#!/usr/bin/env python3
"""postcure-timer — Day 09 of dental-lab-tools.

Post-cure batch timer and due list for 3D-printed parts.

Real pain point: after printing, resin parts must post-cure under UV for
a set time (typically 10–60 minutes depending on resin and part size).
Cure too short and the part stays under-cured and weak; leave it in the
cure station too long and it over-cures and turns brittle. With several
printers feeding one cure station, batches queue up and the operator
loses track of which batch went in when and which one is overdue to come
out. One command adds a batch, one command shows the live due list.

State is a small CSV file (the cure queue). Each row: batch_id, model,
resin, cure_start (ISO local time, e.g. 2026-12-05T19:30), duration_min,
operator, notes. Status is computed against "now" (or --now, for testing
and for checking a past/future moment):

  CURING   now < cure end
  READY    cure end <= now <= cure end + grace (default grace 30 min)
  OVERDUE  now > cure end + grace — take it out, it is over-curing

Usage:
    python3 postcure_timer.py --queue queue.csv --add --batch B-1205-03 \\
        --model U2026120507 --resin "Model Resin Grey" --start 2026-12-05T19:30 \\
        --duration 30 --operator "sunyeung222"
    python3 postcure_timer.py --queue queue.csv --status
    python3 postcure_timer.py --queue queue.csv --status --now 2026-12-05T20:05
    python3 postcure_timer.py --queue queue.csv --collect B-1205-03
    python3 postcure_timer.py --template --out queue-template.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timedelta
from pathlib import Path

COLUMNS = ["batch_id", "model", "resin", "cure_start", "duration_min",
           "operator", "notes"]
DEFAULT_GRACE_MIN = 30


def parse_time(text: str) -> datetime:
    """Parse an ISO local datetime; accepts 'YYYY-MM-DDTHH:MM' or with seconds."""
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ValueError(
        f"cannot parse time {text!r}; expected ISO local time like "
        f"2026-12-05T19:30")


def fmt_time(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M")


def read_queue(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError(
                f"{path}: expected header {COLUMNS}; got {reader.fieldnames}")
        rows = []
        for i, row in enumerate(reader, start=2):
            try:
                row["cure_start_dt"] = parse_time(row["cure_start"])
                row["duration_min"] = int(row["duration_min"])
            except (KeyError, ValueError) as exc:
                raise ValueError(f"{path} line {i}: bad row {row}: {exc}")
            rows.append(row)
        return rows


def write_queue(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({c: row[c] for c in COLUMNS})


def status_of(row: dict, now: datetime, grace_min: int) -> tuple[str, int]:
    """Return (status, minutes) — minutes remaining if CURING, minutes
    since cure end if READY/OVERDUE."""
    end = row["cure_start_dt"] + timedelta(minutes=row["duration_min"])
    delta = int((end - now).total_seconds() // 60)
    if delta > 0:
        return "CURING", delta
    overdue = -delta
    if overdue <= grace_min:
        return "READY", overdue
    return "OVERDUE", overdue


def do_add(args) -> int:
    if args.batch is None or args.model is None or args.resin is None \
            or args.start is None or args.duration is None:
        print("error: --add needs --batch, --model, --resin, --start and "
              "--duration", file=sys.stderr)
        return 1
    if args.duration <= 0:
        print(f"error: --duration must be positive, got {args.duration}",
              file=sys.stderr)
        return 1
    try:
        start = parse_time(args.start)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    try:
        rows = read_queue(args.queue)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if any(r["batch_id"] == args.batch for r in rows):
        print(f"error: batch {args.batch!r} is already in the queue",
              file=sys.stderr)
        return 1
    rows.append({
        "batch_id": args.batch, "model": args.model, "resin": args.resin,
        "cure_start": fmt_time(start), "duration_min": str(args.duration),
        "operator": args.operator or "", "notes": args.notes or "",
        "cure_start_dt": start,
    })
    write_queue(args.queue, rows)
    end = start + timedelta(minutes=args.duration)
    print(f"added {args.batch} ({args.model}, {args.resin}): cure "
          f"{fmt_time(start)}–{fmt_time(end)} ({args.duration} min)")
    return 0


def do_status(args) -> int:
    try:
        rows = read_queue(args.queue)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    now = parse_time(args.now) if args.now else datetime.now()
    if not rows:
        print(f"queue is empty ({args.queue})")
        return 0
    rows.sort(key=lambda r: r["cure_start_dt"]
              + timedelta(minutes=r["duration_min"]))
    print(f"post-cure queue at {fmt_time(now)} "
          f"(grace {args.grace} min after cure end):")
    print(f"{'batch':<12} {'model':<14} {'cure end':<17} {'status':<8} "
          f"{'min':>5}  resin")
    for row in rows:
        end = row["cure_start_dt"] + timedelta(minutes=row["duration_min"])
        status, minutes = status_of(row, now, args.grace)
        print(f"{row['batch_id']:<12} {row['model']:<14} {fmt_time(end):<17} "
              f"{status:<8} {minutes:>5}  {row['resin']}")
    overdue = [r for r in rows
               if status_of(r, now, args.grace)[0] == "OVERDUE"]
    if overdue:
        print(f"WARNING: {len(overdue)} batch(es) OVERDUE: "
              f"{', '.join(r['batch_id'] for r in overdue)} — take them out, "
              f"over-curing makes resin brittle.")
    return 0


def do_collect(args) -> int:
    if args.collect is None:
        print("error: --collect needs a batch id", file=sys.stderr)
        return 1
    try:
        rows = read_queue(args.queue)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    kept = [r for r in rows if r["batch_id"] != args.collect]
    if len(kept) == len(rows):
        print(f"error: batch {args.collect!r} is not in the queue",
              file=sys.stderr)
        return 1
    write_queue(args.queue, kept)
    print(f"collected {args.collect} (removed from queue)")
    return 0


def do_template(out: Path) -> int:
    with open(out, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        writer.writerow(["B-1205-01", "U2026120501", "Model Resin Grey",
                         "2026-12-05T18:00", "30", "sunyeung222", ""])
        writer.writerow(["B-1205-02", "U2026120503", "Surgical Guide Resin",
                         "2026-12-05T18:40", "45", "sunyeung222",
                         "guide, handle with care"])
    print(f"template written to {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Post-cure batch timer: add batches, list the live due "
                    "list, flag batches left in the cure station too long.")
    parser.add_argument("--queue", type=Path, default=Path("cure-queue.csv"),
                        help="cure queue CSV file (default cure-queue.csv)")
    parser.add_argument("--add", action="store_true", help="add a batch")
    parser.add_argument("--batch", help="batch id, e.g. B-1205-03")
    parser.add_argument("--model", help="model / case number")
    parser.add_argument("--resin", help="resin name")
    parser.add_argument("--start", help="cure start, ISO local time "
                                        "e.g. 2026-12-05T19:30")
    parser.add_argument("--duration", type=int,
                        help="cure duration in minutes")
    parser.add_argument("--operator", default="", help="operator name")
    parser.add_argument("--notes", default="", help="notes")
    parser.add_argument("--status", action="store_true",
                        help="show the due list")
    parser.add_argument("--now", help="check time as if it were now "
                                      "(ISO local time), for testing")
    parser.add_argument("--grace", type=int, default=DEFAULT_GRACE_MIN,
                        help=f"minutes after cure end before a batch counts "
                             f"as OVERDUE (default {DEFAULT_GRACE_MIN})")
    parser.add_argument("--collect", metavar="BATCH_ID",
                        help="remove a batch from the queue (collected)")
    parser.add_argument("--template", action="store_true",
                        help="write an example queue CSV and exit")
    parser.add_argument("--out", type=Path, help="output path for --template")
    args = parser.parse_args(argv)

    if args.template:
        if args.out is None:
            parser.error("--template requires --out")
        return do_template(args.out)
    if args.add:
        return do_add(args)
    if args.status:
        return do_status(args)
    if args.collect is not None:
        return do_collect(args)
    parser.error("give one of --add, --status, --collect or --template")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
