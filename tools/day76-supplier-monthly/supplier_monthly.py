#!/usr/bin/env python3
"""Supplier monthly scorecard from delivery records.

Day 23 (supplier-score) is the annual qualification scorecard. This tool is
the monthly purchasing/QA review: feed it the goods-receipt log for resin,
thermoforming film, packaging etc. and it rolls each supplier-month up to
fill rate, on-time rate, incoming-reject rate and a weighted score, with
the month-over-month trend and below-threshold flags - so a film supplier
quietly slipping on delivery shows up in the month it happens, not at the
annual audit.

Input CSV (UTF-8), one row per delivery:
  supplier,material,order_date,promised_date,delivered_date,
  ordered_qty,delivered_qty,rejected_qty[,complaints]

Score (0-100, weights adjustable): fill rate, on-time rate and
(1 - reject rate). A delivery counts on-time when delivered_date <=
promised_date. Quantities are summed per supplier-month (month taken from
delivered_date); reject rate = rejected / delivered. Complaints are
reported, not scored (they belong in the CAPA log, Day 19/73).

Pure standard library. Synthetic example data only.
"""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import date

REQUIRED = ["supplier", "material", "promised_date", "delivered_date",
            "ordered_qty", "delivered_qty", "rejected_qty"]


def parse_date(text, where):
    try:
        return date.fromisoformat((text or "").strip())
    except ValueError:
        raise ValueError(f"{where}: bad date {text!r} (want YYYY-MM-DD)")


def parse_num(text, where):
    try:
        value = float(text)
    except (TypeError, ValueError):
        raise ValueError(f"{where}: expected a number, got {text!r}")
    if value < 0:
        raise ValueError(f"{where}: negative quantity {text!r}")
    return value


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        fields = [f.strip() for f in (reader.fieldnames or [])]
        missing = [c for c in REQUIRED if c not in fields]
        if missing:
            raise ValueError(f"{path}: missing column(s) {', '.join(missing)}; "
                             f"found {', '.join(fields) or '(none)'}")
        rows = []
        for i, raw in enumerate(reader, start=2):
            row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
            if not any(row.values()):
                continue
            where = f"line {i}"
            delivered = parse_date(row["delivered_date"], where + " delivered_date")
            promised = parse_date(row["promised_date"], where + " promised_date")
            ordered = parse_num(row["ordered_qty"], where + " ordered_qty")
            got = parse_num(row["delivered_qty"], where + " delivered_qty")
            rejected = parse_num(row["rejected_qty"], where + " rejected_qty")
            if rejected > got:
                raise ValueError(f"{where}: rejected_qty {rejected:g} exceeds "
                                 f"delivered_qty {got:g} - check the receipt log")
            rows.append({
                "supplier": row["supplier"], "material": row["material"],
                "month": delivered.strftime("%Y-%m"),
                "on_time": delivered <= promised,
                "late_days": max((delivered - promised).days, 0),
                "ordered": ordered, "delivered": got, "rejected": rejected,
                "complaints": int(parse_num(row.get("complaints") or 0,
                                            where + " complaints")),
            })
    if not rows:
        raise ValueError(f"{path}: no delivery rows")
    return rows


def rollup(rows, weights):
    groups = defaultdict(lambda: {"deliveries": 0, "on_time": 0, "late_days": 0,
                                  "ordered": 0.0, "delivered": 0.0,
                                  "rejected": 0.0, "complaints": 0,
                                  "materials": set()})
    for r in rows:
        g = groups[(r["supplier"], r["month"])]
        g["deliveries"] += 1
        g["on_time"] += 1 if r["on_time"] else 0
        g["late_days"] += r["late_days"]
        g["ordered"] += r["ordered"]
        g["delivered"] += r["delivered"]
        g["rejected"] += r["rejected"]
        g["complaints"] += r["complaints"]
        g["materials"].add(r["material"])
    wf, wo, wq = weights
    out = []
    for (supplier, month), g in sorted(groups.items()):
        fill = g["delivered"] / g["ordered"] if g["ordered"] else 0.0
        on_time = g["on_time"] / g["deliveries"]
        reject = g["rejected"] / g["delivered"] if g["delivered"] else 0.0
        score = 100.0 * (wf * min(fill, 1.0) + wo * on_time + wq * (1.0 - reject))
        out.append({**g, "supplier": supplier, "month": month, "fill": fill,
                    "on_time_rate": on_time, "reject_rate": reject,
                    "score": score, "materials": sorted(g["materials"])})
    # month-over-month delta per supplier
    prev = {}
    for r in out:
        r["delta"] = (r["score"] - prev[r["supplier"]]) if r["supplier"] in prev else None
        prev[r["supplier"]] = r["score"]
    return out


def render(rows, threshold):
    lines = ["# Supplier monthly scorecard", "",
             "| Supplier | Month | Deliveries | Fill % | On-time % | Reject % | "
             "Score | Δ vs prev | Complaints | Flag |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        flag = "BELOW-THRESHOLD" if r["score"] < threshold else ""
        if r["delta"] is not None and r["delta"] <= -5:
            flag = (flag + " DROPPING").strip()
        delta = f"{r['delta']:+.1f}" if r["delta"] is not None else "-"
        lines.append(
            f"| {r['supplier']} | {r['month']} | {r['deliveries']} | "
            f"{r['fill']*100:.1f} | {r['on_time_rate']*100:.1f} | "
            f"{r['reject_rate']*100:.2f} | {r['score']:.1f} | {delta} | "
            f"{r['complaints']} | {flag} |")
    lines += ["", "Materials per supplier-month:"]
    for r in rows:
        lines.append(f"- {r['supplier']} {r['month']}: {', '.join(r['materials'])}"
                     + (f" (total late {r['late_days']} d)" if r["late_days"] else ""))
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Monthly supplier scorecard: fill / on-time / reject "
                    "rates, weighted score, trend and threshold flags.")
    ap.add_argument("csv", help="delivery-log CSV (see README for columns)")
    ap.add_argument("--weights", default="0.3,0.3,0.4",
                    help="fill,on-time,quality weights summing to 1 "
                         "(default 0.3,0.3,0.4 - quality heaviest)")
    ap.add_argument("--threshold", type=float, default=85.0,
                    help="flag supplier-months scoring below this (default 85)")
    ap.add_argument("--out", help="write Markdown here (default: stdout)")
    ap.add_argument("--csv-out", help="also write the rollup as CSV here")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 if any supplier-month is below threshold")
    args = ap.parse_args(argv)
    try:
        weights = [float(x) for x in args.weights.split(",")]
        if len(weights) != 3 or any(w < 0 for w in weights) \
                or abs(sum(weights) - 1.0) > 1e-6:
            raise ValueError("--weights must be three non-negative numbers "
                             "summing to 1, e.g. 0.3,0.3,0.4")
        rows = rollup(load(args.csv), weights)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    text = render(rows, args.threshold)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {args.out}")
    else:
        print(text)
    if args.csv_out:
        with open(args.csv_out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["supplier", "month", "deliveries", "fill_pct",
                        "on_time_pct", "reject_pct", "score", "delta",
                        "complaints", "materials"])
            for r in rows:
                w.writerow([r["supplier"], r["month"], r["deliveries"],
                            f"{r['fill']*100:.1f}", f"{r['on_time_rate']*100:.1f}",
                            f"{r['reject_rate']*100:.2f}", f"{r['score']:.1f}",
                            "" if r["delta"] is None else f"{r['delta']:+.1f}",
                            r["complaints"], ";".join(r["materials"])])
        print(f"wrote {args.csv_out}")
    if args.strict and any(r["score"] < args.threshold for r in rows):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
