#!/usr/bin/env python3
"""Self-test for stl_scale_check.py with synthetic STL boxes."""
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from stl_scale_check import check_size, stl_bbox  # noqa: E402

PASS = 0


def check(name, cond):
    global PASS
    assert cond, f"FAIL: {name}"
    PASS += 1
    print(f"  ok {name}")


def box_tris(x, y, z):
    """12 triangles of an axis-aligned box from origin to (x,y,z)."""
    c = [(0, 0, 0), (x, 0, 0), (x, y, 0), (0, y, 0),
         (0, 0, z), (x, 0, z), (x, y, z), (0, y, z)]
    faces = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6),
              (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2),
              (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0)]
    return [(c[a], c[b], c[d]) for a, b, d in faces]


def write_binary_stl(path, tris):
    with open(path, "wb") as f:
        f.write(b"\0" * 80)
        f.write(struct.pack("<I", len(tris)))
        for tri in tris:
            f.write(struct.pack("<3f", 0, 0, 0))
            for v in tri:
                f.write(struct.pack("<3f", *v))
            f.write(struct.pack("<H", 0))


def write_ascii_stl(path, tris):
    lines = ["solid box"]
    for tri in tris:
        lines.append(" facet normal 0 0 0")
        lines.append("  outer loop")
        for v in tri:
            lines.append(f"   vertex {v[0]} {v[1]} {v[2]}")
        lines += ["  endloop", " endfacet"]
    lines.append("endsolid box")
    Path(path).write_text("\n".join(lines), encoding="utf-8")


# --- verdict logic, hand-checked -------------------------------------------
r = check_size((60.1, 50.0, 20.0), (60, 50, 20))
check("within tol PASS", r["verdict"] == "PASS" and r["diagnosis"] is None)
check("deviation mm", abs(r["axes"][0]["deviation_mm"] - 0.1) < 1e-9)

r = check_size((60.6, 50.5, 20.2), (60, 50, 20))  # +1% uniform
check("1% uniform WARN", r["verdict"] == "WARN")
check("101% diagnosed", "101%" in r["diagnosis"])

r = check_size((66, 55, 22), (60, 50, 20))  # 110% compensation twice
check("110% FAIL", r["verdict"] == "FAIL")
check("110% diagnosed", "110%" in r["diagnosis"])
check("110% uniform", r["uniform"] is True)

# inches read as mm: target 60x50x20, file is 25.4x that
r = check_size((60 * 25.4, 50 * 25.4, 20 * 25.4), (60, 50, 20))
check("25.4x FAIL", r["verdict"] == "FAIL")
check("25.4x diagnosed inch/mm", "inches read as millimetres" in r["diagnosis"])

# mm read as inches: file 25.4x too small
r = check_size((60 / 25.4, 50 / 25.4, 20 / 25.4), (60, 50, 20))
check("1/25.4 diagnosed", "millimetres read as inches" in r["diagnosis"])

# cm read as mm: 10x
r = check_size((600, 500, 200), (60, 50, 20))
check("10x diagnosed cm/mm", "centimetres read as millimetres" in r["diagnosis"])

# one stretched axis
r = check_size((60, 50, 26), (60, 50, 20))
check("stretched axis FAIL", r["verdict"] == "FAIL" and not r["uniform"])
check("non-uniform diagnosed", "non-uniform" in r["diagnosis"])

# small part: mm tolerance rescues a big percentage
r = check_size((2.15, 2.0, 2.0), (2.0, 2.0, 2.0))  # +7.5% but 0.15 mm
check("tol-mm rescues small part", r["verdict"] == "PASS")

try:
    check_size((60, 50, 20), (60, 0, 20))
    check("zero target rejected", False)
except ValueError:
    check("zero target rejected", True)

# --- STL parsing + CLI -------------------------------------------------------
with tempfile.TemporaryDirectory() as td:
    good = Path(td) / "model.stl"
    write_binary_stl(good, box_tris(60, 50, 20))
    (lo, hi), n = stl_bbox(good)
    check("binary bbox", hi == (60.0, 50.0, 20.0) and n == 12)

    ascii_f = Path(td) / "model_ascii.stl"
    write_ascii_stl(ascii_f, box_tris(60, 50, 20))
    (lo, hi), n = stl_bbox(ascii_f)
    check("ascii bbox", hi == (60.0, 50.0, 20.0) and n == 12)

    inch = Path(td) / "model_inch.stl"
    write_binary_stl(inch, box_tris(60 * 25.4, 50 * 25.4, 20 * 25.4))

    out = subprocess.run(
        [sys.executable, str(HERE / "stl_scale_check.py"), str(good),
         "--target", "60", "50", "20"], capture_output=True, text=True)
    check("CLI PASS rc=0", out.returncode == 0 and "verdict PASS" in out.stdout)

    out = subprocess.run(
        [sys.executable, str(HERE / "stl_scale_check.py"), str(inch),
         "--target", "60", "50", "20", "--json"],
        capture_output=True, text=True)
    res = json.loads(out.stdout)[0]
    check("CLI FAIL rc=1", out.returncode == 1 and res["verdict"] == "FAIL")
    check("CLI diagnosis in json", "25.4" in res["diagnosis"])

    bad = Path(td) / "not_stl.txt"
    bad.write_text("hello\n", encoding="utf-8")
    out = subprocess.run(
        [sys.executable, str(HERE / "stl_scale_check.py"), str(bad),
         "--target", "60", "50", "20"], capture_output=True, text=True)
    check("CLI garbage file rc=2", out.returncode == 2 and "ERROR" in out.stderr)

out = subprocess.run(
    [sys.executable, str(HERE / "stl_scale_check.py"), "--help"],
    capture_output=True, text=True)
check("CLI --help", out.returncode == 0 and "--target" in out.stdout)

print(f"ALL PASS ({PASS} checks)")
