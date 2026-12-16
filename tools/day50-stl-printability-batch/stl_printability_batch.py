#!/usr/bin/env python3
"""Batch STL printability check for dental models.

Point it at files or a folder of STLs (upper/lower arches, dies,
guides, splints) and it answers, per part, the only question that
matters before the printer starts: can this actually print?

Per part it checks, from a printability point of view:

* watertightness / manifoldness -- open edges (1 face) and
  non-manifold edges (>2 faces), as counts and % of unique edges;
* degenerate (zero-area) and duplicate triangles;
* orientation -- signed volume (whole-shell flip) and the share of
  shared edges traversed in the same direction by both faces
  (locally flipped faces);
* size sanity -- bounding box vs an adjustable dental range
  (default longest axis 10-150 mm); when x25.4 or /25.4 lands in
  range it names the likely inch/mm mix-up;
* wall-thickness estimate -- rays cast from sampled face centroids
  along the inward normal to the first exit face (BVH-accelerated);
  reports min / p5 / median.  It is an estimate: it samples faces,
  not every point, and measures along the normal, which is the
  relevant direction for resin curing / film forming;
* overhang share -- area whose normal points down steeper than a
  threshold angle (default 45 deg from -Z): support demand;
* shells -- connected components and dust fragments (tiny separate
  shells that print as loose crumbs);
* basics -- triangles, signed volume, surface area, file size.

Verdict per part: PRINTABLE / PRINTABLE_WITH_WARNINGS /
NOT_PRINTABLE, with every reason spelled out (metric, value,
threshold).  Exit code is non-zero when any part is NOT_PRINTABLE
(--no-fail to disable), so it can gate a print queue.

Pure Python standard library.  Synthetic examples only; no company
or patient data.
"""

import argparse
import csv
import math
import os
import random
import struct
import sys
from pathlib import Path

# ---------------------------------------------------------------- STL input

def load_triangles(path):
    """Return list of 9-tuples (ax,ay,az,bx,by,bz,cx,cy,cz)."""
    data = Path(path).read_bytes()
    if len(data) >= 84:
        (count,) = struct.unpack_from("<I", data, 80)
        if 84 + 50 * count == len(data):
            tris = []
            fmt = "<12fH"
            for rec in struct.iter_unpack(fmt, data[84:]):
                tris.append(rec[3:12])
            return tris
    text = data.decode("utf-8", "ignore")
    tris, verts = [], []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] == "vertex":
            verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
            if len(verts) == 3:
                tris.append(verts[0] + verts[1] + verts[2])
                verts = []
    return tris


def collect_stls(paths):
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            files.extend(sorted(q for q in p.rglob("*")
                                  if q.is_file() and q.suffix.lower() == ".stl"))
        elif p.is_file():
            files.append(p)
        else:
            print(f"warning: not found, skipped: {p}", file=sys.stderr)
    # de-duplicate, keep order
    seen, out = set(), []
    for f in files:
        key = str(f.resolve())
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out

# ---------------------------------------------------------------- geometry

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


class UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, x):
        parent = self.parent
        root = x
        while parent[root] != root:
            root = parent[root]
        while parent[x] != root:
            parent[x], x = root, parent[x]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


# ---------------------------------------------------------------- BVH for rays

class BVH:
    """Simple AABB BVH over triangles for wall-thickness ray casts."""

    LEAF = 16

    def __init__(self, tris):
        self.tris = tris
        self.bounds = []   # (minx,miny,minz,maxx,maxy,maxz)
        self.cent = []
        for t in tris:
            xs = (t[0], t[3], t[6]); ys = (t[1], t[4], t[7]); zs = (t[2], t[5], t[8])
            self.bounds.append((min(xs), min(ys), min(zs),
                                max(xs), max(ys), max(zs)))
            self.cent.append(((xs[0] + xs[1] + xs[2]) / 3.0,
                              (ys[0] + ys[1] + ys[2]) / 3.0,
                              (zs[0] + zs[1] + zs[2]) / 3.0))
        self.nodes = []    # (bounds, left, right, start, count) count>0 = leaf
        self.order = list(range(len(tris)))
        if tris:
            self._build(0, len(tris))

    def _build(self, start, end):
        idx = len(self.nodes)
        self.nodes.append(None)
        count = end - start
        if count <= self.LEAF:
            b = [math.inf, math.inf, math.inf,
                 -math.inf, -math.inf, -math.inf]
            for i in self.order[start:end]:
                tb = self.bounds[i]
                for k in range(3):
                    if tb[k] < b[k]:
                        b[k] = tb[k]
                    if tb[k + 3] > b[k + 3]:
                        b[k + 3] = tb[k + 3]
            self.nodes[idx] = (tuple(b), -1, -1, start, count)
            return idx
        # split axis = widest centroid spread (sampled ends are enough
        # for a screening tool); median partition keeps build O(n log n)
        seg = self.order[start:end]
        cents = self.cent
        spreads = []
        for axis in range(3):
            vals = [cents[i][axis] for i in seg]
            spreads.append(max(vals) - min(vals))
        axis = spreads.index(max(spreads))
        vals = sorted(cents[i][axis] for i in seg)
        median = vals[len(vals) // 2]
        lo = [i for i in seg if cents[i][axis] < median]
        hi = [i for i in seg if cents[i][axis] >= median]
        if not lo or not hi:
            lo, hi = seg[:count // 2], seg[count // 2:]
        self.order[start:end] = lo + hi
        mid = start + len(lo)
        left = self._build(start, mid)
        right = self._build(mid, end)
        lb, rb = self.nodes[left][0], self.nodes[right][0]
        b = tuple(min(lb[k], rb[k]) if k < 3 else max(lb[k], rb[k])
                  for k in range(6))
        self.nodes[idx] = (b, left, right, start, 0)
        return idx

    @staticmethod
    def _ray_box(b, o, inv_d, t_max):
        t_lo, t_hi = 0.0, t_max
        for k in range(3):
            if inv_d[k] == math.inf or inv_d[k] == -math.inf:
                if o[k] < b[k] or o[k] > b[k + 3]:
                    return False
                continue
            t1 = (b[k] - o[k]) * inv_d[k]
            t2 = (b[k + 3] - o[k]) * inv_d[k]
            if t1 > t2:
                t1, t2 = t2, t1
            if t1 > t_lo:
                t_lo = t1
            if t2 < t_hi:
                t_hi = t2
            if t_lo > t_hi:
                return False
        return True

    def nearest_hit(self, origin, direction, normals, skip_face, t_min=1e-3):
        """Nearest triangle hit with t>t_min whose outward normal has
        positive dot with the ray (an exit face).  Returns t or None."""
        if not self.nodes:
            return None
        inv_d = tuple(1.0 / d if d != 0.0 else math.inf for d in direction)
        best = math.inf
        stack = [0]
        tris = self.tris
        while stack:
            bounds, left, right, start, count = self.nodes[stack.pop()]
            if not self._ray_box(bounds, origin, inv_d, best):
                continue
            if count:
                for i in self.order[start:start + count]:
                    if i == skip_face:
                        continue
                    n = normals[i]
                    if n is None or _dot(n, direction) <= 0.05:
                        continue
                    t = _ray_triangle(origin, direction, tris[i])
                    if t is not None and t_min < t < best:
                        best = t
            else:
                stack.append(left)
                stack.append(right)
        return None if best == math.inf else best


def _ray_triangle(o, d, tri):
    a = tri[0:3]; b = tri[3:6]; c = tri[6:9]
    e1 = _sub(b, a); e2 = _sub(c, a)
    p = _cross(d, e2)
    det = _dot(e1, p)
    if abs(det) < 1e-14:
        return None
    inv = 1.0 / det
    tv = _sub(o, a)
    u = _dot(tv, p) * inv
    if u < -1e-9 or u > 1.0 + 1e-9:
        return None
    q = _cross(tv, e1)
    v = _dot(d, q) * inv
    if v < -1e-9 or u + v > 1.0 + 1e-9:
        return None
    t = _dot(e2, q) * inv
    return t if t > 0 else None


def _percentile(sorted_vals, q):
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos)); hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)

# ---------------------------------------------------------------- analysis

DEFAULTS = dict(min_size=10.0, max_size=150.0, min_wall=0.4,
                overhang_angle=45.0, samples=600,
                open_fail_pct=1.0, nonmanifold_fail_pct=0.5,
                flip_fail_pct=10.0, overhang_warn_pct=40.0)


def analyze(path, opts):
    path = Path(path)
    r = {"file": str(path), "name": path.name,
         "file_bytes": path.stat().st_size if path.exists() else 0,
         "verdict": "NOT_PRINTABLE", "reasons": [], "warnings": []}
    try:
        tris = load_triangles(path)
    except Exception as exc:  # unreadable / corrupt
        r["reasons"].append(f"cannot parse STL: {exc}")
        return r
    n = len(tris)
    r["triangles"] = n
    if n == 0:
        r["reasons"].append("no triangles found (empty or not an STL)")
        return r

    vertex_ids = {}
    normals = [None] * n
    centroids = [None] * n
    areas = [0.0] * n
    edges = {}          # (lo,hi) -> [count, first_face, first_dir_lo_to_hi, same_dir_pairs]
    face_keys = set()
    degenerate = duplicate = 0
    volume6 = 0.0
    area_total = 0.0
    overhang_area = 0.0
    cos_over = math.cos(math.radians(opts["overhang_angle"]))
    bbox = [math.inf, math.inf, math.inf, -math.inf, -math.inf, -math.inf]
    uf = UnionFind(n)

    def vid(x, y, z):
        key = (round(x * 1e5), round(y * 1e5), round(z * 1e5))
        got = vertex_ids.get(key)
        if got is None:
            got = len(vertex_ids)
            vertex_ids[key] = got
        return got

    for i, t in enumerate(tris):
        a, b, c = t[0:3], t[3:6], t[6:9]
        for p in (a, b, c):
            for k in range(3):
                if p[k] < bbox[k]:
                    bbox[k] = p[k]
                if p[k] > bbox[k + 3]:
                    bbox[k + 3] = p[k]
        cr = _cross(_sub(b, a), _sub(c, a))
        cr_len = math.sqrt(_dot(cr, cr))
        area = 0.5 * cr_len
        areas[i] = area
        area_total += area
        centroids[i] = ((a[0] + b[0] + c[0]) / 3.0,
                        (a[1] + b[1] + c[1]) / 3.0,
                        (a[2] + b[2] + c[2]) / 3.0)
        if cr_len < 1e-12:
            degenerate += 1
        else:
            nrm = (cr[0] / cr_len, cr[1] / cr_len, cr[2] / cr_len)
            normals[i] = nrm
            if -nrm[2] > cos_over:      # normal within angle of -Z
                overhang_area += area
        volume6 += _dot(a, _cross(b, c))
        ids = (vid(*a), vid(*b), vid(*c))
        key = tuple(sorted(ids))
        if key in face_keys:
            duplicate += 1
        else:
            face_keys.add(key)
        for u, v in ((ids[0], ids[1]), (ids[1], ids[2]), (ids[2], ids[0])):
            if u == v:
                continue
            ekey = (u, v) if u < v else (v, u)
            rec = edges.get(ekey)
            if rec is None:
                edges[ekey] = [1, i, u < v, 0]
            else:
                rec[0] += 1
                if rec[0] == 2 and (u < v) == rec[2]:
                    rec[3] += 1        # both faces walk edge same way
                uf.union(rec[1], i)

    unique_edges = len(edges)
    open_edges = sum(1 for rec in edges.values() if rec[0] == 1)
    nonmanifold = sum(1 for rec in edges.values() if rec[0] > 2)
    shared = sum(1 for rec in edges.values() if rec[0] == 2)
    same_dir = sum(rec[3] for rec in edges.values())
    dims = [bbox[k + 3] - bbox[k] for k in range(3)]
    volume = volume6 / 6.0

    # shells
    shell_faces = {}
    roots = [0] * n
    for i in range(n):
        root = uf.find(i)
        roots[i] = root
        shell_faces[root] = shell_faces.get(root, 0) + 1
    shell_counts = sorted(shell_faces.values(), reverse=True)
    # dust = tiny separate fragment: few faces AND physically small
    # (a hollow part's inner shell has few faces in low-poly exports
    # but spans the whole part -- that is not dust)
    dust = []
    if len(shell_counts) > 1:
        largest = max(shell_faces, key=shell_faces.get)
        small = {root: [] for root, c in shell_faces.items()
                 if root != largest and c < 100
                 and (c < 0.01 * n or c <= 20)}
        if small:
            for i, root in enumerate(roots):
                if root in small:
                    small[root].append(i)
            for root, faces in small.items():
                xs = [centroids[i][0] for i in faces]
                ys = [centroids[i][1] for i in faces]
                zs = [centroids[i][2] for i in faces]
                diag = math.sqrt((max(xs) - min(xs)) ** 2 +
                                 (max(ys) - min(ys)) ** 2 +
                                 (max(zs) - min(zs)) ** 2)
                if diag < 3.0:
                    dust.append(len(faces))

    # wall thickness estimate
    wall = []
    solid_faces = [i for i in range(n) if normals[i] is not None]
    if solid_faces and opts["samples"] > 0:
        rng = random.Random(20261216)
        if len(solid_faces) > opts["samples"]:
            picked = rng.sample(solid_faces, opts["samples"])
        else:
            picked = solid_faces
        bvh = BVH(tris)
        for i in picked:
            nrm = normals[i]
            direction = (-nrm[0], -nrm[1], -nrm[2])
            cen = centroids[i]
            origin = (cen[0] + direction[0] * 1e-4,
                      cen[1] + direction[1] * 1e-4,
                      cen[2] + direction[2] * 1e-4)
            t = bvh.nearest_hit(origin, direction, normals, skip_face=i)
            if t is not None:
                wall.append(t)
        wall.sort()

    r.update({
        "vertices": len(vertex_ids), "unique_edges": unique_edges,
        "open_edges": open_edges,
        "open_pct": 100.0 * open_edges / unique_edges if unique_edges else 0.0,
        "nonmanifold_edges": nonmanifold,
        "nonmanifold_pct": 100.0 * nonmanifold / unique_edges if unique_edges else 0.0,
        "degenerate": degenerate, "duplicate": duplicate,
        "flip_pct": 100.0 * same_dir / shared if shared else 0.0,
        "dims": dims, "max_dim": max(dims), "volume": volume,
        "area": area_total,
        "overhang_pct": 100.0 * overhang_area / area_total if area_total else 0.0,
        "shells": len(shell_counts), "largest_shell_pct":
            100.0 * shell_counts[0] / n if shell_counts else 0.0,
        "dust_shells": len(dust),
        "wall_samples": len(wall),
        "wall_min": wall[0] if wall else None,
        "wall_p5": _percentile(wall, 0.05),
        "wall_median": _percentile(wall, 0.5),
    })

    fail, warn = r["reasons"], r["warnings"]
    # --- hard failures -------------------------------------------------
    if area_total <= 0 or abs(volume) < 1e-9:
        fail.append("zero enclosed volume / surface area -- not a solid")
    if r["open_pct"] > opts["open_fail_pct"]:
        fail.append(f"not watertight: {open_edges} open edges "
                    f"({r['open_pct']:.2f}% of edges, limit "
                    f"{opts['open_fail_pct']}%) -- slicer will guess the "
                    f"interior; repair/close the shell first")
    elif open_edges:
        warn.append(f"{open_edges} open edges ({r['open_pct']:.3f}%) -- "
                    f"small holes; most slicers close them, verify preview")
    if r["nonmanifold_pct"] > opts["nonmanifold_fail_pct"]:
        fail.append(f"non-manifold: {nonmanifold} edges shared by >2 faces "
                    f"({r['nonmanifold_pct']:.2f}%, limit "
                    f"{opts['nonmanifold_fail_pct']}%)")
    elif nonmanifold:
        warn.append(f"{nonmanifold} non-manifold edges -- check for "
                    f"overlapping shells / duplicated geometry")
    if volume < 0 and r["open_pct"] <= opts["open_fail_pct"]:
        fail.append(f"shell orientation inverted: signed volume "
                    f"{volume:.1f} mm3 < 0 -- normals point inward; "
                    f"flip the mesh before slicing")
    if r["flip_pct"] > opts["flip_fail_pct"]:
        fail.append(f"locally flipped faces: {r['flip_pct']:.1f}% of shared "
                    f"edges walked in the same direction (limit "
                    f"{opts['flip_fail_pct']}%) -- re-orient the mesh")
    elif r["flip_pct"] > 1.0:
        warn.append(f"{r['flip_pct']:.1f}% of shared edges inconsistently "
                    f"oriented -- some faces are flipped")
    bad_faces = degenerate + duplicate
    if n and 100.0 * bad_faces / n > 5.0:
        fail.append(f"degenerate+duplicate faces {bad_faces} "
                    f"({100.0 * bad_faces / n:.1f}% of faces, limit 5%)")
    elif bad_faces:
        warn.append(f"{degenerate} degenerate, {duplicate} duplicate faces")
    # size sanity
    md = r["max_dim"]
    if md < opts["min_size"] or md > opts["max_size"]:
        inch_fixed = md * 25.4 if md < opts["min_size"] else md / 25.4
        if opts["min_size"] <= inch_fixed <= opts["max_size"]:
            fail.append(f"size off: longest axis {md:.2f} mm outside "
                        f"{opts['min_size']:.0f}-{opts['max_size']:.0f} mm, but "
                        f"{'x' if md < opts['min_size'] else '/'}25.4 = "
                        f"{inch_fixed:.1f} mm fits -- likely inch/mm unit "
                        f"mix-up; rescale before printing")
        elif md > 2 * opts["max_size"] or md < opts["min_size"] / 5.0:
            fail.append(f"size absurd: longest axis {md:.2f} mm vs expected "
                        f"{opts['min_size']:.0f}-{opts['max_size']:.0f} mm")
        else:
            warn.append(f"longest axis {md:.1f} mm outside "
                        f"{opts['min_size']:.0f}-{opts['max_size']:.0f} mm "
                        f"dental range -- confirm this is intended "
                        f"(adjust --min-size/--max-size if not a dental part)")
    if shell_counts and r["largest_shell_pct"] < 50.0 and len(shell_counts) > 2:
        warn.append(f"largest shell is only {r['largest_shell_pct']:.0f}% of "
                    f"faces across {len(shell_counts)} shells -- confirm this "
                    f"is a multi-part file, not debris")
    # --- warnings --------------------------------------------------------
    if r["wall_p5"] is not None and r["wall_p5"] < opts["min_wall"]:
        warn.append(f"thin walls (estimate): p5 {r['wall_p5']:.2f} mm, "
                    f"min {r['wall_min']:.2f} mm below {opts['min_wall']} mm "
                    f"-- risk of holes / failed cure in thin regions")
    if r["wall_samples"] == 0:
        warn.append("wall thickness could not be estimated (no ray hits) -- "
                    "shell may be open or inverted")
    if r["overhang_pct"] > opts["overhang_warn_pct"]:
        warn.append(f"overhang {r['overhang_pct']:.0f}% of area faces down "
                    f"steeper than {opts['overhang_angle']:.0f} deg -- heavy "
                    f"support demand; consider re-orienting")
    if dust:
        warn.append(f"{len(dust)} dust shell(s) ({sum(dust)} faces total) -- "
                    f"tiny separate fragments print as loose crumbs; delete them")

    r["verdict"] = ("NOT_PRINTABLE" if fail else
                    "PRINTABLE_WITH_WARNINGS" if warn else "PRINTABLE")
    return r

# ---------------------------------------------------------------- reporting

CSV_FIELDS = ["file", "verdict", "triangles", "vertices", "unique_edges",
              "open_edges", "open_pct", "nonmanifold_edges",
              "nonmanifold_pct", "degenerate", "duplicate", "flip_pct",
              "dim_x", "dim_y", "dim_z", "volume_mm3", "area_mm2",
              "overhang_pct", "shells", "dust_shells", "wall_samples",
              "wall_min_mm", "wall_p5_mm", "wall_median_mm", "file_bytes",
              "reasons", "warnings"]


def _fmt(v, spec="{:.2f}"):
    return "-" if v is None else spec.format(v)


def print_report(results, opts):
    print(f"{'file':<34} {'verdict':<24} {'tris':>8} {'open%':>7} "
          f"{'nonmf%':>7} {'bbox mm':>22} {'wall p5':>8} {'ovh%':>6} "
          f"{'shells':>6}")
    print("-" * 132)
    for r in results:
        if "dims" in r:
            bbox = "x".join(f"{d:.1f}" for d in r["dims"])
            print(f"{r['name'][:34]:<34} {r['verdict']:<24} "
                  f"{r['triangles']:>8} {r['open_pct']:>7.2f} "
                  f"{r['nonmanifold_pct']:>7.2f} {bbox:>22} "
                  f"{_fmt(r['wall_p5']):>8} {r['overhang_pct']:>6.0f} "
                  f"{r['shells']:>6}")
        else:
            print(f"{r['name'][:34]:<34} {r['verdict']:<24} "
                  f"{r.get('triangles', 0):>8}")
        for msg in r["reasons"]:
            print(f"    FAIL: {msg}")
        for msg in r["warnings"]:
            print(f"    warn: {msg}")
    counts = {}
    for r in results:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    print("-" * 132)
    print("summary: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
          + f"  (total {len(results)})")


def write_csv(results, out_path):
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in results:
            dims = r.get("dims", [None, None, None])
            w.writerow({
                "file": r["file"], "verdict": r["verdict"],
                "triangles": r.get("triangles", 0),
                "vertices": r.get("vertices", ""),
                "unique_edges": r.get("unique_edges", ""),
                "open_edges": r.get("open_edges", ""),
                "open_pct": _fmt(r.get("open_pct"), "{:.4f}"),
                "nonmanifold_edges": r.get("nonmanifold_edges", ""),
                "nonmanifold_pct": _fmt(r.get("nonmanifold_pct"), "{:.4f}"),
                "degenerate": r.get("degenerate", ""),
                "duplicate": r.get("duplicate", ""),
                "flip_pct": _fmt(r.get("flip_pct"), "{:.3f}"),
                "dim_x": _fmt(dims[0]), "dim_y": _fmt(dims[1]),
                "dim_z": _fmt(dims[2]),
                "volume_mm3": _fmt(r.get("volume"), "{:.1f}"),
                "area_mm2": _fmt(r.get("area"), "{:.1f}"),
                "overhang_pct": _fmt(r.get("overhang_pct"), "{:.1f}"),
                "shells": r.get("shells", ""),
                "dust_shells": r.get("dust_shells", ""),
                "wall_samples": r.get("wall_samples", ""),
                "wall_min_mm": _fmt(r.get("wall_min"), "{:.3f}"),
                "wall_p5_mm": _fmt(r.get("wall_p5"), "{:.3f}"),
                "wall_median_mm": _fmt(r.get("wall_median"), "{:.3f}"),
                "file_bytes": r["file_bytes"],
                "reasons": " | ".join(r["reasons"]),
                "warnings": " | ".join(r["warnings"]),
            })


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Batch STL printability check for dental models: "
                    "watertightness, orientation, size, wall estimate, "
                    "overhang, shells -> PRINTABLE / warnings / NOT.")
    ap.add_argument("paths", nargs="+",
                    help="STL files and/or folders (folders scanned recursively)")
    ap.add_argument("--out", help="write per-file detail CSV here")
    ap.add_argument("--no-fail", action="store_true",
                    help="exit 0 even if some part is NOT_PRINTABLE")
    ap.add_argument("--min-size", type=float, default=DEFAULTS["min_size"],
                    help="min expected longest axis, mm (default 10)")
    ap.add_argument("--max-size", type=float, default=DEFAULTS["max_size"],
                    help="max expected longest axis, mm (default 150)")
    ap.add_argument("--min-wall", type=float, default=DEFAULTS["min_wall"],
                    help="wall-thickness warning threshold, mm (default 0.4)")
    ap.add_argument("--overhang-angle", type=float,
                    default=DEFAULTS["overhang_angle"],
                    help="down-facing angle from -Z counted as overhang, "
                         "degrees (default 45)")
    ap.add_argument("--samples", type=int, default=DEFAULTS["samples"],
                    help="wall-thickness ray samples per part (default 600; "
                         "0 disables)")
    ap.add_argument("--open-fail-pct", type=float,
                    default=DEFAULTS["open_fail_pct"],
                    help="open-edge %% above which a part is NOT_PRINTABLE "
                         "(default 1.0)")
    args = ap.parse_args(argv)
    opts = dict(DEFAULTS)
    opts.update(min_size=args.min_size, max_size=args.max_size,
                min_wall=args.min_wall, overhang_angle=args.overhang_angle,
                samples=args.samples, open_fail_pct=args.open_fail_pct)

    files = collect_stls(args.paths)
    if not files:
        print("no STL files found", file=sys.stderr)
        return 2
    results = [analyze(f, opts) for f in files]
    print_report(results, opts)
    if args.out:
        write_csv(results, args.out)
        print(f"detail CSV: {args.out}")
    bad = any(r["verdict"] == "NOT_PRINTABLE" for r in results)
    return 0 if (args.no_fail or not bad) else 1


if __name__ == "__main__":
    sys.exit(main())
