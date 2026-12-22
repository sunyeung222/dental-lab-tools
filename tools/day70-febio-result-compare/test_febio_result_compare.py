#!/usr/bin/env python3
"""Self-test: identical logs OK, verdict/time/iteration regressions, strict events, bad input."""
import subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
TOOL = HERE / "febio_result_compare.py"
fails = []
def run(args, cwd):
    return subprocess.run([sys.executable, str(TOOL), *args], cwd=cwd, capture_output=True, text=True)
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f" {extra}" if extra and not cond else ""))
    if not cond: fails.append(name)
def log(steps, iters_per, end="NORMAL TERMINATION", fail_at=None, extra=""):
    out = []
    for s in range(1, steps + 1):
        out.append(f"==== time step {s} ====")
        out += [f"iteration # {i}" for i in range(1, iters_per + 1)]
        if fail_at == s:
            out.append("negative jacobian detected")
        else:
            out.append(f"time step {s} converged at time {s / steps:g}")
    if extra: out.append(extra)
    if end: out.append(f"==== {end} ====")
    return "\n".join(out) + "\n"

with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / "base.log").write_text(log(10, 3))
    (d / "same.log").write_text(log(10, 3))
    r = run(["base.log", "same.log"], d)
    check("identical logs OK", r.returncode == 0 and "OK:" in r.stdout, r.stdout + r.stderr)
    (d / "died.log").write_text(log(10, 3, end="ERROR TERMINATION", fail_at=7))
    r = run(["base.log", "died.log"], d)
    check("verdict+time regression", r.returncode == 1 and "REGRESSION" in r.stdout and "COMPLETED -> FAILED" in r.stdout, r.stdout)
    (d / "slow.log").write_text(log(10, 6))  # 60 vs 30 iterations = +100%
    r = run(["base.log", "slow.log"], d)
    check("iteration blow-up regression", r.returncode == 1 and "iterations 30 -> 60" in r.stdout, r.stdout)
    r = run(["--iter-pct", "150", "base.log", "slow.log"], d)
    check("raised iter threshold passes", r.returncode == 0, r.stdout)
    (d / "cutback.log").write_text(log(10, 3, extra=""))  # placeholder replaced below
    txt = log(10, 3).replace("time step 5 converged", "negative jacobian detected\ntime step 5 converged")
    (d / "cutback.log").write_text(txt)
    r = run(["base.log", "cutback.log"], d)
    check("recovered cutback = note only", r.returncode == 0 and "failure events 0 -> 1" in r.stdout, r.stdout)
    r = run(["--strict", "base.log", "cutback.log"], d)
    check("strict cutback = regression", r.returncode == 1, r.stdout)
    (d / "empty.log").write_text("")
    check("empty log exit 2", run(["base.log", "empty.log"], d).returncode == 2)
    check("missing file exit 2", run(["base.log", "nope.log"], d).returncode == 2)
    check("--help", run(["--help"], d).returncode == 0)
print("ALL PASS" if not fails else f"FAILURES: {fails}")
sys.exit(1 if fails else 0)
