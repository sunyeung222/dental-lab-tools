#!/usr/bin/env python3
"""Self-test: full report+flags, clean report, gaps, duplicate/mean>peak/unit-slip rejection."""
import subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
TOOL = HERE / "plantar_report.py"
fails = []
def run(args, cwd):
    return subprocess.run([sys.executable, str(TOOL), *args], cwd=cwd, capture_output=True, text=True)
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f" {extra}" if extra and not cond else ""))
    if not cond: fails.append(name)
FULL = """side,zone,peak_kpa,mean_kpa
L,heel,210,95
R,heel,180,88
L,midfoot,60,30
R,midfoot,55,28
L,forefoot,320,140
R,forefoot,190,102
L,toes,120,60
R,toes,115,58
"""
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / "zones.csv").write_text(FULL)
    r = run(["zones.csv", "--title", "Case INS-1042"], d)
    check("flags exit 1", r.returncode == 1, r.stdout + r.stderr)
    check("peak flag named", "L forefoot peak 320 kPa" in r.stdout, r.stdout)
    check("asymmetry flag (320 vs 190 = 51%)", "forefoot asymmetry 51%" in r.stdout, r.stdout)
    check("highest peak line", "Highest peak: L forefoot at 320 kPa" in r.stdout)
    check("screening disclaimer", "not a clinical judgement" in r.stdout)
    clean = FULL.replace("320", "185").replace("210", "175")
    (d / "clean.csv").write_text(clean)
    r = run(["clean.csv", "-o", "report.md"], d)
    check("clean report exit 0 + file", r.returncode == 0 and "none" in (d / "report.md").read_text(), r.stdout)
    (d / "gap.csv").write_text(FULL.replace("R,toes,115,58\n", ""))
    r = run(["gap.csv"], d)
    check("missing zone = gap, exit 1", r.returncode == 1 and "R/toes" in r.stdout and "not zero-filled" in r.stdout, r.stdout)
    (d / "dup.csv").write_text(FULL + "L,heel,200,90\n")
    check("duplicate row exit 2", run(["dup.csv"], d).returncode == 2)
    (d / "bad.csv").write_text(FULL.replace("L,heel,210,95", "L,heel,95,210"))
    check("mean>peak exit 2", run(["bad.csv"], d).returncode == 2)
    (d / "unit.csv").write_text(FULL.replace("320", "32000"))
    check("unit slip exit 2", run(["unit.csv"], d).returncode == 2)
    check("missing file exit 2", run(["nope.csv"], d).returncode == 2)
    check("--help", run(["--help"], d).returncode == 0)
print("ALL PASS" if not fails else f"FAILURES: {fails}")
sys.exit(1 if fails else 0)
