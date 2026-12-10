#!/usr/bin/env python3
"""Mesh edge audit -- edge-length / sliver-triangle quality warning.

A scan or CAD export can look smooth and still print badly:
thousands of sub-pixel micro-edges (below the printer's XY pixel,
~0.035-0.05 mm on dental resin printers) bloat the file and make
slicers stutter, long skinny sliver triangles fold into surface
artefacts and pinholes, and a few metre-long edges mean a stray
vertex is dragging the bounding box.  Re-meshing everything by
default destroys anatomy; the useful question is "how bad, and
where in the distribution", before deciding to repair, decimate,
or print as-is.

This tool audits an STL (binary or ASCII): unique-edge length
distribution (min / p5 / median / p95 / max), share of edges below
a micro threshold and above a long threshold, triangle aspect
ratio (longest/shortest edge) with sliver counts, degenerate
triangles, and edge manifoldness (boundary / non-manifold edges).
Verdict PASS / WARN / FAIL with named reasons; exit 1 on FAIL so
it can gate a print queue or an incoming-file check.

Screening thresholds are defaults, not standards -- set them to
your printer pixel and part size.  Pure Python standard library.
No company or patient data.
"""

import argparse
import json
import math
import struct
import sys
from collections import Counter
from pathlib import Path


def load_triangles(path):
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


def _key(v):
    return (round(v[0], 6), round(v[1], 6), round(v[2], 6))


def _dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def percentile(sorted_vals, q):
    if not sorted_vals:
        return 0.0
    i = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return sorted_vals[i]


def audit(tris, micro_mm=0.05, long_mm=5.0, sliver_aspect=10.0):
    if not tris:
        raise ValueError("no triangles in STL")
    edge_use = Counter()
    edge_len = {}
    aspects, degenerate = [], 0
    for tri in tris:
        keys = [_key(v) for v in tri]
        lens = []
        for i in range(3):
            a, b = keys[i], keys[(i + 1) % 3]
            e = (a, b) if a <= b else (b, a)
            edge_use[e] += 1
            if e not in edge_len:
                edge_len[e] = _dist(e[0], e[1])
            lens.append(edge_len[e])
        if min(lens) <= 0 or len(set(keys)) < 3:
            degenerate += 1
            continue
        aspects.append(max(lens) / min(lens))
    lengths = sorted(edge_len.values())
    n_edges = len(lengths)
    micro = sum(1 for x in lengths if x < micro_mm)
    long_ = sum(1 for x in lengths if x > long_mm)
    slivers = sum(1 for a in aspects if a > sliver_aspect)
    boundary = sum(1 for c in edge_use.values() if c == 1)
    nonmanifold = sum(1 for c in edge_use.values() if c > 2)
    # histogram in log-ish buckets (mm)
    buckets = [0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0]
    hist, prev = {}, 0.0
    for b in buckets:
        hist[f"{prev:g}-{b:g}"] = sum(1 for x in lengths if prev <= x < b)
        prev = b
    hist[f">={prev:g}"] = sum(1 for x in lengths if x >= prev)

    reasons, verdict = [], "PASS"
    def flag(level, msg):
        nonlocal verdict
        reasons.append(msg)
        if level == "FAIL" or verdict == "PASS":
            verdict = level
    if degenerate:
        flag("FAIL" if degenerate > 0.01 * len(tris) else "WARN",
             f"{degenerate} degenerate triangle(s)")
    if n_edges and micro / n_edges > 0.20:
        flag("FAIL", f"{micro}/{n_edges} edges ({micro/n_edges:.0%}) below "
                     f"{micro_mm} mm micro threshold -- re-mesh/decimate "
                     f"before slicing")
    elif micro:
        flag("WARN", f"{micro}/{n_edges} edges below {micro_mm} mm "
                     f"(sub-pixel detail will not print)")
    if aspects and slivers / len(aspects) > 0.05:
        flag("FAIL", f"{slivers}/{len(aspects)} sliver triangles "
                     f"(aspect > {sliver_aspect:g}) -- surface artefacts likely")
    elif slivers:
        flag("WARN", f"{slivers} sliver triangle(s) (aspect > {sliver_aspect:g})")
    if long_:
        flag("WARN", f"{long_} edge(s) over {long_mm:g} mm "
                     f"(max {lengths[-1]:.3f} mm -- stray vertex or "
                     f"under-tessellated flat?)")
    if nonmanifold:
        flag("FAIL", f"{nonmanifold} non-manifold edge(s) shared by >2 faces")
    if boundary:
        flag("WARN", f"{boundary} boundary edge(s) -- shell is open")
    return {
        "triangles": len(tris), "unique_edges": n_edges,
        "edge_mm": {"min": round(lengths[0], 4),
                    "p5": round(percentile(lengths, 0.05), 4),
                    "median": round(percentile(lengths, 0.5), 4),
                    "p95": round(percentile(lengths, 0.95), 4),
                    "max": round(lengths[-1], 4)},
        "micro_edges": micro, "long_edges": long_,
        "sliver_triangles": slivers,
        "max_aspect": round(max(aspects), 2) if aspects else None,
        "degenerate_triangles": degenerate,
        "boundary_edges": boundary, "nonmanifold_edges": nonmanifold,
        "histogram_mm": hist,
        "verdict": verdict, "reasons": reasons,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Audit STL mesh quality: edge-length distribution, "
                    "micro/long edges, sliver triangles, manifoldness.")
    ap.add_argument("stl", nargs="+", help="STL file(s), binary or ASCII")
    ap.add_argument("--micro", type=float, default=0.05,
                    help="micro-edge threshold mm (default 0.05, ~printer XY pixel)")
    ap.add_argument("--long", type=float, default=5.0,
                    help="long-edge threshold mm (default 5)")
    ap.add_argument("--sliver", type=float, default=10.0,
                    help="sliver aspect-ratio threshold (default 10)")
    ap.add_argument("--json", action="store_true", help="JSON output")
    args = ap.parse_args(argv)

    results, rc = [], 0
    for path in args.stl:
        try:
            r = audit(load_triangles(path), args.micro, args.long, args.sliver)
        except (OSError, ValueError) as exc:
            print(f"{path}: ERROR {exc}", file=sys.stderr)
            rc = 1
            continue
        r = {"file": path, **r}
        results.append(r)
        if r["verdict"] == "FAIL":
            rc = 1
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            e = r["edge_mm"]
            print(f"{r['file']}: {r['triangles']} triangles, "
                  f"{r['unique_edges']} unique edges, verdict {r['verdict']}")
            print(f"  edge mm min {e['min']} p5 {e['p5']} median {e['median']} "
                  f"p95 {e['p95']} max {e['max']}")
            print(f"  micro(<{args.micro:g}mm) {r['micro_edges']}  "
                  f"long(>{args.long:g}mm) {r['long_edges']}  "
                  f"slivers {r['sliver_triangles']} (max aspect "
                  f"{r['max_aspect']})  degenerate {r['degenerate_triangles']}  "
                  f"boundary {r['boundary_edges']}  "
                  f"non-manifold {r['nonmanifold_edges']}")
            print("  histogram mm: " + "  ".join(
                f"{k}:{v}" for k, v in r["histogram_mm"].items() if v))
            for reason in r["reasons"]:
                print(f"  - {reason}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
