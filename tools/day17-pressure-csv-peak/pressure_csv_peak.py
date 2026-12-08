#!/usr/bin/env python3
"""Plantar pressure time-series CSV -> per-zone peak/mean/PTI summary.

Pressure systems (in-shoe sensors, pressure mats) export one row per frame
and one column per zone/sensor. The insole design question is per zone:
how high does pressure peak, how long does it stay high, and what is the
pressure-time integral (PTI)? This tool answers that from the raw export
with one fixed, documented method, and flags zones whose peak exceeds a
configurable screening threshold (default 200 kPa).

足底压力时序 CSV -> 分区峰值/均值/压力-时间积分汇总。纯标准库。
"""
import argparse
import csv
import json
import math
import sys

TIME_NAMES = {"time_s", "time", "t_s", "timestamp_s"}
DEFAULT_THRESHOLD_KPA = 200.0
CONTACT_KPA = 10.0  # above this a zone counts as loaded/contact


def parse_args(argv):
    p = argparse.ArgumentParser(
        description="Summarise a plantar pressure time-series CSV per zone: "
                    "peak, mean, pressure-time integral, time above threshold.")
    p.add_argument("csv", nargs="?", help="input CSV: optional time_s column + one kPa column per zone")
    p.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD_KPA,
                   help="peak screening threshold in kPa (default %(default)s); zones above it are FLAGged")
    p.add_argument("--fps", type=float, default=None,
                   help="frame rate (Hz) when the CSV has no time column; needed for PTI/duration")
    p.add_argument("--out", help="write per-zone summary CSV to this path")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON instead of the table")
    p.add_argument("--template", action="store_true",
                   help="write a synthetic example input CSV (to --out path, or stdout)")
    return p.parse_args(argv)


def template_rows():
    """Synthetic 2 s stance phase at 50 Hz, four zones, right-foot-like load.

    Heel peaks early (heel strike), forefoot/toes peak late (toe-off);
    forefoot peak exceeds 200 kPa so the FLAG shows. Synthetic, not patient data.
    """
    rows = []
    fps = 50
    for i in range(101):
        t = i / fps
        phase = t / 2.0  # 0..1 across stance
        heel = 285.0 * math.exp(-((phase - 0.18) ** 2) / (2 * 0.10 ** 2))
        midfoot = 65.0 * math.exp(-((phase - 0.45) ** 2) / (2 * 0.18 ** 2))
        forefoot = 342.0 * math.exp(-((phase - 0.78) ** 2) / (2 * 0.13 ** 2))
        toes = 168.0 * math.exp(-((phase - 0.90) ** 2) / (2 * 0.08 ** 2))
        rows.append({
            "time_s": f"{t:.2f}",
            "heel_kpa": f"{heel:.1f}",
            "midfoot_kpa": f"{midfoot:.1f}",
            "forefoot_kpa": f"{forefoot:.1f}",
            "toes_kpa": f"{toes:.1f}",
        })
    return rows


def write_template(out):
    rows = template_rows()
    fields = list(rows[0].keys())
    if out:
        with open(out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        print(f"template written to {out} ({len(rows)} synthetic frames at 50 Hz, "
              f"columns: {','.join(fields)}; forefoot peak > 200 kPa so the FLAG shows)")
    else:
        w = csv.DictWriter(sys.stdout, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def load_series(path):
    """Return (times or None, {zone: [values]}, bad_row_numbers)."""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError("empty CSV (no header row)")
        fields = [f.strip() for f in reader.fieldnames if f and f.strip()]
        time_col = next((f for f in fields if f.lower() in TIME_NAMES), None)
        zone_cols = [f for f in fields if f != time_col]
        if not zone_cols:
            raise ValueError("no pressure columns found (need at least one zone column besides time)")
        times, series, bad = [], {z: [] for z in zone_cols}, []
        for lineno, raw in enumerate(reader, start=2):
            try:
                t = float(raw[time_col]) if time_col else None
                vals = {}
                for z in zone_cols:
                    v = float(raw[z])
                    if math.isnan(v) or v < 0:
                        raise ValueError
                    vals[z] = v
                if t is not None and (math.isnan(t) or (times and t < times[-1])):
                    raise ValueError
            except (TypeError, ValueError, KeyError):
                bad.append(lineno)
                continue
            if time_col:
                times.append(t)
            for z in zone_cols:
                series[z].append(vals[z])
    if not any(series.values()) or not next(iter(series.values())):
        raise ValueError("no valid data rows")
    return (times if time_col else None), series, bad


def summarise(times, series, fps, threshold):
    n = len(next(iter(series.values())))
    if times is None and fps:
        times = [i / fps for i in range(n)]
    duration = (times[-1] - times[0]) if times and n > 1 else None
    zones = {}
    for zone, vals in series.items():
        peak = max(vals)
        peak_idx = vals.index(peak)
        mean = sum(vals) / n
        loaded = [v for v in vals if v > CONTACT_KPA]
        mean_loaded = sum(loaded) / len(loaded) if loaded else 0.0
        pti = None
        if times and n > 1:
            pti = sum((vals[i] + vals[i + 1]) / 2 * (times[i + 1] - times[i])
                      for i in range(n - 1))
        above = sum(1 for v in vals if v > threshold)
        zones[zone] = {
            "frames": n,
            "peak_kpa": round(peak, 1),
            "peak_time_s": round(times[peak_idx], 3) if times else None,
            "mean_kpa": round(mean, 1),
            "mean_loaded_kpa": round(mean_loaded, 1),
            "pti_kpa_s": round(pti, 1) if pti is not None else None,
            "contact_pct": round(100.0 * len(loaded) / n, 1),
            "above_threshold_pct": round(100.0 * above / n, 1),
            "flag": peak > threshold,
        }
    return {"frames": n, "duration_s": round(duration, 3) if duration is not None else None,
            "threshold_kpa": threshold, "zones": zones}


def print_table(result, bad):
    dur = result["duration_s"]
    print(f"frames: {result['frames']}" + (f", duration: {dur} s" if dur is not None
          else " (no time column and no --fps: PTI/duration unavailable)"))
    print(f"screening threshold: {result['threshold_kpa']:.0f} kPa peak "
          f"(configurable, screening only — not a clinical limit)")
    hdr = f"{'zone':<16}{'peak':>8}{'peak@t':>9}{'mean':>8}{'mean>10':>9}{'PTI':>9}{'contact%':>10}{'>thr%':>8}"
    print(hdr)
    for zone, s in result["zones"].items():
        pt = f"{s['peak_time_s']:.2f}s" if s["peak_time_s"] is not None else "-"
        pti = f"{s['pti_kpa_s']:.1f}" if s["pti_kpa_s"] is not None else "-"
        print(f"{zone:<16}{s['peak_kpa']:>8.1f}{pt:>9}{s['mean_kpa']:>8.1f}"
              f"{s['mean_loaded_kpa']:>9.1f}{pti:>9}{s['contact_pct']:>10.1f}"
              f"{s['above_threshold_pct']:>8.1f}" + ("  FLAG" if s["flag"] else ""))
    for zone, s in result["zones"].items():
        if s["flag"]:
            print(f"FLAG: {zone} peak {s['peak_kpa']:.1f} kPa exceeds "
                  f"{result['threshold_kpa']:.0f} kPa screening threshold "
                  f"({s['above_threshold_pct']:.1f}% of frames above) — "
                  f"prioritise offloading/relief for this zone")
    if bad:
        shown = ", ".join(str(b) for b in bad[:10]) + ("..." if len(bad) > 10 else "")
        print(f"skipped {len(bad)} bad row(s) (missing/non-numeric/negative/NaN or time going backwards): lines {shown}")


def write_summary_csv(result, out):
    fields = ["zone", "frames", "peak_kpa", "peak_time_s", "mean_kpa", "mean_loaded_kpa",
              "pti_kpa_s", "contact_pct", "above_threshold_pct", "flag"]
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for zone, s in result["zones"].items():
            w.writerow({"zone": zone, **{k: s[k] for k in fields[1:]}})
    print(f"summary written to {out}")


def main(argv=None):
    args = parse_args(argv)
    if args.template:
        write_template(args.out)
        return 0
    if not args.csv:
        print("error: input CSV required (or use --template)", file=sys.stderr)
        return 2
    if args.threshold <= 0:
        print("error: --threshold must be positive", file=sys.stderr)
        return 2
    if args.fps is not None and args.fps <= 0:
        print("error: --fps must be positive", file=sys.stderr)
        return 2
    try:
        times, series, bad = load_series(args.csv)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = summarise(times, series, args.fps, args.threshold)
    result["bad_rows"] = bad
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print_table(result, bad)
    if args.out:
        write_summary_csv(result, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
