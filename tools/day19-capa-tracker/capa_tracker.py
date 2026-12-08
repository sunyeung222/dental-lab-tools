#!/usr/bin/env python3
"""CAPA register CSV -> overdue / due-soon / aging action list.

Under ISO 13485 a CAPA (corrective and preventive action) register is only
useful if someone regularly answers: what is overdue, what falls due soon,
which effectiveness checks are late, and how old is the open backlog? In a
spreadsheet those answers depend on whoever filters that day. This tool
reads the register CSV and produces the same action list every time, plus
data-quality warnings (duplicate IDs, missing owner/due date, impossible
dates) that audits love to find first.

CAPA 台账 CSV -> 逾期/临期/账龄行动清单。纯标准库。
"""
import argparse
import csv
import datetime
import json
import sys
from collections import Counter

REQUIRED = ["capa_id", "source", "description", "owner", "opened_date", "due_date", "status"]
OPTIONAL = ["effectiveness_due_date", "closed_date"]
CLOSED_STATUSES = {"closed", "close", "done", "completed"}
KNOWN_STATUSES = CLOSED_STATUSES | {"open", "in-progress", "in progress",
                                   "pending-effectiveness", "pending effectiveness"}


def parse_args(argv):
    p = argparse.ArgumentParser(
        description="Analyse a CAPA register CSV: overdue, due-soon, effectiveness "
                    "checks and aging, as of a given date.")
    p.add_argument("csv", nargs="?", help="CAPA register CSV (see --template for columns)")
    p.add_argument("--today", help="reference date YYYY-MM-DD (default: today); "
                                   "pin it for reproducible reports")
    p.add_argument("--window", type=int, default=14,
                   help="due-soon window in days (default %(default)s)")
    p.add_argument("--out", help="write the action list (overdue + due soon + "
                                 "effectiveness overdue) as CSV to this path")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON")
    p.add_argument("--template", action="store_true",
                   help="write a synthetic example register (to --out path, or stdout)")
    return p.parse_args(argv)


TEMPLATE_ROWS = [
    # capa_id, source, description, owner, opened, due, status, effectiveness_due, closed
    ["CAPA-2026-001", "internal-audit", "Thermoforming log missing film lot on 3 records",
     "production-lead", "2026-10-05", "2026-11-04", "in-progress", "", ""],
    ["CAPA-2026-002", "complaint", "Aligner edge roughness reported by clinic",
     "quality", "2026-11-20", "2026-12-20", "open", "", ""],
    ["CAPA-2026-003", "ncr", "Resin lot used past expiry date",
     "quality", "2026-09-01", "2026-10-01", "pending-effectiveness", "2026-11-15", ""],
    ["CAPA-2026-004", "internal-audit", "Laser-mark check character not verified at packing",
     "production-lead", "2026-08-10", "2026-09-09", "closed", "2026-10-09", "2026-09-05"],
    ["CAPA-2026-005", "supplier", "Film thickness CoA missing from delivery",
     "purchasing", "2026-12-01", "2026-12-15", "open", "", ""],
    ["CAPA-2026-006", "complaint", "Insole sizing label mismatch",
     "", "2026-11-28", "", "open", "", ""],
]


def write_template(out):
    fields = REQUIRED + OPTIONAL
    rows = [dict(zip(fields, r)) for r in TEMPLATE_ROWS]
    if out:
        with open(out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        print(f"template written to {out} ({len(rows)} synthetic CAPA rows; analyse with "
              f"--today 2026-12-08 to see overdue/due-soon/effectiveness flags)")
    else:
        w = csv.DictWriter(sys.stdout, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def parse_date(value):
    return datetime.date.fromisoformat(value.strip())


def load_register(path):
    """Return (rows, warnings). Rows keep parsed dates or None."""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError("empty CSV (no header row)")
        fields = [f.strip() for f in reader.fieldnames if f and f.strip()]
        missing = [c for c in REQUIRED if c not in fields]
        if missing:
            raise ValueError(f"missing required column(s): {', '.join(missing)} "
                             f"(see --template)")
        rows, warnings = [], []
        seen_ids = {}
        for lineno, raw in enumerate(reader, start=2):
            row = {c: (raw.get(c) or "").strip() for c in REQUIRED + OPTIONAL}
            row["line"] = lineno
            if not any(row[c] for c in REQUIRED):
                continue  # blank line
            cid = row["capa_id"] or f"(line {lineno})"
            if row["capa_id"] in seen_ids:
                warnings.append(f"line {lineno}: duplicate capa_id {row['capa_id']!r} "
                                f"(first on line {seen_ids[row['capa_id']]})")
            elif row["capa_id"]:
                seen_ids[row["capa_id"]] = lineno
            if not row["owner"]:
                warnings.append(f"line {lineno}: {cid} has no owner")
            status = row["status"].lower()
            row["is_closed"] = status in CLOSED_STATUSES
            if status not in KNOWN_STATUSES:
                warnings.append(f"line {lineno}: {cid} unknown status {row['status']!r}")
            for col in ("opened_date", "due_date", "effectiveness_due_date", "closed_date"):
                row[col + "_d"] = None
                if row[col]:
                    try:
                        row[col + "_d"] = parse_date(row[col])
                    except ValueError:
                        warnings.append(f"line {lineno}: {cid} bad {col} {row[col]!r} (want YYYY-MM-DD)")
            if not row["due_date"] and not row["is_closed"]:
                warnings.append(f"line {lineno}: {cid} open but has no due_date")
            if (row["opened_date_d"] and row["due_date_d"]
                    and row["due_date_d"] < row["opened_date_d"]):
                warnings.append(f"line {lineno}: {cid} due_date before opened_date")
            if row["is_closed"] and not row["closed_date"]:
                warnings.append(f"line {lineno}: {cid} closed but no closed_date")
            rows.append(row)
    if not rows:
        raise ValueError("no CAPA rows found")
    return rows, warnings


def analyse(rows, today, window):
    open_rows = [r for r in rows if not r["is_closed"]]
    overdue, due_soon, eff_overdue = [], [], []
    for r in open_rows:
        if r["due_date_d"]:
            delta = (r["due_date_d"] - today).days
            if delta < 0:
                overdue.append({**brief(r), "days_overdue": -delta})
            elif delta <= window:
                due_soon.append({**brief(r), "days_left": delta})
        if r["effectiveness_due_date_d"] and r["effectiveness_due_date_d"] < today:
            eff_overdue.append({**brief(r),
                                "days_overdue": (today - r["effectiveness_due_date_d"]).days})
    overdue.sort(key=lambda x: -x["days_overdue"])
    due_soon.sort(key=lambda x: x["days_left"])
    eff_overdue.sort(key=lambda x: -x["days_overdue"])
    aging = {"0-30": 0, "31-60": 0, "61-90": 0, ">90": 0, "unknown": 0}
    for r in open_rows:
        if not r["opened_date_d"]:
            aging["unknown"] += 1
            continue
        age = (today - r["opened_date_d"]).days
        if age <= 30:
            aging["0-30"] += 1
        elif age <= 60:
            aging["31-60"] += 1
        elif age <= 90:
            aging["61-90"] += 1
        else:
            aging[">90"] += 1
    return {
        "today": today.isoformat(),
        "window_days": window,
        "total": len(rows),
        "open": len(open_rows),
        "closed": len(rows) - len(open_rows),
        "by_status": dict(Counter(r["status"].lower() or "(blank)" for r in rows)),
        "by_source": dict(Counter(r["source"] or "(blank)" for r in rows)),
        "overdue": overdue,
        "due_soon": due_soon,
        "effectiveness_overdue": eff_overdue,
        "aging_open": aging,
    }


def brief(r):
    return {"capa_id": r["capa_id"], "source": r["source"], "owner": r["owner"],
            "opened_date": r["opened_date"], "due_date": r["due_date"],
            "status": r["status"], "description": r["description"]}


def print_report(result, warnings):
    print(f"as of {result['today']}: {result['total']} CAPA "
          f"({result['open']} open, {result['closed']} closed)")
    print("by status: " + ", ".join(f"{k}={v}" for k, v in sorted(result["by_status"].items())))
    print("by source: " + ", ".join(f"{k}={v}" for k, v in sorted(result["by_source"].items())))
    aging = result["aging_open"]
    print("open aging (days since opened): " +
          ", ".join(f"{k}: {v}" for k, v in aging.items() if v))
    if result["overdue"]:
        print(f"\nOVERDUE ({len(result['overdue'])}):")
        for r in result["overdue"]:
            print(f"  {r['capa_id']}  due {r['due_date']}  {r['days_overdue']}d overdue  "
                  f"owner={r['owner'] or '(none)'}  {r['description']}")
    if result["due_soon"]:
        print(f"\nDUE WITHIN {result['window_days']} DAYS ({len(result['due_soon'])}):")
        for r in result["due_soon"]:
            print(f"  {r['capa_id']}  due {r['due_date']}  {r['days_left']}d left  "
                  f"owner={r['owner'] or '(none)'}  {r['description']}")
    if result["effectiveness_overdue"]:
        print(f"\nEFFECTIVENESS CHECK OVERDUE ({len(result['effectiveness_overdue'])}):")
        for r in result["effectiveness_overdue"]:
            print(f"  {r['capa_id']}  {r['days_overdue']}d overdue  "
                  f"owner={r['owner'] or '(none)'}  {r['description']}")
    if not (result["overdue"] or result["due_soon"] or result["effectiveness_overdue"]):
        print("\nNo overdue or due-soon items. ")
    if warnings:
        print(f"\nDATA QUALITY WARNINGS ({len(warnings)}):")
        for w in warnings:
            print(f"  {w}")


def write_action_csv(result, out):
    fields = ["action", "capa_id", "due_date", "days", "owner", "source", "status", "description"]
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for action, items, day_key in (("overdue", result["overdue"], "days_overdue"),
                                       ("due-soon", result["due_soon"], "days_left"),
                                       ("effectiveness-overdue",
                                        result["effectiveness_overdue"], "days_overdue")):
            for r in items:
                w.writerow({"action": action, "capa_id": r["capa_id"],
                            "due_date": r["due_date"], "days": r[day_key],
                            "owner": r["owner"], "source": r["source"],
                            "status": r["status"], "description": r["description"]})
    print(f"action list written to {out}")


def main(argv=None):
    args = parse_args(argv)
    if args.template:
        write_template(args.out)
        return 0
    if not args.csv:
        print("error: register CSV required (or use --template)", file=sys.stderr)
        return 2
    if args.window < 0:
        print("error: --window must be >= 0", file=sys.stderr)
        return 2
    try:
        today = parse_date(args.today) if args.today else datetime.date.today()
    except ValueError:
        print(f"error: bad --today {args.today!r} (want YYYY-MM-DD)", file=sys.stderr)
        return 2
    try:
        rows, warnings = load_register(args.csv)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = analyse(rows, today, args.window)
    result["warnings"] = warnings
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print_report(result, warnings)
    if args.out:
        write_action_csv(result, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
