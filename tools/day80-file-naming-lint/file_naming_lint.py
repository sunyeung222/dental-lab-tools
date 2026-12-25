#!/usr/bin/env python3
"""Filename lint for dental-lab case/model folders.

Catches the naming habits that break downstream automation and
traceability: spaces and non-ASCII names (slicers, laser software and
zip archives mangle them), 'final_v2' / copy markers (which file is
the released one?), case-only duplicates (collide on Windows shares),
overlong names and Windows-reserved stems. Read-only: it reports,
never renames. Pure standard library.
"""
import argparse
import os
import re
import sys
from collections import defaultdict

WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL",
                    *(f"COM{i}" for i in range(1, 10)),
                    *(f"LPT{i}" for i in range(1, 10))}
COPY_MARKERS = re.compile(r"(\(\d+\)|副本|copy|复制|备份|bak$|~$)", re.IGNORECASE)
VERSION_CHAOS = re.compile(r"(final|最终|定稿|latest|new\d*$|v\d+[-_]v\d+)", re.IGNORECASE)


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="文件夹命名规范检查：空格/中文名/final 乱版/副本标记/"
                    "大小写重名/超长/保留名，只报告不改名。"
                    " / Lint case/model filenames; report only, never rename.")
    p.add_argument("folder", help="folder to scan (recursive)")
    p.add_argument("--ext", default="stl,3mf,obj,ply,csv,pdf,docx,xlsx",
                   help="comma-separated extensions to check (default dental set; "
                        "'all' for every file)")
    p.add_argument("--pattern",
                   help="optional regex every basename must fully match, "
                        r"e.g. 'CASE-\d{6}_(upper|lower)_v\d+\.stl'")
    p.add_argument("--require-token",
                   help="optional regex that must appear in every name, "
                        r"e.g. '\d{8}' for a date stamp")
    p.add_argument("--max-len", type=int, default=80,
                   help="maximum filename length in characters (default 80)")
    p.add_argument("--strict", action="store_true",
                   help="exit 1 if any finding is raised")
    return p.parse_args(argv)


def check_name(name, args):
    findings = []
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    if " " in name:
        findings.append("SPACE")
    if any(ord(c) > 127 for c in name):
        findings.append("NON-ASCII")
    if name != name.strip() or stem.endswith((" ", ".")):
        findings.append("TRAILING-SPACE-OR-DOT")
    if ext and ext != ext.lower():
        findings.append("UPPERCASE-EXT")
    if stem.count(".") >= 1 and re.search(r"\.(stl|3mf|obj|csv|pdf)$", stem, re.I):
        findings.append("DOUBLE-EXT")
    if COPY_MARKERS.search(stem):
        findings.append("COPY-MARKER")
    if VERSION_CHAOS.search(stem):
        findings.append("VERSION-CHAOS")
    if len(name) > args.max_len:
        findings.append(f"TOO-LONG({len(name)}>{args.max_len})")
    if stem.upper() in WINDOWS_RESERVED:
        findings.append("WINDOWS-RESERVED")
    if re.search(r"[#%&{}\\<>*?/$!'\":@+`=|]", name):
        findings.append("RISKY-CHAR")
    if args.pattern and not re.fullmatch(args.pattern, name):
        findings.append("PATTERN-MISMATCH")
    if args.require_token and not re.search(args.require_token, name):
        findings.append("MISSING-TOKEN")
    return findings


def main(argv=None):
    args = parse_args(argv)
    if not os.path.isdir(args.folder):
        print(f"not a folder: {args.folder}", file=sys.stderr)
        return 2
    exts = None if args.ext.strip().lower() == "all" else {
        e.strip().lower().lstrip(".") for e in args.ext.split(",") if e.strip()}
    files = []
    for root, _dirs, names in os.walk(args.folder):
        for name in sorted(names):
            if exts is not None:
                ext = name.rpartition(".")[2].lower()
                if ext not in exts:
                    continue
            files.append(os.path.join(root, name))
    if not files:
        print(f"no matching files under {args.folder}")
        return 0

    by_lower = defaultdict(list)
    for path in files:
        by_lower[os.path.basename(path).lower()].append(path)

    total_findings = 0
    by_code = defaultdict(int)
    for path in files:
        name = os.path.basename(path)
        findings = check_name(name, args)
        dupes = by_lower[name.lower()]
        if len(dupes) > 1 and len({os.path.basename(d) for d in dupes}) > 1:
            findings.append("CASE-ONLY-DUPLICATE")
        elif len(dupes) > 1:
            findings.append("DUPLICATE-BASENAME")
        if findings:
            total_findings += len(findings)
            for f in findings:
                by_code[f.split("(")[0]] += 1
            rel = os.path.relpath(path, args.folder)
            print(f"{rel}\n    {', '.join(findings)}")
    clean = len(files) - sum(1 for p in files
                             if check_name(os.path.basename(p), args)
                             or len(by_lower[os.path.basename(p).lower()]) > 1)
    print(f"\n{len(files)} file(s) checked, {clean} clean, "
          f"{total_findings} finding(s)")
    if by_code:
        print("by code: " + ", ".join(f"{k}={v}" for k, v in sorted(by_code.items())))
    return 1 if (args.strict and total_findings) else 0


if __name__ == "__main__":
    sys.exit(main())
