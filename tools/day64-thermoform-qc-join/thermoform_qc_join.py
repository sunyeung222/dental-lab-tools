#!/usr/bin/env python3
"""Join thermoforming parameters with thickness QC results by model id.

On a clear-aligner line the forming log (machine, film, temperature) and
the thickness measurements live in two different sheets.  When a case
comes back thin or cracked, the first question -- "what were the forming
parameters for this model, and how thin did it actually get?" -- means
hand-matching ids across sheets, which is exactly where rows get lost.
This tool joins the two CSVs on model_id, computes per-model thickness
statistics and thinning ratio against the nominal film thickness, flags
models below a minimum-thickness floor, and lists both kinds of orphans:
formed but never measured, and measured but with no forming record
(a traceability break either way).

Forming CSV columns (header required):
    model_id, machine, film_type, film_thickness_mm, temp_c
Optional: heat_time_s, pressure_bar, operator, date
Thickness CSV columns (header required):
    model_id, point, thickness_mm

Usage:
    python3 thermoform_qc_join.py forming.csv thickness.csv
    python3 thermoform_qc_join.py forming.csv thickness.csv \
        --min-thickness 0.35 --csv-out joined.csv
Exit codes: 0 = clean, 1 = flags/orphans found, 2 = bad input.
"""
import argparse
import csv
import statistics
import sys
from collections import defaultdict

FORMING_REQUIRED = ["model_id", "machine", "film_type",
                    "film_thickness_mm", "temp_c"]
THICK_REQUIRED = ["model_id", "point", "thickness_mm"]


def _read(path, required):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError(f"{path}: empty CSV (no header row)")
        missing = [c for c in required if c not in reader.fieldnames]
        if missing:
            raise ValueError(f"{path}: missing column(s): {', '.join(missing)}")
        return [r for r in reader
                if any((v or "").strip() for v in r.values())]


def load_forming(path):
    forming = {}
    duplicates = []
    for lineno, raw in enumerate(_read(path, FORMING_REQUIRED), start=2):
        model_id = (raw["model_id"] or "").strip()
        if not model_id:
            raise ValueError(f"{path} line {lineno}: empty model_id")
        try:
            film_t = float(raw["film_thickness_mm"])
            temp = float(raw["temp_c"])
        except (TypeError, ValueError):
            raise ValueError(f"{path} line {lineno}: non-numeric film/temp")
        if film_t <= 0:
            raise ValueError(f"{path} line {lineno}: film_thickness_mm <= 0")
        if model_id in forming:
            duplicates.append(model_id)
            continue  # keep first record, report the duplicate
        forming[model_id] = {
            "machine": (raw["machine"] or "").strip(),
            "film_type": (raw["film_type"] or "").strip(),
            "film_thickness_mm": film_t,
            "temp_c": temp,
        }
    if not forming:
        raise ValueError(f"{path}: no forming rows")
    return forming, duplicates


def load_thickness(path):
    points = defaultdict(list)
    for lineno, raw in enumerate(_read(path, THICK_REQUIRED), start=2):
        model_id = (raw["model_id"] or "").strip()
        point = (raw["point"] or "").strip()
        if not model_id or not point:
            raise ValueError(f"{path} line {lineno}: empty model_id/point")
        try:
            value = float(raw["thickness_mm"])
        except (TypeError, ValueError):
            raise ValueError(f"{path} line {lineno}: non-numeric thickness")
        if value <= 0 or value > 5:
            raise ValueError(
                f"{path} line {lineno}: thickness {value} mm implausible "
                f"(aligner sheet is 0.3-1.5 mm; check units)")
        points[model_id].append((point, value))
    if not points:
        raise ValueError(f"{path}: no thickness rows")
    return dict(points)


def join(forming, thickness, min_thickness):
    rows = []
    for model_id in sorted(set(forming) | set(thickness)):
        f = forming.get(model_id)
        pts = thickness.get(model_id, [])
        values = [v for _, v in pts]
        row = {"model_id": model_id, "forming": f, "n_points": len(values),
               "mean": None, "min": None, "min_point": None, "sd": None,
               "thinning_pct": None, "flags": []}
        if values:
            row["mean"] = statistics.fmean(values)
            row["min_point"], row["min"] = min(pts, key=lambda p: p[1])
            row["sd"] = statistics.stdev(values) if len(values) > 1 else 0.0
            if row["min"] < min_thickness:
                row["flags"].append(
                    f"min {row['min']:.2f} mm at {row['min_point']} below "
                    f"floor {min_thickness:g} mm")
        if f and values:
            row["thinning_pct"] = 100.0 * (1 - row["mean"]
                                           / f["film_thickness_mm"])
            if row["mean"] > f["film_thickness_mm"] * 1.05:
                row["flags"].append(
                    f"mean {row['mean']:.2f} mm exceeds nominal film "
                    f"{f['film_thickness_mm']:g} mm (wrong film logged, "
                    f"or measurement includes the model?)")
        if f and not values:
            row["flags"].append("formed but never measured (no QC record)")
        if values and not f:
            row["flags"].append("measured but no forming record "
                                "(traceability break)")
        rows.append(row)
    return rows


def render(rows, duplicates):
    lines = []
    for r in rows:
        f = r["forming"]
        head = (f"{r['model_id']}: {f['machine']}/{f['film_type']} "
                f"{f['film_thickness_mm']:g} mm @ {f['temp_c']:g} C"
                if f else f"{r['model_id']}: (no forming record)")
        if r["n_points"]:
            stats = (f"{r['n_points']} pts, mean {r['mean']:.2f}, "
                     f"min {r['min']:.2f} @ {r['min_point']}, "
                     f"sd {r['sd']:.2f}")
            if r["thinning_pct"] is not None:
                stats += f", thinning {r['thinning_pct']:.0f}% vs nominal"
            lines.append(f"{head} | {stats}")
        else:
            lines.append(f"{head} | no thickness data")
        for flag in r["flags"]:
            lines.append(f"    FLAG: {flag}")
    for dup in duplicates:
        lines.append(f"FLAG: duplicate forming record for {dup} "
                     f"(first kept; check for a re-form or a typo)")
    flagged = sum(1 for r in rows if r["flags"]) + len(duplicates)
    lines.append(f"models: {len(rows)}; flagged: {flagged}")
    return "\n".join(lines) + "\n"


def write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["model_id", "machine", "film_type", "film_thickness_mm",
                    "temp_c", "n_points", "mean_mm", "min_mm", "min_point",
                    "sd_mm", "thinning_pct", "flags"])
        for r in rows:
            f = r["forming"] or {}
            w.writerow([
                r["model_id"], f.get("machine", ""), f.get("film_type", ""),
                f.get("film_thickness_mm", ""), f.get("temp_c", ""),
                r["n_points"],
                f"{r['mean']:.3f}" if r["mean"] is not None else "",
                f"{r['min']:.3f}" if r["min"] is not None else "",
                r["min_point"] or "",
                f"{r['sd']:.3f}" if r["sd"] is not None else "",
                f"{r['thinning_pct']:.1f}" if r["thinning_pct"] is not None else "",
                "; ".join(r["flags"]),
            ])


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Join thermoforming log with thickness QC by model_id.")
    ap.add_argument("forming_csv")
    ap.add_argument("thickness_csv")
    ap.add_argument("--min-thickness", type=float, default=0.35,
                    help="flag models whose thinnest point is below this "
                         "mm (default 0.35)")
    ap.add_argument("--csv-out", help="also write the joined table as CSV")
    args = ap.parse_args(argv)
    try:
        forming, duplicates = load_forming(args.forming_csv)
        thickness = load_thickness(args.thickness_csv)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    rows = join(forming, thickness, args.min_thickness)
    sys.stdout.write(render(rows, duplicates))
    if args.csv_out:
        write_csv(rows, args.csv_out)
        print(f"joined table written to {args.csv_out}")
    flagged = any(r["flags"] for r in rows) or bool(duplicates)
    return 1 if flagged else 0


if __name__ == "__main__":
    sys.exit(main())
