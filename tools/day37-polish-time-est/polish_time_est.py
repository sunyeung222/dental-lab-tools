#!/usr/bin/env python3
"""Polishing / edge-finishing time estimate for thermoformed & printed parts.

Cutting and polishing is the hand-work bottleneck after thermoforming:
every aligner edge, attachment window and support scar is finished by
hand, so a day's queue is really a polishing-minutes queue. Estimate
per part from edge perimeter, attachment count and finish grade, then
total the batch and check it against the minutes actually available in
the shift. Rates are starting points - calibrate them against your own
timed parts (every rate is a flag).
"""
import argparse
import csv
import json
import sys
from collections import defaultdict

# minutes: base handling + per 100 mm edge + per attachment window,
# finish grade multiplier (rough trim / standard / high polish)
DEFAULTS = {"base_min": 1.0, "per_100mm_min": 0.8, "per_attachment_min": 0.4}
GRADE_MULT = {"rough": 0.6, "standard": 1.0, "high": 1.8}
SAMPLE = """part_id,device_type,perimeter_mm,attachments,finish_grade,quantity
C1001-upper,aligner,210,2,standard,1
C1001-lower,aligner,195,2,standard,1
C1002-upper,aligner,225,4,standard,1
G-031,surgical_guide,340,0,rough,1
D-112,denture,380,0,high,1
S-207,splint,290,0,standard,2
"""


def estimate(rows, rates=None, shift_min=None, operators=1):
    rates = {**DEFAULTS, **(rates or {})}
    errors, parts = [], []
    for i, r in enumerate(rows, start=2):
        g = lambda k: (r.get(k) or "").strip()
        part = g("part_id") or f"line{i}"
        grade = (g("finish_grade") or "standard").lower()
        try:
            perim = float(g("perimeter_mm"))
            attach = int(g("attachments") or 0)
            qty = int(g("quantity") or 1)
        except ValueError:
            errors.append(f"line {i} ({part}): perimeter_mm/attachments/"
                          "quantity not numeric")
            continue
        if perim <= 0 or attach < 0 or qty < 1:
            errors.append(f"line {i} ({part}): perimeter must be >0, "
                          "attachments >=0, quantity >=1")
            continue
        if grade not in GRADE_MULT:
            errors.append(f"line {i} ({part}): finish_grade {grade!r} "
                          f"not one of {sorted(GRADE_MULT)}")
            continue
        each = (rates["base_min"] + rates["per_100mm_min"] * perim / 100.0
                + rates["per_attachment_min"] * attach) * GRADE_MULT[grade]
        parts.append({"part_id": part,
                      "device_type": g("device_type") or "?",
                      "perimeter_mm": perim, "attachments": attach,
                      "finish_grade": grade, "quantity": qty,
                      "minutes_each": round(each, 2),
                      "minutes_total": round(each * qty, 2)})
    total = round(sum(p["minutes_total"] for p in parts), 2)
    by_type = defaultdict(float)
    for p in parts:
        by_type[p["device_type"]] += p["minutes_total"]
    out = {"parts": parts, "total_minutes": total,
           "total_hours": round(total / 60.0, 2),
           "by_device_type": {k: round(v, 2) for k, v in sorted(by_type.items())},
           "rates": rates, "grade_multipliers": GRADE_MULT, "errors": errors}
    if shift_min:
        capacity = shift_min * operators
        out["shift"] = {"minutes_per_operator": shift_min,
                        "operators": operators, "capacity_minutes": capacity,
                        "load_pct": round(100.0 * total / capacity, 1),
                        "fits": total <= capacity,
                        "overflow_minutes": round(max(0.0, total - capacity), 2)}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Polishing time estimate from edge perimeter / attachments / finish grade")
    ap.add_argument("csv", nargs="?", help="parts CSV")
    ap.add_argument("--sample", action="store_true", help="print synthetic sample CSV")
    ap.add_argument("--base-min", type=float, help="handling minutes per part")
    ap.add_argument("--per-100mm-min", type=float, help="minutes per 100 mm of edge")
    ap.add_argument("--per-attachment-min", type=float,
                    help="extra minutes per attachment window")
    ap.add_argument("--shift-min", type=float,
                    help="polishing minutes available per operator this shift")
    ap.add_argument("--operators", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.sample:
        print(SAMPLE, end="")
        return 0
    if not a.csv:
        ap.error("give a parts CSV or --sample")
    rates = {}
    if a.base_min is not None:
        rates["base_min"] = a.base_min
    if a.per_100mm_min is not None:
        rates["per_100mm_min"] = a.per_100mm_min
    if a.per_attachment_min is not None:
        rates["per_attachment_min"] = a.per_attachment_min
    with open(a.csv, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    rep = estimate(rows, rates, shift_min=a.shift_min, operators=a.operators)
    if a.json:
        print(json.dumps(rep, indent=2, ensure_ascii=False))
    else:
        for p in rep["parts"]:
            print(f"{p['part_id']} ({p['device_type']}, {p['perimeter_mm']:.0f}mm, "
                  f"{p['attachments']} attachments, {p['finish_grade']}) "
                  f"x{p['quantity']}: {p['minutes_each']} min each, "
                  f"{p['minutes_total']} min")
        print(f"TOTAL: {rep['total_minutes']} min ({rep['total_hours']} h); "
              f"by type {rep['by_device_type']}")
        if "shift" in rep:
            s = rep["shift"]
            print(f"shift capacity {s['capacity_minutes']} min "
                  f"({s['operators']} operator(s)): load {s['load_pct']}%, "
                  + ("fits" if s["fits"]
                     else f"OVERFLOW {s['overflow_minutes']} min - "
                          "queue will not finish this shift"))
        for e in rep["errors"]:
            print(f"ERROR: {e}")
    return 1 if rep["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
