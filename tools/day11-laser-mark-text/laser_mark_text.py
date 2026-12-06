#!/usr/bin/env python3
"""laser-mark-text — Day 11 of dental-lab-tools.

Laser-mark text generator with a check character, for clear aligners,
surgical guides, braces / orthoses and other small 3D-printed medical
devices.

Real pain point: the markable area on an aligner or a guide is tiny, so
the laser text has to be short — but it is also the last line of defence
against mixing up cases, arches (upper/lower) and stages on the bench.
Hand-typed mark text fails in predictable ways: a transposed digit, the
wrong arch letter, a stage number copied from the previous tray, or a
string too long for the marking window that gets silently truncated by
the laser software. This tool generates the mark text from structured
fields, appends a check character so a mis-copied mark can be caught
when it is read back, enforces a maximum length, and refuses duplicate
marks inside one batch.

Mark format (payload + "-" + check character):

    <PREFIX><YYMMDD><SEQ3>-<ARCH><STAGE2>-<CHECK>
    e.g. AL261206001-U12-4

  PREFIX  device code, 2 letters: AL aligner, GD surgical guide,
          BR brace / external fixator, IN orthotic insole,
          DT denture, IM implant component (or any 2 letters A-Z)
  YYMMDD  production date
  SEQ3    sequence number within the day, 001-999
  ARCH    U upper / L lower / B both / X not applicable
  STAGE2  aligner stage or step number 01-99; 00 when not applicable
  CHECK   one check character (0-9A-Z) computed from the payload with
          a documented weighted-sum-mod-36 scheme (see check_char())

Commands:
  --generate   one mark from --prefix/--date/--seq/--arch/--stage
  --verify     check a mark read back off a finished part
  --batch      CSV in (case_id,arch,stage) -> CSV out with mark_text;
               sequence numbers are assigned in file order starting at
               --seq-start; duplicate case/arch/stage rows are rejected
  --template   write an example batch input CSV

Only A-Z, 0-9 and "-" ever appear in the output, so the text is safe
for common laser marking fonts. --max-len (default 18) is enforced:
a mark that does not fit the marking window is an error, never a
silent truncation.

Usage:
    python3 laser_mark_text.py --generate --prefix AL --date 2026-12-06 \\
        --seq 1 --arch U --stage 12
    python3 laser_mark_text.py --verify AL261206001-U12-4
    python3 laser_mark_text.py --batch cases.csv --out marks.csv \\
        --prefix AL --date 2026-12-06 --seq-start 1
    python3 laser_mark_text.py --template --out cases.csv
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import date
from pathlib import Path

CHECK_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
KNOWN_PREFIXES = {
    "AL": "clear aligner",
    "GD": "surgical guide",
    "BR": "brace / external fixator",
    "IN": "orthotic insole",
    "DT": "denture",
    "IM": "implant component",
}
ARCHES = {"U": "upper", "L": "lower", "B": "both", "X": "n/a"}
DEFAULT_MAX_LEN = 18
BATCH_COLUMNS = ["case_id", "arch", "stage"]
MARK_RE = re.compile(
    r"^([A-Z]{2})(\d{6})(\d{3})-([ULBX])(\d{2})-([0-9A-Z])$")


def check_char(payload: str) -> str:
    """Weighted sum mod 36 over the payload characters.

    Character values: 0-9 -> 0-9, A-Z -> 10-35, '-' -> 36.
    Weights cycle 1, 3, 7, 9 (all coprime with 36 for the digit/letter
    values that matter in practice), so a single substituted character
    or a transposition of neighbouring different characters changes
    the check character in the overwhelming majority of cases. This is
    a transcription guard for bench read-back, not a cryptographic MAC.
    """
    total = 0
    weights = (1, 3, 7, 9)
    for i, ch in enumerate(payload):
        if ch == "-":
            value = 36
        else:
            value = CHECK_ALPHABET.index(ch)
        total += weights[i % len(weights)] * value
    return CHECK_ALPHABET[total % 36]


def build_mark(prefix: str, prod_date: date, seq: int, arch: str,
               stage: int) -> str:
    payload = (f"{prefix}{prod_date:%y%m%d}{seq:03d}"
               f"-{arch}{stage:02d}")
    return f"{payload}-{check_char(payload)}"


def validate_fields(prefix: str, seq: int, arch: str, stage: int) -> str | None:
    """Return an error message, or None when the fields are usable."""
    if not re.fullmatch(r"[A-Z]{2}", prefix or ""):
        return (f"prefix must be exactly 2 letters A-Z, got {prefix!r} "
                f"(known: {', '.join(sorted(KNOWN_PREFIXES))})")
    if not 1 <= seq <= 999:
        return f"sequence must be 1-999, got {seq}"
    if arch not in ARCHES:
        return (f"arch must be one of U (upper), L (lower), B (both), "
                f"X (n/a), got {arch!r}")
    if not 0 <= stage <= 99:
        return f"stage must be 0-99 (00 = not applicable), got {stage}"
    return None


def parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"cannot parse date {text!r}; expected YYYY-MM-DD")


def do_generate(args) -> int:
    prefix = (args.prefix or "").upper()
    arch = (args.arch or "").upper()
    missing = [n for n, v in (("--prefix", args.prefix),
                              ("--date", args.date),
                              ("--seq", args.seq),
                              ("--arch", args.arch),
                              ("--stage", args.stage)) if v is None]
    if missing:
        print(f"error: --generate needs {', '.join(missing)}",
              file=sys.stderr)
        return 1
    err = validate_fields(prefix, args.seq, arch, args.stage)
    if err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    try:
        prod_date = parse_date(args.date)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    mark = build_mark(prefix, prod_date, args.seq, arch, args.stage)
    if len(mark) > args.max_len:
        print(f"error: mark {mark} is {len(mark)} characters, over the "
              f"--max-len {args.max_len} marking window; shorten the "
              f"format instead of truncating", file=sys.stderr)
        return 1
    kind = KNOWN_PREFIXES.get(prefix, "custom device code")
    print(mark)
    print(f"  {kind}, produced {prod_date.isoformat()}, "
          f"seq {args.seq:03d}, arch {arch} ({ARCHES[arch]}), "
          f"stage {args.stage:02d}, length {len(mark)}")
    return 0


def do_verify(args) -> int:
    mark = (args.verify or "").strip().upper()
    m = MARK_RE.match(mark)
    if not m:
        print(f"INVALID: {mark!r} does not match the mark format "
              f"<PREFIX><YYMMDD><SEQ3>-<ARCH><STAGE2>-<CHECK>, "
              f"e.g. AL261206001-U12-4", file=sys.stderr)
        return 1
    prefix, yymmdd, seq, arch, stage, check = m.groups()
    payload = mark.rsplit("-", 1)[0]
    expected = check_char(payload)
    if check != expected:
        print(f"INVALID: {mark} — check character should be {expected}, "
              f"not {check}; the mark was mis-copied or the part is "
              f"mis-marked, do not release it on this reading",
              file=sys.stderr)
        return 1
    kind = KNOWN_PREFIXES.get(prefix, "custom device code")
    print(f"VALID: {mark} — {kind}, date 20{yymmdd[:2]}-{yymmdd[2:4]}-"
          f"{yymmdd[4:]}, seq {seq}, arch {arch} ({ARCHES[arch]}), "
          f"stage {stage}")
    return 0


def do_batch(args) -> int:
    prefix = (args.prefix or "").upper()
    missing = [n for n, v in (("--prefix", args.prefix),
                              ("--date", args.date),
                              ("--out", args.out)) if v is None]
    if missing:
        print(f"error: --batch needs {', '.join(missing)}", file=sys.stderr)
        return 1
    try:
        prod_date = parse_date(args.date)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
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

    seen: dict[tuple, int] = {}
    out_rows = []
    for i, row in enumerate(rows, start=2):
        case_id = (row["case_id"] or "").strip()
        arch = (row["arch"] or "").strip().upper()
        stage_text = (row["stage"] or "").strip()
        if not case_id:
            print(f"error: {in_path} line {i}: empty case_id",
                  file=sys.stderr)
            return 1
        try:
            stage = int(stage_text)
        except ValueError:
            print(f"error: {in_path} line {i}: stage {stage_text!r} is "
                  f"not an integer", file=sys.stderr)
            return 1
        seq = args.seq_start + len(out_rows)
        err = validate_fields(prefix, seq, arch, stage)
        if err:
            print(f"error: {in_path} line {i} (case {case_id}): {err}",
                  file=sys.stderr)
            return 1
        key = (case_id, arch, stage)
        if key in seen:
            print(f"error: {in_path} line {i}: duplicate case/arch/stage "
                  f"{case_id}/{arch}/{stage:02d} (first seen on line "
                  f"{seen[key]}); two identical parts in one marking "
                  f"batch usually means a copied row", file=sys.stderr)
            return 1
        seen[key] = i
        mark = build_mark(prefix, prod_date, seq, arch, stage)
        if len(mark) > args.max_len:
            print(f"error: mark {mark} is {len(mark)} characters, over "
                  f"the --max-len {args.max_len} marking window",
                  file=sys.stderr)
            return 1
        out_rows.append({"case_id": case_id, "arch": arch,
                         "stage": f"{stage:02d}", "seq": f"{seq:03d}",
                         "mark_text": mark})

    with open(args.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["case_id", "arch", "stage", "seq", "mark_text"])
        writer.writeheader()
        writer.writerows(out_rows)
    print(f"{len(out_rows)} mark(s) written to {args.out} "
          f"({prefix}, {prod_date.isoformat()}, "
          f"seq {args.seq_start:03d}-{args.seq_start + len(out_rows) - 1:03d}):")
    for row in out_rows:
        print(f"  {row['case_id']:<14} {row['arch']} stage {row['stage']}  "
              f"{row['mark_text']}")
    return 0


def do_template(args) -> int:
    if not args.out:
        print("error: --template needs --out <file.csv>", file=sys.stderr)
        return 1
    rows = [
        {"case_id": "CASE-2601", "arch": "U", "stage": "12"},
        {"case_id": "CASE-2601", "arch": "L", "stage": "12"},
        {"case_id": "CASE-2602", "arch": "U", "stage": "3"},
        {"case_id": "CASE-2603", "arch": "L", "stage": "21"},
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
        description="Generate and verify laser-mark text for aligners, "
                    "surgical guides, braces and insoles: structured "
                    "device/date/sequence/arch/stage fields plus a check "
                    "character, with a marking-window length limit and "
                    "duplicate detection in batch mode.")
    parser.add_argument("--generate", action="store_true",
                        help="generate one mark")
    parser.add_argument("--verify", metavar="MARK",
                        help="verify a mark read back off a finished part")
    parser.add_argument("--batch", metavar="CASES.CSV",
                        help="batch input CSV (case_id,arch,stage)")
    parser.add_argument("--template", action="store_true",
                        help="write an example batch input CSV to --out")
    parser.add_argument("--out", help="output CSV path (batch/template)")
    parser.add_argument("--prefix",
                        help="2-letter device code: AL aligner, GD guide, "
                             "BR brace, IN insole, DT denture, IM implant")
    parser.add_argument("--date", help="production date YYYY-MM-DD")
    parser.add_argument("--seq", type=int, help="sequence number 1-999")
    parser.add_argument("--seq-start", type=int, default=1,
                        help="first sequence number in batch mode "
                             "(default 1)")
    parser.add_argument("--arch",
                        help="U upper, L lower, B both, X not applicable")
    parser.add_argument("--stage", type=int,
                        help="stage/step number 0-99 (00 = n/a)")
    parser.add_argument("--max-len", type=int, default=DEFAULT_MAX_LEN,
                        help=f"marking-window length limit "
                             f"(default {DEFAULT_MAX_LEN}); longer marks "
                             f"are an error, never truncated")
    args = parser.parse_args(argv)

    if args.template:
        return do_template(args)
    if args.generate:
        return do_generate(args)
    if args.verify:
        return do_verify(args)
    if args.batch:
        return do_batch(args)
    parser.error("give one of --generate, --verify, --batch or --template")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
