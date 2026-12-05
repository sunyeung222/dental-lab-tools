#!/usr/bin/env python3
"""resin-batch-trace — Day 10 of dental-lab-tools.

Resin batch traceability register for a dental 3D-print shop.

Real pain point: every printed model, surgical guide or aligner base is
tied to the resin lot it was printed from. When a lot turns out bad —
a bad cure, a brittle batch, a supplier recall — the first question is
"which models were printed from this lot, and are any of them still in
production or already shipped?" The same register answers the daily
questions too: how much resin is left in each open bottle, which lot
expires soon, and whether an opened lot is still within its use window.
Without it, traceability is a paper notebook that nobody can search.

State is two CSV files:
  * lots register (--lots): lot_id, resin_type, supplier, received_date,
    open_date, expiry_date, initial_g, notes
  * usage log (--usage): date, job_id, model_no, lot_id, grams, operator

Commands:
  --add-lot     register a new resin lot
  --use         record resin consumption against a lot
  --report      per-lot traceability report (remaining grams, status,
                models printed) — status OK / LOW / EXPIRING / EXPIRED
  --template    write example lots + usage CSVs

Rules enforced (QMS basics, no silent exceptions):
  * usage against an unknown lot is rejected
  * usage exceeding the remaining grams is rejected
  * usage against an EXPIRED lot is rejected (expired resin must not be
    printed — quarantine the lot instead)
  * a lot is LOW when remaining grams fall below --low-threshold
    (default 100 g); EXPIRING when expiry is within --expiring-days
    (default 30 days); EXPIRED when today is past the expiry date

Dates are YYYY-MM-DD; "today" defaults to the real date and can be
overridden with --today for testing and for back-dated reports.

Usage:
    python3 resin_batch_trace.py --lots lots.csv --usage usage.csv --add-lot \\
        --lot RES-2026-1201-A --resin "Model Resin Grey" --supplier "ACME Resins" \\
        --received 2026-12-01 --opened 2026-12-02 --expiry 2027-06-01 --initial 1000
    python3 resin_batch_trace.py --lots lots.csv --usage usage.csv --use \\
        --lot RES-2026-1201-A --job J-1205-01 --model U2026120501 --grams 85
    python3 resin_batch_trace.py --lots lots.csv --usage usage.csv --report
    python3 resin_batch_trace.py --template --lots lots.csv --usage usage.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import date, timedelta
from pathlib import Path

LOT_COLUMNS = ["lot_id", "resin_type", "supplier", "received_date",
               "open_date", "expiry_date", "initial_g", "notes"]
USAGE_COLUMNS = ["date", "job_id", "model_no", "lot_id", "grams", "operator"]

DEFAULT_LOW_THRESHOLD_G = 100
DEFAULT_EXPIRING_DAYS = 30


def parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"cannot parse date {text!r}; expected YYYY-MM-DD")


def read_lots(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != LOT_COLUMNS:
            raise ValueError(
                f"{path}: expected header {LOT_COLUMNS}; got {reader.fieldnames}")
        rows = []
        for i, row in enumerate(reader, start=2):
            try:
                row["received_date"] = parse_date(row["received_date"])
                row["open_date"] = parse_date(row["open_date"])
                row["expiry_date"] = parse_date(row["expiry_date"])
                row["initial_g"] = float(row["initial_g"])
            except (KeyError, ValueError) as exc:
                raise ValueError(f"{path} line {i}: bad row {row}: {exc}")
            rows.append(row)
        return rows


def write_lots(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=LOT_COLUMNS)
        writer.writeheader()
        for row in rows:
            out = dict(row)
            for col in ("received_date", "open_date", "expiry_date"):
                out[col] = out[col].isoformat()
            out["initial_g"] = f"{row['initial_g']:g}"
            writer.writerow(out)


def read_usage(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != USAGE_COLUMNS:
            raise ValueError(
                f"{path}: expected header {USAGE_COLUMNS}; got {reader.fieldnames}")
        rows = []
        for i, row in enumerate(reader, start=2):
            try:
                row["date"] = parse_date(row["date"])
                row["grams"] = float(row["grams"])
            except (KeyError, ValueError) as exc:
                raise ValueError(f"{path} line {i}: bad row {row}: {exc}")
            rows.append(row)
        return rows


def write_usage(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=USAGE_COLUMNS)
        writer.writeheader()
        for row in rows:
            out = dict(row)
            out["date"] = out["date"].isoformat()
            out["grams"] = f"{row['grams']:g}"
            writer.writerow(out)


def lot_status(lot: dict, remaining: float, today: date,
               low_threshold: float, expiring_days: int) -> str:
    if today > lot["expiry_date"]:
        return "EXPIRED"
    flags = []
    if remaining < low_threshold:
        flags.append("LOW")
    if (lot["expiry_date"] - today).days <= expiring_days:
        flags.append("EXPIRING")
    return " + ".join(flags) if flags else "OK"


def do_add_lot(args) -> int:
    missing = [n for n, v in
               (("--lot", args.lot), ("--resin", args.resin),
                ("--supplier", args.supplier), ("--received", args.received),
                ("--opened", args.opened), ("--expiry", args.expiry),
                ("--initial", args.initial))
               if v is None]
    if missing:
        print(f"error: --add-lot needs {', '.join(missing)}", file=sys.stderr)
        return 1
    if args.initial <= 0:
        print(f"error: --initial must be positive, got {args.initial}",
              file=sys.stderr)
        return 1
    try:
        received = parse_date(args.received)
        opened = parse_date(args.opened)
        expiry = parse_date(args.expiry)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if opened < received:
        print("error: open date is before received date", file=sys.stderr)
        return 1
    if expiry <= opened:
        print("error: expiry date must be after open date", file=sys.stderr)
        return 1
    try:
        lots = read_lots(args.lots)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if any(l["lot_id"] == args.lot for l in lots):
        print(f"error: lot {args.lot!r} is already registered",
              file=sys.stderr)
        return 1
    lots.append({
        "lot_id": args.lot, "resin_type": args.resin,
        "supplier": args.supplier, "received_date": received,
        "open_date": opened, "expiry_date": expiry,
        "initial_g": args.initial, "notes": args.notes or "",
    })
    write_lots(args.lots, lots)
    print(f"registered lot {args.lot} ({args.resin}, {args.supplier}): "
          f"{args.initial:g} g, opened {opened.isoformat()}, "
          f"expires {expiry.isoformat()}")
    return 0


def do_use(args) -> int:
    missing = [n for n, v in
               (("--lot", args.lot), ("--job", args.job),
                ("--model", args.model), ("--grams", args.grams))
               if v is None]
    if missing:
        print(f"error: --use needs {', '.join(missing)}", file=sys.stderr)
        return 1
    if args.grams <= 0:
        print(f"error: --grams must be positive, got {args.grams}",
              file=sys.stderr)
        return 1
    today = parse_date(args.today) if args.today else date.today()
    try:
        lots = read_lots(args.lots)
        usage = read_usage(args.usage)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    lot = next((l for l in lots if l["lot_id"] == args.lot), None)
    if lot is None:
        print(f"error: lot {args.lot!r} is not registered", file=sys.stderr)
        return 1
    if today > lot["expiry_date"]:
        print(f"error: lot {args.lot} expired on "
              f"{lot['expiry_date'].isoformat()} — do not print with it; "
              f"quarantine the lot", file=sys.stderr)
        return 1
    used = sum(u["grams"] for u in usage if u["lot_id"] == args.lot)
    remaining = lot["initial_g"] - used
    if args.grams > remaining:
        print(f"error: only {remaining:g} g left in lot {args.lot}, "
              f"cannot use {args.grams:g} g", file=sys.stderr)
        return 1
    usage.append({
        "date": today, "job_id": args.job, "model_no": args.model,
        "lot_id": args.lot, "grams": args.grams,
        "operator": args.operator or "",
    })
    write_usage(args.usage, usage)
    print(f"recorded {args.grams:g} g from lot {args.lot} for job {args.job} "
          f"(model {args.model}); {remaining - args.grams:g} g left")
    return 0


def do_report(args) -> int:
    today = parse_date(args.today) if args.today else date.today()
    try:
        lots = read_lots(args.lots)
        usage = read_usage(args.usage)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if not lots:
        print(f"no lots registered ({args.lots})")
        return 0
    print(f"resin batch traceability report — {today.isoformat()} "
          f"(LOW below {args.low_threshold:g} g, "
          f"EXPIRING within {args.expiring_days} days):")
    print(f"{'lot':<18} {'resin':<22} {'expiry':<11} {'used g':>7} "
          f"{'left g':>7}  status   models")
    problems = []
    for lot in sorted(lots, key=lambda l: l["expiry_date"]):
        lot_usage = [u for u in usage if u["lot_id"] == lot["lot_id"]]
        used = sum(u["grams"] for u in lot_usage)
        remaining = lot["initial_g"] - used
        status = lot_status(lot, remaining, today,
                            args.low_threshold, args.expiring_days)
        if status != "OK":
            problems.append(lot["lot_id"])
        models = ", ".join(sorted({u["model_no"] for u in lot_usage})) or "-"
        print(f"{lot['lot_id']:<18} {lot['resin_type']:<22} "
              f"{lot['expiry_date'].isoformat():<11} {used:>7.0f} "
              f"{remaining:>7.0f}  {status:<8} {models}")
    if problems:
        print(f"ATTENTION: {len(problems)} lot(s) need action: "
              f"{', '.join(problems)}")
    return 0


def do_template(args) -> int:
    lots = [{
        "lot_id": "RES-2026-1201-A", "resin_type": "Model Resin Grey",
        "supplier": "ACME Resins", "received_date": date(2026, 12, 1),
        "open_date": date(2026, 12, 2), "expiry_date": date(2027, 6, 1),
        "initial_g": 1000.0, "notes": "",
    }, {
        "lot_id": "RES-2026-1120-B", "resin_type": "Surgical Guide Resin",
        "supplier": "ACME Resins", "received_date": date(2026, 11, 20),
        "open_date": date(2026, 11, 21), "expiry_date": date(2026, 12, 20),
        "initial_g": 500.0, "notes": "guide jobs only",
    }]
    usage = [{
        "date": date(2026, 12, 3), "job_id": "J-1203-01",
        "model_no": "U2026120301", "lot_id": "RES-2026-1201-A",
        "grams": 120.0, "operator": "Yang Sen",
    }, {
        "date": date(2026, 12, 4), "job_id": "J-1204-02",
        "model_no": "U2026120405", "lot_id": "RES-2026-1120-B",
        "grams": 95.0, "operator": "Yang Sen",
    }]
    write_lots(args.lots, lots)
    write_usage(args.usage, usage)
    print(f"templates written to {args.lots} and {args.usage}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Resin batch traceability: register lots, record "
                    "consumption per job/model, report remaining stock, "
                    "expiry and which models each lot produced.")
    parser.add_argument("--lots", type=Path, default=Path("resin-lots.csv"),
                        help="lots register CSV (default resin-lots.csv)")
    parser.add_argument("--usage", type=Path, default=Path("resin-usage.csv"),
                        help="usage log CSV (default resin-usage.csv)")
    parser.add_argument("--add-lot", action="store_true",
                        help="register a new resin lot")
    parser.add_argument("--lot", help="lot id, e.g. RES-2026-1201-A")
    parser.add_argument("--resin", help="resin type/name")
    parser.add_argument("--supplier", help="resin supplier")
    parser.add_argument("--received", help="received date YYYY-MM-DD")
    parser.add_argument("--opened", help="open date YYYY-MM-DD")
    parser.add_argument("--expiry", help="expiry date YYYY-MM-DD")
    parser.add_argument("--initial", type=float,
                        help="initial quantity in grams")
    parser.add_argument("--notes", default="", help="notes")
    parser.add_argument("--use", action="store_true",
                        help="record resin consumption against a lot")
    parser.add_argument("--job", help="print job id, e.g. J-1205-01")
    parser.add_argument("--model", help="model / case number")
    parser.add_argument("--grams", type=float,
                        help="grams consumed")
    parser.add_argument("--operator", default="", help="operator name")
    parser.add_argument("--report", action="store_true",
                        help="show the traceability report")
    parser.add_argument("--today", help="date to evaluate as today "
                                        "(YYYY-MM-DD), for testing")
    parser.add_argument("--low-threshold", type=float,
                        default=DEFAULT_LOW_THRESHOLD_G,
                        help=f"remaining grams below which a lot is LOW "
                             f"(default {DEFAULT_LOW_THRESHOLD_G:g})")
    parser.add_argument("--expiring-days", type=int,
                        default=DEFAULT_EXPIRING_DAYS,
                        help=f"days to expiry within which a lot is "
                             f"EXPIRING (default {DEFAULT_EXPIRING_DAYS})")
    parser.add_argument("--template", action="store_true",
                        help="write example lots + usage CSVs and exit")
    args = parser.parse_args(argv)

    if args.template:
        return do_template(args)
    if args.add_lot:
        return do_add_lot(args)
    if args.use:
        return do_use(args)
    if args.report:
        return do_report(args)
    parser.error("give one of --add-lot, --use, --report or --template")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
