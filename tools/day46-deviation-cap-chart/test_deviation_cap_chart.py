#!/usr/bin/env python3
"""Self-test: synthetic thickness data, full flow + edge cases. Run: python3 test_deviation_cap_chart.py"""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deviation_cap_chart as m

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

vals, errs = m.parse(m.SAMPLE, "thickness_mm")
check("sample parses n=30", not errs and len(vals) == 30)
r = m.capability(vals, 0.65, 0.85)   # nominal 0.75 +/- 0.10
check("mean near 0.75", abs(r["mean"] - 0.749) < 0.002)
check("sd ~0.012", 0.010 < r["sd"] < 0.014)
check("Cp ~2.7 (0.20/(6*sd))", 2.4 < r["cp"] < 3.0)
check("Cpk close to Cp (well centred)", abs(r["cpk"] - r["cp"]) < 0.15)
check("capable verdict, no OOS, no small-n warning",
      r["verdict"].startswith("capable") and r["out_of_spec"] == 0 and r["warnings"] == [])

# Hand-checkable case: values 8,9,10,11,12 -> mean 10, sd sqrt(2.5)=1.5811
# spec 4..16: Cp = 12/(6*1.5811)=1.265, Cpk same (centred)
rh = m.capability([8, 9, 10, 11, 12], 4, 16)
check("hand case Cp=1.265", abs(rh["cp"] - 1.265) < 0.001 and abs(rh["cpk"] - 1.265) < 0.001)
check("hand case small-n warning", any("n=5" in w for w in rh["warnings"]))

# Off-centre: same spread shifted up -> Cpk < Cp, limiting upper, off-centre warning
ro = m.capability([x + 3 for x in [8, 9, 10, 11, 12]] * 8, 4, 16)
check("off-centre Cpk<Cp, limiting upper", ro["cpk"] < ro["cp"] and ro["limiting_side"] == "upper")
check("off-centre warning", any("off-centre" in w for w in ro["warnings"]))

# Out-of-spec counting
rx = m.capability([0.70, 0.75, 0.80, 0.90, 0.60] * 6, 0.65, 0.85)
check("OOS counted 12/30", rx["out_of_spec"] == 12 and rx["out_of_spec_pct"] == 40.0)

# Edges: zero variance refused, n<2 refused, USL<=LSL refused
for name, fn in [("zero variance refused", lambda: m.capability([0.75] * 30, 0.65, 0.85)),
                 ("n=1 refused", lambda: m.capability([0.75], 0.65, 0.85)),
                 ("USL<=LSL refused", lambda: m.capability([0.7, 0.8], 0.85, 0.65))]:
    try:
        fn(); check(name, False)
    except ValueError:
        check(name, True)

# Histogram marks spec limits
h = m.histogram(vals, 0.65, 0.85)
check("histogram has LSL/USL marks and bars", "<- LSL" in h and "<- USL" in h and "#" in h)

# Parse errors
_, e = m.parse("id,thickness_mm\nA,0.75\nB,oops\nC,\n", "thickness_mm")
check("bad cells line-numbered", len(e) == 2 and "line 3" in e[0])

# CLI end-to-end
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "t.csv"); open(p, "w").write(m.SAMPLE)
    r1 = subprocess.run([sys.executable, os.path.join(HERE, "deviation_cap_chart.py"), p,
                         "--nominal", "0.75", "--tol", "0.10"], capture_output=True, text=True)
    check("CLI capable exit 0, prints Cpk+histogram",
          r1.returncode == 0 and "Cpk=" in r1.stdout and "<- LSL" in r1.stdout)
    r2 = subprocess.run([sys.executable, os.path.join(HERE, "deviation_cap_chart.py"), p,
                         "--lsl", "0.74", "--usl", "0.76", "--json"], capture_output=True, text=True)
    data = json.loads(r2.stdout)
    check("CLI tight spec exit 1, Cpk<1", r2.returncode == 1 and data["cpk"] < 1.0)
    r3 = subprocess.run([sys.executable, os.path.join(HERE, "deviation_cap_chart.py"), p],
                        capture_output=True, text=True)
    check("CLI missing spec exits 2", r3.returncode == 2)
    r4 = subprocess.run([sys.executable, os.path.join(HERE, "deviation_cap_chart.py"), "--help"],
                        capture_output=True, text=True)
    check("CLI --help works", r4.returncode == 0 and "Cp/Cpk" in r4.stdout)

print(f"\n{len(fails)} failure(s)" if fails else "\nall checks passed")
sys.exit(1 if fails else 0)
