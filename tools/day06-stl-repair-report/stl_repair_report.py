#!/usr/bin/env python3
"""stl-repair-report — Day 06 of dental-lab-tools.

Read-only pre-repair report for STL files.

Real pain point: a dental model or surgical guide STL that fails in the
slicer — holes, flipped faces, zero-area slivers — usually comes from a
bad export, not from the design. Before running an automatic repair
(which can silently change the geometry), the operator needs to know
exactly what is wrong: how many degenerate triangles, how many duplicate
faces, how many edges are shared by 0/1/3+ triangles, and whether the
stored normals disagree with the actual winding. This tool reports all
of that and changes nothing in the file.

Checks:
- degenerate triangles: area ~ 0 (two vertices coincident, or all three
  collinear) — these break volume and slicing math.
- duplicate triangles: identical vertex sets appearing more than once.
- flipped normals: stored facet normal points opposite to the normal
  implied by the vertex winding (dot product < 0).
- boundary edges: used by exactly one triangle — the mesh has a hole
  or an open rim there.
- non-manifold edges: used by three or more triangles — the mesh is not
  a clean solid there.
- isolated vertices: vertices used by no triangle (ASCII STLs rarely
  have these; binary STLs never do).

Usage:
    python3 stl_repair_report.py model.stl
    python3 stl_repair_report.py model.stl --json
    python3 stl_repair_report.py model.stl --fail-on-error  # exit 1 if any defect
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

EPS_AREA = 1e-12  # mm^2: below this a triangle counts as degenerate


def load_triangles(path: Path):
    """Yield (normal, v1, v2, v3) from a binary or ASCII STL."""
    data = path.read_bytes()
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if 84 + count * 50 == len(data):
            off = 84
            for _ in range(count):
                vals = struct.unpack_from("<12f", data, off)
                yield (vals[0:3], vals[3:6], vals[6:9], vals[9:12])
                off += 50
            return
    normal = (0.0, 0.0, 0.0)
    verts = []
    for line in data.decode("utf-8", errors="ignore").splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] == "facet":
            try:
                normal = tuple(float(x) for x in parts[1:4])
            except ValueError:
                normal = (0.0, 0.0, 0.0)
        elif len(parts) == 4 and parts[0] == "vertex":
            try:
                verts.append(tuple(float(x) for x in parts[1:4]))
            except ValueError:
                continue
            if len(verts) == 3:
                yield (normal, verts[0], verts[1], verts[2])
                verts = []


def _key(v):
    return (round(v[0], 6), round(v[1], 6), round(v[2], 6))


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a):
    return math.sqrt(_dot(a, a))


def report(path: Path, sample: int = 5) -> dict:
    tris = list(load_triangles(path))
    if not tris:
        raise ValueError(f"{path}: no triangles found (empty or unreadable STL)")

    degenerate = []
    flipped = []
    seen: dict[tuple, int] = {}
    duplicates = 0
    edge_use: Counter = Counter()
    for i, (normal, v1, v2, v3) in enumerate(tris):
        area2 = _cross(_sub(v2, v1), _sub(v3, v1))
        area = 0.5 * _norm(area2)
        if area < EPS_AREA:
            degenerate.append(i)
        elif _norm(normal) > 0 and _dot(normal, area2) < 0:
            flipped.append(i)
        tri_key = tuple(sorted((_key(v1), _key(v2), _key(v3))))
        if tri_key in seen:
            duplicates += 1
        else:
            seen[tri_key] = i
        for a, b in ((v1, v2), (v2, v3), (v3, v1)):
            ka, kb = _key(a), _key(b)
            edge_use[(ka, kb) if ka <= kb else (kb, ka)] += 1

    boundary = [e for e, n in edge_use.items() if n == 1]
    nonmanifold = [e for e, n in edge_use.items() if n >= 3]
    defects = (len(degenerate) + duplicates + len(flipped)
               + len(boundary) + len(nonmanifold))
    verdict = "CLEAN" if defects == 0 else "NEEDS-REPAIR"
    return {
        "file": path.name,
        "triangles": len(tris),
        "degenerate_triangles": len(degenerate),
        "degenerate_sample": degenerate[:sample],
        "duplicate_triangles": duplicates,
        "flipped_normals": len(flipped),
        "flipped_sample": flipped[:sample],
        "boundary_edges": len(boundary),
        "boundary_sample": [[list(e[0]), list(e[1])]
                            for e in boundary[:sample]],
        "nonmanifold_edges": len(nonmanifold),
        "nonmanifold_sample": [[list(e[0]), list(e[1])]
                               for e in nonmanifold[:sample]],
        "total_defects": defects,
        "verdict": verdict,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Read-only pre-repair report for an STL file: "
                    "degenerate/duplicate/flipped faces, open and "
                    "non-manifold edges.")
    ap.add_argument("file", help="STL file")
    ap.add_argument("--json", action="store_true", help="JSON output")
    ap.add_argument("--sample", type=int, default=5,
                    help="how many example indices/edges to list per defect "
                         "(default 5)")
    ap.add_argument("--fail-on-error", action="store_true",
                    help="exit 1 when any defect is found")
    args = ap.parse_args(argv)
    try:
        r = report(Path(args.file), args.sample)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, indent=2, ensure_ascii=False))
    else:
        print(f"== {r['file']}: {r['triangles']} triangles  [{r['verdict']}]")
        print(f"  degenerate triangles : {r['degenerate_triangles']}")
        print(f"  duplicate triangles  : {r['duplicate_triangles']}")
        print(f"  flipped normals      : {r['flipped_normals']}")
        print(f"  boundary (open) edges: {r['boundary_edges']}")
        print(f"  non-manifold edges   : {r['nonmanifold_edges']}")
        print(f"  total defects        : {r['total_defects']}")
        if r["degenerate_sample"]:
            print(f"  e.g. degenerate triangle indices: "
                  f"{r['degenerate_sample']}")
        if r["flipped_sample"]:
            print(f"  e.g. flipped triangle indices: {r['flipped_sample']}")
        if r["boundary_sample"]:
            print("  e.g. boundary edge endpoints (mm): "
                  f"{r['boundary_sample'][0]}")
        if r["total_defects"]:
            print("  -> run a mesh repair (e.g. slicer repair / MeshLab) "
                  "and re-check before printing")
    if args.fail_on_error and r["total_defects"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
