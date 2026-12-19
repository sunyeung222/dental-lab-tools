#!/usr/bin/env python3
"""Batch STL health report for a whole folder of dental/device models.

Day 01 inspects one STL; a production day brings a folder of dozens
(aligner arches, guides, splints, denture bases).  Opening each in a
viewer to spot the broken export is slow and misses the quiet failures:
an inch-unit export 25.4x too small, an open shell that slices into a
leaking print, a degenerate-face mess from a bad boolean.  This tool
scans every .stl in a folder (binary and ASCII), reports triangles,
bounding box, signed volume, open/non-manifold edges and degenerate
faces per file, and gives a PASS/WARN/FAIL verdict with the reason, so
only the flagged files need human eyes.  Read-only: it never modifies
the models.
"""
import argparse
import csv
import os
import struct
import sys
from collections import Counter


def read_stl(path):
    """Return list of triangles, each ((x,y,z),(x,y,z),(x,y,z))."""
    with open(path, "rb") as f:
        data = f.read()
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if 84 + count * 50 == len(data) and count > 0:
            tris = []
            off = 84
            for _ in range(count):
                vals = struct.unpack_from("<12fH", data, off)
                off += 50
                tris.append(((vals[3], vals[4], vals[5]),
                             (vals[6], vals[7], vals[8]),
                             (vals[9], vals[10], vals[11])))
            return tris
    # ASCII fallback
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise ValueError("not a readable binary or ASCII STL")
    verts = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] == "vertex":
            try:
                verts.append(tuple(float(v) for v in parts[1:4]))
            except ValueError:
                raise ValueError("bad vertex line in ASCII STL")
    if not verts or len(verts) % 3:
        raise ValueError("no complete facets found")
    return [(verts[i], verts[i + 1], verts[i + 2]) for i in range(0, len(verts), 3)]


def inspect(path):
    tris = read_stl(path)
    xs = [v[0] for t in tris for v in t]
    ys = [v[1] for t in tris for v in t]
    zs = [v[2] for t in tris for v in t]
    bbox = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    volume = 0.0
    degenerate = 0
    edges = Counter()
    for a, b, c in tris:
        # signed tetrahedron volume
        volume += (a[0] * (b[1] * c[2] - c[1] * b[2])
                   - a[1] * (b[0] * c[2] - c[0] * b[2])
                   + a[2] * (b[0] * c[1] - c[0] * b[1])) / 6.0
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        cx, cy, cz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        if cx * cx + cy * cy + cz * cz < 1e-18:
            degenerate += 1
        for p, q in ((a, b), (b, c), (c, a)):
            edges[(p, q) if p <= q else (q, p)] += 1
    open_edges = sum(1 for n in edges.values() if n == 1)
    nonmanifold = sum(1 for n in edges.values() if n > 2)
    return dict(triangles=len(tris), bbox=bbox, volume=volume,
                degenerate=degenerate, open_edges=open_edges,
                nonmanifold=nonmanifold)


def verdict(info, min_mm, max_mm):
    reasons, level = [], "PASS"
    longest = max(info["bbox"])
    if longest < min_mm:
        level = "FAIL"
        reasons.append(f"longest side {longest:.2f} mm < {min_mm:g} mm "
                       "(inch-unit export? x25.4 would be "
                       f"{longest * 25.4:.1f} mm)")
    if longest > max_mm:
        level = "FAIL"
        reasons.append(f"longest side {longest:.1f} mm > {max_mm:g} mm "
                       "(unit slip or wrong model?)")
    if info["open_edges"]:
        level = "FAIL"
        reasons.append(f"{info['open_edges']} open edges (shell not watertight)")
    if info["nonmanifold"]:
        level = "FAIL"
        reasons.append(f"{info['nonmanifold']} non-manifold edges")
    if info["volume"] < 0:
        if level == "PASS":
            level = "WARN"
        reasons.append("negative signed volume (normals likely flipped)")
    if info["degenerate"]:
        if level == "PASS":
            level = "WARN"
        reasons.append(f"{info['degenerate']} degenerate faces")
    return level, reasons


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Batch STL health report for a folder: triangles, bounding box, "
                    "volume, open/non-manifold edges, degenerate faces, PASS/WARN/FAIL "
                    "per file. Read-only.")
    p.add_argument("folder", help="folder containing .stl files")
    p.add_argument("--min-mm", type=float, default=5.0,
                   help="flag models whose longest side is below this (default 5 mm)")
    p.add_argument("--max-mm", type=float, default=300.0,
                   help="flag models whose longest side exceeds this (default 300 mm)")
    p.add_argument("--recursive", action="store_true", help="include subfolders")
    p.add_argument("--csv-out", help="also write the per-file table to this CSV")
    args = p.parse_args(argv)
    if not os.path.isdir(args.folder):
        print(f"error: {args.folder} is not a folder", file=sys.stderr)
        return 2
    paths = []
    for dirpath, _dirs, files in os.walk(args.folder):
        for f in sorted(files):
            if f.lower().endswith(".stl"):
                paths.append(os.path.join(dirpath, f))
        if not args.recursive:
            break
    if not paths:
        print(f"error: no .stl files in {args.folder}", file=sys.stderr)
        return 2
    rows, counts = [], Counter()
    for path in sorted(paths):
        name = os.path.relpath(path, args.folder)
        try:
            info = inspect(path)
            level, reasons = verdict(info, args.min_mm, args.max_mm)
        except (OSError, ValueError) as e:
            info, level, reasons = None, "FAIL", [f"unreadable: {e}"]
        counts[level] += 1
        rows.append((name, info, level, reasons))
        if info:
            bx, by, bz = info["bbox"]
            print(f"[{level}] {name}: {info['triangles']} tris, "
                  f"bbox {bx:.1f} x {by:.1f} x {bz:.1f} mm, "
                  f"volume {info['volume']:.1f} mm3, open {info['open_edges']}, "
                  f"non-manifold {info['nonmanifold']}, degenerate {info['degenerate']}")
        else:
            print(f"[{level}] {name}")
        for r in reasons:
            print(f"       {r}")
    print(f"overall: {len(rows)} file(s); PASS {counts['PASS']} / "
          f"WARN {counts['WARN']} / FAIL {counts['FAIL']}")
    if args.csv_out:
        with open(args.csv_out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["file", "verdict", "triangles", "bbox_x_mm", "bbox_y_mm",
                        "bbox_z_mm", "volume_mm3", "open_edges", "nonmanifold_edges",
                        "degenerate_faces", "reasons"])
            for name, info, level, reasons in rows:
                if info:
                    w.writerow([name, level, info["triangles"],
                                *(f"{v:.3f}" for v in info["bbox"]),
                                f"{info['volume']:.3f}", info["open_edges"],
                                info["nonmanifold"], info["degenerate"],
                                "; ".join(reasons)])
                else:
                    w.writerow([name, level, "", "", "", "", "", "", "", "",
                                "; ".join(reasons)])
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
