#!/usr/bin/env python3
"""qc-sampling-plan — Day 12 of dental-lab-tools.

Single-sampling inspection plan calculator (AQL scheme) for incoming
film/resin lots and finished aligner/guide/brace batches.

Real pain point: "inspect some of them" is not a QC plan. Without a
written sample size and accept/reject numbers, one inspector checks 5
pieces and passes a bad lot, the next checks 50 and fails a good one,
and neither decision can be defended in an audit. The standard answer
is an AQL sampling scheme (ISO 2859-1 / ANSI/ASQ Z1.4 / GB/T 2828.1):
lot size + inspection level -> code letter -> sample size n, and
AQL -> accept number Ac / reject number Re. This tool does that lookup
so the bench gets one unambiguous instruction: pull n pieces at
random, accept the lot if defectives <= Ac, reject if >= Re.

Implemented subset (normal inspection, single sampling):
  * general inspection levels I, II (default), III
  * AQL 0.65 / 1.0 / 1.5 / 2.5 / 4.0 / 6.5
  * arrow rule: where the table has a down-arrow, the first plan
    below the arrow is used (larger sample, same AQL column)
  * if the required sample size reaches the lot size, inspect 100%

IMPORTANT: this is a bench calculator for the common subset above,
not a substitute for the controlled copy of ISO 2859-1 / GB/T 2828.1.
Before using a plan in a regulated QMS record, verify n/Ac/Re against
the current standard held by your quality department, and record the
standard, level and AQL in the inspection record. Critical defects
(patient-safety related) are normally handled with an Ac=0 plan or
100% inspection under the device risk file, not by picking a small
AQL here — the tool prints that reminder for AQL <= 0.65.

Commands:
  --lot N --aql A [--level I|II|III] [--defects D]
      one plan; with --defects, also prints the ACCEPT/REJECT verdict
  --batch lots.csv --out plans.csv
      CSV in (lot_id,lot_size,aql,defects) -> CSV out with code
      letter, sample size, Ac, Re and verdict (defects may be blank
      when the inspection has not happened yet)
  --table [--level II] [--aql 2.5]
      print the plan for every lot-size band at one AQL (wall chart)
  --template --out lots.csv
      example batch input

Usage:
    python3 qc_sampling_plan.py --lot 850 --aql 2.5
    python3 qc_sampling_plan.py --lot 850 --aql 2.5 --defects 6
    python3 qc_sampling_plan.py --batch lots.csv --out plans.csv
    python3 qc_sampling_plan.py --table --aql 1.5
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

# Lot-size bands -> code letter at general inspection level II.
# (upper bound inclusive, code letter); level I is one letter lower,
# level III one letter higher (clamped at A / Q).
LOT_BANDS = [
    (8, "A"), (15, "B"), (25, "C"), (50, "D"), (90, "E"), (150, "F"),
    (280, "G"), (500, "H"), (1200, "J"), (3200, "K"), (10000, "L"),
    (35000, "M"), (150000, "N"), (500000, "P"), (None, "Q"),
]
CODE_ORDER = ["A", "B", "C", "D", "E", "F", "G", "H", "J", "K", "L",
              "M", "N", "P", "Q"]
SAMPLE_SIZE = {"A": 2, "B": 3, "C": 5, "D": 8, "E": 13, "F": 20,
               "G": 32, "H": 50, "J": 80, "K": 125, "L": 200,
               "M": 315, "N": 500, "P": 800, "Q": 1250}
AQLS = [0.65, 1.0, 1.5, 2.5, 4.0, 6.5]

# Accept numbers Ac (Re = Ac + 1) for normal inspection, single
# sampling, by code letter and AQL. None = down-arrow in the standard
# table: use the first plan below (next code letter, same AQL column).
AC_TABLE = {
    #        AQL: 0.65  1.0   1.5   2.5   4.0   6.5
    "A": [None, None, None, None, None, None],
    "B": [None, None, None, None, None, None],
    "C": [None, None, None, None, None, 0],
    "D": [None, None, None, None, 0, 1],
    "E": [None, None, None, 0, 1, 2],
    "F": [None, None, 0, 1, 2, 3],
    "G": [None, 0, 1, 2, 3, 5],
    "H": [0, 1, 2, 3, 5, 7],
    "J": [1, 2, 3, 5, 7, 10],
    "K": [2, 3, 5, 7, 10, 14],
    "L": [3, 5, 7, 10, 14, 21],
    "M": [5, 7, 10, 14, 21, None],
    "N": [7, 10, 14, 21, None, None],
    "P": [10, 14, 21, None, None, None],
    "Q": [14, 21, None, None, None, None],
}
# Note on the None cells at the bottom-right (large code letter, loose
# AQL): the standard table has up-arrows there (use the first plan
# above). resolve_plan() handles both directions.


def code_letter(lot_size: int, level: str) -> str:
    for upper, letter in LOT_BANDS:
        if upper is None or lot_size <= upper:
            base = letter
            break
    idx = CODE_ORDER.index(base)
    if level == "I":
        idx = max(0, idx - 1)
    elif level == "III":
        idx = min(len(CODE_ORDER) - 1, idx + 1)
    return CODE_ORDER[idx]


def resolve_plan(letter: str, aql: float) -> tuple[str, int, int, int]:
    """Return (effective letter, n, Ac, Re) applying the arrow rules."""
    col = AQLS.index(aql)
    idx = CODE_ORDER.index(letter)
    if AC_TABLE[letter][col] is not None:
        ac = AC_TABLE[letter][col]
        return letter, SAMPLE_SIZE[letter], ac, ac + 1
    # Down-arrow region (small letter / strict AQL): first plan below.
    # Up-arrow region (large letter / loose AQL): first plan above.
    # The diagonal layout means: if a plan exists further down this
    # column and we are above it, go down; otherwise go up.
    # Strict-AQL side: the nearest defined plan below is the arrow
    # target when the letter is small; loose-AQL side at the bottom of
    # the table arrows up. Decide by which side of the defined block
    # the letter sits on.
    defined = [i for i, code in enumerate(CODE_ORDER)
               if AC_TABLE[code][col] is not None]
    if idx < min(defined):
        target = CODE_ORDER[min(defined)]
    else:
        target = CODE_ORDER[max(defined)]
    ac = AC_TABLE[target][col]
    return target, SAMPLE_SIZE[target], ac, ac + 1


def plan(lot_size: int, aql: float, level: str) -> dict:
    if lot_size < 2:
        raise ValueError(f"lot size must be at least 2, got {lot_size}")
    if aql not in AQLS:
        raise ValueError(
            f"AQL must be one of {', '.join(str(a) for a in AQLS)} "
            f"(implemented subset), got {aql}")
    letter = code_letter(lot_size, level)
    eff_letter, n, ac, re_ = resolve_plan(letter, aql)
    hundred = n >= lot_size
    if hundred:
        n = lot_size
    return {"lot_size": lot_size, "level": level, "aql": aql,
            "code_letter": letter, "effective_letter": eff_letter,
            "sample_size": n, "ac": ac, "re": re_,
            "hundred_percent": hundred}


def verdict(p: dict, defects: int) -> str:
    if defects < 0:
        raise ValueError(f"defects cannot be negative, got {defects}")
    if defects > p["sample_size"]:
        raise ValueError(
            f"defects {defects} exceeds sample size {p['sample_size']}")
    return "ACCEPT" if defects <= p["ac"] else "REJECT"


def describe(p: dict) -> list[str]:
    lines = [
        f"lot size {p['lot_size']}, general inspection level "
        f"{p['level']}, AQL {p['aql']:g} (normal, single sampling)",
        f"code letter {p['code_letter']}"
        + (f" -> arrow rule -> plan {p['effective_letter']}"
           if p["effective_letter"] != p["code_letter"] else ""),
    ]
    if p["hundred_percent"]:
        lines.append(
            f"sample size reaches the lot size: inspect 100% "
            f"({p['sample_size']} pieces), Ac {p['ac']} / Re {p['re']}")
    else:
        lines.append(
            f"pull {p['sample_size']} pieces at random from the lot; "
            f"ACCEPT if defectives <= {p['ac']} (Ac), "
            f"REJECT if defectives >= {p['re']} (Re)")
    if p["aql"] <= 0.65:
        lines.append(
            "note: for critical (patient-safety) defects use an Ac=0 "
            "plan or 100% inspection per the device risk file, not a "
            "small AQL alone")
    lines.append(
        "verify against the controlled copy of ISO 2859-1 / "
        "GB/T 2828.1 before use in a regulated record")
    return lines


def do_single(args) -> int:
    try:
        p = plan(args.lot, args.aql, args.level)
        v = verdict(p, args.defects) if args.defects is not None else None
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for line in describe(p):
        print(line)
    if v is not None:
        print(f"defectives found: {args.defects} -> {v} the lot")
    return 0


BATCH_COLUMNS = ["lot_id", "lot_size", "aql", "defects"]


def do_batch(args) -> int:
    if not args.out:
        print("error: --batch needs --out <plans.csv>", file=sys.stderr)
        return 1
    in_path = Path(args.batch)
    if not in_path.exists():
        print(f"error: batch input {in_path} does not exist",
              file=sys.stderr)
        return 1
    with open(in_path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != BATCH_COLUMNS:
            print(f"error: {in_path}: expected header {BATCH_COLUMNS}; "
                  f"got {reader.fieldnames}", file=sys.stderr)
            return 1
        rows = list(reader)
    if not rows:
        print(f"error: {in_path} has no data rows", file=sys.stderr)
        return 1
    out_rows = []
    for i, row in enumerate(rows, start=2):
        lot_id = (row["lot_id"] or "").strip()
        try:
            lot_size = int(row["lot_size"])
            aql = float(row["aql"])
            defects_text = (row["defects"] or "").strip()
            defects = int(defects_text) if defects_text else None
            p = plan(lot_size, aql, args.level)
            v = verdict(p, defects) if defects is not None else ""
        except (TypeError, ValueError) as exc:
            print(f"error: {in_path} line {i} (lot {lot_id}): {exc}",
                  file=sys.stderr)
            return 1
        out_rows.append({
            "lot_id": lot_id, "lot_size": lot_size, "level": args.level,
            "aql": f"{aql:g}", "code_letter": p["code_letter"],
            "effective_letter": p["effective_letter"],
            "sample_size": p["sample_size"], "ac": p["ac"],
            "re": p["re"],
            "defects": "" if defects is None else defects,
            "verdict": v,
        })
    fields = list(out_rows[0].keys())
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(out_rows)
    print(f"{len(out_rows)} plan(s) written to {args.out} "
          f"(level {args.level}, normal single sampling):")
    for r in out_rows:
        tail = (f", defects {r['defects']} -> {r['verdict']}"
                if r["verdict"] else ", not yet inspected")
        print(f"  {r['lot_id']:<16} lot {r['lot_size']:>6}  "
              f"AQL {r['aql']:>4}  code {r['effective_letter']}  "
              f"n={r['sample_size']:<5} Ac={r['ac']:<3} Re={r['re']}{tail}")
    return 0


def do_table(args) -> int:
    if args.aql not in AQLS:
        print(f"error: AQL must be one of "
              f"{', '.join(str(a) for a in AQLS)}, got {args.aql}",
              file=sys.stderr)
        return 1
    print(f"single-sampling plans, normal inspection, general level "
          f"{args.level}, AQL {args.aql:g}:")
    print(f"{'lot size':<16} {'code':<5} {'n':>6} {'Ac':>4} {'Re':>4}")
    lower = 2
    for upper, _ in LOT_BANDS:
        representative = upper if upper is not None else 500001
        letter = code_letter(representative, args.level)
        eff, n, ac, re_ = resolve_plan(letter, args.aql)
        band = (f"{lower}-{upper}" if upper is not None
                else f"{lower}+")
        # n larger than the lot means 100% inspection for that band.
        n_text = f"{n}*" if upper is not None and n >= upper else str(n)
        print(f"{band:<16} {eff:<5} {n_text:>6} {ac:>4} {re_:>4}")
        if upper is not None:
            lower = upper + 1
    print("* n reaches the lot size in this band: inspect 100% (whenever n >= actual lot size, inspect the whole lot)")
    print("verify against the controlled copy of ISO 2859-1 / "
          "GB/T 2828.1 before use in a regulated record")
    return 0


def do_template(args) -> int:
    if not args.out:
        print("error: --template needs --out <lots.csv>", file=sys.stderr)
        return 1
    rows = [
        {"lot_id": "FILM-2026-1201", "lot_size": 850, "aql": "2.5",
         "defects": 3},
        {"lot_id": "RESIN-2026-1203", "lot_size": 120, "aql": "1.5",
         "defects": ""},
        {"lot_id": "ALIGNER-W49", "lot_size": 2400, "aql": "1.0",
         "defects": 4},
        {"lot_id": "GUIDE-W49", "lot_size": 60, "aql": "0.65",
         "defects": 0},
    ]
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=BATCH_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"template written to {args.out} "
          f"(columns: {', '.join(BATCH_COLUMNS)})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="AQL single-sampling plan calculator (normal "
                    "inspection): lot size + inspection level + AQL -> "
                    "code letter, sample size n, accept/reject numbers "
                    "Ac/Re, with ACCEPT/REJECT verdict and batch CSV.")
    parser.add_argument("--lot", type=int, help="lot size (pieces)")
    parser.add_argument("--aql", type=float,
                        help="AQL: one of 0.65, 1.0, 1.5, 2.5, 4.0, 6.5")
    parser.add_argument("--level", choices=["I", "II", "III"],
                        default="II",
                        help="general inspection level (default II)")
    parser.add_argument("--defects", type=int,
                        help="defectives found in the sample; prints "
                             "the ACCEPT/REJECT verdict")
    parser.add_argument("--batch", metavar="LOTS.CSV",
                        help="batch input CSV (lot_id,lot_size,aql,defects)")
    parser.add_argument("--out", help="output CSV path (batch/template)")
    parser.add_argument("--table", action="store_true",
                        help="print plans for every lot-size band "
                             "(needs --aql)")
    parser.add_argument("--template", action="store_true",
                        help="write an example batch input CSV to --out")
    args = parser.parse_args(argv)

    if args.template:
        return do_template(args)
    if args.table:
        if args.aql is None:
            parser.error("--table needs --aql")
        return do_table(args)
    if args.batch:
        return do_batch(args)
    if args.lot is not None:
        if args.aql is None:
            parser.error("--lot needs --aql")
        return do_single(args)
    parser.error("give --lot N --aql A, --batch, --table or --template")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
