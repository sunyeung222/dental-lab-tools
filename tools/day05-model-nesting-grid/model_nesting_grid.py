#!/usr/bin/env python3
"""model-nesting-grid — Day 05 of dental-lab-tools.

Rectangular nesting estimate for a 3D-printer build platform.

Real pain point: before a print run, the operator has a stack of dental
models / aligner arches / surgical guides to print and needs to know how
many fit on one platform, how full the platform is, and which parts are
left for the next run. Guessing wastes a print slot; over-packing makes
parts touch and fail. This tool packs rectangular footprints (width x
depth) onto the platform with a fixed clearance gap, optionally rotating
parts 90 degrees, and prints a placement grid plus utilization.

The packer is a shelf algorithm: parts are sorted by height descending
and filled row by row. It is a conservative estimate — real slicers may
squeeze a few more parts in with free-form nesting, but a shelf layout
is what an operator can actually reproduce by hand on the platform.

Usage:
    python3 model_nesting_grid.py --platform 192x120 --gap 3 models.csv
    python3 model_nesting_grid.py --platform 192x120 --gap 3 \
        --part "upper-arch,62,48,10" --part "lower-arch,60,46,10,rotate"
    python3 model_nesting_grid.py --platform 192x120 models.csv --json
    python3 model_nesting_grid.py --platform 192x120 models.csv --csv layout.csv

CSV input columns: name,width_mm,depth_mm,count[,allow_rotate]
  allow_rotate is yes/no (default yes). Blank lines and lines starting
  with '#' are ignored.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path


def parse_platform(text: str) -> tuple[float, float]:
    try:
        w, d = text.lower().replace("×", "x").split("x")
        pw, pd = float(w), float(d)
    except ValueError:
        raise ValueError(f"bad platform size {text!r}: use WxD, e.g. 192x120")
    if pw <= 0 or pd <= 0:
        raise ValueError(f"bad platform size {text!r}: dimensions must be > 0")
    return pw, pd


def parse_part_spec(text: str) -> dict:
    fields = [f.strip() for f in text.split(",")]
    if len(fields) not in (4, 5):
        raise ValueError(
            f"bad --part {text!r}: use name,width,depth,count[,rotate|norotate]")
    name = fields[0]
    try:
        w, d = float(fields[1]), float(fields[2])
        count = int(fields[3])
    except ValueError:
        raise ValueError(f"bad --part {text!r}: width/depth/count must be numbers")
    if not name:
        raise ValueError(f"bad --part {text!r}: empty name")
    if w <= 0 or d <= 0:
        raise ValueError(f"bad --part {text!r}: width/depth must be > 0")
    if count < 1:
        raise ValueError(f"bad --part {text!r}: count must be >= 1")
    rotate = True
    if len(fields) == 5:
        flag = fields[4].lower()
        if flag in ("rotate", "yes", "y", "true", "1"):
            rotate = True
        elif flag in ("norotate", "no", "n", "false", "0"):
            rotate = False
        else:
            raise ValueError(f"bad --part {text!r}: 5th field must be "
                             "rotate or norotate")
    return {"name": name, "width_mm": w, "depth_mm": d,
            "count": count, "allow_rotate": rotate}


def load_parts_csv(path: Path) -> list[dict]:
    parts = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f)
                if r and any(c.strip() for c in r)
                and not r[0].strip().startswith("#")]
    if not rows:
        raise ValueError(f"{path}: no part rows found")
    header = [c.strip().lower() for c in rows[0]]
    if "name" in header and "width_mm" in header:
        start = 1
        col = {name: header.index(name) for name in
               ("name", "width_mm", "depth_mm", "count")}
        rot_col = header.index("allow_rotate") if "allow_rotate" in header else None
    else:
        start = 0
        col = {"name": 0, "width_mm": 1, "depth_mm": 2, "count": 3}
        rot_col = 4 if len(rows[0]) > 4 else None
    for ln, row in enumerate(rows[start:], start=start + 1):
        try:
            name = row[col["name"]].strip()
            w, d = float(row[col["width_mm"]]), float(row[col["depth_mm"]])
            count = int(float(row[col["count"]]))
        except (IndexError, ValueError):
            raise ValueError(f"{path} line {ln}: expected "
                             "name,width_mm,depth_mm,count — got "
                             + ",".join(row))
        if not name:
            raise ValueError(f"{path} line {ln}: empty part name")
        if w <= 0 or d <= 0:
            raise ValueError(f"{path} line {ln}: width/depth must be > 0")
        if count < 1:
            raise ValueError(f"{path} line {ln}: count must be >= 1")
        rotate = True
        if rot_col is not None and len(row) > rot_col:
            flag = row[rot_col].strip().lower()
            if flag in ("no", "n", "false", "0", "norotate"):
                rotate = False
        parts.append({"name": name, "width_mm": w, "depth_mm": d,
                      "count": count, "allow_rotate": rotate})
    if not parts:
        raise ValueError(f"{path}: no part rows found")
    return parts


def _orientations(part: dict, gap: float) -> list[tuple[float, float, bool]]:
    """(width, depth, rotated) candidates, best (smallest height) first."""
    w, d = part["width_mm"], part["depth_mm"]
    opts = [(w, d, False)]
    if part["allow_rotate"] and w != d:
        opts.append((d, w, True))
    # Prefer the orientation whose depth is smaller: it makes shorter shelves.
    opts.sort(key=lambda o: o[1])
    return opts


def nest(parts: list[dict], platform_w: float, platform_d: float,
         gap: float) -> dict:
    """Shelf-pack expanded part instances onto the platform.

    Returns placement list and per-part placed/leftover counts.
    """
    instances = []
    for part in parts:
        for _ in range(part["count"]):
            instances.append(part)
    # Biggest footprint first so large parts claim space before small ones.
    instances.sort(key=lambda p: -(p["width_mm"] * p["depth_mm"]))

    placements = []
    unplaced = []
    # Shelves: list of (y, shelf_depth, x_cursor). Shelf depth grows as
    # parts are added; a part that does not fit the current shelf's depth
    # starts a new shelf only if the platform still has room.
    shelf_y = 0.0
    shelf_depth = 0.0
    x = 0.0
    for part in instances:
        placed = False
        for w, d, rotated in _orientations(part, gap):
            fits_x = x + w <= platform_w + 1e-9
            fits_shelf = d <= shelf_depth + 1e-9 or shelf_depth == 0
            if fits_x and fits_shelf:
                placements.append({
                    "name": part["name"], "x_mm": round(x, 2),
                    "y_mm": round(shelf_y, 2),
                    "width_mm": round(w, 2), "depth_mm": round(d, 2),
                    "rotated": rotated,
                })
                x += w + gap
                shelf_depth = max(shelf_depth, d)
                placed = True
                break
        if placed:
            continue
        # Try a new shelf below the current one.
        new_y = shelf_y + shelf_depth + (gap if shelf_depth else 0.0)
        for w, d, rotated in _orientations(part, gap):
            if w <= platform_w + 1e-9 and new_y + d <= platform_d + 1e-9:
                shelf_y, shelf_depth, x = new_y, d, w + gap
                placements.append({
                    "name": part["name"], "x_mm": 0.0,
                    "y_mm": round(shelf_y, 2),
                    "width_mm": round(w, 2), "depth_mm": round(d, 2),
                    "rotated": rotated,
                })
                placed = True
                break
        if not placed:
            unplaced.append(part["name"])

    used_area = sum(p["width_mm"] * p["depth_mm"] for p in placements)
    platform_area = platform_w * platform_d
    per_part: dict[str, dict] = {}
    for part in parts:
        per_part.setdefault(part["name"], {"requested": 0, "placed": 0})
        per_part[part["name"]]["requested"] += part["count"]
    for p in placements:
        per_part[p["name"]]["placed"] += 1
    summary = []
    for name, s in per_part.items():
        summary.append({"name": name, "requested": s["requested"],
                        "placed": s["placed"],
                        "leftover": s["requested"] - s["placed"]})
    return {
        "platform_mm": [platform_w, platform_d],
        "gap_mm": gap,
        "requested_total": len(instances),
        "placed_total": len(placements),
        "leftover_total": len(unplaced),
        "utilization_pct": round(100.0 * used_area / platform_area, 1),
        "used_area_mm2": round(used_area, 1),
        "platform_area_mm2": round(platform_area, 1),
        "per_part": summary,
        "placements": placements,
        "unplaced": unplaced,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Estimate how many model footprints fit on a printer "
                    "build platform (shelf packing).")
    ap.add_argument("csv", nargs="?",
                    help="CSV of parts: name,width_mm,depth_mm,count[,allow_rotate]")
    ap.add_argument("--platform", required=True,
                    help="platform size WxD in mm, e.g. 192x120")
    ap.add_argument("--gap", type=float, default=3.0,
                    help="clearance gap between parts in mm (default 3)")
    ap.add_argument("--part", action="append", default=[],
                    help='one part: "name,width,depth,count[,rotate|norotate]" '
                         "(repeatable)")
    ap.add_argument("--json", action="store_true", help="JSON output")
    ap.add_argument("--csv", dest="csv_out",
                    help="write placement grid to this CSV file")
    args = ap.parse_args(argv)
    try:
        pw, pd = parse_platform(args.platform)
        if args.gap < 0:
            raise ValueError("gap must be >= 0")
        parts = []
        if args.csv:
            parts += load_parts_csv(Path(args.csv))
        parts += [parse_part_spec(s) for s in args.part]
        if not parts:
            raise ValueError("no parts given: pass a CSV file or --part")
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    result = nest(parts, pw, pd, args.gap)
    if args.csv_out:
        with open(args.csv_out, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["name", "x_mm", "y_mm", "width_mm", "depth_mm",
                        "rotated"])
            for p in result["placements"]:
                w.writerow([p["name"], p["x_mm"], p["y_mm"],
                            p["width_mm"], p["depth_mm"],
                            "yes" if p["rotated"] else "no"])
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["leftover_total"] == 0 else 1
    print(f"platform {pw:g}x{pd:g} mm, gap {args.gap:g} mm — "
          f"{result['placed_total']}/{result['requested_total']} placed, "
          f"utilization {result['utilization_pct']}%")
    for s in result["per_part"]:
        mark = "" if s["leftover"] == 0 else f"  !! {s['leftover']} left over"
        print(f"  {s['name']}: {s['placed']}/{s['requested']} placed{mark}")
    for p in result["placements"]:
        rot = " (rotated 90°)" if p["rotated"] else ""
        print(f"    {p['name']} @ ({p['x_mm']}, {p['y_mm']}) "
              f"{p['width_mm']}x{p['depth_mm']} mm{rot}")
    if result["leftover_total"]:
        print(f"  {result['leftover_total']} part(s) do not fit — "
              "run a second print or shrink the gap")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
