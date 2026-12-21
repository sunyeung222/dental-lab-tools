#!/usr/bin/env python3
"""Orthotic-insole order completeness / consistency check.

Reads an insole order CSV (one row per foot) before design/print and flags
what would otherwise be discovered at the design desk or, worse, at
fitting: missing fields, implausible values, foot-length vs shoe-size
mismatch (a classic cm/inch or wrong-foot slip), heel/forefoot thickness
that does not taper, hardness outside the material's sane band, a pair
order missing one foot, and duplicate order+side rows. Each order gets
READY or HOLD with named reasons. Screening ranges are stated in the
output and are workshop sanity bands, not clinical prescriptions.

Pure standard library. Synthetic example data only.
"""
import argparse
import csv
import sys
from collections import Counter, defaultdict
from datetime import date

REQUIRED = ("order_id", "side", "foot_length_mm", "material",
            "thickness_heel_mm", "thickness_forefoot_mm")
# Sane workshop bands (screening only).
RANGES = {
    "foot_length_mm": (150.0, 330.0),
    "arch_height_mm": (5.0, 60.0),
    "heel_cup_mm": (5.0, 40.0),
    "thickness_heel_mm": (2.0, 25.0),
    "thickness_forefoot_mm": (1.0, 15.0),
    "hardness_shore_a": (20.0, 90.0),
}
# Material -> plausible Shore A band for printed/milled insole shells.
MATERIAL_HARDNESS = {
    "tpu": (60.0, 98.0), "pla": (70.0, 90.0), "pa12": (70.0, 90.0),
    "nylon": (70.0, 90.0), "eva": (25.0, 65.0), "pp": (60.0, 85.0),
    "resin": (50.0, 95.0),
}
SIDES = {"l": "L", "left": "L", "左": "L", "r": "R", "right": "R", "右": "R"}


def eu_from_foot_mm(mm):
    """Paris-point approximation: EU size ~ foot length in cm / 0.667 + 2
    (allowance). Screening only, +-1 size is normal between brands."""
    return mm / 10.0 / 0.6667 + 2.0


def parse_rows(path):
    rows, errors = [], []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError("empty CSV (no header row)")
        fields = {f.strip().lower(): f for f in reader.fieldnames if f}
        missing = [c for c in REQUIRED if c not in fields]
        if missing:
            raise ValueError("missing required column(s): " + ", ".join(missing))

        def get(row, name):
            key = fields.get(name)
            return (row.get(key) or "").strip() if key else ""

        for lineno, raw in enumerate(reader, start=2):
            if not any((v or "").strip() for v in raw.values()):
                continue
            row = {"lineno": lineno, "order_id": get(raw, "order_id"),
                   "side_raw": get(raw, "side"),
                   "material": get(raw, "material"),
                   "scan_file": get(raw, "scan_file"),
                   "due_date": get(raw, "due_date"),
                   "pair": get(raw, "pair").lower() in ("y", "yes", "1", "pair", "双")}
            for name in list(RANGES) + ["shoe_size_eu"]:
                v = get(raw, name)
                if not v:
                    row[name] = None
                else:
                    try:
                        row[name] = float(v)
                    except ValueError:
                        errors.append(f"line {lineno}: {name}={v!r} not a number")
                        row[name] = None
            row["side"] = SIDES.get(row["side_raw"].lower())
            rows.append(row)
    return rows, errors


def check_row(row, today):
    problems = []
    if not row["order_id"]:
        problems.append("missing order_id")
    if row["side"] is None:
        problems.append(f"side {row['side_raw']!r} not L/R")
    if not row["material"]:
        problems.append("missing material")
    for name, (lo, hi) in RANGES.items():
        v = row[name]
        if v is None:
            if name in REQUIRED:
                problems.append(f"missing {name}")
        elif not (lo <= v <= hi):
            hint = ""
            if name == "foot_length_mm" and v < 40:
                hint = " (looks like cm or inches, not mm)"
            problems.append(f"{name}={v:g} outside sane band {lo:g}-{hi:g}{hint}")
    fl, eu = row["foot_length_mm"], row["shoe_size_eu"]
    if fl and eu and 150 <= fl <= 330:
        expected = eu_from_foot_mm(fl)
        if abs(eu - expected) > 2.0:
            problems.append(
                f"shoe_size_eu={eu:g} vs foot_length {fl:g} mm "
                f"(expects ~EU {expected:.0f}) - wrong foot or unit slip?")
    heel, fore = row["thickness_heel_mm"], row["thickness_forefoot_mm"]
    if heel is not None and fore is not None and fore > heel:
        problems.append(f"forefoot thickness {fore:g} > heel {heel:g} mm "
                        f"(no taper - check swapped fields)")
    hard = row["hardness_shore_a"]
    band = MATERIAL_HARDNESS.get(row["material"].lower())
    if hard is not None and band and not (band[0] <= hard <= band[1]):
        problems.append(f"hardness {hard:g} Shore A outside {row['material']} "
                        f"band {band[0]:g}-{band[1]:g}")
    if row["due_date"]:
        try:
            due = date.fromisoformat(row["due_date"][:10])
            if due < today:
                problems.append(f"due_date {due} already past")
        except ValueError:
            problems.append(f"due_date {row['due_date']!r} not YYYY-MM-DD")
    return problems


def check_orders(rows, today):
    per_row = {id(r): check_row(r, today) for r in rows}
    by_order = defaultdict(list)
    for r in rows:
        by_order[r["order_id"]].append(r)
    order_problems = {}
    for oid, grp in by_order.items():
        probs = []
        sides = Counter(r["side"] for r in grp if r["side"])
        for side, n in sides.items():
            if n > 1:
                probs.append(f"duplicate {side} foot rows x{n}")
        if any(r["pair"] for r in grp) and set(sides) != {"L", "R"}:
            probs.append(f"pair order but only side(s) {sorted(sides)} present")
        if len(grp) == 2 and "L" in sides and "R" in sides:
            lens = [r["foot_length_mm"] for r in grp if r["foot_length_mm"]]
            if len(lens) == 2 and abs(lens[0] - lens[1]) > 15:
                probs.append(f"L/R foot length differs by "
                             f"{abs(lens[0] - lens[1]):.0f} mm (>15) - "
                             f"verify both scans belong to this order")
        order_problems[oid] = probs
    return per_row, order_problems


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Check orthotic-insole orders (CSV, one row per foot) "
                    "for completeness and consistency before design/print: "
                    "READY or HOLD per order with named reasons.")
    ap.add_argument("csv", help="order CSV: order_id,side,foot_length_mm,"
                                "material,thickness_heel_mm,"
                                "thickness_forefoot_mm[,shoe_size_eu,"
                                "arch_height_mm,heel_cup_mm,"
                                "hardness_shore_a,scan_file,due_date,pair]")
    ap.add_argument("--today", default=None,
                    help="reference date YYYY-MM-DD (default: today)")
    args = ap.parse_args(argv)
    try:
        today = date.fromisoformat(args.today) if args.today else date.today()
        rows, errors = parse_rows(args.csv)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not rows:
        print("error: no order rows", file=sys.stderr)
        return 2
    per_row, order_problems = check_orders(rows, today)
    orders = []
    seen = []
    for r in rows:
        if r["order_id"] not in seen:
            seen.append(r["order_id"])
    hold = 0
    for oid in seen:
        grp = [r for r in rows if r["order_id"] == oid]
        probs = list(order_problems.get(oid, []))
        for r in grp:
            probs += [f"{r['side'] or r['side_raw']}: {p}"
                      for p in per_row[id(r)]]
        status = "HOLD" if probs else "READY"
        hold += status == "HOLD"
        orders.append((oid, status, probs))
        print(f"{oid or '(no id)'}: {status} ({len(grp)} foot row(s))")
        for p in probs:
            print(f"  - {p}")
    for e in errors:
        print("WARNING: " + e)
    print(f"orders: {len(orders)}; READY {len(orders) - hold}; HOLD {hold}")
    print("note: ranges are workshop sanity bands, not clinical prescriptions")
    return 1 if hold or errors else 0


if __name__ == "__main__":
    sys.exit(main())
