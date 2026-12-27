#!/usr/bin/env python3
import csv, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
def run(*args):
    return subprocess.run([sys.executable, os.path.join(HERE, "preop_model_check.py"), *args],
                          capture_output=True, text=True)
def run_csv(text, *args):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "in.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return run("--csv", path, *args)

r = run("--help")
assert r.returncode == 0 and "--tol" in r.stdout, r.stdout
r = run("--sample")
assert r.returncode == 1, r.stdout
for token in ["CASE-001 mandible", "PASS", "inch/mm unit mix-up",
              "cm/mm unit mix-up", "mirror-image risk",
              "engrave scale label", "hollow wall 0.9 mm",
              "summary: 6 cases, 2 PASS, 1 WARN, 3 FAIL"]:
    assert token in r.stdout, (token, r.stdout)
# all-good file passes with exit 0 (1:1 solid + 1:2 hollow thick wall)
r = run_csv("case_id,anatomy,scale,measured_mm,reference_mm,label_left_right,hollow,wall_mm\n"
            "A-1,mandible,1.0,100.5,100.0,left,no,\n"
            "A-2,skull,0.5,85.4,170.0,yes,yes,2.5\n")
assert r.returncode == 0 and "2 PASS, 0 WARN, 0 FAIL" in r.stdout, r.stdout
# 3% deviation fails at default tol, passes with --tol 5
borderline = ("case_id,anatomy,scale,measured_mm,reference_mm,label_left_right,hollow,wall_mm\n"
              "B-1,pelvis,1.0,103.0,100.0,yes,no,\n")
r = run_csv(borderline)
assert r.returncode == 1 and "scale deviation +3.0%" in r.stdout, r.stdout
r = run_csv(borderline, "--tol", "5")
assert r.returncode == 0 and "PASS" in r.stdout, r.stdout
# boundary: zero reference dimension is a FAIL, not a crash
r = run_csv("case_id,anatomy,scale,measured_mm,reference_mm,label_left_right,hollow,wall_mm\n"
            "C-1,femur,1.0,400.0,0,yes,no,\n")
assert r.returncode == 1 and "must be > 0" in r.stdout, r.stdout
# boundary: missing column is a usage error (exit 2) naming the column
r = run_csv("case_id,anatomy,scale\nD-1,skull,1.0\n")
assert r.returncode == 2 and "measured_mm" in r.stderr, r.stderr
# --out writes a result CSV with one row per case
with tempfile.TemporaryDirectory() as d:
    out = os.path.join(d, "out.csv")
    r = run("--sample", "--out", out)
    assert r.returncode == 1
    with open(out, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 6 and rows[2]["status"] == "FAIL", rows
    assert "inch/mm" in rows[2]["notes"], rows[2]
print("PASS preop-model-check")
