#!/usr/bin/env python3
"""stl-split-check — Day 04 of dental-lab-tools.

Multi-solid / isolated-shell check for STL files.

Real pain point: a dental model or surgical guide exported with a stray
floating fragment, a duplicated shell, or the build plate merged in will
print as a surprise extra part — or the slicer silently drops the fragment
and the guide comes out missing a sleeve. Before printing, this tool lists
every disconnected shell in the file: how many triangles each has, its
bounding box and volume, and flags shells that look like dust (tiny
fragments) or a second solid that should have been a separate file.

Shells are connected components of triangles sharing vertices (exact
vertex match after rounding to 1e-6 mm).

Usage:
    python3 stl_split_check.py model.stl
    python3 stl_split_check.py model.stl --json
    python3 stl_split_check.py model.stl --min-triangles 50 --min-volume 1.0
    python3 stl_split_check.py model.stl --fail-on-multi   # exit 1 if >1 shell
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from collections import defaultdict
from pathlib import Path


def load_triangles(path: Path):
    """Yield (v1, v2, v3) vertex tuples from a binary or ASCII STL."""
    data = path.read_bytes()
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if 84 + count * 50 == len(data):
            off = 84
            for _ in range(count):
                vals = struct.unpack_from("<12f", data, off)
                yield (vals[3:6], vals[6:9], vals[9:12])
                off += 50
            return
    verts = []
    for line in data.decode("utf-8", errors="ignore").splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] == "vertex":
            verts.append(tuple(float(x) for x in parts[1:4]))
            if len(verts) == 3:
                yield (verts[0], verts[1], verts[2])
                verts = []


def _key(v):
    return (round(v[0], 6), round(v[1], 6), round(v[2], 6))


class UnionFind:
    def __init__(self):
        self.parent = {}

    def find(self, x):
        p = self.parent.setdefault(x, x)
        while self.parent[p] != p:
            self.parent[p] = self.parent[self.parent[p]]
            p = self.parent[p]
        return p

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def check(path: Path, min_triangles: int = 10, min_volume: float = 1.0) -> dict:
    tris = list(load_triangles(path))
    if not tris:
        raise ValueError(f"{path}: no triangles found (empty or unreadable STL)")
    uf = UnionFind()
    for i, (v1, v2, v3) in enumerate(tris):
        keys = [_key(v) for v in (v1, v2, v3)]
        uf.union((i, 0), (i, 1))
        uf.union((i, 0), (i, 2))
        for k in keys:
            uf.union((i, 0), ("v", k))
    shells = defaultdict(list)
    for i, tri in enumerate(tris):
        shells[uf.find((i, 0))].append(tri)

    out_shells = []
    for tris_in_shell in shells.values():
        mins = [math.inf] * 3
        maxs = [-math.inf] * 3
        vol6 = 0.0
        for v1, v2, v3 in tris_in_shell:
            for v in (v1, v2, v3):
                for j in range(3):
                    mins[j] = min(mins[j], v[j])
                    maxs[j] = max(maxs[j], v[j])
            vol6 += (v1[0] * (v2[1] * v3[2] - v2[2] * v3[1])
                     - v1[1] * (v2[0] * v3[2] - v2[2] * v3[0])
                     + v1[2] * (v2[0] * v3[1] - v2[1] * v3[0]))
        volume = abs(vol6) / 6.0
        size = [round(maxs[j] - mins[j], 3) for j in range(3)]
        n = len(tris_in_shell)
        flags = []
        if n < min_triangles:
            flags.append(f"few triangles ({n} < {min_triangles})")
        if volume < min_volume:
            flags.append(f"tiny volume ({volume:.3f} < {min_volume} mm^3)")
        out_shells.append({
            "triangles": n,
            "bbox_min_mm": [round(x, 3) for x in mins],
            "bbox_max_mm": [round(x, 3) for x in maxs],
            "size_xyz_mm": size,
            "volume_mm3": round(volume, 3),
            "flags": flags,
        })
    out_shells.sort(key=lambda s: -s["triangles"])
    dusty = sum(1 for s in out_shells if s["flags"])
    return {
        "file": path.name,
        "triangles": len(tris),
        "shells": len(out_shells),
        "shell_list": out_shells,
        "suspicious_shells": dusty,
        "verdict": ("SINGLE-SOLID" if len(out_shells) == 1
                    else f"MULTI-SOLID ({len(out_shells)} shells)"),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="List disconnected shells in an STL file.")
    ap.add_argument("file", help="STL file")
    ap.add_argument("--json", action="store_true", help="JSON output")
    ap.add_argument("--min-triangles", type=int, default=10,
                    help="shells with fewer triangles are flagged (default 10)")
    ap.add_argument("--min-volume", type=float, default=1.0,
                    help="shells below this volume in mm^3 are flagged (default 1.0)")
    ap.add_argument("--fail-on-multi", action="store_true",
                    help="exit 1 when the file has more than one shell")
    args = ap.parse_args(argv)
    try:
        r = check(Path(args.file), args.min_triangles, args.min_volume)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, indent=2, ensure_ascii=False))
    else:
        print(f"== {r['file']}: {r['triangles']} triangles, "
              f"{r['shells']} shell(s)  [{r['verdict']}]")
        for i, s in enumerate(r["shell_list"], start=1):
            flag = ("  !! " + "; ".join(s["flags"])) if s["flags"] else ""
            print(f"  shell {i}: {s['triangles']} tris, "
                  f"size {s['size_xyz_mm']} mm, "
                  f"vol {s['volume_mm3']} mm^3{flag}")
        if r["suspicious_shells"]:
            print(f"  {r['suspicious_shells']} suspicious shell(s) — "
                  "check for stray fragments / duplicated solids")
    if args.fail_on_multi and r["shells"] > 1:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
