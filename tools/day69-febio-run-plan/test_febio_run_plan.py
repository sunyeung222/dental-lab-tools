#!/usr/bin/env python3
"""Self-test: grid expansion, cap refusal, placeholder check, template substitution, bad inputs."""
import csv, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
TOOL = HERE / "febio_run_plan.py"
fails = []
def run(args, cwd):
    return subprocess.run([sys.executable, str(TOOL), *args], cwd=cwd, capture_output=True, text=True)
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f" {extra}" if extra and not cond else ""))
    if not cond: fails.append(name)

with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / "params.csv").write_text("param,values\narch_mm,20;24;28\nheel_mm,6;8\nE_MPa,10;25\n")
    r = run(["params.csv", "--prefix", "insole", "--est-min", "12"], d)
    rows = list(csv.DictReader(open(d / "run-plan.csv")))
    check("grid 3x2x2=12 runs", r.returncode == 0 and len(rows) == 12, r.stdout + r.stderr)
    check("unique run ids/logs", len({x["run_id"] for x in rows}) == 12 and len({x["log_file"] for x in rows}) == 12)
    check("first/last combo", rows[0]["arch_mm"] == "20" and rows[-1]["E_MPa"] == "25" and rows[-1]["run_id"] == "insole-012")
    check("command column", rows[0]["command"] == "febio4 -i insole-001.feb -o insole-001.log")
    check("wall time", "144 min" in r.stdout, r.stdout)
    # cap refusal: nothing written
    r = run(["params.csv", "--max-runs", "10", "--out", "nope.csv"], d)
    check("over cap refused, no file", r.returncode == 1 and not (d / "nope.csv").exists(), r.stderr)
    # template substitution + missing placeholder
    (d / "model.feb").write_text("<febio><arch>{arch_mm}</arch><heel>{heel_mm}</heel><E>{E_MPa}</E></febio>")
    r = run(["params.csv", "--prefix", "insole", "--template", "model.feb", "--out-dir", "runs"], d)
    febs = sorted((d / "runs").glob("*.feb"))
    check("12 substituted feb files", r.returncode == 0 and len(febs) == 12, r.stdout + r.stderr)
    check("substitution correct", "<arch>28</arch>" in febs[-1].read_text() and "{" not in febs[-1].read_text())
    (d / "bad.feb").write_text("<arch>{arch_mm}</arch>")
    r = run(["params.csv", "--template", "bad.feb"], d)
    check("missing placeholder refused", r.returncode == 1 and "heel_mm" in r.stderr, r.stderr)
    # bad inputs
    (d / "dup.csv").write_text("param,values\narch_mm,20;20\n")
    check("duplicate values rejected", run(["dup.csv"], d).returncode == 2)
    (d / "empty.csv").write_text("param,values\narch_mm,\n")
    check("empty values rejected", run(["empty.csv"], d).returncode == 2)
    check("missing file exit 2", run(["nope.csv"], d).returncode == 2)
    check("--help", run(["--help"], d).returncode == 0)
print("ALL PASS" if not fails else f"FAILURES: {fails}")
sys.exit(1 if fails else 0)
