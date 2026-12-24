#!/usr/bin/env python3
"""Safety-stock min/max calculator for film, resin and consumables.

The two failure modes on a batch-of-one line are running out of TPU film
mid-week (cases wait, delivery dates slip) and over-stocking resin that
expires on the shelf (Day 85 watches expiry; this tool sizes the stock so
expiry rarely bites). For each item it computes, from your own usage and
lead-time numbers:

  safety stock   = z * sqrt(L * sd_daily^2 + daily^2 * sd_lead^2)
  reorder point  = daily * L + safety stock          (= "min")
  max level      = reorder point + daily * review_days
  order qty      = max(0, max level - on hand - on order), rounded up
                   to whole packs

z comes from the service level you pick (default 95% -> z=1.645): the
probability of not stocking out during one lead time, assuming roughly
normal demand/lead-time variation. If you have no sd estimates yet, leave
them blank and the tool falls back to a flat safety-days buffer, labelled
as such - a labelled approximation beats a fake-precise number.

Input CSV (UTF-8):
  item,unit,daily_use,lead_time_days,on_hand
  optional: daily_use_sd,lead_time_sd,on_order,pack_size,review_days

Pure standard library. Synthetic example data only.
"""
import argparse
import csv
import math
import sys
from statistics import NormalDist

REQUIRED = ["item", "unit", "daily_use", "lead_time_days", "on_hand"]


def parse_num(text, where, default=None):
    text = (text or "").strip()
    if not text:
        if default is not None:
            return default
        raise ValueError(f"{where}: missing number")
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"{where}: expected a number, got {text!r}")
    if value < 0:
        raise ValueError(f"{where}: negative value {text!r}")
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
            where = f"line {i} ({row.get('item') or '?'})"
            daily = parse_num(row["daily_use"], where + " daily_use")
            if daily == 0:
                raise ValueError(f"{where}: daily_use is 0 - dead stock does "
                                 f"not need a reorder point; remove or fix it")
            rows.append({
                "item": row["item"], "unit": row["unit"], "daily": daily,
                "lead": parse_num(row["lead_time_days"], where + " lead_time_days"),
                "on_hand": parse_num(row["on_hand"], where + " on_hand"),
                "daily_sd": parse_num(row.get("daily_use_sd"), where + " daily_use_sd", default=None) if (row.get("daily_use_sd") or "").strip() else None,
                "lead_sd": parse_num(row.get("lead_time_sd"), where + " lead_time_sd", default=None) if (row.get("lead_time_sd") or "").strip() else None,
                "on_order": parse_num(row.get("on_order"), where + " on_order", default=0.0),
                "pack": parse_num(row.get("pack_size"), where + " pack_size", default=1.0),
                "review_days": parse_num(row.get("review_days"), where + " review_days", default=None) if (row.get("review_days") or "").strip() else None,
            })
            if rows[-1]["pack"] <= 0:
                raise ValueError(f"{where}: pack_size must be > 0")
    if not rows:
        raise ValueError(f"{path}: no item rows")
    return rows


def analyse(rows, service_level, safety_days, default_review):
    z = NormalDist().inv_cdf(service_level)
    out = []
    for r in rows:
        if r["daily_sd"] is not None or r["lead_sd"] is not None:
            sd_d = r["daily_sd"] or 0.0
            sd_l = r["lead_sd"] or 0.0
            safety = z * math.sqrt(r["lead"] * sd_d ** 2 + r["daily"] ** 2 * sd_l ** 2)
            basis = f"z={z:.3f}"
        else:
            safety = r["daily"] * safety_days
            basis = f"{safety_days:g} safety-days (no sd given)"
        rop = r["daily"] * r["lead"] + safety
        review = r["review_days"] if r["review_days"] is not None else default_review
        max_level = rop + r["daily"] * review
        need = max_level - r["on_hand"] - r["on_order"]
        order_qty = math.ceil(need / r["pack"]) * r["pack"] if need > 0 else 0.0
        cover_days = (r["on_hand"] + r["on_order"]) / r["daily"]
        if r["on_hand"] <= safety:
            status = "CRITICAL"
        elif r["on_hand"] + r["on_order"] <= rop:
            status = "ORDER-NOW"
        elif r["on_hand"] > max_level:
            status = "OVERSTOCK"
        else:
            status = "OK"
        out.append({**r, "safety": safety, "rop": rop, "max_level": max_level,
                    "order_qty": order_qty, "cover_days": cover_days,
                    "status": status, "basis": basis})
    order = {"CRITICAL": 0, "ORDER-NOW": 1, "OVERSTOCK": 2, "OK": 3}
    out.sort(key=lambda x: (order[x["status"]], x["item"]))
    return out


def fmt(x):
    if float(x).is_integer():
        return f"{x:,.0f}"
    return f"{x:,.1f}" if abs(x) < 1000 else f"{x:,.0f}"


def render(rows, service_level):
    lines = [f"# Inventory min/max (service level {service_level:.0%})", "",
             "| Status | Item | Unit | Safety stock | Min (reorder pt) | "
             "Max | On hand | On order | Cover days | Order qty | Basis |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(
            f"| {r['status']} | {r['item']} | {r['unit']} | {fmt(r['safety'])} | "
            f"{fmt(r['rop'])} | {fmt(r['max_level'])} | {fmt(r['on_hand'])} | "
            f"{fmt(r['on_order'])} | {r['cover_days']:.1f} | {fmt(r['order_qty'])} | "
            f"{r['basis']} |")
    lines += ["",
              "CRITICAL = on hand at/below safety stock. ORDER-NOW = at/below "
              "reorder point. OVERSTOCK = above max (expiry/cash risk).", ""]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Safety stock / reorder point (min) / max level and "
                    "pack-rounded order quantity per stocked item.")
    ap.add_argument("csv", help="inventory CSV (see README for columns)")
    ap.add_argument("--service-level", type=float, default=0.95,
                    help="in-stock probability per lead time, 0.5-0.999 "
                         "(default 0.95)")
    ap.add_argument("--safety-days", type=float, default=3.0,
                    help="fallback buffer in days of use when no sd columns "
                         "are given (default 3)")
    ap.add_argument("--review-days", type=float, default=7.0,
                    help="default review/order cycle in days for the max "
                         "level (default 7)")
    ap.add_argument("--out", help="write Markdown here (default: stdout)")
    ap.add_argument("--csv-out", help="also write the table as CSV here")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 if any item is CRITICAL or ORDER-NOW")
    args = ap.parse_args(argv)
    try:
        if not 0.5 < args.service_level < 0.9995:
            raise ValueError("--service-level must be between 0.5 and 0.999")
        rows = analyse(load(args.csv), args.service_level,
                       args.safety_days, args.review_days)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    text = render(rows, args.service_level)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {args.out}")
    else:
        print(text)
    if args.csv_out:
        with open(args.csv_out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["status", "item", "unit", "safety_stock", "min_reorder_point",
                        "max_level", "on_hand", "on_order", "cover_days", "order_qty"])
            for r in rows:
                w.writerow([r["status"], r["item"], r["unit"], f"{r['safety']:.2f}",
                            f"{r['rop']:.2f}", f"{r['max_level']:.2f}",
                            f"{r['on_hand']:g}", f"{r['on_order']:g}",
                            f"{r['cover_days']:.1f}", f"{r['order_qty']:g}"])
        print(f"wrote {args.csv_out}")
    if args.strict and any(r["status"] in ("CRITICAL", "ORDER-NOW") for r in rows):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
