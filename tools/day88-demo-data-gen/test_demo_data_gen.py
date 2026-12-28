#!/usr/bin/env python3
"""Self-test for demo_data_gen: determinism, planted anomalies, STL
shape, and feeding the CSVs into sibling tools day64/day85/day86."""
import csv
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "demo_data_gen.py"
TOOLS = HERE.parent
fails = []


def check(label, cond):
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        fails.append(label)


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True)


def digest(d):
    h = hashlib.sha256()
    for p in sorted(Path(d).iterdir()):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


with tempfile.TemporaryDirectory() as tmp:
    a, b, c = (Path(tmp) / x for x in "abc")
    r = run("--outdir", str(a), "--seed", "7", "--models", "5")
    check("generation exits 0", r.returncode == 0)
    run("--outdir", str(b), "--seed", "7", "--models", "5")
    run("--outdir", str(c), "--seed", "8", "--models", "5")
    check("same seed byte-identical", digest(a) == digest(b))
    check("different seed differs", digest(a) != digest(c))

    forming = list(csv.DictReader(open(a / "forming.csv", encoding="utf-8")))
    thick = list(csv.DictReader(open(a / "thickness.csv", encoding="utf-8")))
    check("5 models x 8 points", len(forming) == 5 and len(thick) == 40)
    hot = [f for f in forming if f["model_id"] == "M-102"][0]
    check("planted overheated M-102 at 228C", hot["temp_c"] == "228")
    lots = list(csv.DictReader(open(a / "material_lots.csv", encoding="utf-8")))
    check("planted expired lot present",
          any(l["lot"] == "LOT-00-SYN" and l["expiry"] < "2026-01-05"
              for l in lots))
    stl = (a / "arch_model.stl").read_text(encoding="utf-8")
    check("STL solid with facets",
          stl.startswith("solid") and stl.count("facet normal") > 100)
    check("manifest lists planted anomalies",
          "M-102" in (a / "MANIFEST.md").read_text(encoding="utf-8"))

    # Interop: feed generated files into the sibling tools they target.
    day64 = TOOLS / "day64-thermoform-qc-join" / "thermoform_qc_join.py"
    if day64.exists():
        r = subprocess.run([sys.executable, str(day64),
                            str(a / "forming.csv"), str(a / "thickness.csv")],
                           capture_output=True, text=True)
        check("day64 consumes forming+thickness and flags M-102",
              "M-102" in r.stdout and r.returncode in (0, 1))
    day85 = TOOLS / "day85-material-expiry-alert" / "material_expiry_alert.py"
    if day85.exists():
        r = subprocess.run([sys.executable, str(day85), "--csv",
                            str(a / "material_lots.csv"),
                            "--today", "2026-01-05"],
                           capture_output=True, text=True)
        check("day85 consumes lots and sees expired LOT-00-SYN",
              "LOT-00-SYN" in r.stdout)
    day86 = TOOLS / "day86-print-queue-planner" / "print_queue_planner.py"
    if day86.exists():
        r = subprocess.run([sys.executable, str(day86), "--csv",
                            str(a / "print_jobs.csv")],
                           capture_output=True, text=True)
        check("day86 consumes jobs and flags J-999 LATE",
              "J-999" in r.stdout and "LATE" in r.stdout)

    r = run("--outdir", str(Path(tmp) / "x"), "--models", "1")
    check("models<2 is input error exit 2", r.returncode == 2)
    r = run("--outdir", str(Path(tmp) / "x"), "--base-date", "05/01/2026")
    check("bad base-date is input error exit 2", r.returncode == 2)
    r = run("--help")
    check("--help works", r.returncode == 0 and "--seed" in r.stdout)

print(f"{'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
