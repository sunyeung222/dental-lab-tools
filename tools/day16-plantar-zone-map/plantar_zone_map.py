#!/usr/bin/env python3
"""plantar-zone-map — Day 16 of dental-lab-tools.

Plantar point cloud / pressure-mat export -> fixed anatomical zone
shares (heel / midfoot / forefoot / toes) for orthotic insole design
and plantar load review.

Real pain point: a foot scan or pressure mat exports thousands of
(x, y) points in mm, but the design question is zonal — how much of
the load sits under the heel, the arch, the forefoot and the toes?
That decides where an insole needs stiffness, thickness or relief.
Slicing the export by hand in a spreadsheet is slow, and worse, the
cut lines drift from case to case, so two reports are never
comparable. This tool applies one fixed, documented, reproducible
zoning rule to every file: along the foot-length axis (y, heel to
toe) the observed y span is normalised to 0-100% and cut at fixed
percentages (default heel 0-30%, midfoot 30-55%, forefoot 55-85%,
toes 85-100%). The cut percentages are printed in every output, so a
report always states its own convention, and they can be changed
with --zones when a lab uses a different convention — explicitly,
not by dragging spreadsheet rows.

Per zone it reports point count and count share; when the CSV has a
pressure_kpa column it also reports each zone's share of total
pressure and the zone's peak pressure. Left and right feet (side
column, or --side for a single-foot file) are analysed separately,
each normalised by its own y span, and any zone whose left/right
share differs by more than 10 percentage points is flagged — that
asymmetry is exactly what a pair of insoles must not average away.

Input CSV columns: x_mm,y_mm[,pressure_kpa][,side]
  x_mm, y_mm     point coordinates in mm; y runs heel -> toe. The
                 origin does not matter: each side is normalised by
                 its own y range. The cloud must cover heel to toe;
                 a cropped cloud stretches the zones.
  pressure_kpa   optional, >= 0.
  side           optional, L/R (left/right also accepted).

Sanity warnings (analysis still runs): foot length (y span) outside
150-340 mm usually means cm/inch units slipped in; width/length
ratio outside 0.25-0.55 usually means swapped axes or a bad export.
Rows with missing/non-numeric/non-finite values are skipped, counted
and reported — never silently swallowed.

This is a load-distribution summary, not a diagnosis: zone shares
depend on the stated cut convention and on scan coverage, and
clinical decisions stay with the prescriber.

Usage:
    python3 plantar_zone_map.py points.csv
    python3 plantar_zone_map.py points.csv --zones 25,50,80
    python3 plantar_zone_map.py left_foot.csv --side L --out zones.csv
    python3 plantar_zone_map.py points.csv --json
    python3 plantar_zone_map.py --template --out points.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

ZONE_NAMES = ["heel", "midfoot", "forefoot", "toes"]
ZONE_LABELS = ["heel 后跟", "midfoot 中足/足弓",
               "forefoot 前掌", "toes 足趾"]
DEFAULT_CUTS = (30.0, 55.0, 85.0)     # % of foot length, heel -> toe
FOOT_LENGTH_RANGE_MM = (150.0, 340.0)
WIDTH_RATIO_RANGE = (0.25, 0.55)
ASYMMETRY_FLAG_PP = 10.0              # percentage points, L vs R share
CONCENTRATION_NOTE_PCT = 95.0         # one zone holding >= this share
SMALL_SAMPLE_NOTE = 20                # fewer points than this: coarse %
SIDE_ALIASES = {"l": "L", "left": "L", "左": "L",
                "r": "R", "right": "R", "右": "R"}


def parse_zones(text: str) -> tuple[float, float, float]:
    """Parse '--zones 30,55,85' into three increasing cut percentages."""
    parts = [p.strip() for p in text.split(",")]
    if len(parts) != 3:
        raise ValueError(
            f"--zones needs exactly 3 cut percentages for the 4 zones "
            f"(heel/midfoot/forefoot/toes), e.g. 30,55,85; got {text!r}")
    try:
        cuts = tuple(float(p) for p in parts)
    except ValueError:
        raise ValueError(f"--zones values must be numbers; got {text!r}")
    if not all(math.isfinite(c) for c in cuts):
        raise ValueError(f"--zones values must be finite; got {text!r}")
    if not (0.0 < cuts[0] < cuts[1] < cuts[2] < 100.0):
        raise ValueError(
            f"--zones cuts must be strictly increasing inside 0-100, "
            f"e.g. 30,55,85; got {text!r}")
    return cuts  # type: ignore[return-value]


def zone_bounds(cuts: tuple[float, float, float]) -> list[tuple[float, float]]:
    edges = (0.0,) + cuts + (100.0,)
    return [(edges[i], edges[i + 1]) for i in range(4)]


def zone_index(pct: float, cuts: tuple[float, float, float]) -> int:
    """Half-open zones [from, to); the toe tip at 100% lands in toes."""
    for i, cut in enumerate(cuts):
        if pct < cut:
            return i
    return 3


def _parse_float(raw) -> float | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def read_points(path: Path, default_side: str | None,
                side_filter: str | None):
    """Read the CSV. Returns (points_by_side, has_pressure, skipped).

    points_by_side: {"L": [(x, y, pressure|None), ...], ...}
    skipped: list of (line_number, reason) for rejected data rows.
    Structural problems (no header, missing required column, no valid
    rows at all) raise ValueError.
    """
    if not path.exists():
        raise ValueError(f"input {path} does not exist")
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"{path} is empty: no header row")
        # Normalise header names (case/space-insensitive) but keep a map
        # back to the original keys DictReader will use.
        key_for = {}
        for name in reader.fieldnames:
            if name is not None:
                key_for.setdefault(name.strip().lower(), name)
        missing = [c for c in ("x_mm", "y_mm") if c not in key_for]
        if missing:
            raise ValueError(
                f"{path}: missing required column(s) {missing}; "
                f"expected header x_mm,y_mm[,pressure_kpa][,side], "
                f"got {reader.fieldnames}")
        has_pressure = "pressure_kpa" in key_for
        has_side = "side" in key_for

        points: dict[str, list[tuple[float, float, float | None]]] = {}
        skipped: list[tuple[int, str]] = []
        for line_no, row in enumerate(reader, start=2):
            x = _parse_float(row.get(key_for["x_mm"]))
            y = _parse_float(row.get(key_for["y_mm"]))
            if x is None or y is None:
                skipped.append((line_no, "x_mm/y_mm missing or "
                                         "non-numeric"))
                continue
            pressure = None
            if has_pressure:
                pressure = _parse_float(row.get(key_for["pressure_kpa"]))
                if pressure is None or pressure < 0:
                    skipped.append((line_no, "pressure_kpa missing, "
                                             "non-numeric or negative"))
                    continue
            if has_side:
                raw_side = str(row.get(key_for["side"]) or "").strip()
                side = SIDE_ALIASES.get(raw_side.lower())
                if side is None:
                    skipped.append((line_no, f"side must be L or R, "
                                             f"got {raw_side!r}"))
                    continue
            else:
                side = default_side or "all"
            if side_filter and side != side_filter:
                continue
            points.setdefault(side, []).append((x, y, pressure))

    if not points or not any(points.values()):
        if side_filter:
            raise ValueError(
                f"{path}: no valid points for side {side_filter} "
                f"({len(skipped)} row(s) skipped)")
        raise ValueError(
            f"{path}: no valid data rows "
            f"({len(skipped)} row(s) skipped); nothing to analyse")
    return points, has_pressure, skipped


def analyze_side(side: str, pts, cuts, has_pressure: bool) -> dict:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    y_min, y_max = min(ys), max(ys)
    length = y_max - y_min
    width = max(xs) - min(xs)
    if length <= 0:
        raise ValueError(
            f"side {side}: all {len(pts)} point(s) share one y value; "
            f"foot length span is zero, cannot normalise heel->toe")

    warnings = []
    notes = []
    if not FOOT_LENGTH_RANGE_MM[0] <= length <= FOOT_LENGTH_RANGE_MM[1]:
        warnings.append(
            f"foot length (y span) {length:.1f} mm outside "
            f"{FOOT_LENGTH_RANGE_MM[0]:g}-{FOOT_LENGTH_RANGE_MM[1]:g} mm "
            f"— check units (cm/inch mixed in?) before trusting zones")
    ratio = width / length
    if not WIDTH_RATIO_RANGE[0] <= ratio <= WIDTH_RATIO_RANGE[1]:
        warnings.append(
            f"width/length ratio {ratio:.2f} outside "
            f"{WIDTH_RATIO_RANGE[0]}-{WIDTH_RATIO_RANGE[1]} "
            f"(width {width:.1f} mm, length {length:.1f} mm) — "
            f"swapped axes or bad export?")
    if len(pts) < SMALL_SAMPLE_NOTE:
        notes.append(f"only {len(pts)} points; zone shares are coarse")

    bounds = zone_bounds(cuts)
    zones = [{
        "zone": ZONE_NAMES[i],
        "label": ZONE_LABELS[i],
        "y_from_pct": bounds[i][0],
        "y_to_pct": bounds[i][1],
        "count": 0,
        "pressure_sum": 0.0,
        "peak_pressure": None,
    } for i in range(4)]
    total_pressure = 0.0
    for _x, y, pressure in pts:
        pct = (y - y_min) / length * 100.0
        z = zones[zone_index(pct, cuts)]
        z["count"] += 1
        if has_pressure:
            z["pressure_sum"] += pressure
            total_pressure += pressure
            if z["peak_pressure"] is None or pressure > z["peak_pressure"]:
                z["peak_pressure"] = pressure

    total = len(pts)
    for z in zones:
        z["count_pct"] = z["count"] / total * 100.0
        if has_pressure:
            z["pressure_pct"] = (z["pressure_sum"] / total_pressure * 100.0
                                 if total_pressure > 0 else 0.0)
        else:
            z["pressure_pct"] = None
            z["pressure_sum"] = None
    if has_pressure and total_pressure <= 0:
        warnings.append("pressure_kpa column sums to zero; pressure "
                        "shares are meaningless, count shares only")

    top = max(zones, key=lambda z: z["count_pct"])
    if top["count_pct"] >= CONCENTRATION_NOTE_PCT:
        notes.append(
            f"{top['count_pct']:.1f}% of points fall in the "
            f"{top['zone']} zone — check heel-to-toe coverage / "
            f"cropping; a partial cloud distorts every zone share")

    return {
        "side": side,
        "points": total,
        "foot_length_mm": length,
        "foot_width_mm": width,
        "width_length_ratio": ratio,
        "y_min_mm": y_min,
        "y_max_mm": y_max,
        "zones": zones,
        "warnings": warnings,
        "notes": notes,
    }


def asymmetry_flags(results: dict[str, dict], has_pressure: bool) -> list[str]:
    flags = []
    if "L" not in results or "R" not in results:
        return flags
    for i, name in enumerate(ZONE_NAMES):
        left = results["L"]["zones"][i]
        right = results["R"]["zones"][i]
        diff = abs(left["count_pct"] - right["count_pct"])
        if diff > ASYMMETRY_FLAG_PP:
            flags.append(
                f"{name} point share differs left/right by {diff:.1f} "
                f"percentage points (L {left['count_pct']:.1f}% vs "
                f"R {right['count_pct']:.1f}%, > {ASYMMETRY_FLAG_PP:g}) "
                f"— design each side separately, do not average")
        if has_pressure:
            pdiff = abs(left["pressure_pct"] - right["pressure_pct"])
            if pdiff > ASYMMETRY_FLAG_PP:
                flags.append(
                    f"{name} pressure share differs left/right by "
                    f"{pdiff:.1f} percentage points "
                    f"(L {left['pressure_pct']:.1f}% vs "
                    f"R {right['pressure_pct']:.1f}%, "
                    f"> {ASYMMETRY_FLAG_PP:g}) — design each side "
                    f"separately, do not average")
    return flags


def convention_text(cuts) -> str:
    bounds = zone_bounds(cuts)
    return ", ".join(
        f"{ZONE_NAMES[i]} {bounds[i][0]:g}-{bounds[i][1]:g}%"
        for i in range(4))


def print_report(results, cuts, has_pressure, skipped, flags) -> None:
    print(f"zone convention (y normalised heel 0% -> toe 100% per "
          f"side): {convention_text(cuts)}")
    for side in sorted(results, key=lambda s: ("L", "R", "all").index(s)
                       if s in ("L", "R", "all") else 3):
        r = results[side]
        print(f"side {side}: {r['points']} points, foot length "
              f"{r['foot_length_mm']:.1f} mm (y {r['y_min_mm']:.1f}.."
              f"{r['y_max_mm']:.1f}), width {r['foot_width_mm']:.1f} mm "
              f"(width/length {r['width_length_ratio']:.2f})")
        if has_pressure:
            print(f"  {'zone':<22} {'y %':>9} {'count':>7} "
                  f"{'count %':>8} {'press %':>8} {'peak kPa':>9}")
        else:
            print(f"  {'zone':<22} {'y %':>9} {'count':>7} "
                  f"{'count %':>8}")
        for z in r["zones"]:
            yrange = f"{z['y_from_pct']:g}-{z['y_to_pct']:g}"
            line = (f"  {z['label']:<22} {yrange:>9} {z['count']:>7} "
                    f"{z['count_pct']:>7.1f}%")
            if has_pressure:
                peak = (f"{z['peak_pressure']:.1f}"
                        if z["peak_pressure"] is not None else "-")
                line += f" {z['pressure_pct']:>7.1f}% {peak:>9}"
            print(line)
        for w in r["warnings"]:
            print(f"  WARNING: side {side}: {w}")
        for n in r["notes"]:
            print(f"  NOTE: side {side}: {n}")
    if skipped:
        lines = ", ".join(str(n) for n, _ in skipped[:10])
        more = ", ..." if len(skipped) > 10 else ""
        reasons = "; ".join(sorted({reason for _, reason in skipped}))
        print(f"skipped {len(skipped)} bad row(s) (lines {lines}{more}): "
              f"{reasons}")
    for flag in flags:
        print(f"FLAG: {flag}")


def summary_rows(results, skipped_count: int) -> list[dict]:
    rows = []
    for side in sorted(results):
        r = results[side]
        for z in r["zones"]:
            rows.append({
                "side": side,
                "zone": z["zone"],
                "y_from_pct": f"{z['y_from_pct']:g}",
                "y_to_pct": f"{z['y_to_pct']:g}",
                "count": z["count"],
                "count_pct": f"{z['count_pct']:.2f}",
                "pressure_sum_kpa": ("" if z["pressure_sum"] is None
                                     else f"{z['pressure_sum']:.2f}"),
                "pressure_pct": ("" if z["pressure_pct"] is None
                                 else f"{z['pressure_pct']:.2f}"),
                "peak_pressure_kpa": ("" if z["peak_pressure"] is None
                                      else f"{z['peak_pressure']:.2f}"),
                "points_total": r["points"],
                "foot_length_mm": f"{r['foot_length_mm']:.2f}",
                "foot_width_mm": f"{r['foot_width_mm']:.2f}",
                "skipped_rows": skipped_count,
            })
    return rows


def json_payload(results, cuts, has_pressure, skipped, flags) -> dict:
    def rounded(value):
        return None if value is None else round(value, 2)

    sides = {}
    for side, r in results.items():
        sides[side] = {
            "points": r["points"],
            "foot_length_mm": round(r["foot_length_mm"], 2),
            "foot_width_mm": round(r["foot_width_mm"], 2),
            "width_length_ratio": round(r["width_length_ratio"], 4),
            "zones": [{
                "zone": z["zone"],
                "y_from_pct": z["y_from_pct"],
                "y_to_pct": z["y_to_pct"],
                "count": z["count"],
                "count_pct": round(z["count_pct"], 2),
                "pressure_sum_kpa": rounded(z["pressure_sum"]),
                "pressure_pct": rounded(z["pressure_pct"]),
                "peak_pressure_kpa": rounded(z["peak_pressure"]),
            } for z in r["zones"]],
            "warnings": r["warnings"],
            "notes": r["notes"],
        }
    return {
        "zone_convention_pct": {
            ZONE_NAMES[i]: list(zone_bounds(cuts)[i]) for i in range(4)},
        "has_pressure": has_pressure,
        "sides": sides,
        "skipped_rows": len(skipped),
        "skipped_lines": [n for n, _ in skipped],
        "flags": flags,
    }


def _template_rows() -> list[dict]:
    """Deterministic synthetic foot-shaped clouds, both feet.

    Foot length 264 mm, max width 101 mm. The right foot is sampled
    denser under the forefoot and loaded harder there, so the example
    also demonstrates the left/right asymmetry FLAG. Synthetic data
    only — no patient or production data.
    """
    length, max_half = 264.0, 50.5

    def half_width(pct: float) -> float:
        # heel ~62 mm wide, arch narrows, forefoot full 101, toes taper
        if pct < 30:
            return 31.0
        if pct < 55:
            return 27.0
        if pct < 85:
            return max_half
        return 40.0

    def base_pressure(pct: float, side: str) -> float:
        if pct < 30:
            return 260.0
        if pct < 55:
            return 70.0
        if pct < 85:
            return 380.0 if side == "R" else 300.0
        return 150.0

    rows = []
    for side in ("L", "R"):
        # Integer y grid (no float accumulation): 8 mm rows heel->toe,
        # right forefoot rows every 4 mm (twice as dense).
        ys = list(range(0, 145, 8))                       # heel + midfoot
        ys += list(range(152, 225, 4 if side == "R" else 8))  # forefoot
        ys += list(range(232, 265, 8))                    # toes, ends 264
        for y in ys:
            pct = y / length * 100.0
            half = half_width(pct)
            for k in range(-10, 11):
                x = k * 10.1
                if abs(x) > half + 1e-9:
                    continue
                falloff = 1.0 - 0.35 * abs(x) / half
                pressure = base_pressure(pct, side) * falloff
                rows.append({
                    "x_mm": f"{x:.1f}", "y_mm": f"{y:.1f}",
                    "pressure_kpa": f"{pressure:.1f}", "side": side})
    return rows


def do_template(args) -> int:
    if not args.out:
        print("error: --template needs --out <points.csv>",
              file=sys.stderr)
        return 1
    rows = _template_rows()
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["x_mm", "y_mm", "pressure_kpa", "side"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"template written to {args.out} ({len(rows)} synthetic "
          f"points, columns: x_mm,y_mm,pressure_kpa,side; right foot "
          f"is forefoot-heavy so the asymmetry FLAG shows)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Plantar zone map: cut a foot point cloud / "
                    "pressure export (x_mm,y_mm[,pressure_kpa][,side]) "
                    "into heel/midfoot/forefoot/toes by fixed "
                    "foot-length percentages and report each zone's "
                    "point share, pressure share and peak pressure, "
                    "per side, with left/right asymmetry flags.")
    parser.add_argument("input", nargs="?", metavar="POINTS.CSV",
                        help="input CSV: x_mm,y_mm[,pressure_kpa][,side]")
    parser.add_argument("--zones", default="30,55,85",
                        metavar="A,B,C",
                        help="zone cut percentages of foot length, "
                             "heel->toe (default 30,55,85: heel 0-30, "
                             "midfoot 30-55, forefoot 55-85, "
                             "toes 85-100)")
    parser.add_argument("--side", choices=["L", "R", "left", "right"],
                        help="side label for a file without a side "
                             "column; with a side column, analyse "
                             "only this side")
    parser.add_argument("--out", help="write per-zone summary CSV here")
    parser.add_argument("--json", action="store_true",
                        help="print the report as JSON instead of text")
    parser.add_argument("--template", action="store_true",
                        help="write a synthetic example input CSV to --out")
    args = parser.parse_args(argv)

    if args.template:
        return do_template(args)
    if not args.input:
        parser.error("give an input POINTS.CSV or --template")

    try:
        cuts = parse_zones(args.zones)
        side = SIDE_ALIASES[args.side.lower()] if args.side else None
        points, has_pressure, skipped = read_points(
            Path(args.input), default_side=side, side_filter=side)
        results = {s: analyze_side(s, pts, cuts, has_pressure)
                   for s, pts in points.items()}
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    flags = asymmetry_flags(results, has_pressure)

    if args.out:
        rows = summary_rows(results, len(skipped))
        with open(args.out, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    if args.json:
        print(json.dumps(
            json_payload(results, cuts, has_pressure, skipped, flags),
            ensure_ascii=False, indent=2))
    else:
        print_report(results, cuts, has_pressure, skipped, flags)
        if args.out:
            print(f"summary written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
