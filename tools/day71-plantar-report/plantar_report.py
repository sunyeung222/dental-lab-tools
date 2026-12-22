#!/usr/bin/env python3
"""plantar-report — Day 71 of dental-lab-tools.

One-page Markdown plantar-pressure report from a per-zone summary
CSV: both feet side by side, left/right asymmetry per zone, and
screening flags — ready to attach to an insole order or design note.

Real pain point: zone peak/mean numbers come out of the pressure
platform (or day17 pressure-csv-peak) as a bare CSV. Before an
insole is designed or re-checked after fitting, someone has to turn
that into "where is the load, which foot carries more, anything over
the screening line" — and doing it by hand in a spreadsheet is where
left/right get swapped and a missing zone goes unnoticed. This tool
validates the table (both feet, all four zones, no duplicates, sane
values), computes per-zone asymmetry, and writes the one-pager.

Input CSV (one row per foot x zone):
    side,zone,peak_kpa,mean_kpa,pti_kpa_s,area_share_pct
    L,heel,210,95,38,24
    ...
side: L/R (left/right/左/右 ok). zone: heel/midfoot/forefoot/toes
(aliases hindfoot/arch/metatarsal/toe and Chinese names ok).
peak_kpa required; mean/pti/area optional (shown when present).

Flags (screening only, NOT a clinical judgement — printed in the
report): peak over --peak-flag kPa (default 200), zone asymmetry
index |L-R|/((L+R)/2) over --asym-flag % (default 20), a foot
carrying over 60% of total peak sum. Missing foot/zone rows are
listed as data gaps, not silently zero-filled.

Exit codes: 0 = report written, no flags; 1 = report written with
flags/gaps; 2 = input error (bad rows named).

Usage:
    python3 plantar_report.py zones.csv --title "Case INS-1042 fitting check"
    python3 plantar_report.py zones.csv -o report.md --peak-flag 250
"""
from __future__ import annotations
import argparse, csv, sys
from pathlib import Path

SIDES = {"l": "L", "left": "L", "左": "L", "r": "R", "right": "R", "右": "R"}
ZONES = {"heel": "heel", "hindfoot": "heel", "足跟": "heel", "跟": "heel",
         "midfoot": "midfoot", "arch": "midfoot", "足弓": "midfoot", "中足": "midfoot",
         "forefoot": "forefoot", "metatarsal": "forefoot", "met": "forefoot",
         "前掌": "forefoot", "跖": "forefoot",
         "toes": "toes", "toe": "toes", "hallux": "toes", "足趾": "toes", "趾": "toes"}
ZONE_ORDER = ["heel", "midfoot", "forefoot", "toes"]
ZONE_ZH = {"heel": "足跟 heel", "midfoot": "足弓 midfoot", "forefoot": "前掌 forefoot", "toes": "足趾 toes"}

def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if any((v or "").strip() for v in r.values())]
    if not rows:
        raise ValueError("empty CSV")
    data, errors = {}, []
    for i, r in enumerate(rows, 2):
        side = SIDES.get((r.get("side") or "").strip().lower())
        zone = ZONES.get((r.get("zone") or "").strip().lower())
        if not side or not zone:
            errors.append(f"line {i}: bad side/zone {r.get('side')!r}/{r.get('zone')!r}"); continue
        if (side, zone) in data:
            errors.append(f"line {i}: duplicate row {side}/{zone}"); continue
        try:
            peak = float(r["peak_kpa"])
            opt = {k: (float(r[k]) if (r.get(k) or "").strip() else None)
                   for k in ("mean_kpa", "pti_kpa_s", "area_share_pct")}
        except (KeyError, TypeError, ValueError):
            errors.append(f"line {i}: peak_kpa missing or non-numeric"); continue
        if peak < 0 or peak > 3000:
            errors.append(f"line {i}: peak_kpa={peak:g} outside sane band 0-3000 (unit slip?)"); continue
        if opt["mean_kpa"] is not None and opt["mean_kpa"] > peak:
            errors.append(f"line {i}: mean_kpa {opt['mean_kpa']:g} > peak_kpa {peak:g}"); continue
        data[(side, zone)] = {"peak": peak, **opt}
    if errors:
        raise ValueError("; ".join(errors))
    if not data:
        raise ValueError("no valid rows")
    return data

def main(argv=None):
    ap = argparse.ArgumentParser(description="One-page Markdown plantar-pressure report from a per-zone CSV: both feet, per-zone asymmetry, screening flags, data gaps.")
    ap.add_argument("csv", help="zone summary CSV: side,zone,peak_kpa[,mean_kpa,pti_kpa_s,area_share_pct]")
    ap.add_argument("--title", default="Plantar pressure report 足底压力一页报告")
    ap.add_argument("-o", "--out", help="write Markdown here instead of stdout")
    ap.add_argument("--peak-flag", type=float, default=200.0, help="peak kPa screening flag line (default 200)")
    ap.add_argument("--asym-flag", type=float, default=20.0, help="zone asymmetry %% flag line (default 20)")
    a = ap.parse_args(argv)
    try:
        data = load(a.csv)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    flags, gaps = [], []
    for side in "LR":
        for zone in ZONE_ORDER:
            if (side, zone) not in data:
                gaps.append(f"{side}/{zone}")
    lines = [f"# {a.title}", "",
             "| Zone 分区 | L peak | R peak | asym % | L mean | R mean |",
             "|---|---:|---:|---:|---:|---:|"]
    totals = {"L": 0.0, "R": 0.0}
    for zone in ZONE_ORDER:
        l, r = data.get(("L", zone)), data.get(("R", zone))
        for side, d in (("L", l), ("R", r)):
            if d: totals[side] += d["peak"]
        asym = None
        if l and r and (l["peak"] + r["peak"]) > 0:
            asym = abs(l["peak"] - r["peak"]) / ((l["peak"] + r["peak"]) / 2) * 100
            if asym > a.asym_flag:
                flags.append(f"{zone} asymmetry {asym:.0f}% (L {l['peak']:g} vs R {r['peak']:g} kPa) over {a.asym_flag:g}%")
        for side, d in (("L", l), ("R", r)):
            if d and d["peak"] > a.peak_flag:
                flags.append(f"{side} {zone} peak {d['peak']:g} kPa over screening line {a.peak_flag:g} kPa")
        cell = lambda d, k: f"{d[k]:g}" if d and d.get(k) is not None else "-"
        lines.append(f"| {ZONE_ZH[zone]} | {cell(l,'peak')} | {cell(r,'peak')} | "
                      f"{f'{asym:.0f}' if asym is not None else '-'} | {cell(l,'mean_kpa')} | {cell(r,'mean_kpa')} |")
    grand = totals["L"] + totals["R"]
    if grand > 0:
        share_l = totals["L"] / grand * 100
        lines += ["", f"Peak-sum share: L {share_l:.0f}% / R {100 - share_l:.0f}% "
                      f"(L {totals['L']:g} vs R {totals['R']:g} kPa summed over zones)."]
        if share_l > 60 or share_l < 40:
            flags.append(f"one foot carries {max(share_l, 100 - share_l):.0f}% of peak-sum (over 60%)")
    hottest = max(data.items(), key=lambda kv: kv[1]["peak"])
    lines.append(f"Highest peak: {hottest[0][0]} {hottest[0][1]} at {hottest[1]['peak']:g} kPa.")
    if gaps:
        lines += ["", f"**Data gaps 数据缺口:** missing {', '.join(gaps)} — not zero-filled; re-export before relying on asymmetry."]
    lines += ["", "## Flags 筛查标记"]
    lines += [f"- {f}" for f in flags] if flags else ["- none"]
    lines += ["", f"_Screening flags only (peak > {a.peak_flag:g} kPa, asymmetry > {a.asym_flag:g}%): "
                  "workshop triage lines, not a clinical judgement. 仅为车间筛查线，非临床判断。_"]
    report = "\n".join(lines) + "\n"
    if a.out:
        Path(a.out).write_text(report, encoding="utf-8")
        print(f"report -> {a.out} ({len(flags)} flag(s), {len(gaps)} gap(s))")
    else:
        print(report, end="")
    return 1 if flags or gaps else 0

if __name__ == "__main__":
    sys.exit(main())
