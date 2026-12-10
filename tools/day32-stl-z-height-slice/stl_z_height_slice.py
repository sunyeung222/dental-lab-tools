#!/usr/bin/env python3
"""STL Z-height slice profile -- layer areas & resin print-time estimate.

Before a dental model / surgical guide / splint goes on a resin
printer, two questions decide whether the job is sane: how many
layers is it, and where does the cross-section suddenly get big?
Layer count x (exposure + lift) is the print time, and a sudden
area jump is where peel force spikes, supports get ripped, and
flat-bottomed parts delaminate.  Slicer previews show this, but
not as numbers you can log, compare between orientations, or gate
a queue with.

This tool slices an STL (binary or ASCII) at a chosen layer
height, computes the cross-section area of every layer by chaining
triangle/plane intersection segments into loops, and reports:
layer count, height, max/mean area and where the max sits, the
largest adjacent-layer area jump, empty layers inside the part
(floating-island risk), a volume estimate (sum area x layer), and
a resin print-time estimate from exposure/lift settings.

It is a screening estimate, not a slicer: area comes from the
mid-plane of each layer, supports/raft are not included, and
open (non-watertight) shells give approximate areas flagged as
such.  Pure Python standard library.  No company or patient data.
"""

import argparse
import csv
import json
import math
import struct
import sys
from pathlib import Path


def load_triangles(path):
    """Return list of ((x,y,z),(x,y,z),(x,y,z)) from binary/ASCII STL."""
    data = Path(path).read_bytes()
    tris = []
    if len(data) >= 84:
        (count,) = struct.unpack_from("<I", data, 80)
        if count > 0 and 84 + count * 50 == len(data):
            off = 84
            for _ in range(count):
                v = struct.unpack_from("<12fH", data, off)
                tris.append(((v[3], v[4], v[5]), (v[6], v[7], v[8]),
                             (v[9], v[10], v[11])))
                off += 50
            return tris
    verts = []
    for line in data.decode("utf-8", "replace").splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] == "vertex":
            try:
                verts.append(tuple(float(p) for p in parts[1:4]))
            except ValueError:
                continue
            if len(verts) == 3:
                tris.append(tuple(verts))
                verts = []
    return tris


def slice_segments(tris, z):
    """Intersection segments of triangles with plane z (2D points)."""
    segs = []
    for tri in tris:
        pts = []
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            za, zb = a[2] - z, b[2] - z
            if za == 0.0 and zb == 0.0:
                continue
            if (za < 0) != (zb < 0) or za == 0.0 or zb == 0.0:
                if za == zb:
                    continue
                t = za / (za - zb)
                if 0.0 <= t <= 1.0:
                    pts.append((a[0] + t * (b[0] - a[0]),
                                a[1] + t * (b[1] - a[1])))
        # dedupe near-identical points (vertex exactly on plane)
        uniq = []
        for p in pts:
            if all(math.hypot(p[0] - q[0], p[1] - q[1]) > 1e-9 for q in uniq):
                uniq.append(p)
        if len(uniq) >= 2:
            segs.append((uniq[0], uniq[1]))
    return segs


def _key(p):
    return (round(p[0], 5), round(p[1], 5))


def loops_area(segs):
    """Chain segments into loops; return (area, n_loops, n_open)."""
    adj = {}
    for i, (a, b) in enumerate(segs):
        adj.setdefault(_key(a), []).append(i)
        adj.setdefault(_key(b), []).append(i)
    used = [False] * len(segs)
    area, loops, open_loops = 0.0, 0, 0
    for start in range(len(segs)):
        if used[start]:
            continue
        used[start] = True
        chain = [segs[start][0], segs[start][1]]
        # grow from the tail, then (if still open) from the head
        for at_head in (False, True):
            while _key(chain[0]) != _key(chain[-1]):
                end = chain[0] if at_head else chain[-1]
                nxt = None
                for i in adj.get(_key(end), []):
                    if not used[i]:
                        nxt = i
                        break
                if nxt is None:
                    break
                used[nxt] = True
                a, b = segs[nxt]
                far = b if _key(a) == _key(end) else a
                if at_head:
                    chain.insert(0, far)
                else:
                    chain.append(far)
        loops += 1
        if _key(chain[0]) != _key(chain[-1]):
            open_loops += 1
        s = 0.0
        for (x1, y1), (x2, y2) in zip(chain, chain[1:] + chain[:1]):
            s += x1 * y2 - x2 * y1
        area += abs(s) / 2.0
    return area, loops, open_loops


def slice_profile(tris, layer_h):
    if not tris:
        raise ValueError("no triangles in STL")
    if layer_h <= 0:
        raise ValueError("layer height must be positive")
    zmin = min(v[2] for t in tris for v in t)
    zmax = max(v[2] for t in tris for v in t)
    height = zmax - zmin
    if height <= 0:
        raise ValueError("model has zero height in Z (flat / wrong axis?)")
    n_layers = int(math.ceil(height / layer_h - 1e-9))
    rows = []
    for i in range(n_layers):
        z = zmin + (i + 0.5) * layer_h
        if z > zmax:  # last partial layer: sample just below top
            z = zmax - min(layer_h, height) / 2.0
        segs = slice_segments(tris, z)
        area, loops, open_loops = loops_area(segs) if segs else (0.0, 0, 0)
        rows.append({"layer": i + 1, "z_mm": round(z - zmin, 4),
                     "area_mm2": round(area, 3), "loops": loops,
                     "open_loops": open_loops})
    return zmin, zmax, rows


def summarise(rows, layer_h, exposure, lift, base_layers, base_exposure):
    areas = [r["area_mm2"] for r in rows]
    n = len(rows)
    imax = max(range(n), key=lambda i: areas[i])
    jumps = [(abs(areas[i] - areas[i - 1]), i + 1) for i in range(1, n)]
    max_jump, jump_layer = max(jumps) if jumps else (0.0, None)
    # empty layers strictly between first and last non-empty layer
    nonempty = [i for i, a in enumerate(areas) if a > 0]
    empty_inside = []
    if nonempty:
        empty_inside = [i + 1 for i in range(nonempty[0], nonempty[-1] + 1)
                        if areas[i] == 0]
    base = min(base_layers, n)
    seconds = base * (base_exposure + lift) + (n - base) * (exposure + lift)
    return {
        "layers": n,
        "height_mm": round(n * layer_h, 3),
        "max_area_mm2": areas[imax],
        "max_area_layer": imax + 1,
        "mean_area_mm2": round(sum(areas) / n, 3) if n else 0.0,
        "volume_est_mm3": round(sum(areas) * layer_h, 1),
        "max_adjacent_jump_mm2": round(max_jump, 3),
        "max_jump_at_layer": jump_layer,
        "empty_layers_inside": empty_inside,
        "open_loop_layers": [r["layer"] for r in rows if r["open_loops"]],
        "print_time_est_min": round(seconds / 60.0, 1),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Slice an STL by Z height: per-layer cross-section "
                    "area, area jumps, empty layers, resin print-time estimate.")
    ap.add_argument("stl", nargs="+", help="STL file(s), binary or ASCII")
    ap.add_argument("--layer", type=float, default=0.1,
                    help="layer height in mm (default 0.1)")
    ap.add_argument("--exposure", type=float, default=2.0,
                    help="normal exposure seconds/layer (default 2.0)")
    ap.add_argument("--lift", type=float, default=6.0,
                    help="lift/retract seconds/layer (default 6.0)")
    ap.add_argument("--base-layers", type=int, default=5)
    ap.add_argument("--base-exposure", type=float, default=30.0)
    ap.add_argument("--csv", metavar="PATH",
                    help="also write per-layer table to this CSV")
    ap.add_argument("--json", action="store_true", help="JSON output")
    args = ap.parse_args(argv)

    results, rc = [], 0
    for path in args.stl:
        try:
            tris = load_triangles(path)
            _, _, rows = slice_profile(tris, args.layer)
        except (OSError, ValueError) as exc:
            print(f"{path}: ERROR {exc}", file=sys.stderr)
            rc = 1
            continue
        s = summarise(rows, args.layer, args.exposure, args.lift,
                      args.base_layers, args.base_exposure)
        s = {"file": path, "triangles": len(tris), "layer_mm": args.layer, **s}
        results.append((s, rows))
        if s["empty_layers_inside"]:
            rc = 1
    if args.csv and results:
        with open(args.csv, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["file", "layer", "z_mm", "area_mm2", "loops", "open_loops"])
            for s, rows in results:
                for r in rows:
                    w.writerow([s["file"], r["layer"], r["z_mm"],
                                r["area_mm2"], r["loops"], r["open_loops"]])
    if args.json:
        print(json.dumps([s for s, _ in results], indent=2))
    else:
        for s, _ in results:
            print(f"{s['file']}: {s['triangles']} triangles, "
                  f"height {s['height_mm']} mm, {s['layers']} layers "
                  f"@ {s['layer_mm']} mm")
            print(f"  area max {s['max_area_mm2']} mm2 (layer "
                  f"{s['max_area_layer']}), mean {s['mean_area_mm2']} mm2, "
                  f"volume est {s['volume_est_mm3']} mm3")
            print(f"  largest adjacent-layer jump "
                  f"{s['max_adjacent_jump_mm2']} mm2 at layer "
                  f"{s['max_jump_at_layer']} (peel-force spike check)")
            print(f"  print time est {s['print_time_est_min']} min "
                  f"(exposure {args.exposure}s + lift {args.lift}s, "
                  f"base {args.base_layers}x{args.base_exposure}s; "
                  f"supports/raft excluded)")
            if s["empty_layers_inside"]:
                print(f"  WARNING empty layers inside part: "
                      f"{s['empty_layers_inside']} -- floating island / "
                      f"split shell risk")
            if s["open_loop_layers"]:
                print(f"  note: open slice loops on "
                      f"{len(s['open_loop_layers'])} layer(s) -- shell "
                      f"not watertight, areas approximate")
    return rc


if __name__ == "__main__":
    sys.exit(main())
