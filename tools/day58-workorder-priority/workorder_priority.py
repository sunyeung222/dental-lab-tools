#!/usr/bin/env python3
"""Work-order priority queue for a dental / 3D-print lab.

Reads open work orders from CSV, ranks them into today's do-first list
(overdue first, then rush and due-date urgency, with later production
stages weighted up because they are closest to shipping), and marks each
job TODAY or OVERFLOW against the shift's available hours.

Pure Python standard library. Synthetic example data only.
"""
import argparse
import csv
import sys
from datetime import date, datetime

# Canonical production pipeline. Later = closer to ship = weighted up:
# finishing a job already at pack frees the bench and ships today, while
# a job still at design cannot ship today however early it starts.
STAGES = ["design", "print", "postprocess", "thermoform",
          "polish", "qc", "pack", "ship"]
STAGE_ALIASES = {
    "layout": "design", "nesting": "design", "cad": "design",
    "printing": "print", "printed": "print",
    "wash": "postprocess", "cure": "postprocess", "curing": "postprocess",
    "washing": "postprocess", "support-removal": "postprocess",
    "thermoforming": "thermoform", "forming": "thermoform",
    "polishing": "polish", "finish": "polish", "finishing": "polish",
    "trim": "polish", "trimming": "polish", "cutting": "polish",
    "quality": "qc", "inspection": "qc", "check": "qc",
    "packing": "pack", "package": "pack", "packaging": "pack",
    "shipping": "ship", "dispatch": "ship", "ready-to-ship": "ship",
}
EXCLUDED = {"completed", "complete", "done", "shipped", "cancelled",
            "canceled", "closed"}
RUSH_TRUE = {"yes", "y", "true", "1", "rush", "urgent", "expedite"}
RUSH_FALSE = {"no", "n", "false", "0", "", "normal", "standard"}

SAMPLE = """order_id,device,due_date,stage,rush,est_hours,status,note
WO-2601,clear aligner set (12),2026-12-16,polish,no,1.5,open,2 days overdue
WO-2602,surgical guide,2026-12-18,qc,yes,0.8,open,surgery booked tomorrow
WO-2603,orthotic insole pair,2026-12-18,print,no,2.0,open,
WO-2604,study model pair,2026-12-19,pack,no,0.4,open,almost out the door
WO-2605,clear aligner set (20),2026-12-21,design,no,3.0,open,
WO-2606,denture base try-in,2026-12-20,thermoform,yes,1.2,open,clinic asked to expedite
WO-2607,retainer,2026-12-17,ship,no,0.3,shipped,already left
WO-2608,implant model,2026-12-23,print,no,2.5,cancelled,case withdrawn
"""


def parse_date(text):
    text = (text or "").strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def norm_stage(raw):
    """Return (canonical_stage, index) or (raw_lower, -1) if unknown."""
    s = (raw or "").strip().lower().replace("_", "-").replace(" ", "-")
    s = STAGE_ALIASES.get(s, s)
    if s in STAGES:
        return s, STAGES.index(s)
    return s, -1


def priority_score(days_to_due, rush, stage_index):
    """Transparent additive score; every term is printed as a reason.

    overdue : 100 + 5/day overdue (capped at +150) -> always on top
    rush    : +40
    due soon: +30 today, -5 per day out, zero from 6 days out
    stage   : +2 per pipeline step already reached (ship-ready = +14)
    """
    score = 0
    if days_to_due < 0:
        score += 100 + min(-days_to_due, 30) * 5
    else:
        score += max(0, 30 - days_to_due * 5)
    if rush:
        score += 40
    if stage_index >= 0:
        score += stage_index * 2
    return score


def reasons_for(days_to_due, rush, stage, stage_index):
    out = []
    if days_to_due < 0:
        out.append(f"OVERDUE {-days_to_due}d")
    elif days_to_due == 0:
        out.append("DUE-TODAY")
    elif days_to_due <= 6:
        out.append(f"due-in-{days_to_due}d")
    if rush:
        out.append("RUSH")
    if stage_index >= 0:
        left = len(STAGES) - 1 - stage_index
        out.append(f"{stage} ({left} stage(s) to ship)")
    else:
        out.append(f"stage?{stage}")
    return "; ".join(out)


def load_orders(path, today, warn):
    """Return (open_orders, excluded_count, bad_count)."""
    orders, excluded, bad, seen_ids = [], 0, 0, set()
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            warn("empty file: no header row")
            return orders, excluded, bad
        fields = {(f or "").strip().lower(): f for f in reader.fieldnames}

        def cell(row, name, default=""):
            key = fields.get(name)
            return (row.get(key) or default).strip() if key else default

        for lineno, row in enumerate(reader, start=2):
            if not any((v or "").strip() for v in row.values()):
                continue  # blank line, not a bad row
            order_id = cell(row, "order_id")
            status = cell(row, "status").lower()
            stage_raw = cell(row, "stage")
            if status in EXCLUDED or stage_raw.strip().lower() in EXCLUDED:
                excluded += 1
                continue
            due = parse_date(cell(row, "due_date"))
            try:
                est = float(cell(row, "est_hours"))
            except ValueError:
                est = None
            if not order_id or due is None or est is None or est < 0:
                bad += 1
                warn(f"line {lineno}: skipped bad row "
                     f"(order_id={order_id!r} due_date={cell(row, 'due_date')!r} "
                     f"est_hours={cell(row, 'est_hours')!r})")
                continue
            if order_id in seen_ids:
                warn(f"line {lineno}: duplicate order_id {order_id!r}, kept both")
            seen_ids.add(order_id)
            rush_raw = cell(row, "rush").lower()
            if rush_raw in RUSH_TRUE:
                rush = True
            elif rush_raw in RUSH_FALSE:
                rush = False
            else:
                warn(f"line {lineno}: unknown rush value {rush_raw!r} "
                     f"for {order_id}, treated as not rush")
                rush = False
            stage, stage_index = norm_stage(stage_raw)
            if stage_index < 0:
                warn(f"line {lineno}: unknown stage {stage_raw!r} for "
                     f"{order_id}, kept with no stage weighting")
            days = (due - today).days
            orders.append({
                "order_id": order_id,
                "device": cell(row, "device") or "-",
                "due_date": due,
                "days_to_due": days,
                "stage": stage,
                "stage_index": stage_index,
                "rush": rush,
                "est_hours": est,
                "note": cell(row, "note"),
                "row": lineno,
                "score": priority_score(days, rush, stage_index),
                "reasons": reasons_for(days, rush, stage, stage_index),
            })
    return orders, excluded, bad


def rank_orders(orders, capacity_hours):
    """Sort deterministically and greedily fit jobs into today's capacity.

    A job that does not fit the remaining hours is OVERFLOW and does not
    consume capacity, so a smaller later job can still be pulled into
    today; the overflow job itself needs overtime, a split, or tomorrow.
    """
    ranked = sorted(orders, key=lambda o: (
        -o["score"], o["due_date"], not o["rush"],
        -o["stage_index"], o["est_hours"], o["order_id"], o["row"]))
    remaining = capacity_hours
    cum = 0.0
    for i, o in enumerate(ranked, start=1):
        o["rank"] = i
        if o["est_hours"] <= remaining + 1e-9:
            o["plan"] = "TODAY"
            remaining -= o["est_hours"]
            cum += o["est_hours"]
        else:
            o["plan"] = "OVERFLOW"
        o["cum_scheduled_hours"] = round(cum, 3)
    return ranked


def fmt_hours(x):
    return f"{x:g}"


def print_table(ranked, today, capacity_hours, excluded, bad, top=None):
    shown = ranked[:top] if top else ranked
    print(f"work-order priority for {today.isoformat()} "
          f"(shift capacity {fmt_hours(capacity_hours)} h)")
    print(f"{'#':>3}  {'plan':<8} {'order':<10} {'due':<11} {'days':>4}  "
          f"{'stage':<12} {'rush':<4} {'est_h':>5} {'cum_h':>5}  "
          f"{'score':>5}  device / why")
    for o in shown:
        print(f"{o['rank']:>3}  {o['plan']:<8} {o['order_id']:<10} "
              f"{o['due_date'].isoformat():<11} {o['days_to_due']:>4}  "
              f"{o['stage']:<12} {'RUSH' if o['rush'] else '-':<4} "
              f"{o['est_hours']:>5g} {o['cum_scheduled_hours']:>5g}  "
              f"{o['score']:>5}  {o['device']} -- {o['reasons']}"
              + (f" ({o['note']})" if o["note"] else ""))
    today_jobs = [o for o in ranked if o["plan"] == "TODAY"]
    overflow = [o for o in ranked if o["plan"] == "OVERFLOW"]
    overdue = [o for o in ranked if o["days_to_due"] < 0]
    scheduled = sum(o["est_hours"] for o in today_jobs)
    print(f"{len(ranked)} open orders: {len(today_jobs)} fit today "
          f"({fmt_hours(round(scheduled, 3))} h of "
          f"{fmt_hours(capacity_hours)} h), {len(overflow)} overflow "
          f"({fmt_hours(round(sum(o['est_hours'] for o in overflow), 3))} h), "
          f"{len(overdue)} overdue; {excluded} completed/shipped/cancelled "
          f"excluded, {bad} bad rows skipped")
    if top and len(ranked) > top:
        print(f"(showing top {top} of {len(ranked)}; summary counts all)")


def write_csv(ranked, path):
    cols = ["rank", "plan", "order_id", "device", "due_date", "days_to_due",
            "stage", "rush", "est_hours", "cum_scheduled_hours",
            "priority_score", "reasons", "note"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for o in ranked:
            w.writerow([o["rank"], o["plan"], o["order_id"], o["device"],
                        o["due_date"].isoformat(), o["days_to_due"],
                        o["stage"], "yes" if o["rush"] else "no",
                        fmt_hours(o["est_hours"]),
                        fmt_hours(o["cum_scheduled_hours"]), o["score"],
                        o["reasons"], o["note"]])


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Rank dental/3D-print lab work orders into today's "
                    "do-first list: overdue first, then rush and due-date "
                    "urgency, later production stages weighted up, with "
                    "cumulative hours checked against shift capacity.")
    p.add_argument("csv_file", nargs="?",
                   help="work-order CSV: order_id,device,due_date,stage,"
                        "rush,est_hours[,status,note]")
    p.add_argument("--sample", action="store_true",
                   help="print a synthetic sample CSV and exit")
    p.add_argument("--today", metavar="YYYY-MM-DD",
                   help="reference date (default: today)")
    p.add_argument("--capacity-hours", type=float, default=8.0, metavar="H",
                   help="shift hours available today (default: 8)")
    p.add_argument("--top", type=int, metavar="N",
                   help="only display the first N ranked orders")
    p.add_argument("--out", metavar="CSV",
                   help="also write the full ranked list to this CSV")
    args = p.parse_args(argv)

    if args.sample:
        sys.stdout.write(SAMPLE)
        return 0
    if not args.csv_file:
        p.error("csv_file is required (or use --sample)")
    if args.capacity_hours < 0:
        p.error("--capacity-hours must be >= 0")
    if args.top is not None and args.top < 1:
        p.error("--top must be >= 1")
    today = parse_date(args.today) if args.today else date.today()
    if today is None:
        p.error(f"--today is not a valid date: {args.today!r}")

    def warn(msg):
        print(f"warning: {msg}", file=sys.stderr)

    try:
        orders, excluded, bad = load_orders(args.csv_file, today, warn)
    except OSError as exc:
        print(f"error: cannot read {args.csv_file}: {exc}", file=sys.stderr)
        return 2
    ranked = rank_orders(orders, args.capacity_hours)
    print_table(ranked, today, args.capacity_hours, excluded, bad, args.top)
    if args.out:
        try:
            write_csv(ranked, args.out)
        except OSError as exc:
            print(f"error: cannot write {args.out}: {exc}", file=sys.stderr)
            return 2
        print(f"wrote {args.out}")
    # Exit 1 when anything open is already overdue: scriptable morning alarm.
    return 1 if any(o["days_to_due"] < 0 for o in ranked) else 0


if __name__ == "__main__":
    sys.exit(main())
