#!/usr/bin/env python3
"""CAPA aging distribution chart for a medical-device QMS register.

day19 capa-tracker answers "what is overdue today". Management review asks
the slower question: is the open CAPA backlog getting older, where does it
pile up (which owner, which source), and how long do CAPAs actually take to
close? A flat overdue list hides a backlog that is quietly rotting at
90+ days. This tool buckets every open CAPA by age, draws an ASCII bar
chart that survives being pasted into minutes, breaks the buckets down by
owner and source, and reports closed-cycle time (opened -> closed) so the
aging numbers have a yardstick.

CAPA 账龄分布：未关闭 CAPA 按年龄分桶 + ASCII 条形图（可贴进会议纪要），
按责任人/来源拆分，并给出已关闭 CAPA 的实际周期中位数作标尺。纯标准库。
"""
import argparse
import csv
import datetime
import json
import statistics
import sys
from collections import Counter, defaultdict

REQUIRED = ["capa_id", "source", "owner", "opened_date", "status"]
CLOSED = {"closed", "close", "done", "completed", "已关闭", "关闭"}
DEFAULT_BUCKETS = [30, 60, 90, 180]


def parse_args(argv):
    p = argparse.ArgumentParser(
        description="CAPA aging buckets + ASCII chart, by owner/source, with "
                    "closed-cycle-time yardstick.")
    p.add_argument("csv", nargs="?", help="CAPA register CSV (see --template)")
    p.add_argument("--as-of", help="reference date YYYY-MM-DD (default: today)")
    p.add_argument("--buckets", default=",".join(map(str, DEFAULT_BUCKETS)),
                   help="comma-separated age bucket upper bounds in days "
                        "(default %(default)s; last bucket is open-ended)")
    p.add_argument("--stale-days", type=int, default=90,
                   help="open CAPAs older than this are flagged stale "
                        "(default %(default)s)")
    p.add_argument("--out", help="write per-CAPA aging rows as CSV to this path")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON")
    p.add_argument("--template", action="store_true",
                   help="print a synthetic example register and exit")
    return p.parse_args(argv)


TEMPLATE = """capa_id,source,owner,opened_date,due_date,status,closed_date
CAPA-2026-001,internal-audit,production-lead,2026-12-10,2027-01-09,in-progress,
CAPA-2026-002,complaint,quality,2026-11-20,2026-12-20,open,
CAPA-2026-003,ncr,quality,2026-09-01,2026-10-01,pending-effectiveness,
CAPA-2026-004,internal-audit,production-lead,2026-08-10,2026-09-09,closed,2026-09-05
CAPA-2026-005,supplier,purchasing,2026-05-15,2026-06-14,open,
CAPA-2026-006,complaint,quality,2026-10-01,2026-10-31,closed,2026-12-15
CAPA-2026-007,ncr,production-lead,2026-12-20,2027-01-19,open,
"""


def bucket_labels(bounds):
    labels, lo = [], 0
    for hi in bounds:
        labels.append(f"{lo}-{hi}d")
        lo = hi + 1
    labels.append(f">{bounds[-1]}d")
    return labels


def bucket_index(age, bounds):
    for i, hi in enumerate(bounds):
        if age <= hi:
            return i
    return len(bounds)


def load(path, as_of):
    rows, problems, seen = [], [], set()
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        fields = [f.strip() for f in (reader.fieldnames or [])]
        missing = [c for c in REQUIRED if c not in fields]
        if missing:
            raise ValueError(f"missing required column(s): {', '.join(missing)} "
                             f"(run --template for the expected shape)")
        for lineno, raw in enumerate(reader, start=2):
            row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
            if not any(row.values()):
                continue
            cid = row["capa_id"]
            if not cid:
                problems.append(f"line {lineno}: capa_id is empty")
                continue
            if cid in seen:
                problems.append(f"line {lineno}: duplicate capa_id {cid}")
                continue
            seen.add(cid)
            try:
                opened = datetime.date.fromisoformat(row["opened_date"])
            except ValueError:
                problems.append(f"line {lineno} {cid}: opened_date="
                                f"{row['opened_date']!r} is not YYYY-MM-DD")
                continue
            closed = None
            if row.get("closed_date"):
                try:
                    closed = datetime.date.fromisoformat(row["closed_date"])
                except ValueError:
                    problems.append(f"line {lineno} {cid}: closed_date="
                                    f"{row['closed_date']!r} is not YYYY-MM-DD")
                    continue
            status = row["status"].lower()
            is_closed = status in CLOSED
            if is_closed and closed is None:
                problems.append(f"{cid}: status closed but no closed_date — "
                                f"counted closed, excluded from cycle time")
            if closed is not None and not is_closed:
                problems.append(f"{cid}: closed_date present but status={row['status']!r} "
                                f"— treated as closed")
                is_closed = True
            if opened > as_of:
                problems.append(f"{cid}: opened_date {opened} is after as-of {as_of}")
                continue
            if closed is not None and closed < opened:
                problems.append(f"{cid}: closed_date {closed} before opened_date {opened}")
                continue
            rows.append({
                "capa_id": cid, "source": row["source"] or "(blank)",
                "owner": row["owner"] or "(unassigned)",
                "opened_date": opened.isoformat(), "status": row["status"],
                "closed": is_closed,
                "age_days": (as_of - opened).days if not is_closed else None,
                "cycle_days": (closed - opened).days if closed else None,
            })
    return rows, problems


def main(argv=None):
    args = parse_args(argv)
    if args.template:
        sys.stdout.write(TEMPLATE)
        return 0
    if not args.csv:
        print("error: give a CAPA register CSV path (or --template)", file=sys.stderr)
        return 2
    try:
        bounds = [int(x) for x in args.buckets.split(",") if x.strip()]
    except ValueError:
        print("error: --buckets must be comma-separated integers", file=sys.stderr)
        return 2
    if not bounds or bounds != sorted(set(bounds)) or bounds[0] <= 0:
        print("error: --buckets must be strictly increasing positive integers",
              file=sys.stderr)
        return 2
    try:
        as_of = (datetime.date.fromisoformat(args.as_of) if args.as_of
                 else datetime.date.today())
    except ValueError:
        print("error: --as-of must be YYYY-MM-DD", file=sys.stderr)
        return 2
    try:
        rows, problems = load(args.csv, as_of)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not rows:
        for p in problems:
            print(f"PROBLEM {p}", file=sys.stderr)
        print("error: no usable rows", file=sys.stderr)
        return 2

    labels = bucket_labels(bounds)
    open_rows = [r for r in rows if not r["closed"]]
    closed_rows = [r for r in rows if r["closed"]]
    counts = [0] * len(labels)
    by_owner, by_source = defaultdict(Counter), defaultdict(Counter)
    for r in open_rows:
        i = bucket_index(r["age_days"], bounds)
        r["bucket"] = labels[i]
        counts[i] += 1
        by_owner[r["owner"]][labels[i]] += 1
        by_source[r["source"]][labels[i]] += 1
    ages = sorted(r["age_days"] for r in open_rows)
    cycles = sorted(r["cycle_days"] for r in closed_rows if r["cycle_days"] is not None)
    stale = [r for r in open_rows if r["age_days"] > args.stale_days]
    stale.sort(key=lambda r: -r["age_days"])
    flags = []
    if stale:
        flags.append(f"{len(stale)} open CAPA(s) older than {args.stale_days} days: "
                     + ", ".join(f"{r['capa_id']} ({r['age_days']}d, {r['owner']})"
                                 for r in stale))
    unassigned = [r for r in open_rows if r["owner"] == "(unassigned)"]
    if unassigned:
        flags.append(f"{len(unassigned)} open CAPA(s) have no owner")

    result = {
        "as_of": as_of.isoformat(), "buckets": labels, "bucket_counts": counts,
        "open_total": len(open_rows), "closed_total": len(closed_rows),
        "open_age_median_days": statistics.median(ages) if ages else None,
        "open_age_max_days": ages[-1] if ages else None,
        "closed_cycle_median_days": statistics.median(cycles) if cycles else None,
        "closed_cycle_max_days": cycles[-1] if cycles else None,
        "by_owner": {k: dict(v) for k, v in sorted(by_owner.items())},
        "by_source": {k: dict(v) for k, v in sorted(by_source.items())},
        "stale": [r["capa_id"] for r in stale],
        "flags": flags, "problems": problems,
    }

    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["capa_id", "source", "owner", "opened_date", "status",
                        "age_days", "bucket", "cycle_days"])
            for r in sorted(rows, key=lambda x: x["capa_id"]):
                w.writerow([r["capa_id"], r["source"], r["owner"], r["opened_date"],
                            r["status"], "" if r["age_days"] is None else r["age_days"],
                            r.get("bucket", ""), "" if r["cycle_days"] is None
                            else r["cycle_days"]])

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"CAPA aging as of {as_of} — open {len(open_rows)}, closed {len(closed_rows)}")
        width = max(counts) if counts else 0
        for label, count in zip(labels, counts):
            bar = "#" * (round(40 * count / width) if width else 0)
            share = f"{100.0 * count / len(open_rows):.0f}%" if open_rows else "-"
            print(f"  {label:>8} | {bar:<40} {count} ({share})")
        if ages:
            print(f"open age: median {statistics.median(ages):.0f}d, max {ages[-1]}d")
        if cycles:
            print(f"closed cycle time: median {statistics.median(cycles):.0f}d, "
                  f"max {cycles[-1]}d (n={len(cycles)})")
        for title, table in (("by owner", by_owner), ("by source", by_source)):
            if table:
                print(f"{title}:")
                for key in sorted(table):
                    parts = ", ".join(f"{lab}={table[key][lab]}" for lab in labels
                                      if table[key][lab])
                    print(f"  {key}: {parts}")
        for f in flags:
            print(f"FLAG {f}")
        for p in problems:
            print(f"PROBLEM {p}")
        if args.out:
            print(f"aging rows -> {args.out}")
    return 1 if (flags or problems) else 0


if __name__ == "__main__":
    sys.exit(main())
