#!/usr/bin/env python3
"""package-checklist — Day 38 of dental-lab-tools.

Pre-shipment packaging check for clear-aligner / dental-device orders:
reads the packing list CSV, verifies stage completeness per arch, and
prints a tick-box checklist per order — or a HOLD verdict.

Real pain point: the last step before a box leaves is also where the
most embarrassing errors happen — stage 7 packed twice and stage 8
missing, upper and lower swapped, a label whose stage number does not
match the piece inside, or 19 aligners in a 20-stage order. None of
these is visible from the sealed box; all of them are visible in the
packing list if someone actually checks the sequence. This tool does
that check in a second and produces the paper checklist the packer
ticks off piece by piece.

Input CSV columns:
    order_id,device_type,arch,stage,quantity,label_text
  device_type : aligner / retainer / guide / insole / denture / splint / model
  arch        : upper / lower / left / right / na   (U/L also accepted)
  stage       : integer stage number for aligners; blank or 1 for
                single-piece devices
  quantity    : pieces of this line being packed (default 1)
  label_text  : text printed on the pouch/box label (optional; when
                present it must contain the order_id and, for
                aligners, the stage number)

Checks (ERROR -> order is HOLD, exit 1):
  * duplicate (arch, stage) line in an aligner order — two of one
    stage almost always means another stage is missing
  * missing stages in the 1..N sequence of an arch, where N is
    --expected-stages or the highest stage present
  * quantity <= 0, non-integer stage, unknown device_type / arch
  * label_text that does not contain the order_id, or (aligner) does
    not contain the stage number as a standalone number
Warnings (exit 0, exit 1 with --strict):
  * aligner order with only one arch present (check the other arch
    is really not part of this shipment)
  * quantity > 1 on a single aligner stage line (spare? or miscount?)
  * no label_text column values at all (labels cannot be verified)

Usage:
    python3 package_checklist.py packing.csv
    python3 package_checklist.py packing.csv --expected-stages 20
    python3 package_checklist.py packing.csv --checklist checklist.md
    python3 package_checklist.py --sample > packing.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

DEVICES = {"aligner", "retainer", "guide", "insole", "denture", "splint", "model"}
ARCH_ALIASES = {"u": "upper", "upper": "upper", "maxillary": "upper",
                "l": "lower", "lower": "lower", "mandibular": "lower",
                "left": "left", "right": "right", "na": "na", "n/a": "na", "": "na"}

SAMPLE = """order_id,device_type,arch,stage,quantity,label_text
ORD-2026-001,aligner,upper,1,1,ORD-2026-001 U stage 1
ORD-2026-001,aligner,upper,2,1,ORD-2026-001 U stage 2
ORD-2026-001,aligner,upper,3,1,ORD-2026-001 U stage 3
ORD-2026-001,aligner,lower,1,1,ORD-2026-001 L stage 1
ORD-2026-001,aligner,lower,2,1,ORD-2026-001 L stage 2
ORD-2026-001,aligner,lower,3,1,ORD-2026-001 L stage 3
ORD-2026-002,retainer,upper,1,1,ORD-2026-002 upper retainer
ORD-2026-002,retainer,lower,1,1,ORD-2026-002 lower retainer
ORD-2026-003,insole,left,1,1,ORD-2026-003 left insole
ORD-2026-003,insole,right,1,1,ORD-2026-003 right insole
"""


class InputError(Exception):
    """Unreadable input (exit 2)."""


def load_rows(path: Path) -> list[dict]:
    if not path.is_file():
        raise InputError(f"file not found: {path}")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise InputError(str(exc)) from exc
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames is None:
        raise InputError("empty CSV (no header row)")
    fields = {f.strip().lower() for f in reader.fieldnames if f}
    for required in ("order_id", "device_type"):
        if required not in fields:
            raise InputError(f"missing required column: {required}")
    rows = []
    for lineno, raw in enumerate(reader, start=2):
        row = {(k or "").strip().lower(): (v or "").strip()
               for k, v in raw.items() if k}
        if not any(row.values()):
            continue
        row["_line"] = lineno
        rows.append(row)
    if not rows:
        raise InputError("no data rows in CSV")
    return rows


def check(rows: list[dict], expected_stages: int | None) -> dict:
    orders: dict[str, dict] = {}
    for row in rows:
        oid = row.get("order_id", "")
        order = orders.setdefault(oid, {"order_id": oid, "lines": [],
                                        "errors": [], "warnings": []})
        line = row["_line"]
        device = row.get("device_type", "").lower()
        arch_raw = row.get("arch", "").lower()
        arch = ARCH_ALIASES.get(arch_raw)
        stage_raw = row.get("stage", "")
        qty_raw = row.get("quantity", "") or "1"
        label = row.get("label_text", "")

        if not oid:
            order["errors"].append(f"line {line}: empty order_id")
        if device not in DEVICES:
            order["errors"].append(
                f"line {line}: unknown device_type {device!r} "
                f"(expected one of {sorted(DEVICES)})")
        if arch is None:
            order["errors"].append(f"line {line}: unknown arch {arch_raw!r}")
            arch = arch_raw or "na"
        stage = None
        if stage_raw:
            try:
                stage = int(stage_raw)
                if stage < 1:
                    raise ValueError
            except ValueError:
                order["errors"].append(
                    f"line {line}: stage {stage_raw!r} is not a positive integer")
        elif device == "aligner":
            order["errors"].append(f"line {line}: aligner line without a stage number")
        try:
            qty = int(qty_raw)
            if qty <= 0:
                raise ValueError
        except ValueError:
            order["errors"].append(
                f"line {line}: quantity {qty_raw!r} is not a positive integer")
            qty = 0
        if device == "aligner" and qty > 1:
            order["warnings"].append(
                f"line {line}: {qty} pieces of one aligner stage "
                f"({arch} stage {stage}) — spare, or miscount?")
        if label:
            if oid and oid not in label:
                order["errors"].append(
                    f"line {line}: label {label!r} does not contain order_id {oid!r}")
            if device == "aligner" and stage is not None:
                nums = re.findall(r"\d+", label.replace(oid, ""))
                if str(stage) not in nums:
                    order["errors"].append(
                        f"line {line}: label {label!r} does not show stage {stage}")
        order["lines"].append({"line": line, "device_type": device,
                                "arch": arch, "stage": stage,
                                "quantity": qty, "label_text": label})

    for order in orders.values():
        aligner = [l for l in order["lines"] if l["device_type"] == "aligner"]
        if aligner:
            arches = {l["arch"] for l in aligner}
            if len(arches) == 1 and "na" not in arches:
                order["warnings"].append(
                    f"aligner order has only the {next(iter(arches))} arch — "
                    "confirm the other arch is not part of this shipment")
            by_arch: dict[str, list[int]] = defaultdict(list)
            for l in aligner:
                if l["stage"] is not None:
                    by_arch[l["arch"]].append(l["stage"])
            for arch, stages in sorted(by_arch.items()):
                seen, dups = set(), set()
                for s in stages:
                    (dups if s in seen else seen).add(s)
                for s in sorted(dups):
                    order["errors"].append(
                        f"{arch} stage {s} appears {stages.count(s)} times — "
                        "duplicate piece, another stage is probably missing")
                top = expected_stages or max(stages)
                missing = [s for s in range(1, top + 1) if s not in seen]
                if missing:
                    order["errors"].append(
                        f"{arch} arch missing stage(s) {missing} "
                        f"(expected 1..{top}, packed {sorted(seen)})")
                extra = [s for s in seen if expected_stages and s > expected_stages]
                if extra:
                    order["errors"].append(
                        f"{arch} arch has stage(s) {sorted(extra)} beyond "
                        f"expected {expected_stages} stages")
        if not any(l["label_text"] for l in order["lines"]):
            order["warnings"].append(
                "no label_text given — printed labels cannot be verified")
        order["pieces"] = sum(l["quantity"] for l in order["lines"])
        order["verdict"] = "HOLD" if order["errors"] else "READY"
    return {"orders": list(orders.values())}


def render_checklist(result: dict) -> str:
    out = ["# Packaging checklist / 包装核对清单", ""]
    for order in result["orders"]:
        out.append(f"## {order['order_id']} — {order['verdict']} "
                   f"({order['pieces']} piece(s))")
        for l in sorted(order["lines"],
                        key=lambda x: (x["arch"], x["stage"] or 0)):
            stage = f" stage {l['stage']}" if l["stage"] else ""
            label = f" — label: {l['label_text']}" if l["label_text"] else ""
            out.append(f"- [ ] {l['device_type']} {l['arch']}{stage} "
                       f"x{l['quantity']}{label}")
        for e in order["errors"]:
            out.append(f"- **HOLD: {e}**")
        for w in order["warnings"]:
            out.append(f"- note: {w}")
        out.append("- [ ] packer sign / date: __________   "
                   "checker sign / date: __________")
        out.append("")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Packaging checklist + stage-completeness check "
                    "for aligner/device orders.")
    ap.add_argument("csv_file", nargs="?", help="packing list CSV")
    ap.add_argument("--expected-stages", type=int, default=None,
                    help="expected aligner stages per arch (e.g. 20)")
    ap.add_argument("--checklist", metavar="FILE",
                    help="also write the tick-box checklist Markdown to FILE")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--strict", action="store_true",
                    help="warnings also fail (exit 1)")
    ap.add_argument("--sample", action="store_true",
                    help="print a synthetic sample packing list and exit")
    args = ap.parse_args(argv)

    if args.sample:
        print(SAMPLE, end="")
        return 0
    if not args.csv_file:
        ap.error("csv_file is required (or use --sample)")
    if args.expected_stages is not None and args.expected_stages < 1:
        ap.error("--expected-stages must be >= 1")
    try:
        rows = load_rows(Path(args.csv_file))
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = check(rows, args.expected_stages)
    if args.checklist:
        Path(args.checklist).write_text(render_checklist(result),
                                         encoding="utf-8")
    errors = sum(len(o["errors"]) for o in result["orders"])
    warnings = sum(len(o["warnings"]) for o in result["orders"])
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        for order in result["orders"]:
            print(f"{order['order_id']}: {order['verdict']} "
                  f"({order['pieces']} piece(s), {len(order['lines'])} line(s))")
            for e in order["errors"]:
                print(f"  ERROR: {e}")
            for w in order["warnings"]:
                print(f"  warning: {w}")
        print(f"TOTAL: {len(result['orders'])} order(s), "
              f"{errors} error(s), {warnings} warning(s)")
        if args.checklist:
            print(f"checklist written to {args.checklist}")
    if errors or (args.strict and warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
