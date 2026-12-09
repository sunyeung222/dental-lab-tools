#!/usr/bin/env python3
"""Case-ID check character: generate and verify transcription-proof case IDs.

On an aligner / guide / insole production floor the case ID is copied by
hand many times: order sheet -> tray label -> model base -> work order ->
laser mark -> packing list. One mistyped digit pairs the wrong model with
the wrong patient, and nothing looks wrong until fit-check or, worse,
delivery. A check character makes a mistyped ID fail loudly at the next
copy step instead of silently travelling with the part.

This tool issues IDs of the form PREFIX[-YYMMDD]-SEQ-CHECK, e.g.
CA-261209-00042-7, where CHECK is a Luhn mod-36 character computed over
the whole payload (prefix, date and sequence). Luhn mod-36 detects every
single-character substitution and most adjacent transpositions -- the two
errors hand-copying actually produces. It can also verify a list of IDs
typed back from trays, or a whole CSV column from the order system, and
flag duplicates (the same case issued twice is the other classic mix-up).

Important: a failed check means "stop and look at the source document",
never "fix the ID to the expected check character" -- the typo may be in
the payload, not the check character. The expected character is shown
only to help locate the discrepancy.

病例编号校验位生成与验证（Luhn mod-36，防手抄错位/串号）。纯标准库。
"""
import argparse
import csv
import datetime
import json
import re
import sys

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"  # base 36
VALUE = {c: i for i, c in enumerate(ALPHABET)}
ID_RE = re.compile(r"^([A-Z]{1,6})(?:-(\d{6}))?-(\d{1,10})-([0-9A-Z])$")


def check_char(payload):
    """Luhn mod-36 check character for an alphanumeric payload string."""
    total = 0
    # Rightmost payload character is doubled first (check char will sit
    # to its right and is never doubled during verification).
    for i, ch in enumerate(reversed(payload)):
        v = VALUE[ch]
        if i % 2 == 0:
            v *= 2
            v = v // 36 + v % 36  # digit-sum in base 36
        total += v
    return ALPHABET[(36 - total % 36) % 36]


def make_id(prefix, seq, date=None, width=5):
    prefix = prefix.upper()
    if not re.fullmatch(r"[A-Z]{1,6}", prefix):
        raise ValueError("prefix must be 1-6 letters A-Z, got %r" % prefix)
    if seq < 0:
        raise ValueError("sequence must be >= 0")
    seq_str = str(seq).zfill(width)
    if len(seq_str) > width:
        raise ValueError(
            "sequence %d overflows width %d -- widen --width before the "
            "batch wraps into duplicate-looking IDs" % (seq, width))
    parts = [prefix]
    if date:
        parts.append(date)
    parts.append(seq_str)
    payload = "".join(parts)
    return "-".join(parts + [check_char(payload)])


def verify_id(raw):
    """Return dict: ok, reason, expected check char when computable."""
    text = raw.strip()
    result = {"id": raw, "ok": False, "reason": "", "expected_check": None}
    if text != text.upper():
        result["reason"] = "lowercase letters (IDs are issued uppercase)"
        text = text.upper()
    m = ID_RE.match(text)
    if not m:
        result["reason"] = ("format mismatch, expected "
                            "PREFIX[-YYMMDD]-SEQ-CHECK")
        return result
    prefix, date, seq, check = m.groups()
    if date:
        try:
            datetime.datetime.strptime(date, "%y%m%d")
        except ValueError:
            result["reason"] = "date segment %s is not a real date" % date
            return result
    payload = prefix + (date or "") + seq
    expected = check_char(payload)
    result["expected_check"] = expected
    if check != expected:
        result["reason"] = ("check character mismatch (payload implies "
                            "%s) -- re-read the source, do not auto-fix"
                            % expected)
        return result
    if result["reason"]:  # lowercase warning but otherwise valid
        return result
    result["ok"] = True
    result["reason"] = "ok"
    return result


def cmd_gen(args):
    date = None
    if args.date:
        try:
            d = datetime.datetime.strptime(args.date, "%Y-%m-%d").date()
        except ValueError:
            print("error: --date must be YYYY-MM-DD", file=sys.stderr)
            return 2
        date = d.strftime("%y%m%d")
    elif not args.no_date:
        date = datetime.date.today().strftime("%y%m%d")
    try:
        ids = [make_id(args.prefix, args.start + i, date, args.width)
               for i in range(args.count)]
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(ids, indent=2))
    else:
        for case_id in ids:
            print(case_id)
    return 0


def collect_ids(args):
    ids = list(args.ids)
    if args.csv:
        with open(args.csv, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if args.column not in (reader.fieldnames or []):
                raise ValueError("column %r not in CSV header %s"
                                 % (args.column, reader.fieldnames))
            for row in reader:
                value = (row.get(args.column) or "").strip()
                if value:
                    ids.append(value)
    return ids


def cmd_verify(args):
    try:
        ids = collect_ids(args)
    except (OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if not ids:
        print("error: no IDs given (arguments or --csv)", file=sys.stderr)
        return 2
    results = [verify_id(i) for i in ids]
    seen = {}
    for r in results:
        key = r["id"].strip().upper()
        if key in seen:
            r["ok"] = False
            r["reason"] = "duplicate of an earlier ID in this list"
        seen[key] = True
    bad = [r for r in results if not r["ok"]]
    if args.json:
        print(json.dumps({"checked": len(results), "bad": len(bad),
                          "results": results}, indent=2,
                         ensure_ascii=False))
    else:
        for r in results:
            mark = "OK  " if r["ok"] else "FAIL"
            print("%s %s  %s" % (mark, r["id"], r["reason"]))
        print("%d checked, %d ok, %d failed"
              % (len(results), len(results) - len(bad), len(bad)))
    return 1 if (bad and args.strict) else 0


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Generate / verify case IDs with a Luhn mod-36 "
                    "check character (aligner, guide, insole cases).")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("gen", help="issue a batch of new case IDs")
    g.add_argument("--prefix", default="CA",
                   help="device prefix, 1-6 letters (CA aligner, "
                        "SG surgical guide, IN insole, DN denture)")
    g.add_argument("--start", type=int, default=1, help="first sequence")
    g.add_argument("--count", type=int, default=10, help="how many")
    g.add_argument("--width", type=int, default=5,
                   help="sequence zero-pad width")
    g.add_argument("--date", help="issue date YYYY-MM-DD (default today)")
    g.add_argument("--no-date", action="store_true",
                   help="omit the date segment")
    g.add_argument("--json", action="store_true")
    g.set_defaults(func=cmd_gen)

    v = sub.add_parser("verify", help="verify IDs copied from trays/orders")
    v.add_argument("ids", nargs="*", help="IDs to check")
    v.add_argument("--csv", help="CSV file to read IDs from")
    v.add_argument("--column", default="case_id",
                   help="CSV column holding the ID (default case_id)")
    v.add_argument("--strict", action="store_true",
                   help="exit 1 if any ID fails (for release checklists)")
    v.add_argument("--json", action="store_true")
    v.set_defaults(func=cmd_verify)

    args = p.parse_args(argv)
    if getattr(args, "count", 1) < 1:
        p.error("--count must be >= 1")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
