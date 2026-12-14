#!/usr/bin/env python3
"""Self-test: synthetic gait series, full flow + edge cases. Run: python3 test_gait_cycle_split.py"""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gait_cycle_split as m

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

rows, errs = m.parse(m.sample_csv(), "time_s", "total_kpa")
check("sample parses, 661 samples", not errs and len(rows) == 661)
r = m.split_cycles(rows)
check("6 peaks -> 5 cycles", r["peaks"] == 6 and len(r["cycles"]) == 5)
check("mean duration ~1.06 s", abs(r["summary"]["mean_duration_s"] - 1.064) < 0.02)
check("cadence ~56 steps/min (single foot)", 54 < r["summary"]["mean_cadence_steps_min"] < 59)
check("peak load near 344 max amp+base", max(c["peak_load"] for c in r["cycles"]) > 330)
check("impulse positive and ordered", all(c["impulse_load_s"] > 50 for c in r["cycles"]))
check("stance fraction in (0,1)", all(0 < c["stance_frac"] < 1 for c in r["cycles"]))
check("regular trial: low duration CV, no warning",
      r["summary"]["duration_cv_pct"] < 5 and r["warnings"] == [])

# Edge: flat line (standing still / dead sensor) -> no cycles, warning, no crash
flat = [(i / 100, 200.0) for i in range(300)]
rf = m.split_cycles(flat)
check("flat series: <=1 peak, 0 cycles, warned", len(rf["cycles"]) == 0 and rf["warnings"])

# Edge: a pause mid-trial (one 3 s gap) must warn about duration spread
pause = []
for i in range(801):
    t = i / 100
    import math
    v = 4 + sum(a * math.exp(-((t - p) ** 2) / (2 * 0.16 ** 2))
                for p, a in [(0.5, 320), (1.55, 320), (4.6, 320), (5.65, 320), (6.7, 320)])
    pause.append((t, v))
rp = m.split_cycles(pause)
check("pause trial warns", any("1.5x" in w for w in rp["warnings"]) and len(rp["cycles"]) == 4)

# Edge: double-bump within one stance must not split into two cycles
import math
dbl = [(i / 100, 4 + 300 * math.exp(-((i / 100 - 1.0) ** 2) / (2 * 0.13 ** 2))
        + 260 * math.exp(-((i / 100 - 1.35) ** 2) / (2 * 0.13 ** 2))
        + 310 * math.exp(-((i / 100 - 2.1) ** 2) / (2 * 0.13 ** 2))) for i in range(301)]
rd = m.split_cycles(dbl)
check("double-bump stance = 1 cycle", rd["peaks"] == 2 and len(rd["cycles"]) == 1)

# Parse errors: non-monotonic time, negative load, wrong header
_, e1 = m.parse("time_s,total_kpa\n0,10\n0.5,20\n0.4,30\n", "time_s", "total_kpa")
check("non-monotonic time rejected", any("not strictly increasing" in e for e in e1))
_, e2 = m.parse("time_s,total_kpa\n" + "\n".join(f"{i/10},-5" for i in range(12)), "time_s", "total_kpa")
check("negative load rejected", any("negative" in e for e in e2))
_, e3 = m.parse("t,force\n0,1\n", "time_s", "total_kpa")
check("wrong header rejected", bool(e3))

# CLI end-to-end: --sample -> file -> run -> --json; flat file exits 1
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "gait.csv")
    open(p, "w").write(m.sample_csv())
    out = subprocess.run([sys.executable, os.path.join(HERE, "gait_cycle_split.py"), p, "--json"],
                         capture_output=True, text=True)
    data = json.loads(out.stdout)
    check("CLI json exit 0, 5 cycles", out.returncode == 0 and data["summary"]["cycles"] == 5)
    pf = os.path.join(d, "flat.csv")
    open(pf, "w").write("time_s,total_kpa\n" + "\n".join(f"{i/100},200" for i in range(300)))
    out2 = subprocess.run([sys.executable, os.path.join(HERE, "gait_cycle_split.py"), pf],
                          capture_output=True, text=True)
    check("CLI flat exits 1 with WARNING", out2.returncode == 1 and "WARNING" in out2.stdout)
    out3 = subprocess.run([sys.executable, os.path.join(HERE, "gait_cycle_split.py"), "--help"],
                          capture_output=True, text=True)
    check("CLI --help works", out3.returncode == 0 and "gait cycles" in out3.stdout)

print(f"\n{len(fails)} failure(s)" if fails else "\nall checks passed")
sys.exit(1 if fails else 0)
