#!/usr/bin/env python3
"""Controlled-document register CSV -> validated index + audit warnings.

In an ISO 13485 system for 3D-printed medical devices, the controlled
document list is what an auditor asks for first: which SOPs / work
instructions / forms are current, which version, effective since when, and
who owns them. Kept by hand in a spreadsheet it drifts: duplicate numbers,
two "current" versions of one SOP, effective dates in the future, review
dates silently passed. This tool reads the register CSV, validates it with
one fixed rule set, and emits a clean index (Markdown or CSV) plus warnings
with line numbers.

受控文件清单 CSV -> 校验后的索引 + 审核式警告。纯标准库。
"""
import argparse
import csv
import datetime
import json
import re
import sys
from collections import Counter, defaultdict

REQUIRED = ["doc_id", "title", "version", "effective_date", "owner", "category", "status"]
OPTIONAL = ["review_due_date", "supersedes"]
CURRENT = {"current", "effective", "active"}
KNOWN = CURRENT | {"draft", "obsolete", "superseded", "withdrawn"}
VERSION_RE = re.compile(r"^[A-Za-z]?\d+(\.\d+)*$")


def parse_args(argv):
    p = argparse.ArgumentParser(
        description="Validate a controlled-document register CSV and emit "
                    "the current-document index.")
    p.add_argument("csv", nargs="?", help="register CSV (see --template for columns)")
    p.add_argument("--today", help="reference date YYYY-MM-DD (default: today)")
    p.add_argument("--review-window", type=int, default=90,
                   help="flag reviews due within N days (default %(default)s)")
    p.add_argument("--out", help="write the current index as Markdown to this path")
    p.add_argument("--out-csv", help="write the current index as CSV to this path")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON")
    p.add_argument("--template", action="store_true",
                   help="write a synthetic example register (to --out path, or stdout)")
    return p.parse_args(argv)


TEMPLATE_ROWS = [
    ["SOP-PR-001", "Clear aligner thermoforming work instruction", "3.0",
     "2026-09-01", "production-lead", "sop", "current", "2027-09-01", "2.0"],
    ["SOP-PR-002", "Dental model 3D printing and post-cure instruction", "2.1",
     "2026-10-15", "production-lead", "sop", "current", "2026-12-20", "2.0"],
    ["SOP-QA-001", "Incoming inspection of printing resin and film", "1.0",
     "2026-08-01", "quality", "sop", "current", "", ""],
    ["FRM-PR-010", "Thermoforming batch record form", "4.0",
     "2026-11-01", "quality", "form", "current", "2027-11-01", "3.0"],
    ["SOP-PR-001", "Clear aligner thermoforming work instruction (old)", "2.0",
     "2025-09-01", "production-lead", "sop", "obsolete", "", ""],
    ["SOP-PR-003", "Surgical guide sleeve bonding instruction", "1.0",
     "2027-01-15", "engineering", "sop", "current", "2028-01-15", ""],
    ["WI-IN-001", "Orthotic insole finishing and QC instruction", "A",
     "2026-07-01", "", "work-instruction", "current", "2026-11-01", ""],
]


def parse_date(s):
    return datetime.date.fromisoformat(s.strip())


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if not rows:
        raise ValueError("empty file")
    header = [h.strip().lower() for h in rows[0]]
    missing = [c for c in REQUIRED if c not in header]
    if missing:
        raise ValueError(f"missing required columns: {', '.join(missing)}")
    docs = []
    for i, raw in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in raw):
            continue
        rec = {header[j]: (raw[j].strip() if j < len(raw) else "")
               for j in range(len(header))}
        rec["_line"] = i
        docs.append(rec)
    if not docs:
        raise ValueError("no data rows")
    return docs


def analyse(docs, today, window):
    warnings, current = [], []
    seen = defaultdict(list)
    for d in docs:
        seen[(d["doc_id"], d["version"])].append(d["_line"])
    for (doc_id, ver), lines in sorted(seen.items()):
        if len(lines) > 1:
            warnings.append(f"duplicate doc_id+version {doc_id} v{ver} on lines {lines}")
    current_by_id = defaultdict(list)
    for d in docs:
        status = d["status"].lower()
        if status not in KNOWN:
            warnings.append(f"line {d['_line']}: unknown status {d['status']!r} ({d['doc_id']})")
        if not VERSION_RE.match(d["version"]):
            warnings.append(f"line {d['_line']}: version {d['version']!r} is not numeric "
                            f"(e.g. 2.0) for {d['doc_id']}")
        if not d["owner"]:
            warnings.append(f"line {d['_line']}: missing owner for {d['doc_id']}")
        if not d["title"]:
            warnings.append(f"line {d['_line']}: missing title for {d['doc_id']}")
        eff = None
        try:
            eff = parse_date(d["effective_date"])
        except ValueError:
            warnings.append(f"line {d['_line']}: bad effective_date "
                            f"{d['effective_date']!r} for {d['doc_id']}")
        rev = None
        if d.get("review_due_date"):
            try:
                rev = parse_date(d["review_due_date"])
            except ValueError:
                warnings.append(f"line {d['_line']}: bad review_due_date "
                                f"{d['review_due_date']!r} for {d['doc_id']}")
        d["_eff"], d["_rev"], d["_status"] = eff, rev, status
        if status in CURRENT:
            current.append(d)
            current_by_id[d["doc_id"]].append(d)
            if eff and eff > today:
                warnings.append(f"line {d['_line']}: {d['doc_id']} is marked current but "
                                f"effective_date {eff} is in the future")
            if rev and rev < today:
                warnings.append(f"line {d['_line']}: {d['doc_id']} review overdue since {rev} "
                                f"({(today - rev).days}d)")
            elif rev and (rev - today).days <= window:
                warnings.append(f"line {d['_line']}: {d['doc_id']} review due {rev} "
                                f"({(rev - today).days}d left)")
            if not rev:
                warnings.append(f"line {d['_line']}: {d['doc_id']} has no review_due_date")
    for doc_id, lst in sorted(current_by_id.items()):
        if len(lst) > 1:
            vers = ", ".join(f"v{d['version']} (line {d['_line']})" for d in lst)
            warnings.append(f"multiple current versions of {doc_id}: {vers} -- "
                            f"only one may be effective")
    current.sort(key=lambda d: (d["category"], d["doc_id"]))
    return current, warnings


def index_markdown(current, today):
    lines = [f"# Controlled document index (current only, as of {today})", "",
             "| Doc ID | Title | Version | Effective | Owner | Category | Review due |",
             "|---|---|---|---|---|---|---|"]
    for d in current:
        lines.append(f"| {d['doc_id']} | {d['title']} | {d['version']} | "
                     f"{d['effective_date']} | {d['owner'] or '-'} | {d['category']} | "
                     f"{d.get('review_due_date') or '-'} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    args = parse_args(argv)
    if args.template:
        text_lines = [",".join(REQUIRED + OPTIONAL)]
        buf = []
        import io
        s = io.StringIO()
        w = csv.writer(s, lineterminator="\n")
        w.writerow(REQUIRED + OPTIONAL)
        w.writerows(TEMPLATE_ROWS)
        text = s.getvalue()
        if args.out:
            with open(args.out, "w", encoding="utf-8", newline="") as f:
                f.write(text)
            print(f"template written to {args.out} ({len(TEMPLATE_ROWS)} synthetic rows; "
                  f"analyse with --today 2026-12-08 to see the planted warnings)")
        else:
            sys.stdout.write(text)
        return 0
    if not args.csv:
        print("error: give a register CSV or --template", file=sys.stderr)
        return 2
    try:
        today = parse_date(args.today) if args.today else datetime.date.today()
        docs = load(args.csv)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    current, warnings = analyse(docs, today, args.review_window)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(index_markdown(current, today))
    if args.out_csv:
        with open(args.out_csv, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(REQUIRED + OPTIONAL)
            for d in current:
                w.writerow([d.get(c, "") for c in REQUIRED + OPTIONAL])
    if args.json:
        print(json.dumps({
            "as_of": str(today), "total": len(docs), "current": len(current),
            "by_category": dict(Counter(d["category"] for d in current)),
            "current_docs": [{c: d.get(c, "") for c in REQUIRED + OPTIONAL}
                             for d in current],
            "warnings": warnings}, indent=2, ensure_ascii=False))
        return 0
    print(f"as of {today}: {len(docs)} documents, {len(current)} current")
    print("current by category: " +
          ", ".join(f"{k}={v}" for k, v in sorted(
              Counter(d["category"] for d in current).items())))
    print("\nCURRENT INDEX:")
    for d in current:
        print(f"  {d['doc_id']:<12} v{d['version']:<5} eff {d['effective_date']}  "
              f"owner={d['owner'] or '-':<16} {d['title']}")
    print(f"\nWARNINGS ({len(warnings)}):")
    for w_ in warnings:
        print(f"  ! {w_}")
    if args.out:
        print(f"\nindex markdown written to {args.out}")
    if args.out_csv:
        print(f"index csv written to {args.out_csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
