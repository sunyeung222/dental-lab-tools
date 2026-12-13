#!/usr/bin/env python3
"""Self-test: synthetic scan, full flow + edge cases. Run: python3 test_foot_scan_bbox.py"""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import foot_scan_bbox as m

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

pts, errs = m.parse(m.sample_csv())
check("sample parses", not errs and len(pts) == 600)
r = m.analyse(pts, "mm", 8, 6, 5)
check("length ~262mm", 250 < r["length_mm"] < 265)
check("width plausible", 80 < r["width_mm"] < 115)
check("blank = foot + margins, rounded up to 5",
      r["blank_length_mm"] >= r["length_mm"] + 16 and r["blank_length_mm"] % 5 == 0
      and r["blank_width_mm"] >= r["width_mm"] + 12 and r["blank_width_mm"] % 5 == 0)
check("sample no flags", r["flags"] == [])
check("arch height positive, below height", 0 < r["arch_zone_height_mm"] <= r["height_mm"])

# Edge: inch export mistaken for mm
inch = [(x / 25.4, y / 25.4, z / 25.4) for x, y, z in pts]
ri = m.analyse(inch, "mm", 8, 6, 5)
check("inch-as-mm flagged", any("INCHES" in f for f in ri["flags"]))
ri2 = m.analyse(inch, "inch", 8, 6, 5)
check("--unit inch recovers length", abs(ri2["length_mm"] - r["length_mm"]) < 1 and ri2["flags"] == [])

# Edge: foot lying along Y
rot = [(y, x, z) for x, y, z in pts]
check("rotated foot flagged", any("along Y" in f for f in m.analyse(rot, "mm", 8, 6, 5)["flags"]))

# Edge: one stray point must not size the blank
stray = pts + [(900.0, 0.0, 0.0)]
rs = m.analyse(stray, "mm", 8, 6, 5)
check("stray point: blank unchanged + warned",
      rs["blank_length_mm"] == r["blank_length_mm"] and any("stray" in w for w in rs["warnings"]))

# Edge: bad input
_, e = m.parse("a,b,c\n1,2,3\n"); check("bad header rejected", bool(e))
_, e = m.parse("x,y,z\n1,2,oops\n"); check("non-numeric rejected", bool(e))

with tempfile.TemporaryDirectory() as d:
    src = os.path.join(d, "scan.csv"); open(src, "w").write(m.sample_csv())
    p = subprocess.run([sys.executable, os.path.join(HERE, "foot_scan_bbox.py"), src, "--json"],
                       capture_output=True, text=True)
    check("CLI exit 0 + json blank", p.returncode == 0 and json.loads(p.stdout)["blank_length_mm"] > 262)
    p = subprocess.run([sys.executable, os.path.join(HERE, "foot_scan_bbox.py"), "--help"],
                       capture_output=True, text=True)
    check("--help works", p.returncode == 0 and "blank" in p.stdout)
    tiny = os.path.join(d, "tiny.csv"); open(tiny, "w").write("x,y,z\n1,2,3\n")
    p = subprocess.run([sys.executable, os.path.join(HERE, "foot_scan_bbox.py"), tiny],
                       capture_output=True, text=True)
    check("too few points exit 2", p.returncode == 2)

print(f"\n{'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
