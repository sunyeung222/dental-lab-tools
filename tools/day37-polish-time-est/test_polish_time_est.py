#!/usr/bin/env python3
"""Self-test: estimate math, grade/quantity, shift fit, bad rows, CLI."""
import csv
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import polish_time_est as m

checks = 0
def ok(cond, msg):
    global checks
    checks += 1
    assert cond, msg

def rows(text):
    return list(csv.DictReader(io.StringIO(text)))

r = m.estimate(rows(m.SAMPLE), shift_min=420, operators=1)
p = {x["part_id"]: x for x in r["parts"]}
# 1.0 + 0.8*2.10 + 0.4*2 = 3.48
ok(p["C1001-upper"]["minutes_each"] == 3.48, p["C1001-upper"])
# rough guide: (1.0 + 0.8*3.40) * 0.6 = 2.232
ok(p["G-031"]["minutes_each"] == 2.23, p["G-031"])
# high polish denture: (1.0 + 0.8*3.80) * 1.8 = 7.272
ok(p["D-112"]["minutes_each"] == 7.27, p["D-112"])
# quantity multiplies
ok(p["S-207"]["minutes_total"] == round(p["S-207"]["minutes_each"] * 2, 2), p)
ok(r["total_minutes"] == round(sum(x["minutes_total"] for x in r["parts"]), 2), r)
ok(r["by_device_type"]["aligner"] > 0 and "splint" in r["by_device_type"], r)
ok(r["shift"]["fits"] and r["shift"]["overflow_minutes"] == 0, r["shift"])
ok(not r["errors"], r)

# overflow: tiny shift cannot absorb the queue
r = m.estimate(rows(m.SAMPLE), shift_min=10, operators=1)
ok(not r["shift"]["fits"] and r["shift"]["load_pct"] > 100, r["shift"])
ok(r["shift"]["overflow_minutes"] == round(r["total_minutes"] - 10, 2), r)
# two operators double capacity
r2 = m.estimate(rows(m.SAMPLE), shift_min=10, operators=2)
ok(r2["shift"]["capacity_minutes"] == 20, r2["shift"])
# custom rates override defaults
r = m.estimate(rows(m.SAMPLE), rates={"per_100mm_min": 1.6})
ok(r["parts"][0]["minutes_each"] == round(1.0 + 1.6 * 2.10 + 0.8, 2), r)

HDR = "part_id,device_type,perimeter_mm,attachments,finish_grade,quantity\n"
r = m.estimate(rows(HDR + "X1,aligner,0,0,standard,1\n"
                          "X2,aligner,200,-1,standard,1\n"
                          "X3,aligner,200,0,mirror,1\n"
                          "X4,aligner,abc,0,standard,1\n"
                          "X5,aligner,200,0,,0\n"))
ok(len(r["errors"]) == 5 and not r["parts"], r)
# empty queue: zero total, no crash
r = m.estimate([], shift_min=420)
ok(r["total_minutes"] == 0 and r["shift"]["fits"], r)

# CLI end-to-end
with tempfile.TemporaryDirectory() as td:
    pth = Path(td) / "parts.csv"
    pth.write_text(m.SAMPLE, encoding="utf-8")
    out = subprocess.run([sys.executable, str(HERE / "polish_time_est.py"),
                          str(pth), "--shift-min", "15"],
                         capture_output=True, text=True)
    ok(out.returncode == 0 and "OVERFLOW" in out.stdout, out.stdout)
    out = subprocess.run([sys.executable, str(HERE / "polish_time_est.py"),
                          str(pth), "--json"], capture_output=True, text=True)
    ok(json.loads(out.stdout)["total_minutes"] > 0, out.stdout)
    pth.write_text(HDR + "X1,aligner,-5,0,standard,1\n", encoding="utf-8")
    out = subprocess.run([sys.executable, str(HERE / "polish_time_est.py"),
                          str(pth)], capture_output=True, text=True)
    ok(out.returncode == 1 and "ERROR" in out.stdout, out.stdout)

print(f"OK {checks} checks")
