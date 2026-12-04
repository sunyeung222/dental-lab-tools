#!/usr/bin/env python3
"""stl-inspect — Day 01 of dental-lab-tools.

Read-only health check for STL files used in dental / orthotic 3D printing.
Pure standard library. Supports binary and ASCII STL.

Reports: format, triangle count, bounding box (assumed mm), signed volume,
surface area, degenerate triangles, duplicate triangles, flipped-normal
estimate (vs. signed volume sign), and non-manifold edge count.

Usage:
    python3 stl_inspect.py model.stl [more.stl ...]
    python3 stl_inspect.py model.stl --json
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from collections import Counter
from pathlib import Path


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def load_triangles(path: Path):
    """Yield (v1, v2, v3) vertex tuples from a binary or ASCII STL."""
    data = path.read_bytes()
    # Binary STL: 80-byte header + uint32 count + 50 bytes per triangle.
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if 84 + count * 50 == len(data):
            off = 84
            for _ in range(count):
                vals = struct.unpack_from("<12f", data, off)
                yield (vals[3:6], vals[6:9], vals[9:12])
                off += 50
            return
    # ASCII fallback.
    verts = []
    for line in data.decode("utf-8", errors="ignore").splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] == "vertex":
            verts.append(tuple(float(x) for x in parts[1:4]))
            if len(verts) == 3:
                yield (verts[0], verts[1], verts[2])
                verts = []


def inspect(path: Path) -> dict:
    tris = list(load_triangles(path))
    mins = [math.inf] * 3
    maxs = [-math.inf] * 3
    volume6 = 0.0
    area = 0.0
    degenerate = 0
    seen = Counter()
    edges = Counter()
    for v1, v2, v3 in tris:
        for v in (v1, v2, v3):
            for i in range(3):
                mins[i] = min(mins[i], v[i])
                maxs[i] = max(maxs[i], v[i])
        n = _cross(_sub(v2, v1), _sub(v3, v1))
        a = 0.5 * math.sqrt(_dot(n, n))
        area += a
        if a < 1e-12:
            degenerate += 1
        volume6 += _dot(v1, _cross(v2, v3))
        seen[tuple(sorted((v1, v2, v3)))] += 1
        for e in ((v1, v2), (v2, v3), (v3, v1)):
            edges[tuple(sorted(e))] += 1
    volume = volume6 / 6.0
    duplicates = sum(c - 1 for c in seen.values() if c > 1)
    non_manifold = sum(1 for c in edges.values() if c != 2) if tris else 0
    size = [round(maxs[i] - mins[i], 3) for i in range(3)] if tris else [0, 0, 0]
    return {
        "file": path.name,
        "triangles": len(tris),
        "bbox_min_mm": [round(x, 3) for x in mins] if tris else None,
        "bbox_max_mm": [round(x, 3) for x in maxs] if tris else None,
        "size_xyz_mm": size,
        "volume_mm3_signed": round(volume, 2),
        "volume_cm3_abs": round(abs(volume) / 1000.0, 3),
        "surface_area_mm2": round(area, 2),
        "degenerate_triangles": degenerate,
        "duplicate_triangles": duplicates,
        "non_manifold_edges": non_manifold,
        "watertight_by_edges": bool(tris) and non_manifold == 0,
        "normals_outward_likely": volume > 0,
        "unit_warning": ("bounding box > 1000 units: file may be in metres or "
                         "inches, not mm") if size and max(size) > 1000 else None,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Read-only STL health check.")
    ap.add_argument("files", nargs="+", help="STL file(s)")
    ap.add_argument("--json", action="store_true", help="JSON output")
    args = ap.parse_args(argv)
    results = [inspect(Path(f)) for f in args.files]
    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        for r in results:
            print(f"== {r['file']}")
            for k, v in r.items():
                if k != "file" and v is not None:
                    print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
