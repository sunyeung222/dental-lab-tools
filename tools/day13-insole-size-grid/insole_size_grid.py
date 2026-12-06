#!/usr/bin/env python3
"""insole-size-grid — Day 13 of dental-lab-tools.

Foot length / shoe size -> orthotic insole length, grading table and
blank (trim-stock) dimensions.

Real pain point: an insole order arrives as "EU 42" from one clinic, a
foot length in mm from a scanner at another, and "US 9" from a third —
and the person cutting blanks has to turn all of them into one thing:
how long and how wide to print/mill the insole, plus how much trim
margin the blank needs. Guessing here produces the classic failures:
insole 8 mm short (toes overhang the front edge), or a blank cut to
finished size with nothing left to trim after thermoforming. This
tool converts between foot length, EU size and Mondopoint, adds an
explicit toe allowance to get the finished insole length, adds trim
margins to get the blank size, and generates the full grading table
for a size run so blanks can be stocked by size instead of cut one
off at a time.

Conversions (documented approximations — brands vary, measure the
foot when it matters):
  * EU (Paris point): one size = 6.667 mm. Foot length for EU size S
    is approximated as foot_mm = S * 20/3 - 16 (EU 40 -> 250.7 mm,
    EU 42 -> 264.0 mm, EU 44 -> 277.3 mm), matching common fitting
    charts to within ~2 mm. Reverse conversion rounds to the nearest
    half size.
  * Mondopoint = foot length in mm, rounded to the nearest 5.
  * Finished insole length = foot length + toe allowance
    (default 10 mm, configurable; 5-15 mm is the sane range).
  * Blank length = insole length + 2 * end trim margin
    (default 5 mm each end); blank width = foot width + 2 * side
    trim margin (default 6 mm each side).

Width handling: give --width-mm for a measured foot. In grid mode
without measured widths, width is estimated as 0.38 * foot length
(typical adult ratio) and clearly labelled as an estimate; a measured
width/foot ratio outside 0.33-0.45 triggers a warning to re-measure
before cutting, because that usually means a scanning or typing
error, not a foot.

This is a sizing/blanking aid, not a clinical fitting decision: arch
height, posting, material and pathology are prescribed separately.

Commands:
  --foot-mm 264 [--width-mm 101]     one foot -> EU/Mondopoint/insole/blank
  --eu 42 [--width-mm 101]           one EU size -> same output
  --grid --from-eu 35 --to-eu 46 [--out grid.csv]
                                     grading table for a size run
  --batch feet.csv --out sized.csv   CSV (case_id,side,foot_mm,width_mm)
                                     -> sizing per foot; left/right
                                     asymmetry > 5 mm is flagged

Usage:
    python3 insole_size_grid.py --foot-mm 264 --width-mm 101
    python3 insole_size_grid.py --eu 42
    python3 insole_size_grid.py --grid --from-eu 35 --to-eu 46 --out grid.csv
    python3 insole_size_grid.py --batch feet.csv --out sized.csv
    python3 insole_size_grid.py --template --out feet.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

DEFAULT_TOE_ALLOWANCE_MM = 10.0
DEFAULT_END_TRIM_MM = 5.0
DEFAULT_SIDE_TRIM_MM = 6.0
WIDTH_RATIO_ESTIMATE = 0.38
WIDTH_RATIO_SANE = (0.33, 0.45)
FOOT_MM_RANGE = (150.0, 340.0)     # child small to very large adult
ASYMMETRY_FLAG_MM = 5.0


def foot_mm_for_eu(eu: float) -> float:
    return eu * 20.0 / 3.0 - 16.0


def eu_for_foot_mm(foot_mm: float) -> float:
    """Nearest half EU size for a measured foot length."""
    raw = (foot_mm + 16.0) * 3.0 / 20.0
    return round(raw * 2) / 2


def mondopoint(foot_mm: float) -> int:
    return int(round(foot_mm / 5.0) * 5)


def size_one(foot_mm: float, width_mm: float | None,
             toe_allowance: float, end_trim: float,
             side_trim: float) -> dict:
    if not FOOT_MM_RANGE[0] <= foot_mm <= FOOT_MM_RANGE[1]:
        raise ValueError(
            f"foot length {foot_mm:g} mm outside the plausible range "
            f"{FOOT_MM_RANGE[0]:g}-{FOOT_MM_RANGE[1]:g} mm; check the "
            f"measurement / units before sizing")
    warnings = []
    width_estimated = width_mm is None
    if width_estimated:
        width_mm = WIDTH_RATIO_ESTIMATE * foot_mm
    else:
        ratio = width_mm / foot_mm
        if not WIDTH_RATIO_SANE[0] <= ratio <= WIDTH_RATIO_SANE[1]:
            warnings.append(
                f"width/foot ratio {ratio:.2f} outside "
                f"{WIDTH_RATIO_SANE[0]}-{WIDTH_RATIO_SANE[1]}; "
                f"re-measure before cutting (scan or typing error?)")
    if not 5.0 <= toe_allowance <= 15.0:
        warnings.append(
            f"toe allowance {toe_allowance:g} mm outside the usual "
            f"5-15 mm range")
    insole_length = foot_mm + toe_allowance
    return {
        "foot_mm": foot_mm,
        "eu": eu_for_foot_mm(foot_mm),
        "mondopoint": mondopoint(foot_mm),
        "width_mm": width_mm,
        "width_estimated": width_estimated,
        "insole_length_mm": insole_length,
        "blank_length_mm": insole_length + 2 * end_trim,
        "blank_width_mm": width_mm + 2 * side_trim,
        "warnings": warnings,
    }


def fmt_eu(eu: float) -> str:
    return f"{eu:g}"


def describe(s: dict, toe_allowance: float, end_trim: float,
             side_trim: float) -> list[str]:
    width_note = " (estimated, 0.38 x foot length)" \
        if s["width_estimated"] else " (measured)"
    lines = [
        f"foot length {s['foot_mm']:.0f} mm -> EU {fmt_eu(s['eu'])}, "
        f"Mondopoint {s['mondopoint']}",
        f"foot width {s['width_mm']:.0f} mm{width_note}",
        f"finished insole length {s['insole_length_mm']:.0f} mm "
        f"(foot + {toe_allowance:g} mm toe allowance)",
        f"blank to cut/print: {s['blank_length_mm']:.0f} x "
        f"{s['blank_width_mm']:.0f} mm "
        f"(+{end_trim:g} mm trim each end, +{side_trim:g} mm each side)",
    ]
    lines += [f"WARNING: {w}" for w in s["warnings"]]
    return lines


def do_single(args) -> int:
    if args.foot_mm is not None and args.eu is not None:
        print("error: give --foot-mm or --eu, not both", file=sys.stderr)
        return 1
    if args.eu is not None:
        if not 20 <= args.eu <= 52:
            print(f"error: EU size {args.eu:g} outside 20-52",
                  file=sys.stderr)
            return 1
        foot_mm = foot_mm_for_eu(args.eu)
    else:
        foot_mm = args.foot_mm
    try:
        s = size_one(foot_mm, args.width_mm, args.toe_allowance,
                     args.end_trim, args.side_trim)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for line in describe(s, args.toe_allowance, args.end_trim,
                         args.side_trim):
        print(line)
    return 0


def do_grid(args) -> int:
    if args.from_eu > args.to_eu:
        print("error: --from-eu must be <= --to-eu", file=sys.stderr)
        return 1
    if not (20 <= args.from_eu <= 52 and 20 <= args.to_eu <= 52):
        print("error: EU sizes must be within 20-52", file=sys.stderr)
        return 1
    rows = []
    eu = args.from_eu
    while eu <= args.to_eu + 1e-9:
        foot = foot_mm_for_eu(eu)
        s = size_one(foot, None, args.toe_allowance, args.end_trim,
                     args.side_trim)
        rows.append({
            "eu": fmt_eu(eu),
            "foot_mm": f"{foot:.0f}",
            "mondopoint": s["mondopoint"],
            "insole_length_mm": f"{s['insole_length_mm']:.0f}",
            "blank_length_mm": f"{s['blank_length_mm']:.0f}",
            "blank_width_mm_est": f"{s['blank_width_mm']:.0f}",
        })
        eu += args.step
    print(f"insole grading table, EU {fmt_eu(args.from_eu)}-"
          f"{fmt_eu(args.to_eu)} (toe allowance "
          f"{args.toe_allowance:g} mm, trim {args.end_trim:g}/"
          f"{args.side_trim:g} mm; blank width from estimated foot "
          f"width 0.38 x length):")
    print(f"{'EU':>5} {'foot mm':>8} {'Mondo':>6} {'insole mm':>10} "
          f"{'blank L':>8} {'blank W*':>9}")
    for r in rows:
        print(f"{r['eu']:>5} {r['foot_mm']:>8} {r['mondopoint']:>6} "
              f"{r['insole_length_mm']:>10} {r['blank_length_mm']:>8} "
              f"{r['blank_width_mm_est']:>9}")
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"{len(rows)} size(s) written to {args.out}")
    return 0


BATCH_COLUMNS = ["case_id", "side", "foot_mm", "width_mm"]


def do_batch(args) -> int:
    if not args.out:
        print("error: --batch needs --out <sized.csv>", file=sys.stderr)
        return 1
    in_path = Path(args.batch)
    if not in_path.exists():
        print(f"error: batch input {in_path} does not exist",
              file=sys.stderr)
        return 1
    with open(in_path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != BATCH_COLUMNS:
            print(f"error: {in_path}: expected header {BATCH_COLUMNS}; "
                  f"got {reader.fieldnames}", file=sys.stderr)
            return 1
        rows = list(reader)
    if not rows:
        print(f"error: {in_path} has no data rows", file=sys.stderr)
        return 1

    out_rows = []
    by_case: dict[str, dict[str, float]] = {}
    for i, row in enumerate(rows, start=2):
        case_id = (row["case_id"] or "").strip()
        side = (row["side"] or "").strip().upper()
        if side not in ("L", "R"):
            print(f"error: {in_path} line {i}: side must be L or R, "
                  f"got {side!r}", file=sys.stderr)
            return 1
        try:
            foot_mm = float(row["foot_mm"])
            width_text = (row["width_mm"] or "").strip()
            width_mm = float(width_text) if width_text else None
            s = size_one(foot_mm, width_mm, args.toe_allowance,
                         args.end_trim, args.side_trim)
        except (TypeError, ValueError) as exc:
            print(f"error: {in_path} line {i} (case {case_id}): {exc}",
                  file=sys.stderr)
            return 1
        by_case.setdefault(case_id, {})[side] = foot_mm
        out_rows.append({
            "case_id": case_id, "side": side,
            "foot_mm": f"{foot_mm:.0f}", "eu": fmt_eu(s["eu"]),
            "mondopoint": s["mondopoint"],
            "insole_length_mm": f"{s['insole_length_mm']:.0f}",
            "blank_length_mm": f"{s['blank_length_mm']:.0f}",
            "blank_width_mm": f"{s['blank_width_mm']:.0f}",
            "width_estimated": "yes" if s["width_estimated"] else "no",
            "warnings": "; ".join(s["warnings"]),
        })

    flags = []
    for case_id, sides in sorted(by_case.items()):
        if "L" in sides and "R" in sides:
            diff = abs(sides["L"] - sides["R"])
            if diff > ASYMMETRY_FLAG_MM:
                flags.append(
                    f"{case_id}: left/right foot length differs by "
                    f"{diff:.0f} mm (> {ASYMMETRY_FLAG_MM:g} mm) — "
                    f"size each side separately, do not average")

    with open(args.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        writer.writeheader()
        writer.writerows(out_rows)
    print(f"{len(out_rows)} foot/feet sized, written to {args.out}:")
    for r in out_rows:
        warn = f"  WARNING: {r['warnings']}" if r["warnings"] else ""
        print(f"  {r['case_id']:<12} {r['side']}  foot {r['foot_mm']} mm"
              f"  EU {r['eu']}  insole {r['insole_length_mm']} mm"
              f"  blank {r['blank_length_mm']}x{r['blank_width_mm']} mm"
              f"{warn}")
    for flag in flags:
        print(f"FLAG: {flag}")
    return 0


def do_template(args) -> int:
    if not args.out:
        print("error: --template needs --out <feet.csv>", file=sys.stderr)
        return 1
    rows = [
        {"case_id": "CASE-2601", "side": "L", "foot_mm": 264,
         "width_mm": 101},
        {"case_id": "CASE-2601", "side": "R", "foot_mm": 262,
         "width_mm": 100},
        {"case_id": "CASE-2602", "side": "L", "foot_mm": 251,
         "width_mm": ""},
        {"case_id": "CASE-2602", "side": "R", "foot_mm": 243,
         "width_mm": 96},
    ]
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=BATCH_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"template written to {args.out} "
          f"(columns: {', '.join(BATCH_COLUMNS)})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Orthotic insole sizing: foot length / EU size / "
                    "Mondopoint conversion, finished insole length "
                    "with toe allowance, blank dimensions with trim "
                    "margins, grading table and batch sizing with "
                    "left/right asymmetry flag.")
    parser.add_argument("--foot-mm", type=float,
                        help="measured foot length in mm")
    parser.add_argument("--eu", type=float, help="EU shoe size")
    parser.add_argument("--width-mm", type=float,
                        help="measured foot width in mm (optional; "
                             "estimated as 0.38 x length when omitted)")
    parser.add_argument("--toe-allowance", type=float,
                        default=DEFAULT_TOE_ALLOWANCE_MM,
                        help=f"toe allowance added to foot length "
                             f"(default {DEFAULT_TOE_ALLOWANCE_MM:g} mm)")
    parser.add_argument("--end-trim", type=float,
                        default=DEFAULT_END_TRIM_MM,
                        help=f"blank trim margin at each end "
                             f"(default {DEFAULT_END_TRIM_MM:g} mm)")
    parser.add_argument("--side-trim", type=float,
                        default=DEFAULT_SIDE_TRIM_MM,
                        help=f"blank trim margin at each side "
                             f"(default {DEFAULT_SIDE_TRIM_MM:g} mm)")
    parser.add_argument("--grid", action="store_true",
                        help="grading table for an EU size run")
    parser.add_argument("--from-eu", type=float, default=35,
                        help="grid start EU size (default 35)")
    parser.add_argument("--to-eu", type=float, default=46,
                        help="grid end EU size (default 46)")
    parser.add_argument("--step", type=float, default=1,
                        help="grid step in EU sizes (default 1; "
                             "use 0.5 for half sizes)")
    parser.add_argument("--batch", metavar="FEET.CSV",
                        help="batch input CSV "
                             "(case_id,side,foot_mm,width_mm)")
    parser.add_argument("--out", help="output CSV path (grid/batch/template)")
    parser.add_argument("--template", action="store_true",
                        help="write an example batch input CSV to --out")
    args = parser.parse_args(argv)

    if args.template:
        return do_template(args)
    if args.grid:
        return do_grid(args)
    if args.batch:
        return do_batch(args)
    if args.foot_mm is not None or args.eu is not None:
        return do_single(args)
    parser.error("give --foot-mm, --eu, --grid, --batch or --template")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
