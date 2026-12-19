#!/usr/bin/env python3
"""Implant / fixture spec-matrix builder from an inventory CSV.

Turns a flat stock list (system, diameter, length, platform, quantity)
into a diameter x length matrix per system+platform, so a planner can see
at a glance which size combinations actually exist in stock, which are
holes (never stocked / not offered), which are duplicated in the ledger,
and which are low or expired.  Screening aid only: it never recommends a
clinical size; selection stays with the treating clinician and the
manufacturer's catalogue / instructions for use.
"""
import argparse
import csv
import io
import sys
from collections import defaultdict
from datetime import date

SAMPLE = """sku,system,diameter_mm,length_mm,platform,connection,quantity,expiry
IMP-3308NP,DemoSystem,3.3,8,NP,internal-hex,4,2027-06-30
IMP-3310NP,DemoSystem,3.3,10,NP,internal-hex,2,2027-06-30
IMP-4108RP,DemoSystem,4.1,8,RP,internal-hex,6,2027-03-31
IMP-4110RP,DemoSystem,4.1,10,RP,internal-hex,1,2026-12-01
IMP-4112RP,DemoSystem,4.1,12,RP,internal-hex,5,2027-09-30
IMP-4810RP,DemoSystem,4.8,10,RP,internal-hex,3,2027-09-30
IMP-4812RP,DemoSystem,4.8,12,RP,internal-hex,0,2027-09-30
IMP-4110RP,DemoSystem,4.1,10,RP,internal-hex,2,2027-03-31
"""


def parse_rows(text):
    rows, warnings = [], []
    reader = csv.DictReader(io.StringIO(text))
    required = {"system", "diameter_mm", "length_mm", "platform", "quantity"}
    if reader.fieldnames is None or not required.issubset(
            { (f or "").strip() for f in reader.fieldnames }):
        raise ValueError(
            "CSV must have columns: system,diameter_mm,length_mm,platform,quantity"
            " (sku,connection,expiry optional)")
    for lineno, raw in enumerate(reader, start=2):
        r = { (k or "").strip(): (v or "").strip() for k, v in raw.items() }
        if not any(r.values()):
            continue
        try:
            d, length = float(r["diameter_mm"]), float(r["length_mm"])
            qty = int(float(r["quantity"]))
        except ValueError:
            warnings.append(f"line {lineno}: non-numeric diameter/length/quantity, skipped")
            continue
        if not r["system"] or not r["platform"]:
            warnings.append(f"line {lineno}: missing system/platform, skipped")
            continue
        if not (2.0 <= d <= 8.0) or not (4.0 <= length <= 25.0):
            warnings.append(
                f"line {lineno}: diameter {d} / length {length} mm outside plausible "
                "fixture range (2-8 x 4-25 mm), skipped - check units")
            continue
        if qty < 0:
            warnings.append(f"line {lineno}: negative quantity {qty}, skipped")
            continue
        expiry = None
        if r.get("expiry"):
            try:
                expiry = date.fromisoformat(r["expiry"])
            except ValueError:
                warnings.append(f"line {lineno}: expiry {r['expiry']!r} not YYYY-MM-DD, ignored")
        rows.append(dict(sku=r.get("sku", ""), system=r["system"], diameter=d,
                         length=length, platform=r["platform"],
                         connection=r.get("connection", ""), quantity=qty,
                         expiry=expiry, line=lineno))
    return rows, warnings


def analyse(rows, low_stock, today):
    groups = defaultdict(list)
    for r in rows:
        groups[(r["system"], r["platform"])].append(r)
    report = []
    for (system, platform), items in sorted(groups.items()):
        diameters = sorted({r["diameter"] for r in items})
        lengths = sorted({r["length"] for r in items})
        cell = {}
        dupes = []
        for r in items:
            key = (r["diameter"], r["length"])
            if key in cell:
                dupes.append((key, cell[key], r))
                # merge quantities for display but keep the duplicate flag
                cell[key] = dict(cell[key], quantity=cell[key]["quantity"] + r["quantity"])
            else:
                cell[key] = r
        holes = [(d, l) for d in diameters for l in lengths if (d, l) not in cell]
        low = [r for r in cell.values() if 0 < r["quantity"] <= low_stock]
        zero = [r for r in cell.values() if r["quantity"] == 0]
        expired = [r for r in items if r["expiry"] and r["expiry"] < today]
        report.append(dict(system=system, platform=platform, diameters=diameters,
                           lengths=lengths, cell=cell, holes=holes, dupes=dupes,
                           low=low, zero=zero, expired=expired,
                           skus=len(cell), units=sum(r["quantity"] for r in cell.values())))
    return report


def fmt_num(x):
    return f"{x:g}"


def render(report, low_stock):
    out = []
    for g in report:
        out.append(f"== {g['system']} / platform {g['platform']}: "
                   f"{g['skus']} size combinations, {g['units']} units in stock")
        header = "diam\\len | " + " | ".join(f"{fmt_num(l):>6}" for l in g["lengths"])
        out.append(header)
        for d in g["diameters"]:
            cells = []
            for l in g["lengths"]:
                r = g["cell"].get((d, l))
                cells.append(f"{r['quantity']:>6}" if r else "     .")
            out.append(f"{fmt_num(d):>8} | " + " | ".join(cells))
        if g["holes"]:
            out.append("  holes (no such combination in list): " +
                       ", ".join(f"{fmt_num(d)}x{fmt_num(l)}" for d, l in g["holes"]))
        for (d, l), first, again in g["dupes"]:
            out.append(f"  DUPLICATE {fmt_num(d)}x{fmt_num(l)}: lines {first['line']} and "
                       f"{again['line']} (sku {again['sku'] or '?'}) - quantities merged "
                       "for display; fix the ledger")
        for r in sorted(g["zero"], key=lambda r: (r["diameter"], r["length"])):
            out.append(f"  OUT OF STOCK {fmt_num(r['diameter'])}x{fmt_num(r['length'])}"
                       f" ({r['sku'] or 'no sku'})")
        for r in sorted(g["low"], key=lambda r: (r["diameter"], r["length"])):
            out.append(f"  LOW STOCK {fmt_num(r['diameter'])}x{fmt_num(r['length'])}: "
                       f"{r['quantity']} left (<= {low_stock})")
        for r in g["expired"]:
            out.append(f"  EXPIRED {r['sku'] or '?'} {fmt_num(r['diameter'])}x"
                       f"{fmt_num(r['length'])} expired {r['expiry']} qty {r['quantity']}")
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Implant/fixture diameter x length spec matrix from an inventory CSV: "
                    "holes, duplicates, low/zero stock and expired lots per system+platform.")
    p.add_argument("csv", nargs="?", help="inventory CSV path, or - for stdin")
    p.add_argument("--low-stock", type=int, default=2,
                   help="flag combinations with 1..N units left (default 2)")
    p.add_argument("--today", help="reference date YYYY-MM-DD for expiry (default: today)")
    p.add_argument("--csv-out", help="also write one row per combination to this CSV")
    p.add_argument("--sample", action="store_true", help="print a synthetic sample CSV and exit")
    args = p.parse_args(argv)
    if args.sample:
        sys.stdout.write(SAMPLE)
        return 0
    if not args.csv:
        p.error("give an inventory CSV (or --sample)")
    if args.low_stock < 0:
        p.error("--low-stock must be >= 0")
    try:
        today = date.fromisoformat(args.today) if args.today else date.today()
        text = sys.stdin.read() if args.csv == "-" else open(
            args.csv, encoding="utf-8-sig").read()
        rows, warnings = parse_rows(text)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    if not rows:
        print("error: no valid inventory rows", file=sys.stderr)
        return 2
    report = analyse(rows, args.low_stock, today)
    print(render(report, args.low_stock))
    problems = sum(len(g["dupes"]) + len(g["zero"]) + len(g["expired"]) for g in report)
    print(f"overall: {len(report)} system/platform group(s), "
          f"{sum(g['skus'] for g in report)} combinations, "
          f"{sum(g['units'] for g in report)} units; "
          f"{sum(len(g['holes']) for g in report)} holes, "
          f"{sum(len(g['low']) for g in report)} low-stock, {problems} problem(s) "
          "(duplicate/out-of-stock/expired)")
    if args.csv_out:
        with open(args.csv_out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["system", "platform", "diameter_mm", "length_mm", "quantity", "status"])
            for g in report:
                for d in g["diameters"]:
                    for l in g["lengths"]:
                        r = g["cell"].get((d, l))
                        status = ("hole" if r is None else
                                  "out_of_stock" if r["quantity"] == 0 else
                                  "low_stock" if r["quantity"] <= args.low_stock else "ok")
                        w.writerow([g["system"], g["platform"], fmt_num(d), fmt_num(l),
                                    r["quantity"] if r else "", status])
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
