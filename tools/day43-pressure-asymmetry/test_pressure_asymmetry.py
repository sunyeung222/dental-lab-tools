#!/usr/bin/env python3
"""Self-test: synthetic pressures, full flow + edge cases. Run: python3 test_pressure_asymmetry.py"""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pressure_asymmetry as m

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

rows, errs = m.parse(m.SAMPLE)
check("sample parses", not errs and len(rows) == 7)
r = m.analyse(rows, 10, 20)
z = {x["zone"]: x for x in r["zones"]}
# metatarsal_1: (264-201)/232.5 = +27.1% -> flag; hallux (148-121)/134.5=+20.1% -> flag
check("AI math metatarsal_1 +27.1", z["metatarsal_1"]["asymmetry_pct"] == 27.1)
check("AI sign: R-heavier negative", z["metatarsal_4_5"]["asymmetry_pct"] < 0 and z["metatarsal_4_5"]["heavier"] == "R")
check("flags raised", len(r["flags"]) == 2 and any("metatarsal_1" in f for f in r["flags"]))
check("worst zone", r["worst_zone"] == "metatarsal_1")
check("load shares sum 100", abs(r["load_share_left_pct"] + r["load_share_right_pct"] - 100) < 0.11)
check("overall AI left-heavier", r["overall_asymmetry_pct"] > 0)

# Symmetric input: no flags/warnings, AI all zero
sym, _ = m.parse("zone,left_kpa,right_kpa\nheel,300,300\ntoes,50,50\n")
rs = m.analyse(sym, 10, 20)
check("symmetric clean", rs["flags"] == [] and rs["warnings"] == [] and rs["overall_asymmetry_pct"] == 0)

# Edge: one side zero (sensor dropout) flags; both zero warns, no crash/div0
zero, _ = m.parse("zone,left_kpa,right_kpa\nheel,300,0\nmidfoot,0,0\n")
rz = m.analyse(zero, 10, 20)
check("one-side-zero flagged", any("exactly 0" in f for f in rz["flags"]))
check("both-zero warned, AI 0", any("both sides 0" in w for w in rz["warnings"])
      and rz["zones"][1]["asymmetry_pct"] == 0.0)

# Edge: relative vs absolute -- same 30 kPa gap, small zone must outrank heel
rel, _ = m.parse("zone,left_kpa,right_kpa\nheel,315,285\ntoes_2_5,75,45\n")
rr = m.analyse(rel, 10, 20)
check("relative gap ranks toes worst", rr["worst_zone"] == "toes_2_5")

for bad, why in [("zone,left_kpa,right_kpa\nheel,-5,100\n", "negative"),
                 ("zone,left_kpa,right_kpa\nheel,100,100\nheel,90,90\n", "duplicate zone"),
                 ("a,b,c\n1,2,3\n", "bad header"),
                 ("zone,left_kpa,right_kpa\nheel,high,100\n", "non-numeric")]:
    _, e = m.parse(bad); check(f"rejects {why}", bool(e))

with tempfile.TemporaryDirectory() as d:
    src = os.path.join(d, "p.csv"); open(src, "w").write(m.SAMPLE)
    p = subprocess.run([sys.executable, os.path.join(HERE, "pressure_asymmetry.py"), src, "--json"],
                       capture_output=True, text=True)
    check("CLI flags -> exit 1 + json", p.returncode == 1 and json.loads(p.stdout)["worst_zone"] == "metatarsal_1")
    p = subprocess.run([sys.executable, os.path.join(HERE, "pressure_asymmetry.py"), src,
                        "--warn-pct", "30", "--flag-pct", "40"], capture_output=True, text=True)
    check("raised thresholds -> exit 0", p.returncode == 0)
    p = subprocess.run([sys.executable, os.path.join(HERE, "pressure_asymmetry.py"), "--help"],
                       capture_output=True, text=True)
    check("--help works", p.returncode == 0 and "asymmetry" in p.stdout)

print(f"\n{'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
