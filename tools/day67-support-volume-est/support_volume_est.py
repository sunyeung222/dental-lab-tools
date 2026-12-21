#!/usr/bin/env python3
"""Support-volume estimate for resin-printed dental/medical parts.

Reads an STL (binary or ASCII, mm), finds downward-facing overhang facets
whose normal tilts past a threshold angle from straight down, and estimates
the support material needed under them: projected overhang area x mean
support height x lattice fill factor. Also estimates contact-point count
from a pillar spacing, resin mass and cost. This is a quoting / nesting
screening estimate, NOT a slicer replacement: real supports depend on the
slicer's pillar layout, raft and touchpoint settings.

Pure standard library. Synthetic example data only.
"""
import argparse
import math
import struct
import sys


def read_stl(path):
    """Return list of triangles, each ((x,y,z),(x,y,z),(x,y,z))."""
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) >= 84:
        (count,) = struct.unpack_from("<I", data, 80)
        if 84 + 50 * count == len(data) and count > 0:
            tris = []
            off = 84
            for _ in range(count):
                vals = struct.unpack_from("<12fH", data, off)
                tris.append((vals[3:6], vals[6:9], vals[9:12]))
                off += 50
            return tris
    text = data.decode("utf-8", errors="replace")
    verts = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] == "vertex":
            try:
                verts.append(tuple(float(v) for v in parts[1:4]))
            except ValueError:
                raise ValueError(f"bad vertex line: {line.strip()!r}")
    if not verts or len(verts) % 3:
        raise ValueError("no complete triangles found (not a valid STL?)")
    return [tuple(verts[i:i + 3]) for i in range(0, len(verts), 3)]


def facet_geometry(tri):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    norm = math.sqrt(nx * nx + ny * ny + nz * nz)
    if norm == 0:
        return None
    area = 0.5 * norm
    return area, nz / norm, (az + bz + cz) / 3.0


def estimate(tris, angle_deg=45.0, fill=0.12, spacing_mm=4.0,
             plate_z=None):
    """angle_deg uses the slicer convention, measured from horizontal:
    0 = flat downward ceiling, 90 = vertical wall. A facet needs support
    when its angle is below the threshold. Facets resting on the plate
    (centroid at plate level) need no support and are excluded.
    """
    if not (0 < angle_deg < 90):
        raise ValueError("angle must be between 0 and 90 degrees")
    if not (0 < fill <= 1):
        raise ValueError("fill factor must be in (0, 1]")
    if spacing_mm <= 0:
        raise ValueError("spacing must be positive")
    zs = [v[2] for tri in tris for v in tri]
    z_min, z_max = min(zs), max(zs)
    base = z_min if plate_z is None else plate_z
    # Slicer convention: overhang angle measured from horizontal.
    # Flat downward face: nz=-1 (angle 0). Vertical wall: nz=0 (angle 90).
    # Support needed when facet angle < threshold, i.e. -nz > cos(threshold).
    cos_t = math.cos(math.radians(angle_deg))
    total_area = overhang_area = projected = weighted_height = 0.0
    overhang_facets = degenerate = 0
    for tri in tris:
        g = facet_geometry(tri)
        if g is None:
            degenerate += 1
            continue
        area, nz, cz = g
        total_area += area
        if nz < -cos_t and cz - base > 1e-6:
            overhang_facets += 1
            overhang_area += area
            proj = area * (-nz)          # horizontal projection
            projected += proj
            weighted_height += proj * max(cz - base, 0.0)
    mean_height = weighted_height / projected if projected else 0.0
    support_mm3 = projected * mean_height * fill
    contacts = int(round(projected / (spacing_mm ** 2))) if projected else 0
    return {
        "triangles": len(tris), "degenerate": degenerate,
        "z_min": z_min, "z_max": z_max, "height_mm": z_max - z_min,
        "total_area_mm2": total_area, "overhang_facets": overhang_facets,
        "overhang_area_mm2": overhang_area, "projected_mm2": projected,
        "mean_support_height_mm": mean_height,
        "support_mm3": support_mm3, "contacts": contacts,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Estimate resin support volume under STL overhangs "
                    "(projected overhang area x mean height x fill factor). "
                    "Screening estimate for quoting/nesting, not a slicer.")
    ap.add_argument("stl", help="STL file in mm (binary or ASCII)")
    ap.add_argument("--angle", type=float, default=45.0,
                    help="overhang threshold from horizontal, degrees "
                         "(default 45; smaller = only flatter faces)")
    ap.add_argument("--fill", type=float, default=0.12,
                    help="support lattice fill factor (default 0.12)")
    ap.add_argument("--spacing", type=float, default=4.0,
                    help="pillar spacing mm for contact count (default 4)")
    ap.add_argument("--density", type=float, default=1.1,
                    help="resin density g/ml (default 1.1)")
    ap.add_argument("--price-per-kg", type=float, default=None,
                    help="resin price per kg for support cost")
    ap.add_argument("--lift", type=float, default=0.0,
                    help="part lift above plate mm added to support height")
    args = ap.parse_args(argv)
    try:
        tris = read_stl(args.stl)
        est = estimate(tris, args.angle, args.fill, args.spacing,
                       plate_z=min(v[2] for t in tris for v in t) - args.lift)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    ml = est["support_mm3"] / 1000.0
    grams = ml * args.density
    print(f"triangles: {est['triangles']} (degenerate {est['degenerate']}); "
          f"part height {est['height_mm']:.1f} mm")
    print(f"overhang facets (angle < {args.angle:g} deg from horizontal): "
          f"{est['overhang_facets']}, area {est['overhang_area_mm2']:.0f} mm2, "
          f"projected {est['projected_mm2']:.0f} mm2 "
          f"({100 * est['overhang_area_mm2'] / est['total_area_mm2']:.1f}% of surface)"
          if est["total_area_mm2"] else "overhang: none")
    print(f"mean support height: {est['mean_support_height_mm']:.1f} mm; "
          f"estimated contact points @ {args.spacing:g} mm spacing: {est['contacts']}")
    print(f"support volume estimate: {est['support_mm3']:.0f} mm3 = {ml:.2f} ml "
          f"= {grams:.1f} g resin (fill {args.fill:g})")
    if args.price_per_kg is not None:
        print(f"support resin cost: {grams / 1000 * args.price_per_kg:.2f} "
              f"(at {args.price_per_kg:g}/kg)")
    if est["overhang_facets"] == 0:
        print("note: no overhang past threshold - supports may still be "
              "needed for islands/first layers; check in slicer")
    print("note: screening estimate only; slicer pillar layout, raft and "
          "touchpoints change the real number")
    return 0


if __name__ == "__main__":
    sys.exit(main())
