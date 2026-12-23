#!/usr/bin/env python3
"""Self-test for qc_monthly_rollup.py — synthetic QC rows only."""
import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "qc_monthly_rollup.py")
FAILURES = []


def run(args, cwd):
    return subprocess.run([sys.executable, TOOL] + args, cwd=cwd,
                          capture_output=True, text=True)


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(name)


HEADER = "date,device_type,process,inspected,passed,failed,defect_code,defect_count,reworked\n"

with tempfile.TemporaryDirectory() as tmp:
    # 1. Template data: Oct FPY 220/224=98.21, Nov 330/340=97.06 (below 98),
    #    Dec 189/190=99.47; Pareto edge-roughness 8 of 15 failures.
    tpl = run(["--template"], tmp)
    check("template prints", tpl.returncode == 0 and "edge-roughness" in tpl.stdout)
    src = os.path.join(tmp, "qc.csv")
    with open(src, "w", encoding="utf-8") as fh:
        fh.write(tpl.stdout)
    out_csv, out_md = os.path.join(tmp, "rollup.csv"), os.path.join(tmp, "report.md")
    r = run([src, "--out", out_csv, "--md", out_md, "--json"], tmp)
    data = json.loads(r.stdout)
    months = {m["key"]: m for m in data["months"]}
    check("exit 1 when a month is below target", r.returncode == 1, r.stdout + r.stderr)
    check("Oct FPY", months["2026-10"]["fpy_pct"] == 98.21, str(months))
    check("Nov below target + delta", months["2026-11"]["below_target"]
          and months["2026-11"]["fpy_delta_pp"] == -1.15, str(months["2026-11"]))
    check("Dec recovery delta", months["2026-12"]["fpy_delta_pp"] == 2.41,
          str(months["2026-12"]))
    check("Pareto leader", data["pareto"][0]["defect_code"] == "edge-roughness"
          and data["pareto"][0]["count"] == 8
          and data["pareto"][0]["share_pct"] == 53.3, str(data["pareto"]))
    check("device breakdown present",
          any(d["key"] == "aligner" for d in data["by_device"]))
    with open(out_csv, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    check("rollup CSV written", len(rows) == 3 and rows[1]["below_target"] == "yes")
    with open(out_md, encoding="utf-8") as fh:
        md = fh.read()
    check("Markdown report", "Defect Pareto" in md and "2026-11" in md)

    # 2. Clean month above target exits 0.
    clean = os.path.join(tmp, "clean.csv")
    with open(clean, "w", encoding="utf-8") as fh:
        fh.write(HEADER + "2026-12-01,aligner,thermoforming,200,199,1,edge-roughness,1,1\n")
    r = run([clean], tmp)
    check("clean run exits 0", r.returncode == 0 and "99.50" in r.stdout, r.stdout)

    # 3. Boundary/data-quality: non-reconciling row excluded and named,
    #    uncoded failures flagged, defect_count > failed capped.
    messy = os.path.join(tmp, "messy.csv")
    with open(messy, "w", encoding="utf-8") as fh:
        fh.write(HEADER
                 + "2026-12-01,aligner,cutting,100,90,5,cut-line,9,0\n"   # 90+5 != 100
                 + "2026-12-02,aligner,cutting,100,95,5,,0,0\n"          # uncoded
                 + "2026-12-03,aligner,cutting,50,48,2,cut-line,7,0\n")  # count>failed
    r = run([messy, "--json"], tmp)
    data = json.loads(r.stdout)
    check("messy exits 1", r.returncode == 1)
    check("bad row excluded", data["months"][0]["inspected"] == 150, str(data["months"]))
    check("problems named", len(data["problems"]) == 2, str(data["problems"]))
    check("uncoded flagged", data["uncoded_failures"] == 5
          and any("no defect_code" in f for f in data["flags"]), str(data["flags"]))

    # 4. Input errors exit 2.
    r = run([os.path.join(tmp, "nope.csv")], tmp)
    check("missing file exits 2", r.returncode == 2)
    bad = os.path.join(tmp, "bad.csv")
    with open(bad, "w", encoding="utf-8") as fh:
        fh.write("date,inspected\n2026-12-01,10\n")
    r = run([bad], tmp)
    check("missing columns exit 2", r.returncode == 2 and "missing required" in r.stderr)
    r = run([clean, "--yield-target", "101"], tmp)
    check("bad target exits 2", r.returncode == 2)

    # 5. --help works.
    r = run(["--help"], tmp)
    check("--help", r.returncode == 0 and "first-pass" in r.stdout)

print(f"\n{'ALL PASS' if not FAILURES else 'FAILURES: ' + ', '.join(FAILURES)}")
sys.exit(1 if FAILURES else 0)
