#!/usr/bin/env python3
"""Self-test for supplier_score.py — synthetic data only."""
import json
import subprocess
import sys
import tempfile
import os
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import supplier_score as ss

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ok  {name}")
    else:
        FAIL += 1
        print(f"FAIL  {name}  {detail}")


TODAY = date(2026, 12, 9)
W = (0.35, 0.45, 0.20)

rows, warns = ss.load_rows(ss.TEMPLATE)
check("template loads 5 rows, no warnings", len(rows) == 5 and not warns, str(warns))

scored = ss.score(rows, TODAY, W)
by = {r["supplier"]: r for r in scored}

# hand-check Supplier-A: delivery 23/24=95.83, quality 0.7*100+0.3*100=100,
# price: cheapest model-resin is B at 162 -> 162/185*100=87.57
# total = .35*95.83+.45*100+.20*87.57 = 33.54+45+17.51 = 96.06 -> A
a = by["Supplier-A"]
check("A delivery 95.8", abs(a["delivery"] - 95.83) < 0.01, a["delivery"])
check("A quality 100", a["quality"] == 100.0)
check("A price score vs group cheapest", abs(a["price_score"] - 87.57) < 0.01)
check("A total ~96.1 grade A", abs(a["total"] - 96.06) < 0.05 and a["grade"] == "A",
      f"{a['total']} {a['grade']}")

# Supplier-D: licence expired 2026-11-30 -> disqualified despite cheapest film
d = by["Supplier-D"]
check("D disqualified (licence expired)", d["disqualified"] and d["grade"] == "-")
check("D ranked last", scored[-1]["supplier"] == "Supplier-D")
check("D flag names expiry", any("LICENCE-EXPIRED" in f for f in d["flags"]))

# Supplier-B: licence expires 2026-12-20, 11 days -> warning, not disqualified
b = by["Supplier-B"]
check("B expiry warning 11d", any("expires in 11d" in f for f in b["flags"])
      and not b["disqualified"], str(b["flags"]))
# B quality: pass 19/20=95 -> 0.7*95+0.3*95=95.0
check("B quality 95.0", abs(b["quality"] - 95.0) < 1e-9, b["quality"])

# Supplier-E: 4 orders/4 lots -> small-sample flag
check("E small-sample flag", "small-sample" in by["Supplier-E"]["flags"])

# price never compared across materials: C is only... C/D film group,
# C price score = 36/41.5*100 = 86.7 (D still sets baseline even if DQ)
check("C price within film group", abs(by["Supplier-C"]["price_score"] - 86.75) < 0.01)

# missing licence date -> disqualified
rows2, _ = ss.load_rows(
    "supplier,material,orders,on_time,total_lots,reject_lots,coa_pct,unit_price,license_expiry\n"
    "Supplier-X,resin,10,10,10,0,100,100,\n")
s2 = ss.score(rows2, TODAY, W)[0]
check("missing licence date disqualifies", s2["disqualified"]
      and "NO-LICENCE-DATE" in s2["flags"])

# bad rows skipped with warnings: on_time>orders, non-numeric, reject>total
bad = ("supplier,material,orders,on_time,total_lots,reject_lots,coa_pct,unit_price,license_expiry\n"
       "S1,resin,10,11,10,0,100,100,2027-01-01\n"
       "S2,resin,ten,9,10,0,100,100,2027-01-01\n"
       "S3,resin,10,9,10,11,100,100,2027-01-01\n"
       "S4,resin,10,9,10,0,100,100,2027-01-01\n")
rows3, warns3 = ss.load_rows(bad)
check("3 bad rows skipped, 1 kept", len(rows3) == 1 and len(warns3) == 3,
      f"{len(rows3)} {warns3}")

# missing column raises
try:
    ss.load_rows("supplier,material\nS,resin\n")
    check("missing column raises", False)
except ValueError:
    check("missing column raises", True)

# CLI end-to-end: template -> file -> run -> JSON + out CSV
with tempfile.TemporaryDirectory() as td:
    csv_path = os.path.join(td, "sup.csv")
    out_path = os.path.join(td, "rank.csv")
    with open(csv_path, "w") as f:
        f.write(ss.TEMPLATE)
    r = subprocess.run([sys.executable,
                        os.path.join(os.path.dirname(__file__), "supplier_score.py"),
                        csv_path, "--today", "2026-12-09", "--json",
                        "--out", out_path],
                       capture_output=True, text=True)
    check("CLI exit 0", r.returncode == 0, r.stderr)
    data = json.loads(r.stdout)
    # E tops the table on 4 orders but carries the small-sample flag;
    # then C (96.2), A (96.1), B (91.9), disqualified D last
    check("CLI JSON order E,C,A,B,D", [d["supplier"] for d in data] ==
          ["Supplier-E", "Supplier-C", "Supplier-A", "Supplier-B", "Supplier-D"]
          and "small-sample" in data[0]["flags"])
    check("CLI out CSV written", os.path.exists(out_path)
          and "DISQUALIFIED" in open(out_path).read())
    # bad weights rejected
    r2 = subprocess.run([sys.executable,
                         os.path.join(os.path.dirname(__file__), "supplier_score.py"),
                         csv_path, "--weights", "0.5,0.5,0.5"],
                        capture_output=True, text=True)
    check("weights not summing to 1 rejected", r2.returncode != 0)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
