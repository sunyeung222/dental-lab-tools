#!/usr/bin/env python3
"""Self-test for calibration_due.py — synthetic data only."""
import json
import os
import subprocess
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calibration_due as cd

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ok  {name}")
    else:
        FAIL += 1
        print(f"FAIL  {name}  {detail}")


# month-end clamping
check("Jan31+1mo -> Feb28", cd.add_months(date(2026, 1, 31), 1) == date(2026, 2, 28))
check("Jan31+1mo leap -> Feb29", cd.add_months(date(2028, 1, 31), 1) == date(2028, 2, 29))
check("Aug31+6mo -> Feb28", cd.add_months(date(2026, 8, 31), 6) == date(2027, 2, 28))
check("normal +12mo", cd.add_months(date(2026, 6, 15), 12) == date(2027, 6, 15))

TODAY = date(2026, 12, 9)
rows, warns = cd.load_rows(cd.TEMPLATE, TODAY)
check("template 6 rows no warnings", len(rows) == 6 and not warns, str(warns))
items = cd.evaluate(rows, TODAY, 30)
by = {r["asset_id"]: r for r in items}

# MIC-02: 2025-11-20 + 12mo = 2026-11-20, 19 days overdue
check("MIC-02 OVERDUE -19d", by["MIC-02"]["state"] == "OVERDUE"
      and by["MIC-02"]["days_left"] == -19, str(by["MIC-02"]["days_left"]))
# CAL-01: 2026-01-05 + 12mo = 2027-01-05, 27 days -> DUE-SOON
check("CAL-01 DUE-SOON 27d", by["CAL-01"]["state"] == "DUE-SOON"
      and by["CAL-01"]["days_left"] == 27)
# SCL-01: 2026-09-01 + 6mo = 2027-03-01 OK, but no cert
check("SCL-01 OK + no-cert flag", by["SCL-01"]["state"] == "OK"
      and "no-cert-on-file" in by["SCL-01"]["flags"])
# TRQ-01 out of service, past due -> separate state + return flag, not OVERDUE
check("TRQ-01 OUT-OF-SERVICE past-due flag",
      by["TRQ-01"]["state"] == "OUT-OF-SERVICE"
      and any("recalibrate before return" in f for f in by["TRQ-01"]["flags"]))
check("sort: overdue first, out-of-service last",
      items[0]["asset_id"] == "MIC-02" and items[-1]["asset_id"] == "TRQ-01")

# due today = DUE-SOON with 0 days, not overdue
rows2, _ = cd.load_rows(
    "asset_id,name,type,location,last_cal_date,interval_months,cert_no,status\n"
    "A1,Caliper,length,QC,2025-12-09,12,C1,in_service\n", TODAY)
it2 = cd.evaluate(rows2, TODAY, 30)[0]
check("due today -> DUE-SOON 0d", it2["state"] == "DUE-SOON" and it2["days_left"] == 0)

# missing last date -> OVERDUE unknown + warning
rows3, warns3 = cd.load_rows(
    "asset_id,name,type,location,last_cal_date,interval_months,cert_no,status\n"
    "A2,Scale,mass,Store,,12,C2,in_service\n", TODAY)
it3 = cd.evaluate(rows3, TODAY, 30)[0]
check("no last date -> OVERDUE unknown", it3["state"] == "OVERDUE"
      and it3["due_date"] is None and len(warns3) == 1)

# duplicate id, bad interval, future date, unknown status
messy = ("asset_id,name,type,location,last_cal_date,interval_months,cert_no,status\n"
         "A1,Caliper,length,QC,2026-01-01,12,C1,in_service\n"
         "A1,Caliper copy,length,QC,2026-01-01,12,C1,in_service\n"
         "A3,Scale,mass,Store,2026-01-01,0,C3,in_service\n"
         "A4,Logger,temp,Store,2027-01-01,12,C4,in_service\n"
         "A5,Mic,thickness,QC,2026-01-01,12,C5,broken\n")
rows4, warns4 = cd.load_rows(messy, TODAY)
check("dup+bad-interval skipped, 3 kept", len(rows4) == 3, str(len(rows4)))
check("4 warnings (dup, interval, future, status)", len(warns4) == 4, str(warns4))
check("future date flagged", "last-cal-in-future"
      in {r["asset_id"]: r for r in rows4}["A4"]["flags"])

# CLI end-to-end
with tempfile.TemporaryDirectory() as td:
    csv_path = os.path.join(td, "reg.csv")
    out_path = os.path.join(td, "action.csv")
    with open(csv_path, "w") as f:
        f.write(cd.TEMPLATE)
    exe = os.path.join(os.path.dirname(__file__), "calibration_due.py")
    r = subprocess.run([sys.executable, exe, csv_path, "--today", "2026-12-09",
                        "--json", "--out", out_path],
                       capture_output=True, text=True)
    check("CLI exit 0", r.returncode == 0, r.stderr)
    data = json.loads(r.stdout)
    check("CLI JSON 6 items, MIC-02 first overdue",
          len(data) == 6 and data[0]["asset_id"] == "MIC-02"
          and data[0]["state"] == "OVERDUE")
    action = open(out_path).read()
    check("action CSV = overdue+due-soon only",
          "MIC-02" in action and "CAL-01" in action and "MIC-01" not in action)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
