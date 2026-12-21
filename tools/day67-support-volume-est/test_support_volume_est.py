#!/usr/bin/env python3
"""Self-test for support_volume_est.py (synthetic STL geometry only)."""
import math
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import support_volume_est as m

CHECKS = 0


def check(cond, label):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(label)


def box(x0, y0, z0, x1, y1, z1):
    """12 outward-wound triangles of an axis-aligned box."""
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(0, 2, 1), (0, 3, 2),          # bottom (-Z)
             (4, 5, 6), (4, 6, 7),          # top (+Z)
             (0, 1, 5), (0, 5, 4),          # front (-Y)
             (2, 3, 7), (2, 7, 6),          # back (+Y)
             (1, 2, 6), (1, 6, 5),          # right (+X)
             (3, 0, 4), (3, 4, 7)]          # left (-X)
    return [tuple(v[i] for i in f) for f in faces]


def write_binary_stl(path, tris):
    with open(path, "wb") as fh:
        fh.write(b"\0" * 80)
        fh.write(struct.pack("<I", len(tris)))
        for tri in tris:
            fh.write(struct.pack("<3f", 0, 0, 0))
            for vtx in tri:
                fh.write(struct.pack("<3f", *vtx))
            fh.write(struct.pack("<H", 0))


def main():
    # Box resting on plate: bottom face is on the plate -> no support.
    est = m.estimate(box(0, 0, 0, 20, 20, 10))
    check(est["overhang_facets"] == 0, "plate-resting box needs no support")
    check(est["support_mm3"] == 0, "zero support volume")
    check(abs(est["height_mm"] - 10) < 1e-9, "height")

    # Same box lifted 5 mm (plate_z=-5): underside 20x20 at height 5.
    est = m.estimate(box(0, 0, 0, 20, 20, 10), plate_z=-5.0)
    check(est["overhang_facets"] == 2, "lifted underside = 2 facets")
    check(abs(est["projected_mm2"] - 400) < 1e-6, "projected 400 mm2")
    check(abs(est["mean_support_height_mm"] - 5) < 1e-6, "mean height 5")
    check(abs(est["support_mm3"] - 400 * 5 * 0.12) < 1e-6,
          "volume = proj x height x fill")
    check(est["contacts"] == 25, "contacts at 4mm spacing = 400/16")

    # 45-degree downward slope: angle from horizontal = 45, at threshold
    # 45 it is NOT below threshold; at threshold 50 it is.
    slope = [((0, 0, 10), (10, 0, 0), (10, 10, 0)),
             ((0, 0, 10), (10, 10, 0), (0, 10, 10))]
    # winding check via normal z sign
    g = m.facet_geometry(slope[0])
    check(g is not None and abs(abs(g[1]) - math.sqrt(0.5)) < 1e-9,
          "45deg facet nz magnitude")
    if g[1] > 0:  # flip winding so it faces down
        slope = [(a, c, b) for a, b, c in slope]
    est45 = m.estimate(slope, angle_deg=45)
    est50 = m.estimate(slope, angle_deg=50)
    check(est45["overhang_facets"] == 0, "45deg slope passes 45 threshold")
    check(est50["overhang_facets"] == 2, "45deg slope flagged at 50")

    # Degenerate facet counted, not crashed on.
    est = m.estimate(box(0, 0, 0, 10, 10, 10) + [((0, 0, 0),) * 3])
    check(est["degenerate"] == 1, "degenerate counted")

    # Parameter validation (boundary cases).
    for kwargs in ({"angle_deg": 0}, {"angle_deg": 90}, {"fill": 0},
                   {"fill": 1.5}, {"spacing_mm": 0}):
        try:
            m.estimate(box(0, 0, 0, 1, 1, 1), **kwargs)
            check(False, f"should reject {kwargs}")
        except ValueError:
            check(True, f"rejects {kwargs}")

    # CLI end-to-end on a binary STL, with lift + price.
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "part.stl"
        write_binary_stl(p, box(0, 0, 0, 20, 20, 10))
        r = subprocess.run([sys.executable, str(HERE / "support_volume_est.py"),
                            str(p), "--lift", "5", "--price-per-kg", "800"],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"CLI exit 0: {r.stderr}")
        check("support volume estimate: 240 mm3 = 0.24 ml" in r.stdout,
              f"CLI volume line: {r.stdout}")
        check("support resin cost:" in r.stdout, "cost line")
        check("screening estimate only" in r.stdout, "honesty note")
        # ASCII STL also parses.
        a = Path(td) / "part_ascii.stl"
        a.write_text("solid x\n facet normal 0 0 -1\n  outer loop\n"
                     "   vertex 0 0 5\n   vertex 10 10 5\n   vertex 10 0 5\n"
                     "  endloop\n endfacet\nendsolid x\n")
        tris = m.read_stl(str(a))
        check(len(tris) == 1, "ascii stl one triangle")
        # Garbage file -> exit 2, no traceback.
        bad = Path(td) / "bad.stl"
        bad.write_text("not an stl at all")
        r = subprocess.run([sys.executable, str(HERE / "support_volume_est.py"),
                            str(bad)], capture_output=True, text=True)
        check(r.returncode == 2 and "Traceback" not in r.stderr, "bad STL exit 2")
    r = subprocess.run([sys.executable, str(HERE / "support_volume_est.py"),
                        "--help"], capture_output=True, text=True)
    check(r.returncode == 0 and "overhang" in r.stdout, "--help works")

    print(f"OK {CHECKS} checks")


if __name__ == "__main__":
    main()
