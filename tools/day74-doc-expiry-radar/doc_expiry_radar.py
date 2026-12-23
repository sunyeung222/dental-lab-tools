#!/usr/bin/env python3
"""Expiry radar for controlled documents and certificates (90/30/7 days).

A batch-of-one device shop runs on paper that expires: SOP review dates,
material CoAs, equipment/calibration certificates, supplier licences,
training certificates. day20 checks the controlled-document index itself;
this tool is the forward radar over every dated record in one register —
what is already expired, what dies within a week / a month / a quarter,
and who owns each item — so renewals start before an auditor (or a stopped
production line) finds them. Superseded/obsolete rows are excluded but
counted; a missing expiry date is a finding, not a silent pass.

受控文件/证书到期雷达：已过期/7/30/90 天内到期分级清单 + 责任人拆分；
作废行排除但计数，缺到期日是发现项不是默认通过。纯标准库。
"""
import argparse
import csv
import datetime
import json
import sys
from collections import Counter, defaultdict

REQUIRED = ["doc_id", "title", "category", "owner", "expiry_date"]
INACTIVE = {"superseded", "obsolete", "void", "cancelled", "canceled",
            "作废", "已作废", "废止"}
BANDS = [("EXPIRED", None), ("<=7d", 7), ("<=30d", 30), ("<=90d", 90), (">90d", None)]


def parse_args(argv):
    p = argparse.ArgumentParser(
        description="Expiry radar over a document/certificate register: "
                    "expired / 7 / 30 / 90-day bands with owners.")
    p.add_argument("csv", nargs="?", help="register CSV (see --template)")
    p.add_argument("--as-of", help="reference date YYYY-MM-DD (default: today)")
    p.add_argument("--horizon", type=int, default=90,
                   help="only list items expiring within this many days "
                        "(default %(default)s; expired always listed)")
    p.add_argument("--out", help="write the action list as CSV to this path")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON")
    p.add_argument("--template", action="store_true",
                   help="print a synthetic example register and exit")
    return p.parse_args(argv)


TEMPLATE = """doc_id,title,category,owner,expiry_date,status
SOP-PR-014,Thermoforming work instruction,sop,production-lead,2026-12-28,current
SOP-QC-003,Aligner final inspection,sop,quality,2026-11-30,current
CERT-CAL-221,Thickness gauge calibration,calibration,quality,2027-01-15,current
LIC-SUP-08,Resin supplier licence,supplier-licence,purchasing,2027-03-01,current
COA-FILM-55,TPU film certificate of analysis,material-coa,purchasing,2026-12-25,current
TRN-104,Laser-marking operator training,training,production-lead,2027-06-30,current
SOP-PR-009,Old cutting instruction,sop,production-lead,2026-01-01,superseded
CERT-EQ-077,Thermoformer qualification,equipment,quality,,current
"""


def band_for(days_left):
    if days_left < 0:
        return "EXPIRED"
    if days_left <= 7:
        return "<=7d"
    if days_left <= 30:
        return "<=30d"
    if days_left <= 90:
        return "<=90d"
    return ">90d"


def load(path, as_of):
    rows, problems, seen = [], [], set()
    inactive = 0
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
            doc_id = row["doc_id"]
            if not doc_id:
                problems.append(f"line {lineno}: doc_id is empty")
                continue
            if doc_id in seen:
                problems.append(f"line {lineno}: duplicate doc_id {doc_id}")
                continue
            seen.add(doc_id)
            if row.get("status", "").lower() in INACTIVE:
                inactive += 1
                continue
            owner = row["owner"] or "(unassigned)"
            if not row["expiry_date"]:
                problems.append(f"{doc_id} ({row['title']}): no expiry_date — "
                                f"cannot radar, owner {owner}")
                rows.append({"doc_id": doc_id, "title": row["title"],
                             "category": row["category"] or "(blank)", "owner": owner,
                             "expiry_date": None, "days_left": None, "band": "NO-DATE"})
                continue
            try:
                expiry = datetime.date.fromisoformat(row["expiry_date"])
            except ValueError:
                problems.append(f"line {lineno} {doc_id}: expiry_date="
                                f"{row['expiry_date']!r} is not YYYY-MM-DD")
                continue
            days_left = (expiry - as_of).days
            rows.append({"doc_id": doc_id, "title": row["title"],
                         "category": row["category"] or "(blank)", "owner": owner,
                         "expiry_date": expiry.isoformat(), "days_left": days_left,
                         "band": band_for(days_left)})
    return rows, problems, inactive


def main(argv=None):
    args = parse_args(argv)
    if args.template:
        sys.stdout.write(TEMPLATE)
        return 0
    if not args.csv:
        print("error: give a register CSV path (or --template)", file=sys.stderr)
        return 2
    if args.horizon < 0:
        print("error: --horizon must be >= 0", file=sys.stderr)
        return 2
    try:
        as_of = (datetime.date.fromisoformat(args.as_of) if args.as_of
                 else datetime.date.today())
    except ValueError:
        print("error: --as-of must be YYYY-MM-DD", file=sys.stderr)
        return 2
    try:
        rows, problems, inactive = load(args.csv, as_of)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not rows and not problems:
        print("error: no usable rows", file=sys.stderr)
        return 2

    band_counts = Counter(r["band"] for r in rows)
    action = [r for r in rows
              if r["band"] in ("EXPIRED", "NO-DATE")
              or (r["days_left"] is not None and r["days_left"] <= args.horizon)]
    action.sort(key=lambda r: (r["days_left"] is None,
                               r["days_left"] if r["days_left"] is not None else 0,
                               r["doc_id"]))
    by_owner = defaultdict(Counter)
    by_category = defaultdict(Counter)
    for r in action:
        by_owner[r["owner"]][r["band"]] += 1
        by_category[r["category"]][r["band"]] += 1
    flags = []
    expired = [r for r in rows if r["band"] == "EXPIRED"]
    if expired:
        flags.append(f"{len(expired)} record(s) already EXPIRED: "
                     + ", ".join(f"{r['doc_id']} ({-r['days_left']}d ago, {r['owner']})"
                                 for r in sorted(expired, key=lambda x: x['days_left'])))
    urgent = [r for r in rows if r["band"] == "<=7d"]
    if urgent:
        flags.append(f"{len(urgent)} record(s) expire within 7 days: "
                     + ", ".join(f"{r['doc_id']} ({r['days_left']}d, {r['owner']})"
                                 for r in urgent))
    unassigned = [r for r in action if r["owner"] == "(unassigned)"]
    if unassigned:
        flags.append(f"{len(unassigned)} action item(s) have no owner")

    result = {"as_of": as_of.isoformat(), "horizon_days": args.horizon,
              "band_counts": {b: band_counts.get(b, 0)
                              for b in ("EXPIRED", "<=7d", "<=30d", "<=90d", ">90d", "NO-DATE")},
              "inactive_excluded": inactive, "action": action,
              "by_owner": {k: dict(v) for k, v in sorted(by_owner.items())},
              "by_category": {k: dict(v) for k, v in sorted(by_category.items())},
              "flags": flags, "problems": problems}

    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["doc_id", "title", "category", "owner",
                        "expiry_date", "days_left", "band"])
            for r in action:
                w.writerow([r["doc_id"], r["title"], r["category"], r["owner"],
                            r["expiry_date"] or "",
                            "" if r["days_left"] is None else r["days_left"], r["band"]])

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Expiry radar as of {as_of} (horizon {args.horizon}d, "
              f"{inactive} inactive excluded)")
        for band in ("EXPIRED", "<=7d", "<=30d", "<=90d", ">90d", "NO-DATE"):
            print(f"  {band:>8}: {band_counts.get(band, 0)}")
        if action:
            print("\naction list (soonest first):")
            for r in action:
                when = ("no date" if r["days_left"] is None
                        else f"{r['expiry_date']} ({r['days_left']:+d}d)")
                print(f"  [{r['band']:>7}] {r['doc_id']:<14} {when:<22} "
                      f"{r['owner']:<16} {r['title']}")
        for f in flags:
            print(f"FLAG {f}")
        for p in problems:
            print(f"PROBLEM {p}")
        if args.out:
            print(f"action list -> {args.out}")
    return 1 if (flags or problems) else 0


if __name__ == "__main__":
    sys.exit(main())
