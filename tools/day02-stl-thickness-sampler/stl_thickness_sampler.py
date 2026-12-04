#!/usr/bin/env python3
"""stl-thickness-sampler — Day 02 of dental-lab-tools.

Thickness statistics for thermoformed aligners / denture bases / printed
braces from a point-measurement CSV.

Real pain point: after thermoforming, a technician measures film thickness
at a dozen points (cusps, incisal edge, gingival margin...) with a
micrometre and needs to know at once whether the tray is within tolerance
and which points are out — instead of eyeballing a spreadsheet.

Input CSV (header row, column names are matched case-insensitively):
    case_id, part, point_id, location, thickness_mm
    ALN-0042, U03, P01, molar_cusp, 0.74
    ...

Output: per-group (default: per case_id) count, mean, min, max, range,
sample stdev, and out-of-tolerance points against nominal +/- tolerance.

Usage:
    python3 stl_thickness_sampler.py measurements.csv --nominal 0.75 --tol 0.08
    python3 stl_thickness_sampler.py measurements.csv --nominal 0.75 --tol 0.08 --json
    python3 stl_thickness_sampler.py measurements.csv --nominal 0.75 --tol 0.08 --out report.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

# Header aliases (lowercased, stripped) accepted for each column.
ALIASES = {
    "case": {"case", "case_id", "caseid", "order", "order_id"},
    "part": {"part", "model", "tray", "piece", "item"},
    "point": {"point", "point_id", "pointid", "measure_id", "id"},
    "location": {"location", "zone", "site", "position"},
    "value": {"thickness_mm", "thickness", "value_mm", "value", "mm"},
}


def resolve_headers(fieldnames):
    """Map CSV header names to our logical columns; raise on missing."""
    lower = { (h or "").strip().lower(): h for h in fieldnames if h }
    resolved = {}
    for logical, aliases in ALIASES.items():
        for alias in aliases:
            if alias in lower:
                resolved[logical] = lower[alias]
                break
    missing = [c for c in ("value",) if c not in resolved]
    if missing:
        raise ValueError(
            "missing required column(s): thickness value "
            "(expected one of: thickness_mm / thickness / value_mm / value). "
            f"Found headers: {fieldnames}")
    return resolved


def read_measurements(path: Path):
    """Return (rows, warnings). Rows: dicts with case/part/point/location/value."""
    rows, warnings = [], []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError(f"{path}: empty file, no header row found")
        cols = resolve_headers(reader.fieldnames)
        for lineno, rec in enumerate(reader, start=2):
            raw = (rec.get(cols["value"]) or "").strip()
            if raw == "":
                warnings.append(f"line {lineno}: empty thickness, skipped")
                continue
            try:
                value = float(raw)
            except ValueError:
                warnings.append(f"line {lineno}: non-numeric thickness "
                                f"'{raw}', skipped")
                continue
            if not math.isfinite(value):
                warnings.append(f"line {lineno}: non-finite thickness "
                                f"'{raw}', skipped")
                continue
            rows.append({
                "case": (rec.get(cols.get("case", "")) or "").strip() or "?",
                "part": (rec.get(cols.get("part", "")) or "").strip() or "?",
                "point": (rec.get(cols.get("point", "")) or "").strip() or "?",
                "location": (rec.get(cols.get("location", "")) or "").strip() or "?",
                "value": value,
                "line": lineno,
            })
    if not rows:
        raise ValueError(f"{path}: no usable thickness rows found")
    return rows, warnings


def stats(values):
    n = len(values)
    mean = sum(values) / n
    var = sum((v - mean) ** 2 for v in values) / (n - 1) if n > 1 else 0.0
    return {
        "n": n,
        "mean_mm": round(mean, 4),
        "min_mm": round(min(values), 4),
        "max_mm": round(max(values), 4),
        "range_mm": round(max(values) - min(values), 4),
        "stdev_mm": round(math.sqrt(var), 4),
    }


def summarize(rows, nominal, tol, group_by):
    lo, hi = nominal - tol, nominal + tol
    groups = defaultdict(list)
    for r in rows:
        groups[r[group_by]].append(r)
    out = []
    for key in sorted(groups):
        g = groups[key]
        values = [r["value"] for r in g]
        s = stats(values)
        oot = [r for r in g if r["value"] < lo or r["value"] > hi]
        s.update({
            "group": key,
            "nominal_mm": nominal,
            "tol_mm": tol,
            "lower_mm": round(lo, 4),
            "upper_mm": round(hi, 4),
            "within_tol": len(g) - len(oot),
            "out_of_tol": len(oot),
            "out_of_tol_points": [
                {"point": r["point"], "location": r["location"],
                 "value_mm": r["value"], "dev_mm": round(r["value"] - nominal, 4)}
                for r in oot
            ],
            "verdict": "PASS" if not oot else "FAIL",
        })
        out.append(s)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Thickness statistics for thermoformed / printed parts.")
    ap.add_argument("csv", help="measurement CSV (case, part, point, location, thickness_mm)")
    ap.add_argument("--nominal", type=float, required=True,
                    help="nominal thickness in mm, e.g. 0.75")
    ap.add_argument("--tol", type=float, required=True,
                    help="tolerance in mm, e.g. 0.08")
    ap.add_argument("--group-by", choices=["case", "part"], default="case",
                    help="group rows by case or part (default: case)")
    ap.add_argument("--json", action="store_true", help="JSON output")
    ap.add_argument("--out", help="write per-group summary CSV to this path")
    args = ap.parse_args(argv)

    if args.tol < 0:
        print("error: --tol must be >= 0", file=sys.stderr)
        return 2
    try:
        rows, warnings = read_measurements(Path(args.csv))
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)

    summary = summarize(rows, args.nominal, args.tol, args.group_by)
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        for s in summary:
            print(f"== {args.group_by} {s['group']}  [{s['verdict']}]")
            print(f"  n={s['n']}  mean={s['mean_mm']}  min={s['min_mm']}  "
                  f"max={s['max_mm']}  range={s['range_mm']}  stdev={s['stdev_mm']} mm")
            print(f"  spec: {s['nominal_mm']} +/- {s['tol_mm']} mm "
                  f"({s['lower_mm']}..{s['upper_mm']})  "
                  f"within={s['within_tol']}  out={s['out_of_tol']}")
            for p in s["out_of_tol_points"]:
                print(f"  OUT  {p['point']} {p['location']}: {p['value_mm']} mm "
                      f"(dev {p['dev_mm']:+.4f})")
    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["group", "n", "mean_mm", "min_mm", "max_mm", "range_mm",
                        "stdev_mm", "nominal_mm", "tol_mm", "within_tol",
                        "out_of_tol", "verdict"])
            for s in summary:
                w.writerow([s["group"], s["n"], s["mean_mm"], s["min_mm"],
                            s["max_mm"], s["range_mm"], s["stdev_mm"],
                            s["nominal_mm"], s["tol_mm"], s["within_tol"],
                            s["out_of_tol"], s["verdict"]])
        print(f"wrote {args.out}", file=sys.stderr)
    return 0 if all(s["verdict"] == "PASS" for s in summary) else 1


if __name__ == "__main__":
    sys.exit(main())
