#!/usr/bin/env python3
import csv, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
def run(*args):
    return subprocess.run([sys.executable, os.path.join(HERE, "material_expiry_alert.py"), *args],
                          capture_output=True, text=True)
def run_csv(text, *args):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "in.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return run("--csv", path, *args)
HEADER = "material,lot,qty,unit,expiry,opened_date,opened_life_days\n"

r = run("--help")
assert r.returncode == 0 and "--today" in r.stdout, r.stdout
r = run("--sample", "--today", "2026-12-27")
assert r.returncode == 1, r.stdout
for token in ["EXPIRED  AlignFilm-0.75 LOT-F231",
              "effective=2026-12-31 (opened-life, 4d left)",
              "quarantine (do not use): AlignFilm-0.75 LOT-F231",
              "AlignFilm-0.75: LOT-F245 (2027-01-02) -> LOT-F260 (2027-06-30)",
              "summary: 6 lots, 1 EXPIRED, 2 CRITICAL"]:
    assert token in r.stdout, (token, r.stdout)
# all-OK inventory exits 0
r = run_csv(HEADER + "Film,L1,10,sheet,2027-12-31,,\n", "--today", "2026-12-27")
assert r.returncode == 0 and "1 OK" in r.stdout, r.stdout
# boundary: exactly 7 days left is CRITICAL (exit 1), exactly 30 is WARNING (exit 0)
r = run_csv(HEADER + "Film,L1,10,sheet,2027-01-03,,\n", "--today", "2026-12-27")
assert r.returncode == 1 and "CRITICAL" in r.stdout and "7d left" in r.stdout, r.stdout
r = run_csv(HEADER + "Film,L1,10,sheet,2027-01-26,,\n", "--today", "2026-12-27")
assert r.returncode == 0 and "WARNING" in r.stdout and "30d left" in r.stdout, r.stdout
# opened-life earlier than label binds even when label is far away
r = run_csv(HEADER + "Resin,R1,1,bottle,2028-01-01,2026-12-01,20\n",
            "--today", "2026-12-27")
assert r.returncode == 1 and "EXPIRED" in r.stdout and "2026-12-21" in r.stdout, r.stdout
# boundary: bad date is a usage error (exit 2) naming the lot
r = run_csv(HEADER + "Film,L9,10,sheet,31-12-2027,,\n", "--today", "2026-12-27")
assert r.returncode == 2 and "L9" in r.stderr, r.stderr
# --out writes banded lot list
with tempfile.TemporaryDirectory() as d:
    out = os.path.join(d, "out.csv")
    r = run("--sample", "--today", "2026-12-27", "--out", out)
    assert r.returncode == 1
    with open(out, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 6 and rows[0]["band"] == "EXPIRED", rows
    opened = [x for x in rows if x["lot"] == "LOT-R118"][0]
    assert opened["basis"] == "opened-life" and opened["days_left"] == "4", opened
print("PASS material-expiry-alert")
