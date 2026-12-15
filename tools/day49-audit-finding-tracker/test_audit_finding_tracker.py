#!/usr/bin/env python3
"""Self-test for audit_finding_tracker.py — synthetic data only."""
import csv
import io
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from audit_finding_tracker import analyse, aging_bucket, SAMPLE

CHECKS = 0


def check(cond, label):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(label)
    print(f"ok {CHECKS}: {label}")


check(aging_bucket(0) == "0-30d" and aging_bucket(30) == "0-30d", "aging bucket low edge")
check(aging_bucket(31) == "31-90d" and aging_bucket(200) == ">180d", "aging bucket high")

rows = list(csv.DictReader(io.StringIO(SAMPLE)))
report, warnings = analyse(rows, date(2026, 12, 15))
check(report["total"] == 12 and report["open"] == 9 and report["closed"] == 3,
      "sample: 12 findings, 9 open, 3 closed")
check(report["closure_rate_pct"] == 25.0, "closure rate 25%")
check(report["open_by_grade"] == {"minor": 5, "major": 1, "observation": 3},
      "open by grade")
check(report["major_open"] == ["NC-04"], "one major still open (design verification)")
overdue_ids = [r["id"] for r in report["overdue"]]
check(overdue_ids == ["NC-03", "NC-05"], "overdue sorted worst-first (NC-03, NC-05)")
check(report["overdue"][0]["days_overdue"] == 51, "NC-03 is 51 days overdue")
check([r["id"] for r in report["due_soon"]] == ["NC-07", "NC-04"],
      "due-soon within 14d, sorted by due date")
check(report["open_by_clause"].get("7.5.1") == 2, "clause 7.5.1 recurs (2 open)")
check(any("NC-10" in w and "no closure evidence" in w for w in warnings),
      "closed-without-evidence warned (NC-10)")
check(len(warnings) == 1, f"only the NC-10 warning in sample ({warnings})")

# Boundary: due today is not overdue; closed past due is not overdue.
edge = [
    {"id": "E1", "audit_date": "2026-12-01", "grade": "minor", "status": "open",
     "due_date": "2026-12-15", "process": "qc", "clause": "8.2.4"},
    {"id": "E2", "audit_date": "2026-11-01", "grade": "major", "status": "closed",
     "due_date": "2026-11-20", "closure_date": "2026-12-10", "evidence": "报告",
     "process": "qc", "clause": "8.2.4"},
]
rep_e, _ = analyse(edge, date(2026, 12, 15))
check(rep_e["overdue"] == [], "due-today and closed-late are not overdue-open")
check([r["id"] for r in rep_e["due_soon"]] == ["E1"], "due today counts as due-soon")

# Bad data: duplicate, unknown grade/status, due before audit, closed w/o date.
bad = [
    {"id": "B1", "audit_date": "2026-12-10", "grade": "huge", "status": "limbo",
     "due_date": "2026-12-01"},
    {"id": "B1", "audit_date": "bad", "grade": "minor", "status": "closed",
     "due_date": "", "closure_date": "", "evidence": ""},
    {"id": "", "audit_date": "2026-12-01", "grade": "minor", "status": "open",
     "due_date": "2027-01-01"},
]
rep2, warn2 = analyse(bad, date(2026, 12, 15))
check(rep2["total"] == 2, "row without id skipped")
check(any("duplicate id B1" in w for w in warn2), "duplicate warned")
check(any("unknown grade" in w for w in warn2), "unknown grade warned")
check(any("due_date 2026-12-01 before audit_date" in w for w in warn2),
      "due-before-audit warned")
check(any("closed but no closure_date" in w for w in warn2), "closed w/o date warned")

# CLI end-to-end.
here = Path(__file__).parent
sample_csv = here / "_sample_tmp.csv"
sample_csv.write_text(SAMPLE, encoding="utf-8")
try:
    run = subprocess.run([sys.executable, str(here / "audit_finding_tracker.py"),
                          str(sample_csv), "--today", "2026-12-15"],
                         capture_output=True, text=True)
    check(run.returncode == 1, "sample with overdue findings exits 1 (gate)")
    check("OVERDUE" in run.stdout and "NC-03" in run.stdout, "CLI lists overdue")
    check("MAJOR findings still open: NC-04" in run.stdout, "CLI lists open major")
    check("NC-10" in run.stderr, "evidence warning on stderr")
finally:
    sample_csv.unlink(missing_ok=True)
h = subprocess.run([sys.executable, str(here / "audit_finding_tracker.py"), "--help"],
                   capture_output=True, text=True)
check(h.returncode == 0 and "audit finding" in h.stdout.lower(), "--help works")

print(f"\nall {CHECKS} checks passed")
