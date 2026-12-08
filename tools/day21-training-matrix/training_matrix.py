#!/usr/bin/env python3
"""Personnel training matrix CSV -> expiry warnings + role-requirement gaps.

On a 3D-printed medical-device line, who may run which step is a training
question: thermoforming, laser marking, cleaning/disinfection, final QC --
each needs documented training, much of it refreshed on a cycle (GMP,
device-specific SOP revisions, safety). The matrix lives in a spreadsheet
until an auditor asks "show me everyone whose training for the step they
ran last week was current". This tool reads the matrix CSV (one row per
person x topic), computes expiry from trained_date + validity months (or an
explicit due_date), and lists overdue / due-soon training per person. With
an optional requirements CSV (role,topic) it also finds gaps: people whose
role requires a topic they have no current record for at all.

人员培训矩阵 CSV -> 到期预警 + 岗位要求缺口。纯标准库。
"""
import argparse
import calendar
import csv
import datetime
import io
import json
import sys
from collections import defaultdict

REQUIRED = ["person", "role", "topic", "trained_date"]
OPTIONAL = ["validity_months", "due_date", "trainer", "result"]
DEFAULT_VALIDITY = 12


def parse_args(argv):
    p = argparse.ArgumentParser(
        description="Analyse a training matrix CSV: overdue, due-soon and "
                    "missing required training, as of a given date.")
    p.add_argument("csv", nargs="?", help="training matrix CSV (see --template)")
    p.add_argument("--requirements",
                   help="optional CSV with columns role,topic: topics each "
                        "role must hold current training for")
    p.add_argument("--today", help="reference date YYYY-MM-DD (default: today)")
    p.add_argument("--window", type=int, default=30,
                   help="due-soon window in days (default %(default)s)")
    p.add_argument("--out", help="write overdue+due-soon+gap action list CSV here")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON")
    p.add_argument("--template", action="store_true",
                   help="write synthetic example matrix (to --out, or stdout); "
                        "with --requirements PATH also write example requirements")
    return p.parse_args(argv)


TEMPLATE_ROWS = [
    ["operator-a", "production", "thermoforming SOP-PR-001", "2025-11-20", "12", "", "production-lead", "pass"],
    ["operator-a", "production", "laser marking WI-PR-004", "2026-06-01", "12", "", "production-lead", "pass"],
    ["operator-a", "production", "cleaning & disinfection SOP-PR-005", "2026-01-10", "12", "", "quality", "pass"],
    ["operator-b", "production", "thermoforming SOP-PR-001", "2026-09-15", "12", "", "production-lead", "pass"],
    ["operator-b", "production", "laser marking WI-PR-004", "2025-12-20", "12", "", "production-lead", "pass"],
    ["inspector-c", "qc", "final inspection & thickness QC", "2026-03-01", "12", "", "quality", "pass"],
    ["inspector-c", "qc", "thermoforming SOP-PR-001", "2026-03-01", "12", "", "production-lead", "fail"],
    ["engineer-d", "engineering", "surgical guide design review", "2026-05-01", "", "2027-05-01", "external", "pass"],
]
TEMPLATE_REQS = [
    ["production", "thermoforming SOP-PR-001"],
    ["production", "laser marking WI-PR-004"],
    ["production", "cleaning & disinfection SOP-PR-005"],
    ["qc", "final inspection & thickness QC"],
    ["qc", "thermoforming SOP-PR-001"],
    ["engineering", "surgical guide design review"],
]


def parse_date(s):
    return datetime.date.fromisoformat(s.strip())


def add_months(d, months):
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return datetime.date(y, m, day)


def load_csv(path, required):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if not rows:
        raise ValueError(f"{path}: empty file")
    header = [h.strip().lower() for h in rows[0]]
    missing = [c for c in required if c not in header]
    if missing:
        raise ValueError(f"{path}: missing required columns: {', '.join(missing)}")
    out = []
    for i, raw in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in raw):
            continue
        rec = {header[j]: (raw[j].strip() if j < len(raw) else "")
               for j in range(len(header))}
        rec["_line"] = i
        out.append(rec)
    if not out:
        raise ValueError(f"{path}: no data rows")
    return out


def analyse(records, reqs, today, window):
    warnings, overdue, due_soon = [], [], []
    # latest passing record per (person, topic) decides currency
    latest = {}
    people_roles = {}
    for r in records:
        people_roles[r["person"]] = r["role"]
        try:
            trained = parse_date(r["trained_date"])
        except ValueError:
            warnings.append(f"line {r['_line']}: bad trained_date "
                            f"{r['trained_date']!r} ({r['person']}/{r['topic']})")
            continue
        if trained > today:
            warnings.append(f"line {r['_line']}: trained_date {trained} is in the "
                            f"future ({r['person']}/{r['topic']})")
        if r.get("due_date"):
            try:
                due = parse_date(r["due_date"])
            except ValueError:
                warnings.append(f"line {r['_line']}: bad due_date {r['due_date']!r}")
                continue
        else:
            months = DEFAULT_VALIDITY
            if r.get("validity_months"):
                try:
                    months = int(r["validity_months"])
                    if months <= 0:
                        raise ValueError
                except ValueError:
                    warnings.append(f"line {r['_line']}: bad validity_months "
                                    f"{r['validity_months']!r}, using {DEFAULT_VALIDITY}")
                    months = DEFAULT_VALIDITY
            due = add_months(trained, months)
        passed = r.get("result", "").lower() not in {"fail", "failed", "不合格"}
        rec = {**r, "_trained": trained, "_due": due, "_passed": passed}
        key = (r["person"], r["topic"])
        if key not in latest or trained > latest[key]["_trained"]:
            latest[key] = rec
    for (person, topic), rec in sorted(latest.items()):
        item = {"person": person, "role": rec["role"], "topic": topic,
                "trained_date": str(rec["_trained"]), "due_date": str(rec["_due"])}
        if not rec["_passed"]:
            overdue.append({**item, "state": "failed-not-retrained",
                            "days": (today - rec["_trained"]).days})
        elif rec["_due"] < today:
            overdue.append({**item, "state": "overdue",
                            "days": (today - rec["_due"]).days})
        elif (rec["_due"] - today).days <= window:
            due_soon.append({**item, "state": "due-soon",
                             "days": (rec["_due"] - today).days})
    overdue.sort(key=lambda x: -x["days"])
    due_soon.sort(key=lambda x: x["days"])
    gaps = []
    if reqs:
        req_by_role = defaultdict(set)
        for q in reqs:
            req_by_role[q["role"]].add(q["topic"])
        current = {(p, t) for (p, t), rec in latest.items()
                   if rec["_passed"] and rec["_due"] >= today}
        for person, role in sorted(people_roles.items()):
            for topic in sorted(req_by_role.get(role, ())):
                if (person, topic) not in current:
                    # distinguish never trained vs lapsed/failed (already listed)
                    state = ("lapsed-or-failed" if (person, topic) in latest
                             else "never-trained")
                    gaps.append({"person": person, "role": role, "topic": topic,
                                 "state": state})
    return overdue, due_soon, gaps, warnings, len(latest), len(people_roles)


def write_csv_text(header, rows):
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return s.getvalue()


def main(argv=None):
    args = parse_args(argv)
    if args.template:
        text = write_csv_text(REQUIRED + OPTIONAL, TEMPLATE_ROWS)
        if args.out:
            with open(args.out, "w", encoding="utf-8", newline="") as f:
                f.write(text)
            print(f"template written to {args.out} ({len(TEMPLATE_ROWS)} synthetic rows; "
                  f"analyse with --today 2026-12-08)")
            if args.requirements:
                with open(args.requirements, "w", encoding="utf-8", newline="") as f:
                    f.write(write_csv_text(["role", "topic"], TEMPLATE_REQS))
                print(f"requirements written to {args.requirements} "
                      f"({len(TEMPLATE_REQS)} synthetic rows)")
        else:
            sys.stdout.write(text)
        return 0
    if not args.csv:
        print("error: give a training matrix CSV or --template", file=sys.stderr)
        return 2
    try:
        today = parse_date(args.today) if args.today else datetime.date.today()
        records = load_csv(args.csv, REQUIRED)
        reqs = load_csv(args.requirements, ["role", "topic"]) if args.requirements else None
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    overdue, due_soon, gaps, warnings, pairs, people = analyse(
        records, reqs, today, args.window)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["person", "role", "topic", "state", "trained_date",
                        "due_date", "days"])
            for x in overdue + due_soon:
                w.writerow([x["person"], x["role"], x["topic"], x["state"],
                            x["trained_date"], x["due_date"], x["days"]])
            for g in gaps:
                if g["state"] == "never-trained":
                    w.writerow([g["person"], g["role"], g["topic"], g["state"],
                                "", "", ""])
    if args.json:
        print(json.dumps({"as_of": str(today), "people": people,
                          "person_topic_pairs": pairs, "overdue": overdue,
                          "due_soon": due_soon, "gaps": gaps,
                          "warnings": warnings}, indent=2, ensure_ascii=False))
        return 0
    print(f"as of {today}: {people} people, {pairs} person-topic pairs")
    print(f"\nOVERDUE / FAILED ({len(overdue)}):")
    for x in overdue:
        print(f"  {x['person']:<14} {x['topic']:<42} trained {x['trained_date']} "
              f"due {x['due_date']}  {x['state']} {x['days']}d")
    print(f"\nDUE WITHIN {args.window} DAYS ({len(due_soon)}):")
    for x in due_soon:
        print(f"  {x['person']:<14} {x['topic']:<42} due {x['due_date']}  "
              f"{x['days']}d left")
    if reqs:
        print(f"\nROLE-REQUIREMENT GAPS ({len(gaps)}):")
        for g in gaps:
            print(f"  {g['person']:<14} role={g['role']:<12} missing current: "
                  f"{g['topic']}  [{g['state']}]")
    if warnings:
        print(f"\nWARNINGS ({len(warnings)}):")
        for w_ in warnings:
            print(f"  ! {w_}")
    if args.out:
        print(f"\naction list written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
