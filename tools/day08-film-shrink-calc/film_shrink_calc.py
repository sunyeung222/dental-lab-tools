#!/usr/bin/env python3
"""film-shrink-calc — Day 08 of dental-lab-tools.

Thermoforming film draw ratio and local thinning estimate.

Real pain point: when a flat aligner film is thermoformed over a printed
model, the film stretches — the deeper the draw, the thinner the film gets
at the steep walls and cusp tips. A 0.75 mm film can come out at 0.45 mm
over a tall molar, and that thin spot is where the aligner cracks in the
patient's mouth or fails to hold its programmed force. The operator needs
to know *before* forming whether a given model + film combination is
likely to thin below the safe minimum, so the film thickness or the model
height can be adjusted in advance.

Method (approximation, stated honestly): assuming volume is conserved
during forming, the local thickness is

    t = t0 * (flat_area / formed_area)

where flat_area is the film area covering the zone before forming and
formed_area is the surface area of that zone after forming. The draw
ratio is formed_area / flat_area. This ignores friction, temperature
gradients and material anisotropy, so the numbers are a screening
estimate — always verify the real thickness with a measurement tool
(see day02 stl-thickness-sampler) before changing a production recipe.

Input modes:
  * single zone: --thickness, --flat-area, --formed-area
  * simple cup (cylindrical draw): --thickness, --radius, --depth
  * zone table: --zones zones.csv (zone, flat_area_mm2, formed_area_mm2)

Usage:
    python3 film_shrink_calc.py --thickness 0.75 --flat-area 1200 --formed-area 1850
    python3 film_shrink_calc.py --thickness 0.75 --radius 8 --depth 12
    python3 film_shrink_calc.py --thickness 0.75 --zones zones.csv --min-thickness 0.5 --out report.csv
    python3 film_shrink_calc.py --template --out zones-template.csv
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

# Default minimum acceptable formed thickness for a clear aligner (mm).
# A formed aligner thinner than this is flagged; the value is a screening
# threshold, not a material specification — confirm against your film
# supplier's datasheet and your own thickness measurements.
DEFAULT_MIN_THICKNESS_MM = 0.50


def estimate_thickness(t0: float, flat_area: float, formed_area: float) -> tuple[float, float]:
    """Return (draw_ratio, estimated_thickness_mm).

    Raises ValueError for non-positive areas or a formed area smaller
    than the flat area (forming only stretches film, it cannot shrink it).
    """
    if flat_area <= 0:
        raise ValueError(f"flat area must be positive, got {flat_area}")
    if formed_area <= 0:
        raise ValueError(f"formed area must be positive, got {formed_area}")
    if formed_area < flat_area:
        raise ValueError(
            f"formed area ({formed_area}) is smaller than flat area "
            f"({flat_area}); forming stretches film, it cannot shrink it"
        )
    draw_ratio = formed_area / flat_area
    return draw_ratio, t0 * flat_area / formed_area


def cup_formed_area(radius: float, depth: float) -> float:
    """Surface area of a simple cylindrical cup draw (mm^2).

    Flat disc of radius r is drawn into a cup of the same radius and
    depth h: base pi*r^2 plus wall 2*pi*r*h.
    """
    if radius <= 0:
        raise ValueError(f"radius must be positive, got {radius}")
    if depth < 0:
        raise ValueError(f"depth must not be negative, got {depth}")
    return math.pi * radius * radius + 2.0 * math.pi * radius * depth


def cup_flat_area(radius: float) -> float:
    return math.pi * radius * radius


def assess(thickness: float, min_thickness: float) -> str:
    return "OK" if thickness >= min_thickness else "THIN — below minimum"


def format_row(zone: str, draw_ratio: float, thickness: float,
               min_thickness: float) -> str:
    status = assess(thickness, min_thickness)
    return (f"{zone:<18} draw {draw_ratio:6.3f}x   "
            f"est. thickness {thickness:5.3f} mm   {status}")


def read_zones(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        required = {"zone", "flat_area_mm2", "formed_area_mm2"}
        if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
            raise ValueError(
                f"{path}: expected columns zone, flat_area_mm2, formed_area_mm2; "
                f"got {reader.fieldnames}"
            )
        rows = []
        for i, row in enumerate(reader, start=2):
            try:
                rows.append({
                    "zone": row["zone"].strip(),
                    "flat_area": float(row["flat_area_mm2"]),
                    "formed_area": float(row["formed_area_mm2"]),
                })
            except (TypeError, ValueError):
                raise ValueError(f"{path} line {i}: non-numeric area value: {row}")
        if not rows:
            raise ValueError(f"{path}: no data rows")
        return rows


def write_template(path: Path) -> None:
    rows = [
        ["zone", "flat_area_mm2", "formed_area_mm2"],
        ["incisor_flat", "900", "1150"],
        ["canine_wall", "700", "1230"],
        ["molar_cusp", "600", "1480"],
    ]
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(rows)
    print(f"template written to {path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Estimate thermoforming film thinning (draw ratio x "
                    "estimated formed thickness) — screening approximation, "
                    "verify with real thickness measurements.")
    parser.add_argument("--thickness", type=float,
                        help="starting film thickness in mm (e.g. 0.75)")
    parser.add_argument("--flat-area", type=float,
                        help="film area before forming in mm^2")
    parser.add_argument("--formed-area", type=float,
                        help="surface area after forming in mm^2")
    parser.add_argument("--radius", type=float,
                        help="cup radius in mm (simple cylindrical draw)")
    parser.add_argument("--depth", type=float,
                        help="cup draw depth in mm (simple cylindrical draw)")
    parser.add_argument("--zones", type=Path,
                        help="CSV zone table: zone, flat_area_mm2, formed_area_mm2")
    parser.add_argument("--min-thickness", type=float,
                        default=DEFAULT_MIN_THICKNESS_MM,
                        help=f"minimum acceptable formed thickness in mm "
                             f"(default {DEFAULT_MIN_THICKNESS_MM})")
    parser.add_argument("--out", type=Path,
                        help="write the zone report as CSV")
    parser.add_argument("--template", action="store_true",
                        help="write an example zones CSV and exit")
    args = parser.parse_args(argv)

    if args.template:
        if args.out is None:
            parser.error("--template requires --out")
        write_template(args.out)
        return 0

    if args.thickness is None:
        parser.error("--thickness is required")
    if args.thickness <= 0:
        parser.error(f"--thickness must be positive, got {args.thickness}")
    if args.min_thickness <= 0:
        parser.error(f"--min-thickness must be positive, got {args.min_thickness}")

    results: list[tuple[str, float, float]] = []
    if args.zones is not None:
        try:
            zones = read_zones(args.zones)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        for zone in zones:
            try:
                ratio, thick = estimate_thickness(
                    args.thickness, zone["flat_area"], zone["formed_area"])
            except ValueError as exc:
                print(f"error: zone {zone['zone']!r}: {exc}", file=sys.stderr)
                return 1
            results.append((zone["zone"], ratio, thick))
    elif args.radius is not None or args.depth is not None:
        if args.radius is None or args.depth is None:
            parser.error("--radius and --depth must be given together")
        try:
            flat = cup_flat_area(args.radius)
            formed = cup_formed_area(args.radius, args.depth)
            ratio, thick = estimate_thickness(args.thickness, flat, formed)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        results.append((f"cup r={args.radius} d={args.depth}", ratio, thick))
    elif args.flat_area is not None and args.formed_area is not None:
        try:
            ratio, thick = estimate_thickness(
                args.thickness, args.flat_area, args.formed_area)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        results.append(("single zone", ratio, thick))
    else:
        parser.error("give --flat-area + --formed-area, --radius + --depth, "
                     "or --zones")

    print(f"film {args.thickness:.2f} mm, minimum {args.min_thickness:.2f} mm "
          f"(screening estimate — volume-conservation approximation)")
    worst = min(t for _, _, t in results)
    for zone, ratio, thick in results:
        print(format_row(zone, ratio, thick, args.min_thickness))
    thin = [z for z, _, t in results if t < args.min_thickness]
    if thin:
        print(f"WARNING: {len(thin)} zone(s) below minimum: {', '.join(thin)} — "
              f"consider a thicker film or a lower draw height, and verify "
              f"with real thickness measurements.")
    else:
        print(f"all zones at or above {args.min_thickness:.2f} mm "
              f"(worst {worst:.3f} mm)")

    if args.out is not None:
        with open(args.out, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["zone", "draw_ratio", "est_thickness_mm",
                             "min_thickness_mm", "status"])
            for zone, ratio, thick in results:
                writer.writerow([zone, f"{ratio:.3f}", f"{thick:.3f}",
                                 f"{args.min_thickness:.2f}",
                                 assess(thick, args.min_thickness)])
        print(f"report written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
