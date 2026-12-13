#!/usr/bin/env python3
"""Self-test: synthetic data, full flow + edge cases. Run: python3 test_insole_thickness_map.py"""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import insole_thickness_map as m

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

rows, errs = m.parse(m.SAMPLE)
check("sample parses clean", not errs and len(rows) == 18)
res = m.analyse(rows, 1.2, 8.0, 2.0, 0.5)
check("sample stats", res["stats"]["min_mm"] == 1.8 and res["stats"]["max_mm"] == 6.0)
check("sample no flags", res["flags"] == [])
check("asymmetry arch_medial -0.7 warned", any("ASYM arch_medial" in w for w in res["warnings"]))
heat = m.heatmap_csv(rows)
check("heatmap header+9 zones", heat.count("\n") == 10 and "L_norm_0_1" in heat)
check("heatmap heel normalised 1.000", "heel,6.00,6.00,1.000,1.000,+0.00" in heat)

# Edge cases: thin zone flags, abrupt step warns, bad rows rejected
thin, _ = m.parse("side,zone,thickness_mm\nL,heel,6.0\nL,midfoot,0.8\n")
r2 = m.analyse(thin, 1.2, 8.0, 2.0, 0.5)
check("thin zone flagged", any("THIN L/midfoot" in f for f in r2["flags"]))
check("missing zones warned", any("missing zone" in w for w in r2["warnings"]))
step, _ = m.parse("side,zone,thickness_mm\nR,heel,7.5\nR,arch_medial,3.0\n")
check("abrupt step warned", any("STEP R heel->arch_medial" in w
      for w in m.analyse(step, 1.2, 8.0, 2.0, 0.5)["warnings"]))
for bad, why in [("side,zone,thickness_mm\nX,heel,3\n", "bad side"),
                 ("side,zone,thickness_mm\nL,ankle,3\n", "unknown zone"),
                 ("side,zone,thickness_mm\nL,heel,-1\n", "negative"),
                 ("side,zone,thickness_mm\nL,heel,3\nL,heel,4\n", "duplicate"),
                 ("a,b,c\n1,2,3\n", "bad header")]:
    _, e = m.parse(bad)
    check(f"rejects {why}", bool(e))

# CLI end-to-end
with tempfile.TemporaryDirectory() as d:
    src, out = os.path.join(d, "t.csv"), os.path.join(d, "heat.csv")
    open(src, "w").write(m.SAMPLE)
    p = subprocess.run([sys.executable, os.path.join(HERE, "insole_thickness_map.py"),
                        src, "--out", out, "--json"], capture_output=True, text=True)
    check("CLI exit 0 + json", p.returncode == 0 and json.loads(p.stdout)["stats"]["n"] == 18)
    check("CLI wrote heatmap", os.path.exists(out) and "metatarsal_1" in open(out).read())
    p = subprocess.run([sys.executable, os.path.join(HERE, "insole_thickness_map.py"),
                        "--help"], capture_output=True, text=True)
    check("--help works", p.returncode == 0 and "thickness" in p.stdout)
    p = subprocess.run([sys.executable, os.path.join(HERE, "insole_thickness_map.py"),
                        os.path.join(d, "nope.csv")], capture_output=True, text=True)
    check("missing file exit 2", p.returncode == 2)

print(f"\n{ 'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
