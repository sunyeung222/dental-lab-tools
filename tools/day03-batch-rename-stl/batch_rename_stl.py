#!/usr/bin/env python3
"""batch-rename-stl — Day 03 of dental-lab-tools.

Rename STL files to the production naming rule, driven by a mapping CSV.

Real pain point: models arrive from the scanner / designer with names like
`scan_20261204_001.stl` or `final_v2 (1).stl`. On the production floor every
file must be traceable by case, jaw and step, e.g.
`ALN-0042-U-S03.stl`. Renaming 50 files by hand is slow and error-prone;
a wrong name can send the wrong tray to the wrong patient.

Naming rule (fixed, documented here and in the README):
    ALN-<case_id>-<jaw>-S<step:02d>.stl
    jaw: U (upper) or L (lower); step: 1..99

Input: mapping CSV with columns source, case_id, jaw, step
    source,case_id,jaw,step
    scan_20261204_001.stl,0042,U,3
    final_v2 (1).stl,0042,L,3

Safety:
  * Dry run is the DEFAULT: prints the plan and changes nothing.
  * `--apply` performs the renames.
  * Collision: two sources mapping to the same target, or a target that
    already exists, aborts that row (reported, exit code 1) — never
    overwrites.
  * Missing source files are reported and skipped.
  * `--prefix` changes the ALN- prefix for other product lines
    (e.g. INS- for insoles, BRACE- for braces).

Usage:
    python3 batch_rename_stl.py --dir ./models --mapping mapping.csv
    python3 batch_rename_stl.py --dir ./models --mapping mapping.csv --apply
    python3 batch_rename_stl.py --dir ./models --mapping mapping.csv --apply --prefix INS-
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

CASE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$")


def target_name(case_id: str, jaw: str, step: int, prefix: str) -> str:
    return f"{prefix}{case_id}-{jaw}-S{step:02d}.stl"


def build_plan(directory: Path, mapping_path: Path, prefix: str):
    """Return (plan, errors). plan: list of (source_path, target_path)."""
    plan, errors = [], []
    seen_targets = {}
    with open(mapping_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError(f"{mapping_path}: empty mapping file")
        need = {"source", "case_id", "jaw", "step"}
        have = {(h or "").strip().lower() for h in reader.fieldnames if h}
        missing = need - have
        if missing:
            raise ValueError(
                f"{mapping_path}: missing column(s): {sorted(missing)} "
                f"(need source, case_id, jaw, step)")
        for lineno, rec in enumerate(reader, start=2):
            src_name = (rec.get("source") or "").strip()
            case_id = (rec.get("case_id") or "").strip()
            jaw = (rec.get("jaw") or "").strip().upper()
            step_raw = (rec.get("step") or "").strip()
            tag = f"line {lineno} ({src_name or '?'})"
            if not src_name:
                errors.append(f"{tag}: empty source, skipped")
                continue
            src = directory / src_name
            if not src.exists():
                errors.append(f"{tag}: source file not found, skipped")
                continue
            if not CASE_RE.match(case_id):
                errors.append(f"{tag}: invalid case_id '{case_id}', skipped")
                continue
            if jaw not in ("U", "L"):
                errors.append(f"{tag}: jaw must be U or L, got '{jaw}', skipped")
                continue
            try:
                step = int(step_raw)
            except ValueError:
                errors.append(f"{tag}: step must be an integer, got '{step_raw}', skipped")
                continue
            if not 1 <= step <= 99:
                errors.append(f"{tag}: step out of range 1..99: {step}, skipped")
                continue
            tgt_name = target_name(case_id, jaw, step, prefix)
            tgt = directory / tgt_name
            if tgt_name in seen_targets:
                errors.append(f"{tag}: target {tgt_name} already claimed by "
                              f"{seen_targets[tgt_name]}, skipped")
                continue
            if tgt.exists() and tgt.resolve() != src.resolve():
                errors.append(f"{tag}: target {tgt_name} already exists, skipped")
                continue
            seen_targets[tgt_name] = src_name
            plan.append((src, tgt))
    return plan, errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Rename STL files to the production naming rule "
                    "(dry run by default).")
    ap.add_argument("--dir", required=True, help="directory holding the STL files")
    ap.add_argument("--mapping", required=True, help="mapping CSV (source,case_id,jaw,step)")
    ap.add_argument("--apply", action="store_true",
                    help="actually rename (default: dry run only)")
    ap.add_argument("--prefix", default="ALN-",
                    help="file prefix, default ALN- (e.g. INS- for insoles)")
    args = ap.parse_args(argv)

    directory = Path(args.dir)
    if not directory.is_dir():
        print(f"error: --dir is not a directory: {directory}", file=sys.stderr)
        return 2
    try:
        plan, errors = build_plan(directory, Path(args.mapping), args.prefix)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    for e in errors:
        print(f"skip: {e}", file=sys.stderr)
    mode = "APPLY" if args.apply else "DRY-RUN"
    print(f"[{mode}] {len(plan)} rename(s) planned, {len(errors)} row(s) skipped")
    renamed = 0
    for src, tgt in plan:
        if src.name == tgt.name:
            print(f"  already named: {src.name}")
            continue
        print(f"  {src.name}  ->  {tgt.name}")
        if args.apply:
            try:
                src.rename(tgt)
                renamed += 1
            except OSError as e:
                print(f"  FAILED {src.name}: {e}", file=sys.stderr)
                errors.append(str(e))
    if args.apply:
        print(f"renamed {renamed} file(s)")
    else:
        print("dry run only — nothing changed. Add --apply to rename.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
