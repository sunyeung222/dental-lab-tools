#!/usr/bin/env python3
"""Self-test: synthetic box / stepped / split solids, real slicing."""
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import stl_z_height_slice as m

checks = 0
def ok(cond, msg):
    global checks
    checks += 1
    assert cond, msg

def box_tris(x0, y0, z0, x1, y1, z1):
    c = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
         (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
    f = [(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),
         (1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)]
    return [tuple(c[i] for i in t) for t in f]

def write_binary(path, tris):
    with open(path, "wb") as fh:
        fh.write(b"\0" * 80)
        fh.write(struct.pack("<I", len(tris)))
        for t in tris:
            fh.write(struct.pack("<12fH", 0,0,1, *t[0], *t[1], *t[2], 0))

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    # 60x50x20 dental-model-like box: every layer area 3000 mm2
    write_binary(td/"box.stl", box_tris(0,0,0,60,50,20))
    tris = m.load_triangles(td/"box.stl")
    ok(len(tris) == 12, "binary load")
    _, _, rows = m.slice_profile(tris, 0.1)
    ok(len(rows) == 200, f"layers {len(rows)}")
    ok(all(abs(r["area_mm2"]-3000) < 0.01 for r in rows), "box area")
    s = m.summarise(rows, 0.1, 2.0, 6.0, 5, 30.0)
    ok(s["max_area_mm2"] == 3000.0 and s["volume_est_mm3"] == 60000.0, "vol")
    ok(s["max_adjacent_jump_mm2"] == 0.0 and not s["empty_layers_inside"], "flat")
    # time: 5*(30+6)+195*8 = 1740s = 29.0 min
    ok(s["print_time_est_min"] == 29.0, f"time {s['print_time_est_min']}")

    # stepped part: 40x40 base 10mm + 20x20 top 10mm -> jump 1200 at layer 101
    tris = box_tris(0,0,0,40,40,10) + box_tris(10,10,10,30,30,20)
    write_binary(td/"step.stl", tris)
    _, _, rows = m.slice_profile(m.load_triangles(td/"step.stl"), 0.1)
    s = m.summarise(rows, 0.1, 2, 6, 5, 30)
    ok(s["max_area_mm2"] == 1600.0, "step max")
    ok(abs(s["max_adjacent_jump_mm2"] - 1200) < 0.01, f"jump {s}")
    ok(s["max_jump_at_layer"] == 101, f"jump layer {s['max_jump_at_layer']}")

    # split shells with a Z gap -> empty layers inside, CLI exit 1
    tris = box_tris(0,0,0,30,30,5) + box_tris(0,0,10,30,30,15)
    write_binary(td/"split.stl", tris)
    r = subprocess.run([sys.executable, str(HERE/"stl_z_height_slice.py"),
                        str(td/"split.stl"), "--layer", "1.0"],
                       capture_output=True, text=True)
    ok(r.returncode == 1 and "empty layers" in r.stdout, r.stdout + r.stderr)

    # ASCII STL + JSON + CSV via CLI
    asc = td/"box_ascii.stl"
    lines = ["solid box"]
    for t in box_tris(0,0,0,10,10,10):
        lines += [" facet normal 0 0 1", "  outer loop"]
        lines += [f"   vertex {v[0]} {v[1]} {v[2]}" for v in t]
        lines += ["  endloop", " endfacet"]
    lines.append("endsolid box")
    asc.write_text("\n".join(lines))
    r = subprocess.run([sys.executable, str(HERE/"stl_z_height_slice.py"),
                        str(asc), "--layer", "0.5", "--json",
                        "--csv", str(td/"layers.csv")],
                       capture_output=True, text=True)
    ok(r.returncode == 0, r.stderr)
    data = json.loads(r.stdout)
    ok(data[0]["layers"] == 20 and data[0]["max_area_mm2"] == 100.0, data)
    csv_lines = (td/"layers.csv").read_text().strip().splitlines()
    ok(len(csv_lines) == 21 and csv_lines[0].startswith("file,layer"), "csv")

    # boundary: layer taller than part -> 1 layer; flat model -> error
    _, _, rows = m.slice_profile(box_tris(0,0,0,10,10,3), 5.0)
    ok(len(rows) == 1 and rows[0]["area_mm2"] == 100.0, "thick layer")
    try:
        m.slice_profile(box_tris(0,0,0,10,10,0), 0.1)
        ok(False, "flat should raise")
    except ValueError:
        ok(True, "flat raises")
    r = subprocess.run([sys.executable, str(HERE/"stl_z_height_slice.py"),
                        str(td/"missing.stl")], capture_output=True, text=True)
    ok(r.returncode == 1 and "ERROR" in r.stderr, "missing file")
    r = subprocess.run([sys.executable, str(HERE/"stl_z_height_slice.py"),
                        "--help"], capture_output=True, text=True)
    ok(r.returncode == 0 and "layer" in r.stdout, "help")

print(f"PASS {checks} checks")
