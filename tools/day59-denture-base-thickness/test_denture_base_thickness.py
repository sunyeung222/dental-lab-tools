#!/usr/bin/env python3
"""Self-test for denture_base_thickness.py (synthetic data only)."""
import csv
import os
import statistics
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from denture_base_thickness import SAMPLE, analyse, load  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
checks = 0


def ok(cond, label):
    global checks
    assert cond, label
    checks += 1


def rows(text):
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    head = lines[0].split(",")
    return [dict(zip(head, ln.split(","))) for ln in lines[1:]]


# --- 1. Realistic synthetic full flow (the shipped sample) ---------------
rep = analyse(rows(SAMPLE))
by = {(a["case_id"], a["arch"]): a for a in rep["arches"]}
ok(rep["summary"]["cases"] == 3, "3 cases")
ok(rep["summary"]["arches"] == 4, "4 arches")
ok(rep["summary"]["points"] == 20, "20 points")
ok(not rep["warnings"], "sample has no warnings")

a = by[("D-2601", "upper")]
vals = [2.42, 2.35, 2.51, 2.18, 2.24, 1.86]
ok(a["n"] == 6, "D-2601 upper n")
ok(a["mean_mm"] == round(statistics.fmean(vals), 3), "mean")
ok(a["sd_mm"] == round(statistics.stdev(vals), 3), "sample SD")
ok(a["min_mm"] == 1.86 and a["thinnest_point"] == "flange_front",
   "thinnest point named")
ok(a["max_mm"] == 2.51 and a["thickest_point"] == "palate_right",
   "thickest point named")
ok(a["verdict"] == "PASS", "in-spec arch passes")

a = by[("D-2602", "upper")]
ok(a["verdict"] == "FAIL", "thin palate fails the arch")
ok(a["thin_points"] == [{"point": "palate_midline", "mm": 1.32}],
   "thin point listed with value")
ok(a["thinnest_point"] == "palate_midline", "thinnest is the thin point")

a = by[("D-2603", "lower")]
ok(a["verdict"] == "WARN", "thick-only arch warns, does not fail")
ok(a["thick_points"] == [{"point": "lingual_left", "mm": 3.42}],
   "thick point listed")
ok(rep["any_fail"] is True, "any_fail set by D-2602")
s = rep["summary"]
ok((s["pass_cases"], s["warn_cases"], s["fail_cases"]) == (1, 1, 1),
   "case verdict counts")
ok(s["overall_thinnest"] == {"case_id": "D-2602", "arch": "upper",
                             "point": "palate_midline", "mm": 1.32},
   "overall thinnest")

# --- 2. Boundary: exactly on a limit is in spec --------------------------
rep = analyse(rows("""case_id,arch,point,thickness_mm
B1,upper,p1,1.5
B1,upper,p2,3.0
B1,upper,p3,2.0
"""))
ok(rep["arches"][0]["verdict"] == "PASS", "limit values pass")
ok(rep["any_fail"] is False, "no fail on boundary")

# --- 3. Configurable spec changes the verdict ----------------------------
rep = analyse(rows(SAMPLE), min_mm=2.0, max_mm=2.5)
by = {(a["case_id"], a["arch"]): a for a in rep["arches"]}
ok(by[("D-2601", "upper")]["verdict"] == "FAIL",
   "tighter min turns 1.86 flange into a fail")
ok(by[("D-2601", "lower")]["verdict"] == "FAIL",
   "1.97 ridge fails a 2.0 min")

# --- 4. Single-point case: SD is n/a, no crash ---------------------------
rep = analyse(rows("""case_id,arch,point,thickness_mm
S1,lower,ridge_left,2.10
"""))
a = rep["arches"][0]
ok(a["n"] == 1 and a["sd_mm"] is None, "single point SD is None")
ok(a["mean_mm"] == a["min_mm"] == a["max_mm"] == 2.10, "single point stats")
ok(a["verdict"] == "PASS", "single in-spec point passes")

# --- 5. Abnormal rows: warned + skipped, good rows survive ---------------
rep = analyse(rows("""case_id,arch,point,thickness_mm
X1,upper,palate,2.20
X1,upper,palate,9.99
X1,middle,ridge,2.00
X1,upper,flange,0
X1,upper,flange2,-1.2
X1,upper,flange3,abc
X1,upper,flange4,24.0
,upper,flange5,2.00
X1,lower,ridge,1.40
"""))
w = "\n".join(rep["warnings"])
ok("duplicate point X1 upper palate" in w, "duplicate point warned")
ok("invalid arch 'middle'" in w, "invalid arch warned")
ok(w.count("non-positive") == 2, "zero and negative warned")
ok("not a number" in w, "non-numeric warned")
ok("implausible" in w, "24 mm unit slip warned")
ok("missing case_id" in w, "missing case warned")
by = {(a["case_id"], a["arch"]): a for a in rep["arches"]}
ok(by[("X1", "upper")]["n"] == 1
   and by[("X1", "upper")]["mean_mm"] == 2.20,
   "first duplicate kept, bad rows excluded from stats")
ok(by[("X1", "lower")]["verdict"] == "FAIL", "thin lower arch fails")

# --- 6. Arch aliases normalise -------------------------------------------
rep = analyse(rows("""case_id,arch,point,thickness_mm
A1,U,p1,2.0
A1,maxillary,p2,2.2
A1,下颌,p3,2.1
"""))
ok({(a["case_id"], a["arch"]) for a in rep["arches"]}
   == {("A1", "upper"), ("A1", "lower")}, "U/maxillary/下颌 normalised")
ok(rep["summary"]["points"] == 3, "alias rows all counted")

# --- 7. Empty input does not crash ----------------------------------------
rep = analyse([])
ok(rep["summary"]["cases"] == 0 and rep["any_fail"] is False,
   "empty input -> zero summary")

# --- 8. CLI end-to-end: sample, exit codes, --out CSV, --help ------------
def run(*argv, **kw):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, "denture_base_thickness.py"),
         *argv], capture_output=True, text=True, **kw)

r = run("--help")
ok(r.returncode == 0 and "--min-mm" in r.stdout, "--help works")
r = run("--sample")
ok(r.returncode == 0 and r.stdout.startswith("case_id,arch,point"),
   "--sample prints CSV")

with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "m.csv")
    out = os.path.join(td, "summary.csv")
    with open(src, "w", encoding="utf-8") as f:
        f.write(SAMPLE)
    r = run(src, "--out", out)
    ok(r.returncode == 1, "exit 1 when a case FAILs (thin point)")
    ok("THIN palate_midline 1.32 mm" in r.stdout, "thin line printed")
    ok("THICK lingual_left 3.42 mm" in r.stdout, "thick line printed")
    ok("overall: 3 cases, 4 arches, 20 points" in r.stdout,
       "overall summary printed")
    with open(out, newline="", encoding="utf-8") as f:
        out_rows = list(csv.DictReader(f))
    ok(len(out_rows) == 4, "--out has one row per arch")
    fail = [x for x in out_rows if x["verdict"] == "FAIL"]
    ok(len(fail) == 1 and fail[0]["case_id"] == "D-2602"
       and fail[0]["thin_points"] == "palate_midline=1.32",
       "--out FAIL row carries the thin point")

    # Passing file (thick only) exits 0; stdin works too.
    good = ("case_id,arch,point,thickness_mm\n"
            "G1,upper,palate,2.4\nG1,upper,flange,3.3\n")
    r = run("-", input=good)
    ok(r.returncode == 0 and "[WARN]" in r.stdout,
       "stdin input, thick-only exits 0 with WARN")

    # Bad spec is rejected by argparse (exit 2), missing file too.
    r = run(src, "--min-mm", "3", "--max-mm", "2")
    ok(r.returncode == 2, "min >= max rejected")
    r = run(os.path.join(td, "nope.csv"))
    ok(r.returncode == 2 and "cannot read" in r.stderr,
       "missing file -> exit 2")

    # load() round-trips the sample file.
    ok(len(load(src)) == 20, "load() reads all sample rows")

print(f"all {checks} checks passed")
