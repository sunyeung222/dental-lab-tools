#!/usr/bin/env python3
"""Self-test for aligner_tray_map.py with realistic synthetic packing lists."""
import csv
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "aligner_tray_map.py")
sys.path.insert(0, HERE)
import aligner_tray_map as tm  # noqa: E402

CHECKS = 0


def check(cond, label):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(label)
    print(f"ok {CHECKS}: {label}")


def write(path, rows, header=("case_id", "arch", "stage", "stage_total")):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        # Two cases: A = U20/L18, B = U10 only. Shuffled input order.
        rows = ([["CASE-A", "U", s, 20] for s in range(20, 0, -1)]
                + [["CASE-A", "lower", s, 18] for s in range(1, 19)]
                + [["CASE-B", "upper", s, 10] for s in range(1, 11)])
        good = os.path.join(tmp, "good.csv")
        write(good, rows)
        parsed = tm.load_rows(good)
        check(tm.check_completeness(parsed) == [],
              "complete cases pass completeness (aliases U/L normalised)")
        a = tm.assign_slots(parsed, slots_per_tray=12, cols=4)
        check(len(a) == 48, "all 48 aligners assigned")
        # CASE-A U: stages 1-12 tray1, 13-20 tray2; L starts fresh tray3,
        # 13-18 tray4; CASE-B tray5. Upper/lower never share a tray.
        by = {(x["case_id"], x["arch"], x["stage"]): x for x in a}
        check(by[("CASE-A", "U", 1)]["tray"] == 1
              and by[("CASE-A", "U", 12)]["slot"] == 12
              and by[("CASE-A", "U", 13)]["tray"] == 2,
              "tray rolls over at slot capacity in stage order")
        check(by[("CASE-A", "L", 1)]["tray"] == 3,
              "lower arch starts a fresh tray (never mixed with upper)")
        check(by[("CASE-B", "U", 1)]["tray"] == 5,
              "new case starts a fresh tray")
        check(by[("CASE-A", "U", 6)]["row"] == 2
              and by[("CASE-A", "U", 6)]["col"] == 2,
              "slot maps to grid row/col")
        text = tm.render(a, [], 12, 4)
        check("Tray 1: case CASE-A arch U (12/12 slots)" in text
              and "U01" in text and "problems: 0" in text,
              "tray map renders with tick-off grid")

        # Problems: missing stage, duplicate, beyond declared total.
        bad = os.path.join(tmp, "bad.csv")
        write(bad, [["CASE-C", "U", s, 10] for s in [1, 2, 3, 4, 6, 7, 7, 11]])
        problems = tm.check_completeness(tm.load_rows(bad))
        check(any("missing stage(s) 5, 8, 9, 10" in p for p in problems),
              "gaps against declared total named")
        check(any("stage 7 appears 2 times" in p for p in problems),
              "duplicate stage flagged")
        check(any("exceeds declared stage_total" in p for p in problems),
              "stage beyond declared total flagged")
        # Without stage_total, gaps are checked against max stage present.
        nototal = os.path.join(tmp, "nototal.csv")
        write(nototal, [["CASE-D", "L", s] for s in [1, 2, 4]],
              header=("case_id", "arch", "stage"))
        problems = tm.check_completeness(tm.load_rows(nototal))
        check(any("missing stage(s) 3 of 1..4" in p for p in problems),
              "gap detected without declared total")

        # Bad input edges.
        for rows_bad, label in [
                ([["CASE-E", "X", 1, 5]], "unknown arch rejected"),
                ([["CASE-E", "U", 0, 5]], "stage 0 rejected"),
                ([["CASE-E", "U", "two", 5]], "non-integer stage rejected")]:
            p = os.path.join(tmp, "edge.csv")
            write(p, rows_bad)
            try:
                tm.load_rows(p)
                check(False, label)
            except ValueError:
                check(True, label)

        # CLI exit codes + csv-out.
        out_csv = os.path.join(tmp, "map.csv")
        r = subprocess.run([sys.executable, TOOL, good, "--csv-out", out_csv],
                           capture_output=True, text=True)
        check(r.returncode == 0 and os.path.exists(out_csv),
              "CLI complete packing exits 0 + csv-out")
        lines = open(out_csv, encoding="utf-8").read().strip().splitlines()
        check(lines[0] == "case_id,arch,stage,tray,slot,row,col"
              and len(lines) == 49, "slot CSV has header + 48 rows")
        r = subprocess.run([sys.executable, TOOL, bad],
                           capture_output=True, text=True)
        check(r.returncode == 1 and "PROBLEM" in r.stdout,
              "CLI incomplete packing exits 1")
        r = subprocess.run([sys.executable, TOOL, good, "--slots", "4",
                            "--cols", "8"], capture_output=True, text=True)
        check(r.returncode == 2, "cols > slots rejected")
        r = subprocess.run([sys.executable, TOOL, "--help"],
                           capture_output=True, text=True)
        check(r.returncode == 0 and "tray" in r.stdout.lower(),
              "--help works")
    print(f"ALL {CHECKS} CHECKS PASSED")


if __name__ == "__main__":
    main()
