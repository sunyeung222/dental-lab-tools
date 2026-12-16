#!/usr/bin/env python3
"""Self-test for equipment_maint_due.py — synthetic ledger, boundary cases."""
import csv
import io
import os
import subprocess
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import equipment_maint_due as m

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
rep = m.analyse(rows_from(m.SAMPLE), TODAY)
check(rep["active"] == 6, "6 active")
check(rep["skipped"] == {"idle": 1, "retired": 1}, "idle/retired skipped")
# EQ-T01: 2026-10-15 + 45d = 2026-11-29 -> 17d overdue
# EQ-L01: 2026-09-01 + 90d = 2026-11-30 -> 16d overdue
check([i["equipment_id"] for i in rep["overdue"]][:2] == ["EQ-T01", "EQ-L01"],
      "overdue sorted by urgency")
check(rep["overdue"][0]["due"] == "2026-11-29"
      and rep["overdue"][0]["days_left"] == -17, "thermoformer due math")
# EQ-C01: 2026-12-01 + 14d = 2026-12-15 -> 1d overdue, joins overdue list?
# (it must: due yesterday) -> actually overdue has 3 entries
check(len(rep["overdue"]) == 3 and rep["overdue"][-1]["equipment_id"] == "EQ-C01",
      "curing box 1d overdue")
# EQ-P01: 2026-11-20 + 30d = 2026-12-20 -> in 4d, due soon
check([i["equipment_id"] for i in rep["due_soon"]] == ["EQ-P01"], "due soon")
check(rep["due_soon"][0]["days_left"] == 4, "due-soon days")
# EQ-W01 override next_due 2026-12-28 wins over last+interval (2026-12-28 too,
# basis must say ledger) ; EQ-P02 due 2027-01-09 ok
w = [i for i in rep["ok"] if i["equipment_id"] == "EQ-W01"][0]
check(w["basis"] == "ledger next_due" and w["due"] == "2026-12-28", "override wins")
check(rep["warnings"] == [], "sample has no warnings")

# boundary: due today = due soon (not overdue); due in exactly window = soon;
# window+1 = ok
edge = rows_from(
    "equipment_id,name,type,location,last_maint_date,interval_days,next_due,responsible,status\n"
    "EQ-A,A,printer,x,2026-11-16,30,,t,active\n"   # due 2026-12-16 today
    "EQ-B,B,printer,x,2026-11-23,30,,t,active\n"   # due 2026-12-23 = +7
    "EQ-C,C,printer,x,2026-11-24,30,,t,active\n")  # due 2026-12-24 = +8
rep2 = m.analyse(edge, TODAY, due_soon_days=7)
check(rep2["overdue"] == [], "due today is not overdue")
check([i["equipment_id"] for i in rep2["due_soon"]] == ["EQ-A", "EQ-B"],
      "window boundary inclusive")
check([i["equipment_id"] for i in rep2["ok"]] == ["EQ-C"], "window+1 ok")

# ledger errors: future last date, missing interval, dup id, bad interval
bad = rows_from(
    "equipment_id,name,type,location,last_maint_date,interval_days,next_due,responsible,status\n"
    "EQ-X,X,printer,x,2027-01-01,30,,t,active\n"
    "EQ-Y,Y,printer,x,2026-12-01,,,t,active\n"
    "EQ-X,X2,printer,x,2026-12-01,30,,t,active\n"
    "EQ-Z,Z,hovercraft,x,2026-12-01,abc,,t,active\n")
rep3 = m.analyse(bad, TODAY)
check(any("in the future" in w for w in rep3["warnings"]), "future last date")
check(any("EQ-Y" in w and "cannot compute" in w for w in rep3["warnings"]),
      "missing interval")
check(any("duplicate equipment_id EQ-X" in w for w in rep3["warnings"]), "dup id")
check(any("unknown type" in w for w in rep3["warnings"]), "unknown type")
check(any("not an integer" in w for w in rep3["warnings"]), "bad interval")

# CLI end-to-end
here = os.path.dirname(os.path.abspath(__file__))
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td, "equip.csv")
    with open(p, "w") as f:
        f.write(m.SAMPLE)
    r = subprocess.run([sys.executable, os.path.join(here, "equipment_maint_due.py"),
                        p, "--today", "2026-12-16"], capture_output=True, text=True)
    check(r.returncode == 1, "CLI exit 1 when overdue exists")
    check("EQ-T01" in r.stdout and "17d overdue" in r.stdout, "CLI names overdue")
    r = subprocess.run([sys.executable, os.path.join(here, "equipment_maint_due.py"),
                        "--help"], capture_output=True, text=True)
    check(r.returncode == 0 and "maintenance" in r.stdout.lower(), "--help works")

print(f"OK {CHECKS} checks passed")
