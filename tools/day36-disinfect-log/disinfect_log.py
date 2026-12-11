#!/usr/bin/env python3
"""Cleaning/disinfection log: blank template generator + record checker.

Two jobs that come up at every aligner/guide/insole bench:
  --template N   print a blank log sheet (CSV) with N numbered rows to fill
                 in at the sink / UV cabinet;
  check LOG.csv  validate filled records: every batch has method, agent,
                 concentration and contact time where the method needs
                 them, an operator, and a pass/fail result; flag contact
                 times below your configured minimum and batches recorded
                 twice. Thresholds are screening defaults you set from
                 your own SOP / agent label, not disinfection guidance.
"""
import argparse
import csv
import json
import sys
from collections import Counter

FIELDS = ["date", "time", "batch_id", "device_type", "method", "agent",
          "concentration_pct", "contact_min", "operator", "result"]
# methods that need a chemical agent + concentration on the record
CHEMICAL = {"chemical", "immersion", "spray", "wipe"}
METHODS = CHEMICAL | {"uv", "steam", "ultrasonic", "dry_heat"}
SAMPLE = """date,time,batch_id,device_type,method,agent,concentration_pct,contact_min,operator,result
2026-12-11,09:10,B-2601,aligner,uv,,,10,op-a,pass
2026-12-11,09:40,B-2602,aligner,immersion,peroxide-based,3.0,15,op-a,pass
2026-12-11,10:05,B-2603,surgical_guide,ultrasonic,enzymatic,1.0,8,op-b,pass
2026-12-11,10:30,B-2604,insole,wipe,alcohol-based,70,2,op-b,pass
"""


def template(rows):
    lines = [",".join(FIELDS)]
    for i in range(1, rows + 1):
        lines.append(",".join(["", "", f"B-{i:04d}"] + [""] * 7))
    return "\n".join(lines) + "\n"


def check(rows, min_contact=None):
    """min_contact: dict method -> minimum minutes (your SOP values)."""
    min_contact = min_contact or {}
    errors, warnings = [], []
    batches = Counter()
    by_method, by_operator = Counter(), Counter()
    for i, r in enumerate(rows, start=2):
        g = lambda k: (r.get(k) or "").strip()
        batch, method, result = g("batch_id"), g("method").lower(), g("result").lower()
        if not any(g(k) for k in FIELDS if k != "batch_id"):
            continue                      # blank template row (id pre-printed)
        batches[batch] += 1
        by_method[method or "?"] += 1
        by_operator[g("operator") or "?"] += 1
        for k in ("date", "batch_id", "device_type", "method", "operator", "result"):
            if not g(k):
                errors.append(f"line {i}: missing {k}")
        if method and method not in METHODS:
            warnings.append(f"line {i}: unknown method {method!r} "
                            f"(known: {sorted(METHODS)})")
        if method in CHEMICAL:
            if not g("agent"):
                errors.append(f"line {i}: chemical method {method} without agent")
            if not g("concentration_pct"):
                errors.append(f"line {i}: chemical method {method} "
                                "without concentration_pct")
        conc = g("concentration_pct")
        if conc:
            try:
                v = float(conc)
                if not 0 < v <= 100:
                    errors.append(f"line {i}: concentration_pct {v} outside (0,100]")
            except ValueError:
                errors.append(f"line {i}: concentration_pct {conc!r} not a number")
        contact = g("contact_min")
        if not contact:
            errors.append(f"line {i}: missing contact_min")
        else:
            try:
                mins = float(contact)
                if mins <= 0:
                    errors.append(f"line {i}: contact_min {mins} <= 0")
                elif method in min_contact and mins < min_contact[method]:
                    warnings.append(
                        f"line {i}: {method} contact {mins} min below your "
                        f"configured minimum {min_contact[method]} min "
                        f"(batch {batch})")
            except ValueError:
                errors.append(f"line {i}: contact_min {contact!r} not a number")
        if result and result not in ("pass", "fail"):
            errors.append(f"line {i}: result {result!r} not pass/fail")
        if result == "fail":
            warnings.append(f"line {i}: batch {batch} recorded FAIL - "
                            "reprocess record expected")
    for batch, n in batches.items():
        if batch and n > 1:
            warnings.append(f"batch {batch} recorded {n} times "
                            "(reprocess or duplicate entry?)")
    return {"records": sum(batches.values()), "batches": len(batches),
            "by_method": dict(sorted(by_method.items())),
            "by_operator": dict(sorted(by_operator.items())),
            "errors": errors, "warnings": warnings}


def parse_min_contact(items):
    out = {}
    for it in items or []:
        if "=" not in it:
            raise SystemExit(f"--min-contact expects method=minutes, got {it!r}")
        k, v = it.split("=", 1)
        out[k.strip().lower()] = float(v)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Cleaning/disinfection log template + record checker")
    ap.add_argument("csv", nargs="?", help="filled log CSV to check")
    ap.add_argument("--template", type=int, metavar="N",
                    help="print blank log sheet with N numbered rows")
    ap.add_argument("--sample", action="store_true", help="print synthetic filled log")
    ap.add_argument("--min-contact", action="append", metavar="METHOD=MIN",
                    help="your SOP minimum contact minutes per method, "
                         "repeatable, e.g. --min-contact immersion=10 --min-contact uv=5")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.template:
        print(template(a.template), end="")
        return 0
    if a.sample:
        print(SAMPLE, end="")
        return 0
    if not a.csv:
        ap.error("give a log CSV, --template N or --sample")
    with open(a.csv, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    rep = check(rows, parse_min_contact(a.min_contact))
    if a.json:
        print(json.dumps(rep, indent=2, ensure_ascii=False))
    else:
        print(f"{rep['records']} records, {rep['batches']} batches; "
              f"methods {rep['by_method']}; operators {rep['by_operator']}")
        for w in rep["warnings"]:
            print(f"WARN: {w}")
        for e in rep["errors"]:
            print(f"ERROR: {e}")
        print("verdict: " + ("FAIL" if rep["errors"] else "PASS")
              + f" ({len(rep['errors'])} errors, {len(rep['warnings'])} warnings)")
    return 1 if rep["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
