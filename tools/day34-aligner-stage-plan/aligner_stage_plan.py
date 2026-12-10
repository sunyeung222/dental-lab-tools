#!/usr/bin/env python3
"""Aligner stage-plan CSV validator -- catch plan errors pre-production.

A clear-aligner stage plan arrives as a table: stage number, arch,
which teeth carry attachments (and what type), where IPR
(interproximal reduction) happens and how much, wear days per
stage.  Production then prints/thermoforms every stage from it.
Table errors become physical errors: a skipped or duplicated
stage number, an attachment listed on a tooth of the wrong arch,
an FDI number that does not exist (19, 40), IPR of 2.0 mm typed
for 0.2, attachments that vanish for two stages and come back.
Each is cheap to catch in the CSV and expensive after printing.

This tool validates the plan CSV and reports errors (must fix,
exit 1) separately from warnings (review): per-arch stage
sequence continuity/duplicates, FDI tooth validity and arch
match, attachment teeth/type pairing, attachment appear/vanish/
reappear tracking, IPR amount range and per-contact totals, wear
days range, upper/lower stage-count mismatch, and total plan
duration.  `--sample` writes a synthetic example plan to start
from.  Screening ranges are defaults, not clinical guidance --
set them to your protocol.  Pure Python standard library.
Synthetic data only; no patient data.
"""

import argparse
import csv
import io
import json
import sys
from collections import defaultdict

ARCHES = {"u": "upper", "upper": "upper", "maxillary": "upper",
          "l": "lower", "lower": "lower", "mandibular": "lower"}
SAMPLE = """stage,arch,attachment_teeth,attachment_type,ipr_teeth,ipr_mm,wear_days
1,upper,13;23,rectangular,,,7
1,lower,33;43,rectangular,,,7
2,upper,13;23,rectangular,12-13,0.2,7
2,lower,33;43,rectangular,,,7
3,upper,13;23,rectangular,,,10
3,lower,33;43,rectangular,32-33,0.2,10
"""


def parse_fdi(text):
    """Return (tooth int or None, error or None). FDI: quadrant 1-4, tooth 1-8."""
    t = text.strip()
    if not t.isdigit() or len(t) != 2:
        return None, f"'{text}' is not a 2-digit FDI tooth number"
    q, n = int(t[0]), int(t[1])
    if q not in (1, 2, 3, 4) or not (1 <= n <= 8):
        return None, f"FDI {t} does not exist (quadrant 1-4, tooth 1-8)"
    return int(t), None


def tooth_arch(tooth):
    return "upper" if tooth // 10 in (1, 2) else "lower"


def split_list(text):
    return [p.strip() for p in (text or "").replace(",", ";").split(";")
            if p.strip()]


def validate(rows, ipr_max=0.5, wear_min=5, wear_max=21):
    errors, warnings = [], []
    stages = defaultdict(dict)          # arch -> stage -> row info
    ipr_totals = defaultdict(float)     # contact -> total mm
    for idx, row in enumerate(rows, start=2):  # CSV line (header = 1)
        where = f"line {idx}"
        arch = ARCHES.get((row.get("arch") or "").strip().lower())
        if arch is None:
            errors.append(f"{where}: arch '{row.get('arch')}' not upper/lower")
            continue
        try:
            stage = int((row.get("stage") or "").strip())
            if stage < 1:
                raise ValueError
        except ValueError:
            errors.append(f"{where}: stage '{row.get('stage')}' not a positive integer")
            continue
        if stage in stages[arch]:
            errors.append(f"{where}: duplicate {arch} stage {stage}")
            continue
        # attachments
        att_teeth, att_type = split_list(row.get("attachment_teeth")), \
            (row.get("attachment_type") or "").strip()
        teeth = []
        for t in att_teeth:
            tooth, err = parse_fdi(t)
            if err:
                errors.append(f"{where}: attachment tooth {err}")
            elif tooth_arch(tooth) != arch:
                errors.append(f"{where}: attachment tooth {tooth} is "
                              f"{tooth_arch(tooth)}, row arch is {arch}")
            else:
                teeth.append(tooth)
        if teeth and not att_type:
            errors.append(f"{where}: attachment teeth listed but "
                          f"attachment_type empty")
        if att_type and not att_teeth:
            errors.append(f"{where}: attachment_type '{att_type}' but no "
                          f"attachment_teeth")
        if len(teeth) != len(set(teeth)):
            warnings.append(f"{where}: duplicate attachment tooth in one stage")
        # IPR
        ipr_contacts = split_list(row.get("ipr_teeth"))
        ipr_raw = (row.get("ipr_mm") or "").strip()
        if ipr_contacts and not ipr_raw:
            errors.append(f"{where}: ipr_teeth listed but ipr_mm empty")
        if ipr_raw and not ipr_contacts:
            errors.append(f"{where}: ipr_mm given but no ipr_teeth contact")
        if ipr_raw:
            try:
                ipr = float(ipr_raw)
            except ValueError:
                errors.append(f"{where}: ipr_mm '{ipr_raw}' not a number")
                ipr = None
            if ipr is not None:
                if ipr <= 0:
                    errors.append(f"{where}: ipr_mm {ipr} must be positive")
                elif ipr > ipr_max:
                    errors.append(f"{where}: ipr_mm {ipr} over {ipr_max} mm "
                                  f"per contact -- decimal-point typo?")
                for contact in ipr_contacts:
                    parts = contact.replace(" ", "").split("-")
                    if len(parts) != 2:
                        errors.append(f"{where}: IPR contact '{contact}' "
                                      f"should look like 12-13")
                        continue
                    ok_contact = True
                    for p in parts:
                        tooth, err = parse_fdi(p)
                        if err:
                            errors.append(f"{where}: IPR tooth {err}")
                            ok_contact = False
                        elif tooth_arch(tooth) != arch:
                            errors.append(f"{where}: IPR tooth {tooth} is "
                                          f"{tooth_arch(tooth)}, row is {arch}")
                            ok_contact = False
                    if ok_contact:
                        ipr_totals[contact.replace(" ", "")] += ipr
        # wear days
        wear_raw = (row.get("wear_days") or "").strip()
        wear = None
        if wear_raw:
            try:
                wear = float(wear_raw)
                if not (wear_min <= wear <= wear_max):
                    warnings.append(f"{where}: wear_days {wear:g} outside "
                                    f"{wear_min}-{wear_max} screening range")
            except ValueError:
                errors.append(f"{where}: wear_days '{wear_raw}' not a number")
        stages[arch][stage] = {"attachment_teeth": sorted(set(teeth)),
                               "attachment_type": att_type, "wear_days": wear}
    if not stages:
        errors.append("no valid stage rows")
    summary = {}
    for arch, by_stage in sorted(stages.items()):
        nums = sorted(by_stage)
        missing = [s for s in range(1, nums[-1] + 1) if s not in by_stage]
        if missing:
            errors.append(f"{arch}: missing stage(s) {missing} "
                          f"(sequence must run 1..{nums[-1]})")
        # attachment continuity: vanish then reappear
        seen, gone = set(), set()
        for s in nums:
            cur = set(by_stage[s]["attachment_teeth"])
            for t in cur & gone:
                warnings.append(f"{arch} stage {s}: attachment on {t} "
                                f"reappears after disappearing -- intentional?")
            gone |= seen - cur
            seen |= cur
        total_wear = sum(v["wear_days"] or 0 for v in by_stage.values())
        summary[arch] = {"stages": len(nums), "max_stage": nums[-1],
                         "attachment_teeth_ever": sorted(seen),
                         "total_wear_days": total_wear}
    if len(summary) == 2:
        counts = [v["stages"] for v in summary.values()]
        if counts[0] != counts[1]:
            warnings.append(f"upper/lower stage counts differ "
                            f"({summary['upper']['stages']} vs "
                            f"{summary['lower']['stages']}) -- confirm "
                            f"passive stages are intended")
    for contact, total in sorted(ipr_totals.items()):
        if total > ipr_max:
            warnings.append(f"IPR contact {contact}: cumulative {total:.2f} mm "
                            f"over {ipr_max} mm screening cap")
    return {"errors": errors, "warnings": warnings, "summary": summary,
            "ipr_totals_mm": {k: round(v, 3) for k, v in sorted(ipr_totals.items())}}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Validate a clear-aligner stage-plan CSV: stage "
                    "sequence, FDI teeth, attachments, IPR, wear days.")
    ap.add_argument("csv", nargs="?", help="stage-plan CSV (see --sample)")
    ap.add_argument("--sample", action="store_true",
                    help="print a synthetic example plan CSV and exit")
    ap.add_argument("--ipr-max", type=float, default=0.5,
                    help="max IPR mm per contact screening cap (default 0.5)")
    ap.add_argument("--wear-min", type=float, default=5)
    ap.add_argument("--wear-max", type=float, default=21)
    ap.add_argument("--json", action="store_true", help="JSON output")
    args = ap.parse_args(argv)
    if args.sample:
        print(SAMPLE, end="")
        return 0
    if not args.csv:
        ap.error("give a CSV file or --sample")
    try:
        text = open(args.csv, newline="", encoding="utf-8-sig").read()
    except OSError as exc:
        print(f"{args.csv}: ERROR {exc}", file=sys.stderr)
        return 1
    rows = list(csv.DictReader(io.StringIO(text)))
    required = {"stage", "arch"}
    if not rows or not required <= set(rows[0]):
        print(f"{args.csv}: ERROR CSV needs at least stage,arch columns "
              f"(see --sample)", file=sys.stderr)
        return 1
    r = validate(rows, args.ipr_max, args.wear_min, args.wear_max)
    if args.json:
        print(json.dumps({"file": args.csv, **r}, indent=2))
    else:
        for arch, s in r["summary"].items():
            print(f"{arch}: {s['stages']} stages (1..{s['max_stage']}), "
                  f"attachments ever on {s['attachment_teeth_ever'] or 'none'}, "
                  f"total wear {s['total_wear_days']:g} days "
                  f"(~{s['total_wear_days']/7:.1f} weeks)")
        if r["ipr_totals_mm"]:
            print("IPR totals mm: " + ", ".join(
                f"{k}={v}" for k, v in r["ipr_totals_mm"].items()))
        for e in r["errors"]:
            print(f"ERROR {e}")
        for w in r["warnings"]:
            print(f"WARN  {w}")
        print(f"verdict: {'FAIL' if r['errors'] else 'PASS'} "
              f"({len(r['errors'])} errors, {len(r['warnings'])} warnings)")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
