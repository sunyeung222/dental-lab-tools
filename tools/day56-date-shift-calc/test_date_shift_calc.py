#!/usr/bin/env python3
"""Self-test for date_shift_calc with synthetic data."""
import os
import subprocess
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import date_shift_calc as dc

HERE = os.path.dirname(os.path.abspath(__file__))
checks = 0

def ok(cond, msg):
    global checks
    checks += 1
    assert cond, msg

# month-end clamping, incl. leap year (the classic hand-count error)
ok(dc.add_months(date(2026, 1, 31), 1) == date(2026, 2, 28), "Jan31+1mo")
ok(dc.add_months(date(2028, 1, 31), 1) == date(2028, 2, 29), "leap Feb29")
ok(dc.add_months(date(2026, 1, 31), 12) == date(2027, 1, 31), "+12mo exact")
ok(dc.add_months(date(2026, 3, 31), -1) == date(2026, 2, 28), "backwards")
ok(dc.shift(date(2026, 12, 17), 1, "years") == date(2027, 12, 17), "years")
ok(dc.shift(date(2026, 12, 17), 2, "weeks") == date(2026, 12, 31), "weeks")
ok(dc.shift(date(2026, 6, 15), 180, "days") == date(2026, 12, 12), "days")

# business days: 2026-12-17 is a Thursday; +5bd skips the weekend
ok(date(2026, 12, 17).weekday() == 3, "anchor weekday Thu")
ok(dc.add_business_days(date(2026, 12, 17), 5) == date(2026, 12, 24),
   "+5 business days -> Thu 24th")
ok(dc.add_business_days(date(2026, 12, 17), 0) == date(2026, 12, 17),
   "zero offset boundary")
ok(dc.add_business_days(date(2026, 12, 24), -5) == date(2026, 12, 17),
   "negative business days round-trip")
hol = frozenset({date(2026, 12, 25)})
ok(dc.add_business_days(date(2026, 12, 24), 1, hol) == date(2026, 12, 28),
   "holiday + weekend skipped")

try:
    dc.shift(date(2026, 1, 1), 1, "fortnights"); ok(False, "bad unit")
except ValueError:
    ok(True, "unknown unit rejected")

with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "dates.csv"); open(f, "w").write(dc.SAMPLE)
    proc = subprocess.run([sys.executable,
                           os.path.join(HERE, "date_shift_calc.py"), f,
                           "--today", "2026-12-17"],
                          capture_output=True, text=True)
    ok(proc.returncode == 1, "expired items -> exit 1")
    ok("EXPIRED  STERILE-C" in proc.stdout, "sterile expiry flagged")
    ok("2026-12-24" in proc.stdout, "delivery promise date computed")
    ok("5 dates calculated, 1 expired, 2 due-soon" in proc.stdout,
       f"summary: {proc.stdout.splitlines()[-1]}")
    # bad row does not kill the batch
    open(f, "w").write("item_id,base_date,offset,unit\n"
                       "X,not-a-date,3,days\nY,2026-12-17,10,days\n")
    proc = subprocess.run([sys.executable,
                           os.path.join(HERE, "date_shift_calc.py"), f,
                           "--today", "2026-12-17"],
                          capture_output=True, text=True)
    ok(proc.returncode == 0 and "2026-12-27" in proc.stdout
       and "warning" in proc.stderr, "bad row warned, rest computed")
    proc = subprocess.run([sys.executable,
                           os.path.join(HERE, "date_shift_calc.py"),
                           "--help"], capture_output=True, text=True)
    ok(proc.returncode == 0 and "--warn-days" in proc.stdout, "--help")

print(f"PASS {checks} checks")
