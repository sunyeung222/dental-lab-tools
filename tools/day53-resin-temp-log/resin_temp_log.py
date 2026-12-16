#!/usr/bin/env python3
"""Resin storage temperature-log summary with excursion detection.

树脂储存温度记录汇总：牙科 3D 打印树脂（模型树脂、导板树脂、矫治器
直打树脂）说明书都给了储存温度范围，超限会加速老化、黏度漂移、打印
失败率上升；但温度记录往往是手抄本或导出 CSV，没人逐行看。本工具按
储存单元（冰箱/恒温柜/库房）汇总：读数数、最低/最高/均值、超限次数
与占比，并把连续超限合并成"超限事件"（起止时间、持续小时、峰值偏离），
再揪出记录断档（两次记录间隔过长=那段时间没人监测）。限值默认
18–28 °C（常见说明书口径），以所用树脂 IFU 为准，可用 --min/--max 改。

Summarises a resin-storage temperature log per storage unit: reading
count, min/max/mean, out-of-range count and share, consecutive
out-of-range readings merged into excursion episodes (start, end,
duration, peak deviation), and logging gaps (unmonitored periods).
Default limits 18-28 C; always confirm against the resin IFU.

Pure stdlib. Synthetic example data only.
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime

SAMPLE = """\
timestamp,storage_unit,resin_batch,temp_c
2026-12-01 08:00,cabinet_a,RS-2609-A,22.4
2026-12-01 20:00,cabinet_a,RS-2609-A,23.1
2026-12-02 08:00,cabinet_a,RS-2609-A,22.8
2026-12-02 20:00,cabinet_a,RS-2609-A,24.0
2026-12-03 08:00,cabinet_a,RS-2609-A,29.6
2026-12-03 20:00,cabinet_a,RS-2609-A,30.8
2026-12-04 08:00,cabinet_a,RS-2609-A,28.9
2026-12-04 20:00,cabinet_a,RS-2609-A,25.2
2026-12-05 08:00,cabinet_a,RS-2609-A,23.7
2026-12-08 08:00,cabinet_a,RS-2609-A,22.9
2026-12-01 08:00,fridge_b,RS-2610-B,19.8
2026-12-02 08:00,fridge_b,RS-2610-B,20.5
2026-12-03 08:00,fridge_b,RS-2610-B,17.2
2026-12-04 08:00,fridge_b,RS-2610-B,19.1
2026-12-05 08:00,fridge_b,RS-2610-B,20.0
"""


def parse_ts(s):
    s = s.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ValueError(f"bad timestamp '{s}'")


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [{(k or "").strip(): (v or "").strip() for k, v in r.items()}
                for r in csv.DictReader(f)]


def analyse(rows, tmin=18.0, tmax=28.0, gap_hours=36.0):
    warnings = []
    units = defaultdict(list)
    seen = set()
    for r in rows:
        unit = r.get("storage_unit") or "(unknown)"
        try:
            ts = parse_ts(r.get("timestamp", ""))
            temp = float(r.get("temp_c", ""))
        except ValueError as e:
            warnings.append(f"{unit}: skipped row ({e})")
            continue
        key = (unit, ts)
        if key in seen:
            warnings.append(f"{unit}: duplicate reading at {ts:%Y-%m-%d %H:%M}")
        seen.add(key)
        units[unit].append({"ts": ts, "temp": temp,
                            "batch": r.get("resin_batch", "")})

    report = {}
    for unit, readings in sorted(units.items()):
        readings.sort(key=lambda x: x["ts"])
        temps = [x["temp"] for x in readings]
        oor = [x for x in readings if x["temp"] < tmin or x["temp"] > tmax]

        episodes, cur = [], None
        for x in readings:
            bad = x["temp"] < tmin or x["temp"] > tmax
            if bad and cur is None:
                cur = {"start": x["ts"], "end": x["ts"], "readings": 1,
                       "peak_dev": max(tmin - x["temp"], x["temp"] - tmax),
                       "batches": {x["batch"]} if x["batch"] else set()}
            elif bad:
                cur["end"] = x["ts"]
                cur["readings"] += 1
                cur["peak_dev"] = max(cur["peak_dev"],
                                      tmin - x["temp"], x["temp"] - tmax)
                if x["batch"]:
                    cur["batches"].add(x["batch"])
            elif cur is not None:
                episodes.append(cur)
                cur = None
        if cur is not None:
            episodes.append(cur)

        gaps = []
        for a, b in zip(readings, readings[1:]):
            hours = (b["ts"] - a["ts"]).total_seconds() / 3600
            if hours > gap_hours:
                gaps.append({"from": f"{a['ts']:%Y-%m-%d %H:%M}",
                             "to": f"{b['ts']:%Y-%m-%d %H:%M}",
                             "hours": round(hours, 1)})
        report[unit] = {
            "readings": len(readings),
            "batches": sorted({x["batch"] for x in readings if x["batch"]}),
            "min_c": min(temps), "max_c": max(temps),
            "mean_c": round(sum(temps) / len(temps), 2),
            "out_of_range": len(oor),
            "out_of_range_pct": round(100 * len(oor) / len(readings), 1),
            "episodes": [
                {"start": f"{e['start']:%Y-%m-%d %H:%M}",
                 "end": f"{e['end']:%Y-%m-%d %H:%M}",
                 "duration_h": round((e["end"] - e["start"]).total_seconds() / 3600, 1),
                 "readings": e["readings"],
                 "peak_deviation_c": round(e["peak_dev"], 1),
                 "batches": sorted(e["batches"])}
                for e in episodes],
            "logging_gaps": gaps,
        }
    return {"limits_c": [tmin, tmax], "gap_threshold_h": gap_hours,
            "units": report, "warnings": warnings,
            "any_excursion": any(u["out_of_range"] for u in report.values())}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Resin storage temperature log: per-unit summary, "
                    "out-of-range excursions, logging gaps.")
    ap.add_argument("csv", nargs="?", help="temperature log CSV")
    ap.add_argument("--min", type=float, default=18.0, dest="tmin",
                    help="lower storage limit C (default 18, check resin IFU)")
    ap.add_argument("--max", type=float, default=28.0, dest="tmax",
                    help="upper storage limit C (default 28, check resin IFU)")
    ap.add_argument("--gap-hours", type=float, default=36.0,
                    help="logging-gap threshold in hours (default 36)")
    ap.add_argument("--sample", action="store_true", help="print a sample log CSV")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    if args.sample:
        sys.stdout.write(SAMPLE)
        return 0
    if not args.csv:
        ap.error("a temperature log CSV is required (or use --sample)")
    if args.tmin >= args.tmax:
        ap.error("--min must be below --max")
    rep = analyse(load(args.csv), args.tmin, args.tmax, args.gap_hours)

    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(f"storage limits {args.tmin:g}-{args.tmax:g} C "
              f"(confirm against resin IFU); gap threshold {args.gap_hours:g}h")
        for unit, u in rep["units"].items():
            print(f"{unit}: {u['readings']} readings, batches "
                  f"{','.join(u['batches']) or '-'}, "
                  f"min {u['min_c']:g} / mean {u['mean_c']:g} / max {u['max_c']:g} C, "
                  f"out of range {u['out_of_range']} ({u['out_of_range_pct']:g}%)")
            for e in u["episodes"]:
                print(f"  EXCURSION {e['start']} -> {e['end']} "
                      f"({e['duration_h']:g}h, {e['readings']} readings, "
                      f"peak deviation {e['peak_deviation_c']:g} C"
                      + (f", batches {','.join(e['batches'])}" if e["batches"] else "")
                      + ")")
            for g in u["logging_gaps"]:
                print(f"  LOGGING GAP {g['from']} -> {g['to']} ({g['hours']:g}h unmonitored)")
        for w in rep["warnings"]:
            print(f"warning: {w}", file=sys.stderr)
    return 1 if rep["any_excursion"] else 0


if __name__ == "__main__":
    sys.exit(main())
