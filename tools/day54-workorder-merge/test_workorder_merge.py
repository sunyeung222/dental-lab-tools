#!/usr/bin/env python3
"""Self-test for workorder_merge with synthetic data."""
import csv
import io
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import workorder_merge as wm

HERE = os.path.dirname(os.path.abspath(__file__))
checks = 0

def ok(cond, msg):
    global checks
    checks += 1
    assert cond, msg

with tempfile.TemporaryDirectory() as d:
    a, b = os.path.join(d, "a.csv"), os.path.join(d, "b.csv")
    open(a, "w").write(wm.SAMPLE_A)
    open(b, "w").write(wm.SAMPLE_B)
    r = wm.merge([a, b])
    ok(r["total_in"] == 8, "8 rows in")
    ok(len(r["merged"]) == 4, f"4 merged, got {len(r['merged'])}")
    ok(r["exact_dupes"] == 1, "WO-2603 exact dupe dropped")
    ok(len(r["conflicts"]) == 1 and r["conflicts"][0]["key"] == "WO-2604",
       "WO-2604 conflict held out")
    ok("stages" in r["conflicts"][0]["differing_fields"], "stages diff named")
    ok(any("missing work_order_id" in w for w in r["warnings"]),
       "missing-id row warned")
    ok("note" in r["columns"], "column union includes note")
    ids = [x["work_order_id"] for x in r["merged"]]
    ok(ids == ["WO-2602", "WO-2601", "WO-2605", "WO-2603"],
       f"sorted by due date then id: {ids}")
    ok("WO-2604" not in ids, "conflict not silently merged")

    # identical files: everything dedupes, no conflicts
    r2 = wm.merge([a, a])
    ok(len(r2["merged"]) == 4 and r2["exact_dupes"] == 4
       and not r2["conflicts"], "same file twice fully deduped")

    # boundary: file without key column + empty file
    c = os.path.join(d, "c.csv"); open(c, "w").write("foo,bar\n1,2\n")
    e = os.path.join(d, "e.csv"); open(e, "w").write("")
    r3 = wm.merge([a, c, e])
    ok(len(r3["merged"]) == 4, "keyless/empty files do not break merge")
    ok(any("no 'work_order_id' column" in w for w in r3["warnings"]),
       "keyless file warned")

    # CLI end-to-end with outputs
    out, conf = os.path.join(d, "m.csv"), os.path.join(d, "x.csv")
    proc = subprocess.run([sys.executable, os.path.join(HERE, "workorder_merge.py"),
                           a, b, "--out", out, "--conflicts-out", conf],
                          capture_output=True, text=True)
    ok(proc.returncode == 1, "exit 1 when conflicts exist")
    ok("CONFLICT WO-2604" in proc.stdout, "conflict printed")
    rows = list(csv.DictReader(open(out)))
    ok(len(rows) == 4 and rows[0]["work_order_id"] == "WO-2602",
       "merged CSV written sorted")
    crows = list(csv.DictReader(open(conf)))
    ok(len(crows) == 2 and all(x["work_order_id"] == "WO-2604" for x in crows),
       "both conflict versions exported")

    proc = subprocess.run([sys.executable, os.path.join(HERE, "workorder_merge.py"),
                           a, a, "--json"], capture_output=True, text=True)
    ok(proc.returncode == 0 and json.loads(proc.stdout)["merged"] == 4,
       "clean merge exit 0 + JSON")
    proc = subprocess.run([sys.executable, os.path.join(HERE, "workorder_merge.py"),
                           "--help"], capture_output=True, text=True)
    ok(proc.returncode == 0 and "--key" in proc.stdout, "--help works")

print(f"PASS {checks} checks")
