#!/usr/bin/env python3
"""Self-test for capa_tracker.py — synthetic register only."""
import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "capa_tracker.py")
FAILURES = []
HEADER = ["capa_id", "source", "description", "owner", "opened_date",
          "due_date", "status", "effectiveness_due_date", "closed_date"]


def run(args, cwd):
    return subprocess.run([sys.executable, TOOL] + args, cwd=cwd,
                          capture_output=True, text=True)


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(name)


def write_csv(path, rows, header=HEADER):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def analyse(path, td, today="2026-12-08", extra=()):
    r = run([path, "--today", today, "--json"] + list(extra), td)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def main():
    with tempfile.TemporaryDirectory() as td:
        # 1. Template as of 2026-12-08: hand-checked expectations.
        tpl = os.path.join(td, "tpl.csv")
        r = run(["--template", "--out", tpl], td)
        check("template written", r.returncode == 0 and os.path.exists(tpl), r.stdout + r.stderr)
        d = analyse(tpl, td)
        check("totals", d["total"] == 6 and d["open"] == 5 and d["closed"] == 1, str(d))
        overdue_ids = [x["capa_id"] for x in d["overdue"]]
        check("overdue set+order", overdue_ids == ["CAPA-2026-003", "CAPA-2026-001"], str(overdue_ids))
        check("overdue days", d["overdue"][0]["days_overdue"] == 68
              and d["overdue"][1]["days_overdue"] == 34, str(d["overdue"]))
        check("due soon", [x["capa_id"] for x in d["due_soon"]] == ["CAPA-2026-002", "CAPA-2026-005"]
              or [x["capa_id"] for x in d["due_soon"]] == ["CAPA-2026-005", "CAPA-2026-002"],
              str(d["due_soon"]))
        check("due-soon sorted by days left",
              d["due_soon"][0]["days_left"] <= d["due_soon"][1]["days_left"], str(d["due_soon"]))
        check("effectiveness overdue",
              [x["capa_id"] for x in d["effectiveness_overdue"]] == ["CAPA-2026-003"]
              and d["effectiveness_overdue"][0]["days_overdue"] == 23,
              str(d["effectiveness_overdue"]))
        # aging of 5 open: opened 10-05 (64d), 11-20 (18d), 09-01 (98d), 12-01 (7d), 11-28 (10d)
        check("aging buckets", d["aging_open"] == {"0-30": 3, "31-60": 0, "61-90": 1,
                                                   ">90": 1, "unknown": 0}, str(d["aging_open"]))
        check("warnings: no owner + no due date",
              any("CAPA-2026-006" in w and "no owner" in w for w in d["warnings"])
              and any("CAPA-2026-006" in w and "no due_date" in w for w in d["warnings"]),
              str(d["warnings"]))

        # 2. Due exactly today = due-soon with 0 days left, not overdue.
        p = os.path.join(td, "a.csv")
        write_csv(p, [["CAPA-1", "ncr", "x", "quality", "2026-12-01", "2026-12-08", "open", "", ""],
                      ["CAPA-2", "ncr", "y", "quality", "2026-12-01", "2026-12-07", "closed", "", "2026-12-07"]])
        d = analyse(p, td)
        check("due today not overdue", d["overdue"] == []
              and d["due_soon"][0]["days_left"] == 0, str(d))
        check("closed past-due not overdue", d["closed"] == 1, str(d))

        # 3. Data-quality warnings: duplicate id, bad date, due<opened,
        #    unknown status, closed without closed_date.
        p2 = os.path.join(td, "b.csv")
        write_csv(p2, [
            ["CAPA-1", "ncr", "x", "quality", "2026-12-01", "2026-12-20", "open", "", ""],
            ["CAPA-1", "ncr", "dup", "quality", "2026-12-02", "2026-12-21", "open", "", ""],
            ["CAPA-2", "ncr", "bad date", "quality", "2026-13-01", "2026-12-20", "open", "", ""],
            ["CAPA-3", "ncr", "backwards", "quality", "2026-12-10", "2026-12-01", "open", "", ""],
            ["CAPA-4", "ncr", "odd status", "quality", "2026-12-01", "2026-12-20", "limbo", "", ""],
            ["CAPA-5", "ncr", "no close date", "quality", "2026-11-01", "2026-11-20", "closed", "", ""],
        ])
        d = analyse(p2, td)
        w = " | ".join(d["warnings"])
        check("duplicate id warning", "duplicate capa_id" in w, w)
        check("bad date warning", "bad opened_date" in w, w)
        check("due before opened warning", "due_date before opened_date" in w, w)
        check("unknown status warning", "unknown status" in w, w)
        check("closed w/o date warning", "closed but no closed_date" in w, w)

        # 4. Errors: missing column, empty file, missing file, bad --today/window.
        p3 = os.path.join(td, "c.csv")
        write_csv(p3, [["CAPA-1", "open"]], header=["capa_id", "status"])
        check("missing columns rejected", run([p3], td).returncode == 2)
        pe = os.path.join(td, "empty.csv")
        open(pe, "w").close()
        check("empty file rejected", run([pe], td).returncode == 2)
        check("missing file rejected", run([os.path.join(td, "nope.csv")], td).returncode == 2)
        check("bad --today rejected", run([tpl, "--today", "08/12/2026"], td).returncode == 2)
        check("bad --window rejected", run([tpl, "--window", "-1"], td).returncode == 2)

        # 5. Action-list CSV: overdue 2 + due-soon 2 + effectiveness 1 = 5 rows.
        out = os.path.join(td, "actions.csv")
        run([tpl, "--today", "2026-12-08", "--out", out], td)
        with open(out, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        check("action CSV rows", len(rows) == 5
              and {r["action"] for r in rows} == {"overdue", "due-soon", "effectiveness-overdue"},
              str(rows))

        # 6. Window parameter respected: window 0 -> nothing due-soon in template.
        d = analyse(tpl, td, extra=["--window", "0"])
        check("window 0", d["due_soon"] == [], str(d["due_soon"]))

        # 7. --help works.
        check("--help", run(["--help"], td).returncode == 0)

    if FAILURES:
        print(f"\n{len(FAILURES)} FAILURE(S): {FAILURES}")
        return 1
    print("\nALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
