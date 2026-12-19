#!/usr/bin/env python3
"""Self-test for implant_spec_matrix.py (synthetic data only)."""
import io
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import implant_spec_matrix as m

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


rows, warns = m.parse_rows(m.SAMPLE)
check("sample parses 8 rows no warnings", len(rows) == 8 and not warns)
rep = m.analyse(rows, low_stock=2, today=date(2026, 12, 19))
check("two platform groups", len(rep) == 2)
rp = [g for g in rep if g["platform"] == "RP"][0]
check("RP holes include 4.8x8 and 4.1? no", (4.8, 8.0) in rp["holes"] and (4.1, 10.0) not in rp["holes"])
check("duplicate 4.1x10 detected", len(rp["dupes"]) == 1 and rp["dupes"][0][0] == (4.1, 10.0))
check("duplicate quantities merged 1+2=3", rp["cell"][(4.1, 10.0)]["quantity"] == 3)
check("zero stock 4.8x12 flagged", [r["sku"] for r in rp["zero"]] == ["IMP-4812RP"])
check("expired lot flagged (2026-12-01 < 2026-12-19)", len(rp["expired"]) == 1)
np_ = [g for g in rep if g["platform"] == "NP"][0]
check("low stock 3.3x10 qty2", len(np_["low"]) == 1)
text = m.render(rep, 2)
check("matrix renders hole dot and flags", "holes" in text and "DUPLICATE" in text and "EXPIRED" in text)

# boundary / bad rows
bad = ("system,diameter_mm,length_mm,platform,quantity\n"
       "S,41,10,RP,3\n"          # cm/inch-style slip -> implausible
       "S,4.1,10,RP,-1\n"        # negative
       "S,x,10,RP,3\n"           # non-numeric
       "S,4.1,10,RP,3\n")
rows2, warns2 = m.parse_rows(bad)
check("bad rows skipped with 3 warnings, 1 kept", len(rows2) == 1 and len(warns2) == 3)
try:
    m.parse_rows("a,b,c\n1,2,3\n")
    check("missing columns raises", False)
except ValueError:
    check("missing columns raises", True)

# CLI end-to-end
with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "inv.csv")
    out_csv = os.path.join(td, "matrix.csv")
    open(src, "w").write(m.SAMPLE)
    r = subprocess.run([sys.executable, os.path.join(HERE, "implant_spec_matrix.py"),
                        src, "--today", "2026-12-19", "--csv-out", out_csv],
                       capture_output=True, text=True)
    check("CLI exit 1 when problems exist", r.returncode == 1)
    check("CLI overall line", "overall:" in r.stdout and "problem(s)" in r.stdout)
    body = open(out_csv).read()
    check("csv-out has hole + out_of_stock rows", "hole" in body and "out_of_stock" in body)
    clean = os.path.join(td, "clean.csv")
    open(clean, "w").write("system,diameter_mm,length_mm,platform,quantity\nS,4.1,10,RP,9\n")
    r2 = subprocess.run([sys.executable, os.path.join(HERE, "implant_spec_matrix.py"), clean],
                        capture_output=True, text=True)
    check("clean inventory exit 0", r2.returncode == 0)
    r3 = subprocess.run([sys.executable, os.path.join(HERE, "implant_spec_matrix.py"),
                         "--sample"], capture_output=True, text=True)
    check("--sample prints CSV", r3.returncode == 0 and r3.stdout.startswith("sku,system"))
    r4 = subprocess.run([sys.executable, os.path.join(HERE, "implant_spec_matrix.py"),
                         os.path.join(td, "nope.csv")], capture_output=True, text=True)
    check("missing file exit 2", r4.returncode == 2)

print(f"\n{ 'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
