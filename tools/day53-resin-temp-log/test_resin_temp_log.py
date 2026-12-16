#!/usr/bin/env python3
"""Self-test for resin_temp_log.py — synthetic log, boundary cases."""
import csv
import io
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import resin_temp_log as m

CHECKS = 0


def check(cond, label):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(label)


def rows_from(text):
    return [{(k or "").strip(): (v or "").strip() for k, v in r.items()}
            for r in csv.DictReader(io.StringIO(text))]


rep = m.analyse(rows_from(m.SAMPLE))
a, b = rep["units"]["cabinet_a"], rep["units"]["fridge_b"]
check(a["readings"] == 10 and b["readings"] == 5, "reading counts")
check(a["min_c"] == 22.4 and a["max_c"] == 30.8, "cabinet min/max")
check(a["out_of_range"] == 3 and a["out_of_range_pct"] == 30.0, "cabinet oor")
# 3 consecutive hot readings merge into ONE episode, peak 30.8-28=2.8
check(len(a["episodes"]) == 1, "consecutive oor merges to one episode")
e = a["episodes"][0]
check(e["start"] == "2026-12-03 08:00" and e["end"] == "2026-12-04 08:00"
      and e["duration_h"] == 24.0 and e["readings"] == 3
      and e["peak_deviation_c"] == 2.8 and e["batches"] == ["RS-2609-A"],
      "episode fields")
# 2026-12-05 08:00 -> 2026-12-08 08:00 = 72h gap > 36h threshold
check(len(a["logging_gaps"]) == 1 and a["logging_gaps"][0]["hours"] == 72.0,
      "logging gap detected")
# fridge: single cold reading 17.2, deviation 0.8, zero-duration episode
check(b["out_of_range"] == 1 and len(b["episodes"]) == 1
      and b["episodes"][0]["peak_deviation_c"] == 0.8
      and b["episodes"][0]["duration_h"] == 0.0, "cold excursion")
check(rep["any_excursion"] is True, "any_excursion")

# boundary: exactly at limits is IN range; separate oor readings split episodes
edge = rows_from(
    "timestamp,storage_unit,resin_batch,temp_c\n"
    "2026-12-01 08:00,u,B1,18.0\n"
    "2026-12-01 20:00,u,B1,28.0\n"
    "2026-12-02 08:00,u,B1,28.1\n"
    "2026-12-02 20:00,u,B1,25.0\n"
    "2026-12-03 08:00,u,B1,17.9\n")
rep2 = m.analyse(edge)
u = rep2["units"]["u"]
check(u["out_of_range"] == 2, "limit values are in range")
check(len(u["episodes"]) == 2, "in-range reading splits episodes")

# custom limits from a stricter IFU; bad rows warned and skipped, dup warned
rep3 = m.analyse(rows_from(m.SAMPLE), tmin=20.0, tmax=25.0)
check(rep3["units"]["cabinet_a"]["out_of_range"] == 4, "stricter IFU limits")
bad = rows_from(
    "timestamp,storage_unit,resin_batch,temp_c\n"
    "2026-12-01 08:00,u,B1,22.0\n"
    "2026-12-01 08:00,u,B1,22.5\n"
    "not-a-time,u,B1,22.0\n"
    "2026-12-02 08:00,u,B1,warm\n")
rep4 = m.analyse(bad)
check(rep4["units"]["u"]["readings"] == 2, "bad rows skipped")
check(any("duplicate" in w for w in rep4["warnings"]), "duplicate warned")
check(len(rep4["warnings"]) == 3, "all three bad rows warned")
check(rep4["any_excursion"] is False, "no excursion in clean subset")

# CLI end-to-end
here = os.path.dirname(os.path.abspath(__file__))
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td, "temp.csv")
    with open(p, "w") as f:
        f.write(m.SAMPLE)
    r = subprocess.run([sys.executable, os.path.join(here, "resin_temp_log.py"), p],
                       capture_output=True, text=True)
    check(r.returncode == 1, "CLI exit 1 on excursion")
    check("EXCURSION" in r.stdout and "LOGGING GAP" in r.stdout, "CLI reports both")
    r = subprocess.run([sys.executable, os.path.join(here, "resin_temp_log.py"),
                        "--help"], capture_output=True, text=True)
    check(r.returncode == 0 and "temperature" in r.stdout.lower(), "--help works")

print(f"OK {CHECKS} checks passed")
