#!/usr/bin/env python3
"""Shift output statistics for a batch-of-one dental device line.

Aggregates a shift production log (one row per process run) into
process x shift totals: planned / good / scrap / rework, first-pass
yield, scrap rate and units per hour, with reconciliation and
below-target flags. Pure standard library.
"""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import date

REQUIRED = ["date", "shift", "process", "planned_qty", "good_qty", "scrap_qty"]


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="班次产量统计：按工序×班次汇总计划/良品/报废/返工、"
                    "一次合格率与单位小时产量，并标记对不上账与低于目标的行。"
                    " / Shift output stats by process x shift with yield and flags.")
    p.add_argument("csv_file", help="shift log CSV (see README for columns)")
    p.add_argument("--target-yield", type=float, default=0.98,
                   help="first-pass yield target as a fraction (default 0.98)")
    p.add_argument("--max-scrap-rate", type=float, default=0.05,
                   help="scrap-rate ceiling as a fraction (default 0.05)")
    p.add_argument("--csv-out", help="also write the summary table to this CSV")
    p.add_argument("--strict", action="store_true",
                   help="exit 1 if any flag is raised")
    return p.parse_args(argv)


def num(row, key, lineno, errors, required=True):
    raw = (row.get(key) or "").strip()
    if raw == "":
        if required:
            errors.append(f"line {lineno}: {key} is empty")
        return None
    try:
        val = float(raw)
    except ValueError:
        errors.append(f"line {lineno}: {key}={raw!r} is not a number")
        return None
    if val < 0:
        errors.append(f"line {lineno}: {key}={raw} is negative")
        return None
    return val


def load(path):
    rows, errors = [], []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit(f"missing required columns: {', '.join(missing)}")
        for lineno, row in enumerate(reader, start=2):
            if not any((v or "").strip() for v in row.values()):
                continue
            d = (row.get("date") or "").strip()
            try:
                date.fromisoformat(d)
            except ValueError:
                errors.append(f"line {lineno}: date={d!r} is not YYYY-MM-DD")
                continue
            planned = num(row, "planned_qty", lineno, errors)
            good = num(row, "good_qty", lineno, errors)
            scrap = num(row, "scrap_qty", lineno, errors)
            rework = num(row, "rework_qty", lineno, errors, required=False) or 0.0
            minutes = num(row, "minutes", lineno, errors, required=False)
            if None in (planned, good, scrap):
                continue
            rows.append({
                "date": d,
                "shift": (row.get("shift") or "").strip() or "?",
                "process": (row.get("process") or "").strip() or "?",
                "operator": (row.get("operator") or "").strip(),
                "planned": planned, "good": good, "scrap": scrap,
                "rework": rework, "minutes": minutes,
            })
    return rows, errors


def summarise(rows, target_yield, max_scrap):
    groups = defaultdict(lambda: {"runs": 0, "planned": 0.0, "good": 0.0,
                                  "scrap": 0.0, "rework": 0.0, "minutes": 0.0,
                                  "timed_runs": 0})
    for r in rows:
        g = groups[(r["process"], r["shift"])]
        g["runs"] += 1
        for k in ("planned", "good", "scrap", "rework"):
            g[k] += r[k]
        if r["minutes"]:
            g["minutes"] += r["minutes"]
            g["timed_runs"] += 1
    out = []
    for (process, shift), g in sorted(groups.items()):
        made = g["good"] + g["scrap"]
        yield_ = g["good"] / made if made else None
        scrap_rate = g["scrap"] / made if made else None
        uph = g["good"] / (g["minutes"] / 60) if g["minutes"] else None
        flags = []
        if made > g["planned"]:
            flags.append("OVERCOUNT")  # good+scrap exceeds plan: log error or unplanned rework
        if g["planned"] and made < g["planned"]:
            flags.append("SHORT")      # planned units unaccounted for
        if yield_ is not None and yield_ < target_yield:
            flags.append("BELOW-TARGET")
        if scrap_rate is not None and scrap_rate > max_scrap:
            flags.append("HIGH-SCRAP")
        if made == 0:
            flags.append("NO-OUTPUT")
        out.append({**g, "process": process, "shift": shift, "yield": yield_,
                    "scrap_rate": scrap_rate, "uph": uph, "flags": flags})
    return out


def fmt(v, spec="{:.0f}"):
    return "-" if v is None else spec.format(v)


def main(argv=None):
    args = parse_args(argv)
    rows, errors = load(args.csv_file)
    for e in errors:
        print(f"WARN {e}", file=sys.stderr)
    if not rows:
        print("no valid rows", file=sys.stderr)
        return 2
    summary = summarise(rows, args.target_yield, args.max_scrap_rate)

    print(f"{'process':<16}{'shift':<8}{'runs':>5}{'planned':>9}{'good':>8}"
          f"{'scrap':>7}{'rework':>8}{'yield':>8}{'scrap%':>8}{'good/h':>8}  flags")
    any_flag = False
    for s in summary:
        any_flag = any_flag or bool(s["flags"])
        print(f"{s['process']:<16}{s['shift']:<8}{s['runs']:>5}"
              f"{s['planned']:>9.0f}{s['good']:>8.0f}{s['scrap']:>7.0f}"
              f"{s['rework']:>8.0f}"
              f"{fmt(s['yield'] * 100 if s['yield'] is not None else None, '{:.1f}%'):>8}"
              f"{fmt(s['scrap_rate'] * 100 if s['scrap_rate'] is not None else None, '{:.1f}%'):>8}"
              f"{fmt(s['uph'], '{:.1f}'):>8}  {','.join(s['flags'])}")

    tot_planned = sum(s["planned"] for s in summary)
    tot_good = sum(s["good"] for s in summary)
    tot_scrap = sum(s["scrap"] for s in summary)
    made = tot_good + tot_scrap
    print(f"\nTOTAL planned={tot_planned:.0f} good={tot_good:.0f} "
          f"scrap={tot_scrap:.0f} "
          f"yield={tot_good / made * 100:.1f}% " if made else "\nTOTAL no output",
          f"({len(rows)} runs, {len({r['date'] for r in rows})} day(s))")

    # Operator view: who needs coaching vs which process is the problem.
    ops = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        if r["operator"]:
            ops[r["operator"]][0] += r["good"]
            ops[r["operator"]][1] += r["scrap"]
    if ops:
        print("\noperator good/scrap/yield:")
        for op, (g, s) in sorted(ops.items()):
            y = g / (g + s) * 100 if g + s else 0
            print(f"  {op:<12} {g:.0f}/{s:.0f}  {y:.1f}%")

    if args.csv_out:
        with open(args.csv_out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["process", "shift", "runs", "planned", "good", "scrap",
                        "rework", "yield_pct", "scrap_pct", "good_per_hour", "flags"])
            for s in summary:
                w.writerow([s["process"], s["shift"], s["runs"], f"{s['planned']:.0f}",
                            f"{s['good']:.0f}", f"{s['scrap']:.0f}", f"{s['rework']:.0f}",
                            "" if s["yield"] is None else f"{s['yield'] * 100:.2f}",
                            "" if s["scrap_rate"] is None else f"{s['scrap_rate'] * 100:.2f}",
                            "" if s["uph"] is None else f"{s['uph']:.2f}",
                            ";".join(s["flags"])])
        print(f"\nwrote {args.csv_out}")
    return 1 if (args.strict and any_flag) else 0


if __name__ == "__main__":
    sys.exit(main())
