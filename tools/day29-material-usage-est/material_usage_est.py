#!/usr/bin/env python3
"""Material usage estimate for dental/medical 3D-printing production.

Two consumables dominate unit cost on an aligner / dental-model floor:
photopolymer resin (models, guides, splints) and thermoforming film
(aligners, retainers).  Quotes, stock orders and per-case costing all
need a per-unit consumption figure *before* the job runs, but the
slicer number is only available after slicing, and film usage is
usually guessed as "one sheet per aligner" even when two models fit
on a sheet -- or when trim waste eats the saving.

This tool gives a transparent, reproducible estimate from the numbers
you already have at quoting time:

  resin mode
    part volume  = bounding-box volume x fill ratio
                   (or pass --volume-ml from the slicer to skip the
                   bounding-box approximation entirely)
    resin / part = (part + supports) x (1 + waste ratio)
    layers       = ceil(height / layer height)  (sanity figure)

  film mode
    models/sheet = grid nesting of the model footprint (+ margin)
                   on the sheet, both orientations tried
    sheets       = ceil(qty / models-per-sheet)
    trim waste   = 1 - used footprint area / sheet area

Every ratio is an explicit input with a stated default, so the
estimate can be calibrated against real consumption (weigh the vat,
count the sheets) instead of being a black box.  It is an estimate
for quoting and stock planning, not a substitute for the slicer's
own volume or for batch-record actuals.

Pure Python standard library.  No company or patient data.
"""

import argparse
import json
import math
import sys


def _positive(name, value):
    if value is None or value <= 0:
        raise ValueError(f"{name} must be > 0, got {value}")
    return value


def _ratio(name, value, lo=0.0, hi=2.0):
    if value is None or not (lo <= value <= hi):
        raise ValueError(f"{name} must be between {lo} and {hi}, got {value}")
    return value


def estimate_resin(bbox_mm=None, volume_ml=None, layer_height_mm=0.05,
                   fill_ratio=0.25, support_ratio=0.30, waste_ratio=0.05,
                   density_g_ml=1.10, qty=1, price_per_litre=None):
    """Resin consumption estimate.  Returns a dict of figures.

    bbox_mm: (x, y, z) bounding box in mm, or None if volume_ml given.
    volume_ml: slicer-reported part volume in ml (1 ml = 1 cm3).
    fill_ratio: solid fraction of the bounding box (hollow/shell
        models sit low, solid models high; calibrate per product).
    support_ratio: support volume as a fraction of part volume.
    waste_ratio: vat film, failed prints, cleaning loss allowance.
    """
    _positive("layer-height", layer_height_mm)
    _ratio("fill-ratio", fill_ratio, 0.0, 1.0)
    _ratio("support-ratio", support_ratio)
    _ratio("waste-ratio", waste_ratio)
    _positive("density", density_g_ml)
    if qty < 1:
        raise ValueError(f"qty must be >= 1, got {qty}")

    layers = None
    bbox_volume_ml = None
    if volume_ml is not None:
        _positive("volume-ml", volume_ml)
        part_ml = float(volume_ml)
        basis = "slicer volume"
        if bbox_mm is not None:
            x, y, z = (_positive("bbox", v) for v in bbox_mm)
            bbox_volume_ml = x * y * z / 1000.0
            layers = math.ceil(z / layer_height_mm)
    else:
        if bbox_mm is None:
            raise ValueError("resin mode needs --bbox X Y Z or --volume-ml")
        x, y, z = (_positive("bbox", v) for v in bbox_mm)
        bbox_volume_ml = x * y * z / 1000.0
        part_ml = bbox_volume_ml * fill_ratio
        layers = math.ceil(z / layer_height_mm)
        basis = "bounding box x fill ratio"

    support_ml = part_ml * support_ratio
    per_part_ml = (part_ml + support_ml) * (1.0 + waste_ratio)
    total_ml = per_part_ml * qty
    out = {
        "mode": "resin",
        "basis": basis,
        "bbox_volume_ml": round(bbox_volume_ml, 3) if bbox_volume_ml else None,
        "layers": layers,
        "layer_height_mm": layer_height_mm,
        "fill_ratio": fill_ratio if volume_ml is None else None,
        "part_volume_ml": round(part_ml, 3),
        "support_volume_ml": round(support_ml, 3),
        "waste_ratio": waste_ratio,
        "resin_per_part_ml": round(per_part_ml, 3),
        "resin_per_part_g": round(per_part_ml * density_g_ml, 2),
        "qty": qty,
        "resin_total_ml": round(total_ml, 2),
        "resin_total_litres": round(total_ml / 1000.0, 4),
    }
    if price_per_litre is not None:
        _positive("price-per-litre", price_per_litre)
        out["cost_per_part"] = round(per_part_ml / 1000.0 * price_per_litre, 4)
        out["cost_total"] = round(total_ml / 1000.0 * price_per_litre, 2)
    return out


def _grid_fit(sheet_w, sheet_h, item_w, item_h, margin):
    """How many items fit in a plain grid (no rotation mixing)."""
    cols = int((sheet_w + margin) // (item_w + margin))
    rows = int((sheet_h + margin) // (item_h + margin))
    return max(cols, 0) * max(rows, 0), max(cols, 0), max(rows, 0)


def estimate_film(sheet_mm, thickness_mm=0.75, footprint_mm=None,
                  models_per_sheet=None, margin_mm=5.0, qty=1,
                  price_per_sheet=None):
    """Thermoforming-film consumption estimate.

    sheet_mm: (width, height) of one film sheet in mm.
    footprint_mm: (x, y) footprint of one model incl. trim allowance,
        used to compute grid nesting; or pass models_per_sheet
        directly if your former/frame dictates it.
    """
    sw, sh = (_positive("sheet", v) for v in sheet_mm)
    _positive("thickness", thickness_mm)
    _ratio("margin", margin_mm, 0.0, 100.0)
    if qty < 1:
        raise ValueError(f"qty must be >= 1, got {qty}")

    orientation = None
    if models_per_sheet is not None:
        if models_per_sheet < 1:
            raise ValueError("models-per-sheet must be >= 1")
        per_sheet = int(models_per_sheet)
        basis = "models-per-sheet given"
    else:
        if footprint_mm is None:
            raise ValueError(
                "film mode needs --footprint X Y or --models-per-sheet")
        fw, fh = (_positive("footprint", v) for v in footprint_mm)
        n1, c1, r1 = _grid_fit(sw, sh, fw, fh, margin_mm)
        n2, c2, r2 = _grid_fit(sw, sh, fh, fw, margin_mm)
        if n1 == 0 and n2 == 0:
            raise ValueError(
                f"footprint {fw}x{fh} mm does not fit sheet {sw}x{sh} mm")
        if n2 > n1:
            per_sheet, orientation = n2, f"rotated {c2}x{r2}"
        else:
            per_sheet, orientation = n1, f"upright {c1}x{r1}"
        basis = "grid nesting of footprint"

    sheets = math.ceil(qty / per_sheet)
    sheet_area = sw * sh
    used_area = None
    trim_waste = None
    if footprint_mm is not None:
        fw, fh = footprint_mm
        used_area = per_sheet * fw * fh
        trim_waste = 1.0 - used_area / sheet_area
    out = {
        "mode": "film",
        "basis": basis,
        "sheet_mm": [sw, sh],
        "thickness_mm": thickness_mm,
        "models_per_sheet": per_sheet,
        "orientation": orientation,
        "qty": qty,
        "sheets_needed": sheets,
        "film_per_part_sheets": round(sheets / qty, 4),
        "trim_waste_ratio": round(trim_waste, 4) if trim_waste is not None else None,
        "sheet_area_cm2": round(sheet_area / 100.0, 1),
    }
    if price_per_sheet is not None:
        _positive("price-per-sheet", price_per_sheet)
        out["cost_total"] = round(sheets * price_per_sheet, 2)
        out["cost_per_part"] = round(sheets * price_per_sheet / qty, 4)
    return out


def _fmt_resin(r):
    lines = [
        f"Resin estimate ({r['basis']})",
        f"  part volume      : {r['part_volume_ml']} ml",
        f"  supports         : {r['support_volume_ml']} ml",
        f"  waste allowance  : {r['waste_ratio']:.0%}",
        f"  resin per part   : {r['resin_per_part_ml']} ml "
        f"({r['resin_per_part_g']} g)",
    ]
    if r["layers"]:
        lines.append(f"  layers           : {r['layers']} "
                     f"at {r['layer_height_mm']} mm")
    lines.append(f"  qty {r['qty']} -> total {r['resin_total_ml']} ml "
                 f"({r['resin_total_litres']} L)")
    if "cost_per_part" in r:
        lines.append(f"  cost per part    : {r['cost_per_part']}")
        lines.append(f"  cost total       : {r['cost_total']}")
    lines.append("Estimate for quoting/stock planning; calibrate fill, "
                 "support and waste ratios against actuals.")
    return "\n".join(lines)


def _fmt_film(r):
    lines = [
        f"Film estimate ({r['basis']})",
        f"  sheet            : {r['sheet_mm'][0]}x{r['sheet_mm'][1]} mm, "
        f"{r['thickness_mm']} mm thick",
        f"  models per sheet : {r['models_per_sheet']}"
        + (f" ({r['orientation']})" if r["orientation"] else ""),
    ]
    if r["trim_waste_ratio"] is not None:
        lines.append(f"  trim waste       : {r['trim_waste_ratio']:.1%} "
                     "of sheet area")
    lines.append(f"  qty {r['qty']} -> sheets needed {r['sheets_needed']} "
                 f"({r['film_per_part_sheets']} sheet/part)")
    if "cost_per_part" in r:
        lines.append(f"  cost per part    : {r['cost_per_part']}")
        lines.append(f"  cost total       : {r['cost_total']}")
    lines.append("Estimate for quoting/stock planning; confirm nesting "
                 "against your former frame and trim allowance.")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Estimate resin / thermoforming-film consumption "
                    "per part from bounding box, layer height and "
                    "explicit fill/support/waste ratios.")
    p.add_argument("mode", choices=["resin", "film"])
    p.add_argument("--bbox", nargs=3, type=float, metavar=("X", "Y", "Z"),
                   help="part bounding box in mm (resin mode)")
    p.add_argument("--volume-ml", type=float,
                   help="slicer-reported part volume in ml (resin mode; "
                        "skips the bounding-box approximation)")
    p.add_argument("--layer-height", type=float, default=0.05,
                   help="layer height in mm (default 0.05)")
    p.add_argument("--fill-ratio", type=float, default=0.25,
                   help="solid fraction of bounding box (default 0.25; "
                        "calibrate per product)")
    p.add_argument("--support-ratio", type=float, default=0.30,
                   help="support volume as fraction of part (default 0.30)")
    p.add_argument("--waste-ratio", type=float, default=0.05,
                   help="waste allowance fraction (default 0.05)")
    p.add_argument("--density", type=float, default=1.10,
                   help="resin density g/ml (default 1.10)")
    p.add_argument("--price-per-litre", type=float,
                   help="resin price per litre, for cost output")
    p.add_argument("--sheet", nargs=2, type=float, metavar=("W", "H"),
                   help="film sheet size in mm (film mode)")
    p.add_argument("--thickness", type=float, default=0.75,
                   help="film thickness in mm (default 0.75)")
    p.add_argument("--footprint", nargs=2, type=float, metavar=("X", "Y"),
                   help="one model footprint incl. trim allowance, mm")
    p.add_argument("--models-per-sheet", type=int,
                   help="models per sheet if your frame dictates it")
    p.add_argument("--margin", type=float, default=5.0,
                   help="gap between footprints in mm (default 5)")
    p.add_argument("--price-per-sheet", type=float,
                   help="film price per sheet, for cost output")
    p.add_argument("--qty", type=int, default=1, help="number of parts")
    p.add_argument("--json", action="store_true", help="JSON output")
    a = p.parse_args(argv)

    try:
        if a.mode == "resin":
            r = estimate_resin(
                bbox_mm=a.bbox, volume_ml=a.volume_ml,
                layer_height_mm=a.layer_height, fill_ratio=a.fill_ratio,
                support_ratio=a.support_ratio, waste_ratio=a.waste_ratio,
                density_g_ml=a.density, qty=a.qty,
                price_per_litre=a.price_per_litre)
            text = _fmt_resin(r)
        else:
            if a.sheet is None:
                raise ValueError("film mode needs --sheet W H")
            r = estimate_film(
                sheet_mm=a.sheet, thickness_mm=a.thickness,
                footprint_mm=a.footprint,
                models_per_sheet=a.models_per_sheet, margin_mm=a.margin,
                qty=a.qty, price_per_sheet=a.price_per_sheet)
            text = _fmt_film(r)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    print(json.dumps(r, indent=2) if a.json else text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
