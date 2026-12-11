#!/usr/bin/env python3
"""Self-test: yield/film/Pareto math, warnings, bad rows, CLI."""
import csv
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import thermo_cycle_count as m

checks = 0
def ok(cond, msg):
    global checks
    checks += 1
    assert cond, msg

def rows(text):
    return list(csv.DictReader(io.StringIO(text)))

r = m.summarise(rows(m.SAMPLE), capacity=10)
ok(r["totals"] == {"cycles": 8, "ok": 5, "yield_pct": 62.5,
                   "film_sheets": 8}, r["totals"])
d = {(x["date"], x["machine"]): x for x in r["days"]}
ok(d[("2026-12-10", "TF-1")]["cycles"] == 5, d)
ok(d[("2026-12-10", "TF-1")]["yield_pct"] == 60.0, d)       # 3 ok / 5
ok(d[("2026-12-10", "TF-1")]["utilisation_pct"] == 50.0, d)
ok(d[("2026-12-10", "TF-2")]["yield_pct"] == 100.0, d)
ok(r["film_sheets_by_type"] == {"PETG 1.00mm": 2, "TPU 0.75mm": 6}, r)
ok([p["reason"] for p in r["scrap_pareto"]] == ["webbing", "thin spot"], r)
ok(all(p["share_pct"] == 50.0 for p in r["scrap_pareto"]), r)
ok(any("yield 60.0%" in w for w in r["warnings"]), r["warnings"])
ok(not r["errors"], r)

HDR = "date,machine,operator,film_type,film_thickness_mm,case_id,arch,result,scrap_reason\n"
# bad result + missing machine are errors, not counted
r = m.summarise(rows(HDR + "2026-12-10,TF-1,op,TPU,0.75,C1,upper,maybe,\n"
                           "2026-12-10,,op,TPU,0.75,C2,upper,ok,\n"))
ok(len(r["errors"]) == 2 and r["totals"]["cycles"] == 0, r)
# scrap without reason + duplicate ok + ok with reason -> warnings
r = m.summarise(rows(HDR + "2026-12-10,TF-1,op,TPU,0.75,C1,upper,scrap,\n"
                           "2026-12-10,TF-1,op,TPU,0.75,C2,upper,ok,\n"
                           "2026-12-10,TF-1,op,TPU,0.75,C2,upper,ok,webbing\n"))
ok(any("without scrap_reason" in w for w in r["warnings"]), r)
ok(any("duplicate ok" in w for w in r["warnings"]), r)
ok(any("carries scrap_reason" in w for w in r["warnings"]), r)
ok(r["scrap_pareto"][0]["reason"] == "(no reason)", r)
# empty log does not divide by zero
r = m.summarise([])
ok(r["totals"]["yield_pct"] == 0.0 and not r["days"], r)

# CLI end-to-end: sample -> report, date filter, json, bad file exit code
with tempfile.TemporaryDirectory() as td:
    p = Path(td) / "log.csv"
    p.write_text(m.SAMPLE, encoding="utf-8")
    out = subprocess.run([sys.executable, str(HERE / "thermo_cycle_count.py"),
                          str(p), "--capacity", "10"],
                         capture_output=True, text=True)
    ok(out.returncode == 0 and "TOTAL: 8 cycles" in out.stdout, out.stdout)
    out = subprocess.run([sys.executable, str(HERE / "thermo_cycle_count.py"),
                          str(p), "--date", "2026-12-11", "--json"],
                         capture_output=True, text=True)
    rep = json.loads(out.stdout)
    ok(rep["totals"]["cycles"] == 2, rep)
    p.write_text(HDR + "2026-12-10,TF-1,op,TPU,0.75,C1,upper,bogus,\n",
                 encoding="utf-8")
    out = subprocess.run([sys.executable, str(HERE / "thermo_cycle_count.py"),
                          str(p)], capture_output=True, text=True)
    ok(out.returncode == 1 and "ERROR" in out.stdout, out.stdout)

print(f"OK {checks} checks")
