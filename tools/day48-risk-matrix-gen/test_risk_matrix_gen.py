#!/usr/bin/env python3
"""Self-test for risk_matrix_gen.py — synthetic data only."""
import csv
import io
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from risk_matrix_gen import analyse, render_matrix, zone, SAMPLE
from collections import Counter

CHECKS = 0


def check(cond, label):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(label)
    print(f"ok {CHECKS}: {label}")


# Grid corners and monotonicity: raising S or P never improves the zone.
order = {"A": 0, "R": 1, "U": 2}
check(zone(1, 1) == "A" and zone(5, 5) == "U", "grid corners A..U")
check(zone(5, 1) == "R", "catastrophic but improbable = reduce, not acceptable")
check(zone(1, 5) == "R", "negligible but frequent = reduce")
mono = all(order[zone(s, p)] <= order[zone(s + 1, p)] and
           order[zone(s, p)] <= order[zone(s, p + 1)]
           for s in range(1, 5) for p in range(1, 5))
check(mono, "grid is monotone in both axes")
try:
    zone(0, 3)
    check(False, "severity 0 must raise")
except ValueError:
    check(True, "severity 0 raises ValueError")

rows = list(csv.DictReader(io.StringIO(SAMPLE)))
report, warnings = analyse(rows)
check(report["total"] == 10 and not warnings, "sample: 10 hazards, no warnings")
check(report["residual_unacceptable"] == [], "sample: nothing residual-unacceptable")
check(set(report["residual_alarp"]) == {"R-01", "R-02", "R-03", "R-04", "R-06", "R-09", "R-10"},
      "critical/catastrophic residuals stay in ALARP zone")
check(report["flagged"].get("R-10") and
      any("no control" in f for f in report["flagged"]["R-10"]),
      "hazard without controls flagged")
check(any("unchanged" in f for f in report["flagged"]["R-10"]),
      "unchanged non-acceptable residual flagged")
r03 = next(r for r in report["records"] if r["id"] == "R-03")
check(r03["zone"] == "U" and r03["residual_zone"] == "R",
      "guide sleeve offset: U before controls, R after")

# Bad data: out-of-range, non-integer, missing residual, residual severity up.
bad = [
    {"id": "B1", "device": "aligner", "hazard": "x", "harm": "y",
     "severity": "6", "probability": "2", "controls": "c",
     "residual_severity": "3", "residual_probability": "1"},
    {"id": "B2", "device": "aligner", "hazard": "x", "harm": "y",
     "severity": "high", "probability": "2", "controls": "c",
     "residual_severity": "", "residual_probability": ""},
    {"id": "B3", "device": "insole", "hazard": "x", "harm": "y",
     "severity": "2", "probability": "5", "controls": "c",
     "residual_severity": "4", "residual_probability": "5"},
    {"id": "B3", "device": "insole", "hazard": "dup", "harm": "y",
     "severity": "1", "probability": "1", "controls": "c",
     "residual_severity": "1", "residual_probability": "1"},
]
rep2, warn2 = analyse(bad)
check(rep2["total"] == 2, "invalid S/P rows skipped, valid kept")
check(any("duplicate id B3" in w for w in warn2), "duplicate id warned")
check(any("residual severity (4) higher" in w for w in warn2),
      "residual severity increase warned")
check(rep2["residual_unacceptable"] == ["B3"], "S4xP5 residual is unacceptable")

lines = render_matrix(Counter({(5, 1): 2}), "t")
check(any("R:2" in ln for ln in lines), "matrix renders cell counts")

# CLI end-to-end.
here = Path(__file__).parent
sample_csv = here / "_sample_tmp.csv"
sample_csv.write_text(SAMPLE, encoding="utf-8")
try:
    run = subprocess.run([sys.executable, str(here / "risk_matrix_gen.py"), str(sample_csv)],
                         capture_output=True, text=True)
    check(run.returncode == 0, "sample CLI exits 0 (no residual unacceptable)")
    check("residual risk (after controls)" in run.stdout, "CLI prints both matrices")
    check("R-10" in run.stdout and "FLAG" in run.stdout, "CLI flags uncontrolled hazard")
finally:
    sample_csv.unlink(missing_ok=True)
m = subprocess.run([sys.executable, str(here / "risk_matrix_gen.py"), "--matrix-only"],
                   capture_output=True, text=True)
check(m.returncode == 0 and "catastrophic" in m.stdout, "--matrix-only with labels")
h = subprocess.run([sys.executable, str(here / "risk_matrix_gen.py"), "--help"],
                   capture_output=True, text=True)
check(h.returncode == 0 and "risk matrix" in h.stdout.lower(), "--help works")

print(f"\nall {CHECKS} checks passed")
