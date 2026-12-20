#!/usr/bin/env python3
"""Aligner tray slot map: which tray, which slot, for every aligner.

A finished case is dozens of near-identical clear shells.  They get
packed into compartment trays, and the classic packing errors are a
missing stage, a duplicated stage, upper/lower swapped, or a stage
sequence that silently skips a number -- all invisible until the patient
opens the box.  This tool takes the packing list (one row per aligner),
checks stage completeness per case/arch, then assigns every aligner a
tray number and slot (row/column) in packing order and prints a tray map
the packer can tick off slot by slot.  Trays never mix cases, and a new
arch starts on a fresh tray row block so upper and lower cannot be
confused at a glance.

Packing CSV columns (header required):
    case_id, arch, stage
    arch: U/L (also upper/lower).  stage: positive integer.
Optional: stage_total (declared total per arch; checked if present).

Usage:
    python3 aligner_tray_map.py packing.csv
    python3 aligner_tray_map.py packing.csv --slots 12 --cols 4 \
        --csv-out tray_map.csv
Exit codes: 0 = complete & mapped, 1 = completeness problems,
2 = bad input.
"""
import argparse
import csv
import sys
from collections import defaultdict

REQUIRED = ["case_id", "arch", "stage"]
ARCH_ALIASES = {"u": "U", "upper": "U", "maxilla": "U",
                "l": "L", "lower": "L", "mandible": "L"}


def load_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError("empty CSV (no header row)")
        missing = [c for c in REQUIRED if c not in reader.fieldnames]
        if missing:
            raise ValueError(f"missing column(s): {', '.join(missing)}")
        rows = []
        for lineno, raw in enumerate(reader, start=2):
            if not any((v or "").strip() for v in raw.values()):
                continue
            case_id = (raw["case_id"] or "").strip()
            arch_raw = (raw["arch"] or "").strip().lower()
            if not case_id:
                raise ValueError(f"line {lineno}: empty case_id")
            if arch_raw not in ARCH_ALIASES:
                raise ValueError(
                    f"line {lineno}: arch {raw['arch']!r} not U/L "
                    f"(upper/lower also accepted)")
            try:
                stage = int((raw["stage"] or "").strip())
            except ValueError:
                raise ValueError(f"line {lineno}: stage is not an integer")
            if stage < 1:
                raise ValueError(f"line {lineno}: stage must be >= 1")
            total = None
            if (raw.get("stage_total") or "").strip():
                try:
                    total = int(raw["stage_total"].strip())
                except ValueError:
                    raise ValueError(f"line {lineno}: stage_total not integer")
                if total < 1:
                    raise ValueError(f"line {lineno}: stage_total must be >= 1")
            rows.append({"case_id": case_id, "arch": ARCH_ALIASES[arch_raw],
                         "stage": stage, "stage_total": total})
    if not rows:
        raise ValueError("no packing rows")
    return rows


def check_completeness(rows):
    """Per (case, arch): duplicates, gaps, declared-total mismatch."""
    groups = defaultdict(list)
    totals = {}
    problems = []
    for r in rows:
        groups[(r["case_id"], r["arch"])].append(r["stage"])
        if r["stage_total"] is not None:
            key = (r["case_id"], r["arch"])
            if key in totals and totals[key] != r["stage_total"]:
                problems.append(
                    f"{r['case_id']} {r['arch']}: conflicting stage_total "
                    f"{totals[key]} vs {r['stage_total']}")
            totals[key] = r["stage_total"]
    for (case_id, arch), stages in sorted(groups.items()):
        seen = defaultdict(int)
        for s in stages:
            seen[s] += 1
        for s, n in sorted(seen.items()):
            if n > 1:
                problems.append(
                    f"{case_id} {arch}: stage {s} appears {n} times "
                    f"(duplicate shell or double entry)")
        top = max(stages)
        declared = totals.get((case_id, arch))
        expected_top = declared if declared is not None else top
        missing = [s for s in range(1, expected_top + 1) if s not in seen]
        if missing:
            problems.append(
                f"{case_id} {arch}: missing stage(s) "
                f"{', '.join(map(str, missing))} of 1..{expected_top}")
        if declared is not None and top > declared:
            problems.append(
                f"{case_id} {arch}: stage {top} exceeds declared "
                f"stage_total {declared}")
    return problems


def assign_slots(rows, slots_per_tray, cols):
    """Packing order: case, then U before L, then stage.  New case = new
    tray; new arch starts a fresh tray too (upper/lower never share)."""
    ordered = sorted(rows, key=lambda r: (r["case_id"],
                                          0 if r["arch"] == "U" else 1,
                                          r["stage"]))
    assignments = []
    tray = 0
    slot_in_tray = slots_per_tray  # force first item onto tray 1
    current_group = None
    for r in ordered:
        group = (r["case_id"], r["arch"])
        if group != current_group or slot_in_tray >= slots_per_tray:
            tray += 1
            slot_in_tray = 0
            current_group = group
        slot_in_tray += 1
        row_idx = (slot_in_tray - 1) // cols + 1
        col_idx = (slot_in_tray - 1) % cols + 1
        assignments.append({**r, "tray": tray, "slot": slot_in_tray,
                            "row": row_idx, "col": col_idx})
    return assignments


def render(assignments, problems, slots_per_tray, cols):
    lines = []
    trays = defaultdict(list)
    for a in assignments:
        trays[a["tray"]].append(a)
    for tray in sorted(trays):
        items = trays[tray]
        head = items[0]
        lines.append(f"Tray {tray}: case {head['case_id']} "
                     f"arch {head['arch']} "
                     f"({len(items)}/{slots_per_tray} slots)")
        grid = {}
        for a in items:
            grid[(a["row"], a["col"])] = f"{a['arch']}{a['stage']:02d}"
        n_rows = (slots_per_tray + cols - 1) // cols
        for rr in range(1, n_rows + 1):
            cells = [grid.get((rr, cc), "  . ") for cc in range(1, cols + 1)]
            lines.append("  " + " | ".join(cells))
    for p in problems:
        lines.append(f"PROBLEM: {p}")
    lines.append(f"aligners: {len(assignments)}; trays: {len(trays)}; "
                 f"problems: {len(problems)}")
    return "\n".join(lines) + "\n"


def write_csv(assignments, path):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["case_id", "arch", "stage", "tray", "slot", "row", "col"])
        for a in assignments:
            w.writerow([a["case_id"], a["arch"], a["stage"], a["tray"],
                        a["slot"], a["row"], a["col"]])


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Assign aligners to tray slots and check stage "
                    "completeness per case/arch.")
    ap.add_argument("csv", help="packing CSV (case_id, arch, stage[, stage_total])")
    ap.add_argument("--slots", type=int, default=12,
                    help="slots per tray (default 12)")
    ap.add_argument("--cols", type=int, default=4,
                    help="tray grid columns (default 4)")
    ap.add_argument("--csv-out", help="also write slot assignments as CSV")
    args = ap.parse_args(argv)
    if args.slots < 1 or args.cols < 1 or args.cols > args.slots:
        print("error: need 1 <= cols <= slots", file=sys.stderr)
        return 2
    try:
        rows = load_rows(args.csv)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    problems = check_completeness(rows)
    assignments = assign_slots(rows, args.slots, args.cols)
    sys.stdout.write(render(assignments, problems, args.slots, args.cols))
    if args.csv_out:
        write_csv(assignments, args.csv_out)
        print(f"slot map written to {args.csv_out}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
