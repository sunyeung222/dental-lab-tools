#!/usr/bin/env python3
"""Tray / work-order labels from a CSV: validated, sorted, print-ready text.

Models, aligners, guides and insoles travel the floor in trays, and the
tray label is the only thing tying a physical part to its case, stage and
due date. Hand-written labels are where stages get swapped (upper stage 12
in the lower stage 21 tray), rush cases sit unnoticed at the bottom of
the pile, and a tray with no due date is discovered overdue at packing.
This tool turns the day's work-order CSV into fixed-width labels that can
go straight to a label printer or an A4 sheet for cutting:

- Every row is validated first: required fields present, due date is a
  real date, priority is a known value, quantity is a positive integer,
  and the same case+arch+stage does not appear twice (two trays claiming
  to be the same stage is a mix-up waiting to happen). Bad rows are
  reported with line numbers and NOT printed as labels -- a label with a
  guessed field is worse than no label.
- Labels print rush-first, then by due date, so the top of the stack is
  the order to work in. Overdue trays are marked OVERDUE on the label.
- Each label carries the case ID large, device/arch/stage, process step,
  quantity, due date and a checkbox row for the downstream steps, so the
  tray itself becomes the travelling checklist.

周转盘/工单标签文本生成（CSV 批量，校验+加急优先排序+逾期标记）。纯标准库。
"""
import argparse
import csv
import datetime
import json
import sys

WIDTH = 44          # printable columns on a 80mm label at default font
PRIORITIES = {"rush": 0, "urgent": 0, "加急": 0,
              "normal": 1, "普通": 1, "": 1,
              "low": 2, "低": 2}
REQUIRED = ("case_id", "device", "process", "due")
TEMPLATE = """case_id,device,arch,stage,process,qty,due,priority,operator
CA-261209-00042-7,aligner,upper,12,thermoforming,1,2026-12-10,normal,op-a
CA-261209-00042-7,aligner,lower,12,thermoforming,1,2026-12-10,normal,op-a
SG-261209-00007-3,surgical guide,,1,post-cure,1,2026-12-09,rush,op-b
IN-261209-0018-5,insole,left,,polishing,1,2026-12-11,normal,op-c
DN-261208-00031-2,denture,upper,,packing,1,2026-12-08,normal,op-a
"""


def parse_rows(path, today):
    """Return (labels, problems). Bad rows become problems, never labels."""
    labels, problems = [], []
    seen = {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError("CSV missing required column(s): %s (header: %s)"
                             % (", ".join(missing), reader.fieldnames))
        for lineno, row in enumerate(reader, start=2):
            row = {k: (v or "").strip() for k, v in row.items() if k}
            if not any(row.values()):
                continue
            errs = []
            for col in REQUIRED:
                if not row.get(col):
                    errs.append("missing %s" % col)
            due = None
            if row.get("due"):
                try:
                    due = datetime.date.fromisoformat(row["due"])
                except ValueError:
                    errs.append("due %r is not YYYY-MM-DD" % row["due"])
            prio_raw = row.get("priority", "").lower()
            if prio_raw not in PRIORITIES:
                errs.append("unknown priority %r (rush/normal/low)"
                            % row.get("priority"))
            qty = 1
            if row.get("qty"):
                try:
                    qty = int(row["qty"])
                    if qty < 1:
                        errs.append("qty must be >= 1")
                except ValueError:
                    errs.append("qty %r is not an integer" % row["qty"])
            stage = row.get("stage", "")
            if stage and not stage.isdigit():
                errs.append("stage %r is not a number" % stage)
            key = (row.get("case_id", "").upper(), row.get("arch", "").lower(),
                   stage, row.get("process", "").lower())
            if key in seen and not errs:
                errs.append("duplicate tray for same case/arch/stage/process "
                            "as line %d" % seen[key])
            if errs:
                problems.append({"line": lineno,
                                 "case_id": row.get("case_id", "?"),
                                 "errors": errs})
                continue
            seen[key] = lineno
            labels.append({
                "case_id": row["case_id"].upper(),
                "device": row["device"],
                "arch": row.get("arch", ""),
                "stage": stage,
                "process": row["process"],
                "qty": qty,
                "due": due,
                "priority": PRIORITIES[prio_raw],
                "priority_label": ("RUSH" if PRIORITIES[prio_raw] == 0 else
                                   "low" if PRIORITIES[prio_raw] == 2
                                   else "normal"),
                "operator": row.get("operator", ""),
                "overdue": due < today,
                "due_today": due == today,
            })
    labels.sort(key=lambda l: (l["priority"], l["due"], l["case_id"],
                               l["arch"], l["stage"]))
    return labels, problems


def _line(text=""):
    return "| " + text[:WIDTH - 4].ljust(WIDTH - 4) + " |"


def render_label(label, steps):
    border = "+" + "-" * (WIDTH - 2) + "+"
    flags = []
    if label["priority"] == 0:
        flags.append("*** RUSH ***")
    if label["overdue"]:
        flags.append("OVERDUE")
    elif label["due_today"]:
        flags.append("DUE TODAY")
    what = label["device"]
    if label["arch"]:
        what += " / " + label["arch"]
    if label["stage"]:
        what += " / stage " + label["stage"]
    lines = [border, _line(label["case_id"])]
    if flags:
        lines.append(_line(" ".join(flags)))
    lines += [_line(what),
             _line("process: %s    qty: %d" % (label["process"],
                                               label["qty"])),
             _line("due: %s%s" % (label["due"].isoformat(),
                                   "    op: " + label["operator"]
                                   if label["operator"] else ""))]
    if steps:
        lines.append(_line(" ".join("[ ]" + s for s in steps)))
    lines.append(border)
    return lines


def render(labels, steps, per_row, copies):
    blocks = []
    for label in labels:
        for _ in range(copies):
            blocks.append(render_label(label, steps))
    out = []
    for i in range(0, len(blocks), per_row):
        group = blocks[i:i + per_row]
        height = max(len(b) for b in group)
        for r in range(height):
            out.append("  ".join(b[r] if r < len(b) else " " * WIDTH
                                 for b in group).rstrip())
        out.append("")
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Generate validated tray/work-order labels from a "
                    "work-order CSV (rush first, overdue marked).")
    p.add_argument("csv", nargs="?", help="work-order CSV")
    p.add_argument("--template", action="store_true",
                   help="print a sample CSV and exit")
    p.add_argument("--today", help="reference date YYYY-MM-DD "
                   "(default: today; for reprinting a past day's stack)")
    p.add_argument("--steps", default="QC,pack",
                   help="comma-separated checkbox steps on each label "
                        "(empty string for none)")
    p.add_argument("--per-row", type=int, default=1,
                   help="labels side by side (A4 sheet: 2)")
    p.add_argument("--copies", type=int, default=1,
                   help="copies per label (tray + work order = 2)")
    p.add_argument("--process", help="only labels for this process step")
    p.add_argument("--strict", action="store_true",
                   help="exit 1 if any row was rejected")
    p.add_argument("--json", action="store_true",
                   help="machine-readable label/problem report instead "
                        "of printable labels")
    args = p.parse_args(argv)

    if args.template:
        print(TEMPLATE, end="")
        return 0
    if not args.csv:
        p.error("give a work-order CSV (or --template)")
    if args.per_row < 1 or args.copies < 1:
        p.error("--per-row and --copies must be >= 1")
    today = datetime.date.today()
    if args.today:
        try:
            today = datetime.date.fromisoformat(args.today)
        except ValueError:
            print("error: --today must be YYYY-MM-DD", file=sys.stderr)
            return 2
    try:
        labels, problems = parse_rows(args.csv, today)
    except (OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if args.process:
        labels = [l for l in labels
                  if l["process"].lower() == args.process.lower()]

    if args.json:
        print(json.dumps({
            "labels": [{**l, "due": l["due"].isoformat()} for l in labels],
            "problems": problems}, indent=2, ensure_ascii=False))
    else:
        steps = [s.strip() for s in args.steps.split(",") if s.strip()]
        if labels:
            print(render(labels, steps, args.per_row, args.copies))
        print("%d label(s) ready, %d row(s) rejected"
              % (len(labels) * args.copies, len(problems)),
              file=sys.stderr)
        for prob in problems:
            print("REJECTED line %d (%s): %s"
                  % (prob["line"], prob["case_id"],
                     "; ".join(prob["errors"])), file=sys.stderr)
    return 1 if (problems and args.strict) else 0


if __name__ == "__main__":
    sys.exit(main())
