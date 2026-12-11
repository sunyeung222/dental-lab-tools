#!/usr/bin/env python3
"""Thermoforming daily report: cycles, yield, film consumption, scrap Pareto.

Reads a cycle log CSV (one row per forming cycle) and summarises per
date x machine: total cycles, ok / scrap / rework, first-pass yield,
film sheets consumed by type+thickness, scrap-reason Pareto, and
capacity utilisation when a rated cycles/day is given. Data-quality
problems (bad result values, scrap without a reason, duplicate
case+arch+date rows) are flagged instead of silently counted.
"""
import argparse
import csv
import io
import json
import sys
from collections import Counter, defaultdict

RESULTS = ("ok", "scrap", "rework")
SAMPLE = """date,machine,operator,film_type,film_thickness_mm,case_id,arch,result,scrap_reason
2026-12-10,TF-1,op-a,TPU,0.75,C1001,upper,ok,
2026-12-10,TF-1,op-a,TPU,0.75,C1001,lower,ok,
2026-12-10,TF-1,op-a,TPU,0.75,C1002,upper,scrap,webbing
2026-12-10,TF-1,op-a,TPU,0.75,C1002,upper,ok,
2026-12-10,TF-1,op-b,PETG,1.00,C1003,upper,rework,edge wrinkle
2026-12-10,TF-2,op-b,PETG,1.00,C1004,lower,ok,
2026-12-11,TF-1,op-a,TPU,0.75,C1005,upper,ok,
2026-12-11,TF-1,op-a,TPU,0.75,C1005,lower,scrap,thin spot
"""


def summarise(rows, capacity=None, yield_warn=90.0):
    errors, warnings = [], []
    groups = defaultdict(Counter)          # (date, machine) -> result counts
    film = Counter()                       # (film_type, thickness) -> sheets
    scrap_reasons = Counter()
    seen = Counter()
    for i, r in enumerate(rows, start=2):  # CSV line number (header = 1)
        date = (r.get("date") or "").strip()
        machine = (r.get("machine") or "").strip()
        result = (r.get("result") or "").strip().lower()
        reason = (r.get("scrap_reason") or "").strip()
        if not date or not machine:
            errors.append(f"line {i}: missing date/machine")
            continue
        if result not in RESULTS:
            errors.append(f"line {i}: result {result!r} not one of {RESULTS}")
            continue
        if result in ("scrap", "rework") and not reason:
            warnings.append(f"line {i}: {result} without scrap_reason "
                            "(Pareto will under-count)")
        if result == "ok" and reason:
            warnings.append(f"line {i}: ok row carries scrap_reason {reason!r}")
        key = (date, (r.get("case_id") or "").strip(),
               (r.get("arch") or "").strip().lower(), result)
        seen[key] += 1
        if key[1] and seen[key] > 1 and result == "ok":
            warnings.append(f"line {i}: duplicate ok cycle for case "
                            f"{key[1]} {key[2]} on {date} (double-count?)")
        groups[(date, machine)][result] += 1
        groups[(date, machine)]["total"] += 1
        ftype = (r.get("film_type") or "?").strip() or "?"
        thick = (r.get("film_thickness_mm") or "?").strip() or "?"
        film[(ftype, thick)] += 1          # one sheet per cycle
        if result == "scrap":
            scrap_reasons[reason or "(no reason)"] += 1
    days = []
    for (date, machine) in sorted(groups):
        c = groups[(date, machine)]
        total = c["total"]
        yld = round(100.0 * c["ok"] / total, 1) if total else 0.0
        entry = {"date": date, "machine": machine, "cycles": total,
                 "ok": c["ok"], "scrap": c["scrap"], "rework": c["rework"],
                 "yield_pct": yld, "film_sheets": total}
        if capacity:
            entry["utilisation_pct"] = round(100.0 * total / capacity, 1)
        if yld < yield_warn:
            warnings.append(f"{date} {machine}: yield {yld}% below "
                            f"{yield_warn}% warning line")
        days.append(entry)
    total_cycles = sum(d["cycles"] for d in days)
    total_ok = sum(d["ok"] for d in days)
    return {
        "days": days,
        "film_sheets_by_type": {f"{t} {th}mm": n
                                for (t, th), n in sorted(film.items())},
        "scrap_pareto": [{"reason": r, "count": n,
                          "share_pct": round(100.0 * n /
                                             max(1, sum(scrap_reasons.values())), 1)}
                         for r, n in scrap_reasons.most_common()],
        "totals": {"cycles": total_cycles, "ok": total_ok,
                   "yield_pct": round(100.0 * total_ok / total_cycles, 1)
                   if total_cycles else 0.0,
                   "film_sheets": total_cycles},
        "errors": errors, "warnings": warnings,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Thermoforming cycle log -> daily yield / film / scrap report")
    ap.add_argument("csv", nargs="?", help="cycle log CSV")
    ap.add_argument("--sample", action="store_true", help="print synthetic sample CSV")
    ap.add_argument("--capacity", type=int,
                    help="rated cycles per machine-day (for utilisation %%)")
    ap.add_argument("--yield-warn", type=float, default=90.0,
                    help="warn when a machine-day yield %% is below this (default 90)")
    ap.add_argument("--date", help="only report this date (YYYY-MM-DD)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.sample:
        print(SAMPLE, end="")
        return 0
    if not a.csv:
        ap.error("give a cycle log CSV or --sample")
    with open(a.csv, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if a.date:
        rows = [r for r in rows if (r.get("date") or "").strip() == a.date]
    rep = summarise(rows, capacity=a.capacity, yield_warn=a.yield_warn)
    if a.json:
        print(json.dumps(rep, indent=2, ensure_ascii=False))
    else:
        for d in rep["days"]:
            util = (f", utilisation {d['utilisation_pct']}%"
                    if "utilisation_pct" in d else "")
            print(f"{d['date']} {d['machine']}: {d['cycles']} cycles "
                  f"(ok {d['ok']}, scrap {d['scrap']}, rework {d['rework']}), "
                  f"yield {d['yield_pct']}%, film {d['film_sheets']} sheets{util}")
        t = rep["totals"]
        print(f"TOTAL: {t['cycles']} cycles, yield {t['yield_pct']}%, "
              f"film {t['film_sheets']} sheets")
        print("film by type: " + ", ".join(
            f"{k} x{v}" for k, v in rep["film_sheets_by_type"].items()))
        if rep["scrap_pareto"]:
            print("scrap Pareto: " + ", ".join(
                f"{p['reason']} x{p['count']} ({p['share_pct']}%)"
                for p in rep["scrap_pareto"]))
        for w in rep["warnings"]:
            print(f"WARN: {w}")
        for e in rep["errors"]:
            print(f"ERROR: {e}")
    return 1 if rep["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
