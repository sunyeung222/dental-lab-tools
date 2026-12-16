#!/usr/bin/env python3
"""Self-test for change_control_log.py — synthetic ledger, boundary cases."""
import csv
import io
import os
import subprocess
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import change_control_log as m

CHECKS = 0


def check(cond, label):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(label)


def rows_from(text):
    return [{(k or "").strip(): (v or "").strip() for k, v in r.items()}
            for r in csv.DictReader(io.StringIO(text))]


TODAY = date(2026, 12, 16)
sample = rows_from(m.SAMPLE)
rep = m.analyse(sample, TODAY)

check(rep["total"] == 7 and rep["open"] == 5 and rep["closed"] == 2, "counts")
check(rep["open_by_risk"].get("high") == 2, "open high-risk count")
# CC-2026-004 approved, planned 2026-12-10 -> 6d overdue implementation
check([r["id"] for r in rep["overdue_implementation"]] == ["CC-2026-004"],
      "overdue implementation id")
check(rep["overdue_implementation"][0]["days_overdue"] == 6, "overdue days")
# CC-2026-002 effectiveness due 2026-12-01 -> 15d overdue; CC-2026-003 due
# 2026-12-19 not yet due
check([r["id"] for r in rep["overdue_effectiveness"]] == ["CC-2026-002"],
      "overdue effectiveness id")
check(rep["overdue_effectiveness"][0]["days_overdue"] == 15, "eff overdue days")
# CC-2026-007 closed with result pass but no effectiveness date -> warning
check(any("CC-2026-007" in w and "no effectiveness" in w for w in rep["warnings"]),
      "fake closure warning")
check(rep["high_risk_without_validation"] == [], "no high-risk w/o validation in sample")
check(m.next_id(sample, 2026) == "CC-2026-008", "next id")
check(m.next_id(sample, 2027) == "CC-2027-001", "next id new year resets")

# boundary: planned/effectiveness due exactly today is NOT overdue
edge = rows_from(
    "id,request_date,category,title,reason,risk,validation_required,approver,"
    "approval_date,status,planned_date,implemented_date,effectiveness_due,"
    "effectiveness_date,effectiveness_result\n"
    "CC-2026-010,2026-12-01,process,A,r,low,no,x,2026-12-05,approved,2026-12-16,,,,\n"
    "CC-2026-011,2026-11-01,process,B,r,low,no,x,2026-11-05,implemented,"
    "2026-11-10,2026-11-10,2026-12-16,,\n")
rep2 = m.analyse(edge, TODAY)
check(rep2["overdue_implementation"] == [], "due today != overdue impl")
check(rep2["overdue_effectiveness"] == [], "due today != overdue eff")

# implemented without approval + high risk without validation + dup id
bad = rows_from(
    "id,request_date,category,title,reason,risk,validation_required,approver,"
    "approval_date,status,planned_date,implemented_date,effectiveness_due,"
    "effectiveness_date,effectiveness_result\n"
    "CC-2026-020,2026-11-01,material,C,r,high,no,,,implemented,2026-11-10,"
    "2026-11-09,,,\n"
    "CC-2026-020,2026-11-02,material,D,r,low,no,x,2026-11-03,draft,2027-01-01,,,,\n"
    "CC-2026-021,2026-11-01,weird,E,r,extreme,maybe,x,not-a-date,limbo,,,,,\n")
rep3 = m.analyse(bad, TODAY)
check(any("no approval date" in w for w in rep3["warnings"]), "impl w/o approval")
check(any("duplicate id CC-2026-020" in w for w in rep3["warnings"]), "dup id")
check(any("unknown category" in w for w in rep3["warnings"]), "unknown category")
check(any("unknown risk" in w for w in rep3["warnings"]), "unknown risk")
check(any("bad approval_date" in w for w in rep3["warnings"]), "bad date")
check(rep3["high_risk_without_validation"] == ["CC-2026-020"], "high no validation")
check(rep3["effectiveness_due_missing"] == ["CC-2026-020"], "eff due missing")

# CLI end-to-end: sample -> analyse -> exit code 1 (overdue effectiveness)
here = os.path.dirname(os.path.abspath(__file__))
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td, "changes.csv")
    with open(p, "w") as f:
        f.write(m.SAMPLE)
    r = subprocess.run([sys.executable, os.path.join(here, "change_control_log.py"),
                        p, "--today", "2026-12-16"], capture_output=True, text=True)
    check(r.returncode == 1, "CLI exit 1 on overdue effectiveness")
    check("CC-2026-002" in r.stdout and "OVERDUE effectiveness" in r.stdout,
          "CLI names overdue change")
    r = subprocess.run([sys.executable, os.path.join(here, "change_control_log.py"),
                        p, "--today", "2026-12-16", "--next-id"],
                       capture_output=True, text=True)
    check(r.stdout.strip() == "CC-2026-008", "CLI next-id")
    r = subprocess.run([sys.executable, os.path.join(here, "change_control_log.py"),
                        "--help"], capture_output=True, text=True)
    check(r.returncode == 0 and "change" in r.stdout.lower(), "--help works")

print(f"OK {CHECKS} checks passed")
