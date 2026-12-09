#!/usr/bin/env python3
"""Self-test: synthetic day's work orders incl. bad rows and duplicates."""
import datetime
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tray_label_gen import parse_rows, render, WIDTH

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "tray_label_gen.py")
TODAY = datetime.date(2026, 12, 9)

CSV_TEXT = """case_id,device,arch,stage,process,qty,due,priority,operator
CA-261209-00042-7,aligner,upper,12,thermoforming,1,2026-12-10,normal,op-a
CA-261209-00042-7,aligner,lower,12,thermoforming,1,2026-12-10,normal,op-a
SG-261209-00007-3,surgical guide,,1,post-cure,1,2026-12-09,rush,op-b
IN-261209-0018-5,insole,left,,polishing,2,2026-12-11,low,op-c
DN-261208-00031-2,denture,upper,,packing,1,2026-12-08,normal,op-a
CA-261209-00043-5,aligner,upper,3,thermoforming,1,,normal,op-a
CA-261209-00042-7,aligner,upper,12,thermoforming,1,2026-12-10,normal,op-a
BR-261209-00001-1,brace,right,,printing,0,2026-12-12,whenever,op-d
"""


def run(*argv):
    return subprocess.run([sys.executable, SCRIPT, *argv],
                          capture_output=True, text=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "orders.csv")
        with open(path, "w") as fh:
            fh.write(CSV_TEXT)

        labels, problems = parse_rows(path, TODAY)
        # 5 good trays; missing-due, duplicate tray, qty/priority row out.
        assert len(labels) == 5, labels
        assert len(problems) == 3, problems
        reasons = " | ".join(";".join(p["errors"]) for p in problems)
        assert "missing due" in reasons
        assert "duplicate tray" in reasons
        assert "qty must be >= 1" in reasons
        assert "unknown priority" in reasons
        assert [p["line"] for p in problems] == [7, 8, 9]

        # Rush first even though its due date is not the earliest;
        # overdue denture next; low-priority insole last.
        order = [l["case_id"] for l in labels]
        assert order[0] == "SG-261209-00007-3", order
        assert order[1] == "DN-261208-00031-2", order
        assert order[-1] == "IN-261209-0018-5", order
        assert labels[1]["overdue"] and labels[0]["due_today"]

        text = render(labels, ["QC", "pack"], per_row=1, copies=1)
        assert "*** RUSH ***" in text and "OVERDUE" in text
        assert "stage 12" in text and "[ ]QC" in text
        for line in text.splitlines():
            assert len(line) <= WIDTH, repr(line)

        two_up = render(labels[:2], [], per_row=2, copies=2)
        assert two_up.count("SG-261209-00007-3") == 2  # copies
        assert max(len(l) for l in two_up.splitlines()) <= WIDTH * 2 + 2

        # CLI end-to-end.
        out = run(path, "--today", "2026-12-09")
        assert out.returncode == 0, out.stderr
        assert "5 label(s) ready, 3 row(s) rejected" in out.stderr
        assert "REJECTED line 8" in out.stderr
        strict = run(path, "--today", "2026-12-09", "--strict")
        assert strict.returncode == 1
        only = run(path, "--today", "2026-12-09",
                   "--process", "thermoforming", "--json")
        report = json.loads(only.stdout)
        assert len(report["labels"]) == 2, report
        assert all(l["process"] == "thermoforming"
                   for l in report["labels"])

        # Template is itself a valid input file.
        tmpl = run("--template")
        assert tmpl.returncode == 0
        tpath = os.path.join(tmp, "template.csv")
        with open(tpath, "w") as fh:
            fh.write(tmpl.stdout)
        labels2, problems2 = parse_rows(tpath, TODAY)
        assert len(labels2) == 5 and not problems2, (labels2, problems2)

        # Boundary: header missing a required column -> clean error.
        bad = os.path.join(tmp, "bad.csv")
        with open(bad, "w") as fh:
            fh.write("case_id,device\nX-1,aligner\n")
        out = run(bad)
        assert out.returncode == 2 and "missing required" in out.stderr
        assert "Traceback" not in out.stderr

    print("OK tray-label-gen: 5 labels rush-first/overdue-marked, "
          "3 bad rows rejected with line numbers, copies/2-up/template ok")


if __name__ == "__main__":
    main()
