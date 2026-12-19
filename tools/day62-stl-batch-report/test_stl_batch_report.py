#!/usr/bin/env python3
"""Self-test for stl_batch_report.py (synthetic STLs generated in temp dir)."""
import os
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stl_batch_report as m

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


def box_tris(sx, sy, sz, flip=False, drop_top=False):
    # 8 corners, 12 triangles, outward winding
    v = [(0, 0, 0), (sx, 0, 0), (sx, sy, 0), (0, sy, 0),
         (0, 0, sz), (sx, 0, sz), (sx, sy, sz), (0, sy, sz)]
    faces = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
             (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
             (1, 2, 6), (1, 6, 5), (3, 0, 4), (3, 4, 7)]
    if drop_top:
        faces = faces[:2] + faces[4:]
    tris = [(v[a], v[b], v[c]) for a, b, c in faces]
    if flip:
        tris = [(a, c, b) for a, b, c in tris]
    return tris


def write_binary(path, tris):
    with open(path, "wb") as f:
        f.write(b"\0" * 80)
        f.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            f.write(struct.pack("<12fH", 0, 0, 0, *a, *b, *c, 0))


def write_ascii(path, tris):
    with open(path, "w") as f:
        f.write("solid demo\n")
        for a, b, c in tris:
            f.write(" facet normal 0 0 0\n  outer loop\n")
            for v in (a, b, c):
                f.write(f"   vertex {v[0]} {v[1]} {v[2]}\n")
            f.write("  endloop\n endfacet\n")
        f.write("endsolid demo\n")


with tempfile.TemporaryDirectory() as td:
    write_binary(os.path.join(td, "arch_upper.stl"), box_tris(60, 50, 18))
    write_ascii(os.path.join(td, "guide_ascii.stl"), box_tris(40, 30, 10))
    write_binary(os.path.join(td, "open_shell.stl"), box_tris(50, 40, 12, drop_top=True))
    write_binary(os.path.join(td, "inch_slip.stl"), box_tris(2.4, 2.0, 0.7))
    write_binary(os.path.join(td, "flipped.stl"), box_tris(30, 25, 8, flip=True))
    open(os.path.join(td, "broken.stl"), "wb").write(b"not an stl at all")
    open(os.path.join(td, "notes.txt"), "w").write("ignore me")

    info = m.inspect(os.path.join(td, "arch_upper.stl"))
    check("box: 12 tris, watertight, volume 54000",
          info["triangles"] == 12 and info["open_edges"] == 0
          and abs(info["volume"] - 54000) < 1)
    check("box verdict PASS", m.verdict(info, 5, 300)[0] == "PASS")
    info_a = m.inspect(os.path.join(td, "guide_ascii.stl"))
    check("ascii STL parsed, PASS", info_a["triangles"] == 12
          and m.verdict(info_a, 5, 300)[0] == "PASS")
    lvl, why = m.verdict(m.inspect(os.path.join(td, "open_shell.stl")), 5, 300)
    check("open shell FAIL with open-edge reason",
          lvl == "FAIL" and any("open edges" in w for w in why))
    lvl, why = m.verdict(m.inspect(os.path.join(td, "inch_slip.stl")), 5, 300)
    check("inch-slip FAIL with x25.4 hint",
          lvl == "FAIL" and any("25.4" in w for w in why))
    lvl, why = m.verdict(m.inspect(os.path.join(td, "flipped.stl")), 5, 300)
    check("flipped normals WARN", lvl == "WARN" and any("flipped" in w for w in why))

    out_csv = os.path.join(td, "report.csv")
    r = subprocess.run([sys.executable, os.path.join(HERE, "stl_batch_report.py"),
                        td, "--csv-out", out_csv], capture_output=True, text=True)
    check("CLI exit 1 with FAILs present", r.returncode == 1)
    check("CLI overall 6 files PASS2 WARN1 FAIL3",
          "6 file(s); PASS 2 / WARN 1 / FAIL 3" in r.stdout)
    body = open(out_csv).read()
    check("csv-out rows incl broken file", "broken.stl,FAIL" in body and "arch_upper.stl,PASS" in body)

    clean = os.path.join(td, "clean")
    os.makedirs(clean)
    write_binary(os.path.join(clean, "ok.stl"), box_tris(50, 40, 10))
    r2 = subprocess.run([sys.executable, os.path.join(HERE, "stl_batch_report.py"), clean],
                        capture_output=True, text=True)
    check("clean folder exit 0", r2.returncode == 0)
    r3 = subprocess.run([sys.executable, os.path.join(HERE, "stl_batch_report.py"),
                         os.path.join(td, "nope")], capture_output=True, text=True)
    check("missing folder exit 2", r3.returncode == 2)

print(f"\n{'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
