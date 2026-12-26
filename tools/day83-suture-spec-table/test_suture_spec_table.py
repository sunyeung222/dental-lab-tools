#!/usr/bin/env python3
import subprocess, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
def run(*args):
    return subprocess.run([sys.executable, os.path.join(HERE, "suture_spec_table.py"), *args],
                          capture_output=True, text=True)
r = run()
assert r.returncode == 0 and "11-0" in r.stdout and "0.200-0.249" in r.stdout, r.stdout
r = run("--usp", "3-0")
assert "metric 2" in r.stdout and "0.200-0.249" in r.stdout, r.stdout
r = run("--usp", "1-0")  # label variant of USP 0
assert "USP 0" in r.stdout and "metric 3.5" in r.stdout, r.stdout
r = run("--metric", "2.5")  # the gap: no synthetic USP size
assert r.returncode == 2 and "no synthetic USP" in r.stderr, r.stderr
r = run("--diameter", "0.27")
assert r.returncode == 1 and "metric 2.5" in r.stdout, r.stdout
r = run("--diameter", "0.32")
assert r.returncode == 0 and "USP 2-0" in r.stdout, r.stdout
r = run("--usp", "99-0")
assert r.returncode == 2
r = run("--sample", "--today", "2026-12-26")
assert r.returncode == 1, r.stdout
for token in ["METRIC-MISMATCH", "DIAMETER-OUT-OF-RANGE", "EXPIRED(2026-01-01)", "3 flagged"]:
    assert token in r.stdout, (token, r.stdout)
print("PASS suture-spec-table")
