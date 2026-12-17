#!/usr/bin/env python3
"""Verify barcode label text before printing (charset, length, check digit).

条码文本校验：矫治器/导板/义齿包装标签、周转盘标签在打印前，条码
文本常由编号规则拼出来——小写字母进 Code 39、EAN-13 校验位算错、
混入空格或中文，打印出来扫不出，只能整批撕标重打，还可能让追溯
断链。本工具在打印前批量校验：按码制查字符集与长度，EAN-13 /
UPC-A / ITF-14 复算校验位并给出正确值，Code 39 可选 Mod-43 校验
字符；重复条码文本（两件货同码）单独报警。支持单条 --text 快速查
和 CSV 批量查。

Pre-print check of label barcode text for aligner/guide/denture
packaging and tray labels: lowercase slipping into Code 39, a wrong
EAN-13 check digit, stray spaces or CJK characters all print fine and
scan never - the batch gets re-labelled and traceability breaks. This
tool checks charset and length per symbology, recomputes EAN-13 /
UPC-A / ITF-14 check digits (and optional Code 39 Mod-43), and flags
duplicate barcode text across rows. Single --text or batch CSV.

Pure stdlib. Synthetic example data only.
"""
import argparse
import csv
import json
import sys
from collections import Counter

CODE39_CHARS = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%")
CODE39_VALUES = {c: i for i, c in enumerate(
    "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%")}

SAMPLE = """\
label_id,barcode_text,symbology
LBL-01,WO2601-U-03,code39
LBL-02,wo2602-l-01,code39
LBL-03,5901234123457,ean13
LBL-04,5901234123458,ean13
LBL-05,036000291452,upca
LBL-06,WO2601-U-03,code39
LBL-07,CASE A01,code128
LBL-08,12345,itf14
"""


def gs1_check_digit(digits):
    """Check digit for EAN-13/UPC-A/ITF-14 body (without check digit)."""
    total = 0
    for i, ch in enumerate(reversed(digits)):
        total += int(ch) * (3 if i % 2 == 0 else 1)
    return str((10 - total % 10) % 10)


def verify(text, symbology, code39_check=False):
    """Return (ok, [problems], suggestion_or_None)."""
    sym = symbology.strip().lower().replace("-", "").replace("_", "")
    problems, suggestion = [], None
    if text != text.strip():
        problems.append("leading/trailing whitespace")
    t = text.strip()
    if not t:
        return False, ["empty barcode text"], None
    if sym in ("ean13", "upca", "itf14"):
        want = {"ean13": 13, "upca": 12, "itf14": 14}[sym]
        if not t.isdigit():
            problems.append(f"{sym} must be digits only")
        elif len(t) != want:
            problems.append(f"{sym} must be {want} digits, got {len(t)}")
            if len(t) == want - 1:
                suggestion = t + gs1_check_digit(t)
        else:
            correct = gs1_check_digit(t[:-1])
            if t[-1] != correct:
                problems.append(f"check digit {t[-1]} wrong, "
                                f"should be {correct}")
                suggestion = t[:-1] + correct
    elif sym == "code39":
        bad = sorted({c for c in t if c not in CODE39_CHARS})
        if bad:
            problems.append("characters not in Code 39: "
                            + " ".join(repr(c) for c in bad)
                            + " (lowercase is the usual culprit)")
            fixed = t.upper()
            if all(c in CODE39_CHARS for c in fixed):
                suggestion = fixed
        if "*" in t:
            problems.append("'*' is the Code 39 start/stop character, "
                            "do not include it in the text")
        if code39_check and not bad and len(t) >= 2:
            body, given = t[:-1], t[-1]
            want_c = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%"[
                sum(CODE39_VALUES[c] for c in body) % 43]
            if given != want_c:
                problems.append(f"Mod-43 check character {given!r} wrong, "
                                f"should be {want_c!r}")
                suggestion = body + want_c
    elif sym == "code128":
        bad = sorted({c for c in t if not (32 <= ord(c) <= 126)})
        if bad:
            problems.append("non-printable/non-ASCII characters: "
                            + " ".join(repr(c) for c in bad))
    else:
        problems.append(f"unknown symbology '{symbology}' "
                        f"(use code39/code128/ean13/upca/itf14)")
    return not problems, problems, suggestion


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Verify barcode label text (charset/length/check "
                    "digit) before printing.")
    p.add_argument("file", nargs="?", help="CSV: label_id,barcode_text,"
                                           "symbology")
    p.add_argument("--text", help="verify a single barcode text")
    p.add_argument("--symbology", default="code39",
                   help="symbology for --text (default code39)")
    p.add_argument("--code39-check", action="store_true",
                   help="treat last Code 39 character as Mod-43 check")
    p.add_argument("--json", action="store_true", help="JSON report")
    p.add_argument("--sample", action="store_true",
                   help="print synthetic sample CSV and exit")
    args = p.parse_args(argv)
    if args.sample:
        sys.stdout.write(SAMPLE); return 0
    rows = []
    if args.text is not None:
        rows = [{"label_id": "-", "barcode_text": args.text,
                 "symbology": args.symbology}]
    elif args.file:
        try:
            with open(args.file, newline="", encoding="utf-8-sig") as f:
                rows = [{(k or "").strip(): (v or "").strip()
                         for k, v in r.items() if k}
                        for r in csv.DictReader(f)]
        except OSError as e:
            print(f"error: {e}", file=sys.stderr); return 2
    else:
        p.error("give a CSV file or --text")
    results = []
    for r in rows:
        if not any(r.values()):
            continue
        ok, problems, suggestion = verify(
            r.get("barcode_text", ""), r.get("symbology", ""),
            code39_check=args.code39_check)
        results.append({"label_id": r.get("label_id", ""),
                        "barcode_text": r.get("barcode_text", ""),
                        "symbology": r.get("symbology", ""),
                        "ok": ok, "problems": problems,
                        "suggestion": suggestion})
    dupes = {t for t, n in Counter(
        r["barcode_text"] for r in results if r["barcode_text"]).items()
        if n > 1}
    failed = [r for r in results if not r["ok"]]
    if args.json:
        print(json.dumps({"checked": len(results), "failed": len(failed),
                          "duplicate_texts": sorted(dupes),
                          "results": results}, ensure_ascii=False, indent=2))
    else:
        for r in results:
            if r["ok"]:
                print(f"PASS {r['label_id']} {r['barcode_text']} "
                      f"({r['symbology']})")
            else:
                line = (f"FAIL {r['label_id']} {r['barcode_text']!r} "
                        f"({r['symbology']}): {'; '.join(r['problems'])}")
                if r["suggestion"]:
                    line += f"  -> use {r['suggestion']}"
                print(line)
        for t in sorted(dupes):
            ids = [r["label_id"] for r in results
                   if r["barcode_text"] == t]
            print(f"DUPLICATE barcode text {t!r} on labels "
                  f"{', '.join(ids)} - two items, one code, traceability "
                  f"breaks")
        print(f"{len(results)} labels checked, {len(failed)} failed, "
              f"{len(dupes)} duplicate texts")
    return 1 if failed or dupes else 0


if __name__ == "__main__":
    sys.exit(main())
