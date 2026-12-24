#!/usr/bin/env python3
"""Training gap report: role x skill coverage for a batch-of-one device shop.

Day 21 (training-matrix) answers "whose training is overdue?". This tool
answers the staffing question behind it: for every role/skill the QMS
requires, how many people are actually qualified right now, where is the
single point of failure (one qualified person = line stops when they are
sick), and who is one level away and cheapest to cross-train?

Inputs (CSV, UTF-8):
  requirements: role,skill,min_level,min_coverage
  staff:        person,role,skill,level,expiry_date   (expiry_date optional)

A person counts as qualified for a requirement when their role matches,
their level >= min_level, and their training has not expired (expiry_date
>= --today, or blank). Levels are plain integers (e.g. 0=none, 1=supervised,
2=independent, 3=trainer) - the scale is yours, the tool only compares.

Pure standard library. No company or patient data; synthetic examples only.
"""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import date


def parse_date(text, where):
    text = (text or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"{where}: bad date {text!r} (want YYYY-MM-DD)")


def read_csv(path, required):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        fields = [f.strip() for f in (reader.fieldnames or [])]
        missing = [c for c in required if c not in fields]
        if missing:
            raise ValueError(f"{path}: missing column(s) {', '.join(missing)}; "
                             f"found {', '.join(fields) or '(none)'}")
        rows = []
        for i, raw in enumerate(reader, start=2):
            row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
            if any(row.values()):
                row["_line"] = i
                rows.append(row)
    return rows


def to_int(text, where):
    try:
        return int(text)
    except (TypeError, ValueError):
        raise ValueError(f"{where}: expected an integer, got {text!r}")


def analyse(requirements, staff, today):
    """Return (report_rows, person_gaps, warnings)."""
    warnings = []
    # staff[(role, skill)] = list of dicts
    by_rs = defaultdict(list)
    seen = set()
    for r in staff:
        key = (r["person"], r["role"], r["skill"])
        if key in seen:
            warnings.append(f"staff line {r['_line']}: duplicate record for "
                            f"{r['person']}/{r['role']}/{r['skill']} - last one wins in counts below is NOT applied; both rows counted once")
            continue
        seen.add(key)
        level = to_int(r["level"], f"staff line {r['_line']} level")
        expiry = parse_date(r.get("expiry_date", ""), f"staff line {r['_line']}")
        by_rs[(r["role"], r["skill"])].append(
            {"person": r["person"], "level": level, "expiry": expiry})

    report = []
    person_gaps = defaultdict(list)
    for r in requirements:
        role, skill = r["role"], r["skill"]
        min_level = to_int(r["min_level"], f"requirements line {r['_line']} min_level")
        min_cov = to_int(r["min_coverage"], f"requirements line {r['_line']} min_coverage")
        if min_cov < 1:
            raise ValueError(f"requirements line {r['_line']}: min_coverage must be >= 1")
        people = by_rs.get((role, skill), [])
        qualified, expired, near = [], [], []
        for p in people:
            lapsed = p["expiry"] is not None and p["expiry"] < today
            if p["level"] >= min_level and not lapsed:
                qualified.append(p["person"])
            elif p["level"] >= min_level and lapsed:
                expired.append(p["person"])
            elif p["level"] == min_level - 1 and not lapsed:
                near.append(p["person"])
            if p["level"] < min_level or lapsed:
                person_gaps[p["person"]].append(
                    f"{role}/{skill}: level {p['level']} (need {min_level})"
                    + (" EXPIRED" if lapsed else ""))
        gap = min_cov - len(qualified)
        if len(qualified) == 0:
            status = "UNCOVERED"
        elif gap > 0:
            status = "SHORT"
        elif len(qualified) == 1:
            status = "SINGLE-POINT"
        else:
            status = "OK"
        report.append({
            "role": role, "skill": skill, "min_level": min_level,
            "min_coverage": min_cov, "qualified": sorted(qualified),
            "expired": sorted(expired), "near": sorted(near),
            "gap": max(gap, 0), "status": status,
        })
    order = {"UNCOVERED": 0, "SHORT": 1, "SINGLE-POINT": 2, "OK": 3}
    report.sort(key=lambda x: (order[x["status"]], x["role"], x["skill"]))
    return report, dict(person_gaps), warnings


def render(report, person_gaps, warnings, today):
    lines = [f"# Training gap report ({today.isoformat()})", ""]
    counts = defaultdict(int)
    for r in report:
        counts[r["status"]] += 1
    lines.append("Requirements: {n} | UNCOVERED {u} | SHORT {s} | "
                 "SINGLE-POINT {p} | OK {o}".format(
                     n=len(report), u=counts["UNCOVERED"], s=counts["SHORT"],
                     p=counts["SINGLE-POINT"], o=counts["OK"]))
    lines += ["", "| Status | Role | Skill | Need | Qualified | Gap | Who / notes |",
              "|---|---|---|---|---|---|---|"]
    for r in report:
        notes = ", ".join(r["qualified"]) or "-"
        if r["expired"]:
            notes += f" | expired (retrain first): {', '.join(r['expired'])}"
        if r["near"]:
            notes += f" | one level away: {', '.join(r['near'])}"
        lines.append(f"| {r['status']} | {r['role']} | {r['skill']} | "
                     f"L{r['min_level']} x{r['min_coverage']} | {len(r['qualified'])} | "
                     f"{r['gap']} | {notes} |")
    if person_gaps:
        lines += ["", "## Per-person gaps (training plan input)", ""]
        for person in sorted(person_gaps):
            lines.append(f"- **{person}**: " + "; ".join(sorted(person_gaps[person])))
    if warnings:
        lines += ["", "## Data warnings", ""] + [f"- {w}" for w in warnings]
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Role x skill training-coverage gap report "
                    "(uncovered / short / single-point-of-failure).")
    ap.add_argument("--requirements", required=True,
                    help="CSV: role,skill,min_level,min_coverage")
    ap.add_argument("--staff", required=True,
                    help="CSV: person,role,skill,level[,expiry_date]")
    ap.add_argument("--today", default=date.today().isoformat(),
                    help="reference date YYYY-MM-DD (default: today)")
    ap.add_argument("--out", help="write Markdown report here (default: stdout)")
    ap.add_argument("--gaps-csv", help="also write the gap table as CSV here")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 if any requirement is UNCOVERED or SHORT")
    args = ap.parse_args(argv)
    try:
        today = parse_date(args.today, "--today")
        req = read_csv(args.requirements, ["role", "skill", "min_level", "min_coverage"])
        staff = read_csv(args.staff, ["person", "role", "skill", "level"])
        if not req:
            raise ValueError("requirements CSV has no data rows")
        report, person_gaps, warnings = analyse(req, staff, today)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    text = render(report, person_gaps, warnings, today)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {args.out}")
    else:
        print(text)
    if args.gaps_csv:
        with open(args.gaps_csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["status", "role", "skill", "min_level", "min_coverage",
                        "qualified_count", "gap", "qualified", "expired", "one_level_away"])
            for r in report:
                w.writerow([r["status"], r["role"], r["skill"], r["min_level"],
                            r["min_coverage"], len(r["qualified"]), r["gap"],
                            ";".join(r["qualified"]), ";".join(r["expired"]),
                            ";".join(r["near"])])
        print(f"wrote {args.gaps_csv}")
    if args.strict and any(r["status"] in ("UNCOVERED", "SHORT") for r in report):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
