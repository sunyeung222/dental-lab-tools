#!/usr/bin/env python3
"""Expiry alert for aligner film / resin lots, with FEFO pick order.

Two expiry clocks run on production materials: the printed shelf-life
date, and the shorter in-use life once a resin bottle is opened. The
effective expiry is whichever comes first -- a bottle opened 60 days
ago with a 60-day in-use life is done even if the label says next year.
This tool bands every lot EXPIRED / CRITICAL (<=7 d) / WARNING (<=30 d)
/ OK, quarantines expired lots, and prints the FEFO (first-expiry,
first-out) pick order per material. Exit 1 if anything is expired or
within 7 days, so it can gate a morning material check.
"""
import argparse, csv, io, sys
from datetime import date, timedelta

SAMPLE = """material,lot,qty,unit,expiry,opened_date,opened_life_days
AlignFilm-0.75,LOT-F231,120,sheet,2026-12-20,,
AlignFilm-0.75,LOT-F245,300,sheet,2027-01-02,,
AlignFilm-0.75,LOT-F260,500,sheet,2027-06-30,,
ModelResin-Grey,LOT-R118,4,bottle,2027-08-31,2026-11-01,60
ModelResin-Grey,LOT-R125,6,bottle,2027-09-30,,
SurgicalGuideResin,LOT-G077,2,bottle,2027-01-20,,
"""
REQUIRED = ["material", "lot", "qty", "unit", "expiry",
            "opened_date", "opened_life_days"]


def parse_date(s, what):
    try:
        return date.fromisoformat((s or "").strip())
    except ValueError:
        raise ValueError(f"{what}: bad date {s!r} (want YYYY-MM-DD)")


def evaluate(rows, today):
    lots = []
    for row in rows:
        material = (row.get("material") or "").strip()
        lot = (row.get("lot") or "").strip()
        if not material or not lot:
            raise ValueError("row with empty material/lot")
        expiry = parse_date(row.get("expiry"), f"{material} {lot} expiry")
        opened_raw = (row.get("opened_date") or "").strip()
        life_raw = (row.get("opened_life_days") or "").strip()
        notes = []
        effective, basis = expiry, "label"
        if opened_raw and life_raw:
            opened = parse_date(opened_raw, f"{material} {lot} opened_date")
            try:
                life = int(life_raw)
            except ValueError:
                raise ValueError(f"{material} {lot}: opened_life_days "
                                 f"{life_raw!r} is not an integer")
            opened_expiry = opened + timedelta(days=life)
            if opened_expiry < expiry:
                effective, basis = opened_expiry, "opened-life"
                notes.append(f"opened {opened} + {life}d in-use life "
                             f"binds before label {expiry}")
        elif opened_raw or life_raw:
            notes.append("opened_date/opened_life_days incomplete: "
                         "in-use life not applied")
        days = (effective - today).days
        if days < 0:
            band = "EXPIRED"
        elif days <= 7:
            band = "CRITICAL"
        elif days <= 30:
            band = "WARNING"
        else:
            band = "OK"
        lots.append({"material": material, "lot": lot,
                     "qty": (row.get("qty") or "").strip(),
                     "unit": (row.get("unit") or "").strip(),
                     "expiry": expiry, "effective": effective,
                     "basis": basis, "days": days, "band": band,
                     "notes": notes})
    return lots


def main():
    p = argparse.ArgumentParser(
        description="Band film/resin lots by effective expiry (label vs "
                    "opened in-use life) and print FEFO pick order.")
    p.add_argument("--csv", help="inventory CSV: material,lot,qty,unit,expiry,"
                                 "opened_date,opened_life_days")
    p.add_argument("--sample", action="store_true",
                   help="check built-in synthetic inventory")
    p.add_argument("--today", help="reference date YYYY-MM-DD (default today)")
    p.add_argument("--out", help="write lot list with bands to this CSV")
    a = p.parse_args()
    try:
        today = parse_date(a.today, "--today") if a.today else date.today()
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.sample:
        text = SAMPLE
    elif a.csv:
        try:
            with open(a.csv, newline="", encoding="utf-8-sig") as f:
                text = f.read()
        except OSError as e:
            print(f"error: cannot read {a.csv}: {e}", file=sys.stderr)
            return 2
    else:
        p.print_help()
        return 2
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        print(f"error: CSV missing column(s): {', '.join(missing)}",
              file=sys.stderr)
        return 2
    try:
        lots = evaluate(list(reader), today)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    order = {"EXPIRED": 0, "CRITICAL": 1, "WARNING": 2, "OK": 3}
    lots.sort(key=lambda x: (order[x["band"]], x["effective"],
                             x["material"], x["lot"]))
    counts = {b: 0 for b in order}
    for x in lots:
        counts[x["band"]] += 1
        when = (f"expired {-x['days']}d ago" if x["days"] < 0
                else f"{x['days']}d left")
        line = (f"{x['band']:<8} {x['material']} {x['lot']} "
                f"qty={x['qty']}{x['unit']} effective={x['effective']} "
                f"({x['basis']}, {when})")
        if x["notes"]:
            line += " [" + "; ".join(x["notes"]) + "]"
        print(line)
    expired = [x for x in lots if x["band"] == "EXPIRED"]
    if expired:
        print("quarantine (do not use): " +
              ", ".join(f"{x['material']} {x['lot']}" for x in expired))
    print("FEFO pick order (usable lots, first-expiry first-out):")
    for material in sorted({x["material"] for x in lots}):
        usable = sorted((x for x in lots if x["material"] == material
                         and x["band"] != "EXPIRED"),
                        key=lambda x: (x["effective"], x["lot"]))
        if usable:
            print(f"  {material}: " + " -> ".join(
                f"{x['lot']} ({x['effective']})" for x in usable))
    print(f"summary: {len(lots)} lots, {counts['EXPIRED']} EXPIRED, "
          f"{counts['CRITICAL']} CRITICAL (<=7d), "
          f"{counts['WARNING']} WARNING (<=30d), {counts['OK']} OK "
          f"(as of {today})")
    if a.out:
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["material", "lot", "qty", "unit", "label_expiry",
                        "effective_expiry", "basis", "days_left", "band",
                        "notes"])
            for x in lots:
                w.writerow([x["material"], x["lot"], x["qty"], x["unit"],
                            x["expiry"], x["effective"], x["basis"],
                            x["days"], x["band"], "; ".join(x["notes"])])
    return 1 if counts["EXPIRED"] or counts["CRITICAL"] else 0


if __name__ == "__main__":
    sys.exit(main())
