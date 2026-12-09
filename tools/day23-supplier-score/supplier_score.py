#!/usr/bin/env python3
"""Supplier scorecard for medical 3D-printing materials (resin / film / powder).

ISO 13485 purchasing control asks for supplier evaluation with defined
criteria, and re-evaluation on a schedule. In practice the scorecard is a
spreadsheet someone rebuilds from memory before the audit: delivery counted
one way this quarter and another way next, price compared across different
materials, and — the dangerous one — a supplier whose business licence /
production qualification expired still ranked "preferred" because the score
never looked at the certificate. This tool takes one CSV of purchasing
facts per supplier+material and applies one fixed, documented rule set:

- Qualification gate first: licence/qualification expiry missing or past
  -> DISQUALIFIED regardless of score; expiring within 90 days -> warning.
- Delivery score  = on-time orders / orders.
- Quality score   = 0.7 * lot pass rate + 0.3 * CoA coverage
  (lots arriving without a certificate of analysis are a traceability gap,
  so they cost points even when the material itself passes).
- Price score     = cheapest unit price in the same material group = 100,
  others scaled by min/price. Never compared across materials.
- Weighted total (default delivery .35 / quality .45 / price .20) + grade
  A/B/C/D and a plain-language recommendation.
- Small samples are flagged, not hidden: fewer than 5 lots or 5 orders
  means the score is provisional.

医用打印材料供方评分表（交付/质量/价格加权，资质证照先行一票否决）。
纯标准库。
"""
import argparse
import csv
import io
import json
import sys
from datetime import date

TEMPLATE = """supplier,material,orders,on_time,total_lots,reject_lots,coa_pct,unit_price,license_expiry
Supplier-A,model-resin,24,23,26,0,100,185.0,2027-06-30
Supplier-B,model-resin,18,15,20,1,95,162.0,2026-12-20
Supplier-C,aligner-film,30,29,32,0,100,41.5,2028-01-15
Supplier-D,aligner-film,12,12,14,2,80,36.0,2026-11-30
Supplier-E,guide-resin,4,4,4,0,100,420.0,2027-03-31
"""

REQUIRED = ["supplier", "material", "orders", "on_time", "total_lots",
            "reject_lots", "coa_pct", "unit_price", "license_expiry"]


def parse_date(s):
    return date.fromisoformat(s.strip())


def load_rows(text):
    """Return (rows, warnings). Bad rows are skipped and counted, never silent."""
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise ValueError("empty CSV (no header row)")
    missing = [c for c in REQUIRED if c not in reader.fieldnames]
    if missing:
        raise ValueError("missing column(s): " + ", ".join(missing))
    rows, warnings = [], []
    for i, raw in enumerate(reader, start=2):
        supplier = (raw.get("supplier") or "").strip()
        material = (raw.get("material") or "").strip()
        if not supplier and not material:
            continue
        try:
            orders = int(raw["orders"])
            on_time = int(raw["on_time"])
            total_lots = int(raw["total_lots"])
            reject_lots = int(raw["reject_lots"])
            coa_pct = float(raw["coa_pct"])
            unit_price = float(raw["unit_price"])
        except (TypeError, ValueError):
            warnings.append(f"line {i} ({supplier or '?'}): non-numeric field, row skipped")
            continue
        problems = []
        if orders <= 0:
            problems.append("orders<=0")
        if on_time < 0 or on_time > orders:
            problems.append("on_time outside 0..orders")
        if total_lots <= 0:
            problems.append("total_lots<=0")
        if reject_lots < 0 or reject_lots > total_lots:
            problems.append("reject_lots outside 0..total_lots")
        if not 0 <= coa_pct <= 100:
            problems.append("coa_pct outside 0..100")
        if unit_price <= 0:
            problems.append("unit_price<=0")
        if problems:
            warnings.append(f"line {i} ({supplier}): " + "; ".join(problems) + ", row skipped")
            continue
        expiry_raw = (raw.get("license_expiry") or "").strip()
        expiry = None
        if expiry_raw:
            try:
                expiry = parse_date(expiry_raw)
            except ValueError:
                warnings.append(f"line {i} ({supplier}): bad license_expiry "
                                f"'{expiry_raw}', treated as missing")
        rows.append({
            "supplier": supplier, "material": material, "orders": orders,
            "on_time": on_time, "total_lots": total_lots,
            "reject_lots": reject_lots, "coa_pct": coa_pct,
            "unit_price": unit_price, "license_expiry": expiry,
        })
    return rows, warnings


def score(rows, today, weights, expiry_warn_days=90):
    wd, wq, wp = weights
    # price baseline per material group
    min_price = {}
    for r in rows:
        m = r["material"]
        min_price[m] = min(min_price.get(m, r["unit_price"]), r["unit_price"])
    out = []
    for r in rows:
        delivery = 100.0 * r["on_time"] / r["orders"]
        pass_rate = 100.0 * (r["total_lots"] - r["reject_lots"]) / r["total_lots"]
        quality = 0.7 * pass_rate + 0.3 * r["coa_pct"]
        price = 100.0 * min_price[r["material"]] / r["unit_price"]
        total = wd * delivery + wq * quality + wp * price
        flags = []
        disqualified = False
        if r["license_expiry"] is None:
            disqualified = True
            flags.append("NO-LICENCE-DATE")
        elif r["license_expiry"] < today:
            disqualified = True
            flags.append(f"LICENCE-EXPIRED {r['license_expiry'].isoformat()}")
        elif (r["license_expiry"] - today).days <= expiry_warn_days:
            flags.append(f"licence expires in {(r['license_expiry'] - today).days}d")
        if r["total_lots"] < 5 or r["orders"] < 5:
            flags.append("small-sample")
        if r["coa_pct"] < 100:
            flags.append(f"CoA {r['coa_pct']:g}%")
        if disqualified:
            grade, verdict = "-", "DISQUALIFIED - do not order until qualification renewed"
        elif total >= 90:
            grade, verdict = "A", "preferred supplier"
        elif total >= 80:
            grade, verdict = "B", "approved, routine monitoring"
        elif total >= 70:
            grade, verdict = "C", "approved with improvement plan"
        else:
            grade, verdict = "D", "suspend / re-evaluate before next order"
        out.append({**r, "delivery": delivery, "quality": quality,
                    "price_score": price, "total": total, "grade": grade,
                    "verdict": verdict, "flags": flags,
                    "disqualified": disqualified})
    # qualified first by score desc, disqualified last
    out.sort(key=lambda r: (r["disqualified"], -r["total"], r["supplier"]))
    return out


def render(scored, today, weights):
    wd, wq, wp = weights
    lines = [f"Supplier scorecard  (today {today.isoformat()}, "
             f"weights delivery {wd:g} / quality {wq:g} / price {wp:g})",
             f"{'#':>2}  {'supplier':<14}{'material':<14}{'deliv':>6}{'qual':>6}"
             f"{'price':>6}{'total':>7}  grade  verdict / flags"]
    for i, r in enumerate(scored, 1):
        flag_txt = ("  [" + "; ".join(r["flags"]) + "]") if r["flags"] else ""
        lines.append(f"{i:>2}  {r['supplier']:<14}{r['material']:<14}"
                     f"{r['delivery']:>6.1f}{r['quality']:>6.1f}"
                     f"{r['price_score']:>6.1f}{r['total']:>7.1f}  "
                     f"{r['grade']:<5}  {r['verdict']}{flag_txt}")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Score medical 3D-printing material suppliers: "
                    "qualification gate + delivery/quality/price weighting.")
    p.add_argument("csv", nargs="?", help="supplier facts CSV (see --template)")
    p.add_argument("--template", action="store_true", help="print example CSV and exit")
    p.add_argument("--today", help="reference date YYYY-MM-DD (default: today)")
    p.add_argument("--weights", default="0.35,0.45,0.20",
                   help="delivery,quality,price weights summing to 1")
    p.add_argument("--expiry-warn-days", type=int, default=90,
                   help="warn when licence expires within N days (default 90)")
    p.add_argument("--out", help="also write ranking CSV to this path")
    p.add_argument("--json", action="store_true", help="JSON output")
    args = p.parse_args(argv)

    if args.template:
        print(TEMPLATE, end="")
        return 0
    if not args.csv:
        p.error("csv path required (or --template)")
    try:
        weights = tuple(float(x) for x in args.weights.split(","))
        if len(weights) != 3 or abs(sum(weights) - 1.0) > 1e-9 or min(weights) < 0:
            raise ValueError
    except ValueError:
        p.error("--weights must be three non-negative numbers summing to 1")
    today = parse_date(args.today) if args.today else date.today()

    with open(args.csv, encoding="utf-8-sig") as f:
        text = f.read()
    try:
        rows, warnings = load_rows(text)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    if not rows:
        print("error: no valid supplier rows", file=sys.stderr)
        return 2

    scored = score(rows, today, weights, args.expiry_warn_days)
    if args.json:
        print(json.dumps([{
            "supplier": r["supplier"], "material": r["material"],
            "delivery": round(r["delivery"], 1), "quality": round(r["quality"], 1),
            "price_score": round(r["price_score"], 1),
            "total": round(r["total"], 1), "grade": r["grade"],
            "verdict": r["verdict"], "flags": r["flags"],
        } for r in scored], ensure_ascii=False, indent=2))
    else:
        print(render(scored, today, weights))
    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["rank", "supplier", "material", "delivery", "quality",
                        "price_score", "total", "grade", "verdict", "flags"])
            for i, r in enumerate(scored, 1):
                w.writerow([i, r["supplier"], r["material"],
                            f"{r['delivery']:.1f}", f"{r['quality']:.1f}",
                            f"{r['price_score']:.1f}", f"{r['total']:.1f}",
                            r["grade"], r["verdict"], "; ".join(r["flags"])])
    return 0


if __name__ == "__main__":
    sys.exit(main())
