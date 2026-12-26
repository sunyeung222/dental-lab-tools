#!/usr/bin/env python3
import subprocess, sys, tempfile, os
HERE = os.path.dirname(os.path.abspath(__file__))
def run(*args):
    return subprocess.run([sys.executable, os.path.join(HERE, "brace_size_grid.py"), *args],
                          capture_output=True, text=True)
r = run("--sample")
assert r.returncode == 1, r.stdout + r.stderr
for token in ["BR-001 wrist L", "-> S", "OUT-OF-RANGE", "UNIT-SUSPECT", "ASYMMETRY(1.7cm)", "BETWEEN-SIZES"]:
    assert token in r.stdout, (token, r.stdout)
r = run("--circumference", "19.5", "--base-cm", "19.5")
assert r.returncode == 0 and "-> M scale=1.000" in r.stdout, r.stdout
r = run("--circumference", "15.0")  # exact boundary -> upper band, between-sizes
assert "-> S" in r.stdout and "BETWEEN-SIZES" in r.stdout, r.stdout
r = run("--bands", "S:14-17,M:18-20", "--circumference", "16")  # gap in bands
assert r.returncode == 2 and "not contiguous" in r.stderr, r.stderr
with tempfile.TemporaryDirectory() as d:
    bad = os.path.join(d, "bad.csv"); out = os.path.join(d, "out.csv")
    open(bad, "w").write("case_id,site,side,circumference_cm\nX,wrist,L,abc\nY,wrist,L,19.0\n")
    r = run(bad, "--out", out)
    assert r.returncode == 1 and "BAD-VALUE" in r.stdout, r.stdout
    assert "Y,wrist,L,19.0,,M" in open(out).read()
    r = run(os.path.join(d, "missing.csv"))
    assert r.returncode == 2
print("PASS brace-size-grid")
