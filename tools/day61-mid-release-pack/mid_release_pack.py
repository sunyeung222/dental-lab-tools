#!/usr/bin/env python3
"""Mid-release pack audit for a dayNN-<name> tool collection.

Before tagging a release (v0.5.0 midway, v1.0.0 at the end) somebody has
to prove the pack is complete: every tool folder has a runnable main
program, a README and a self-test; day numbers have no gaps or
duplicates; the root README index lists every tool exactly once; no
placeholder/TODO text or hard-coded personal paths slipped in.  Doing
that by eye across 60+ folders misses things.  This tool scans the tree
and emits a release manifest (Markdown) plus a PASS/FAIL verdict, so a
release is cut from evidence, not memory.
"""
import argparse
import os
import re
import sys

DAY_RE = re.compile(r"^day(\d+)-(.+)$")
# Only comment-style unfinished markers count: a tool that *discusses* or
# *detects* TODOs (e.g. an SOP checker) must not flag itself.
PLACEHOLDER_RE = re.compile(
    r"(^\s*(#|//|<!--|/\*)\s*(TODO|FIXME|XXX)\b|^\s*(TODO|FIXME):)",
    re.IGNORECASE | re.MULTILINE)
HARDCODED_RE = re.compile(r"(/home/[A-Za-z0-9_.-]+/|[A-Za-z]:\\Users\\)")


def scan(root):
    tools_dir = os.path.join(root, "tools")
    if not os.path.isdir(tools_dir):
        raise ValueError(f"no tools/ directory under {root}")
    tools, problems = [], []
    seen_days = {}
    for name in sorted(os.listdir(tools_dir)):
        path = os.path.join(tools_dir, name)
        if not os.path.isdir(path) or name.startswith("."):
            continue
        m = DAY_RE.match(name)
        if not m:
            problems.append(f"{name}: folder does not match dayNN-<name>")
            continue
        day = int(m.group(1))
        if day in seen_days:
            problems.append(f"day {day}: duplicate folders {seen_days[day]} and {name}")
        seen_days[day] = name
        files = sorted(f for f in os.listdir(path) if os.path.isfile(os.path.join(path, f)))
        mains = [f for f in files if f.endswith(".py") and not f.startswith("test_")]
        tests = [f for f in files if f.startswith("test_") and f.endswith(".py")]
        readme = "README.md" in files
        entry = dict(day=day, name=m.group(2), folder=name, files=files,
                     mains=mains, tests=tests, readme=readme)
        if not mains:
            problems.append(f"{name}: no main .py program")
        if not tests:
            problems.append(f"{name}: no test_*.py self-test")
        if not readme:
            problems.append(f"{name}: no README.md")
        for f in files:
            if f.endswith((".py", ".md")):
                try:
                    text = open(os.path.join(path, f), encoding="utf-8").read()
                except (OSError, UnicodeDecodeError):
                    problems.append(f"{name}/{f}: unreadable / not UTF-8")
                    continue
                # the scanner itself legitimately contains these patterns
                if f == os.path.basename(__file__):
                    continue
                if not f.startswith("test_") and PLACEHOLDER_RE.search(text):
                    problems.append(f"{name}/{f}: unfinished TODO/FIXME marker present")
                if HARDCODED_RE.search(text):
                    problems.append(f"{name}/{f}: hard-coded personal path present")
        tools.append(entry)
    tools.sort(key=lambda t: t["day"])
    if tools:
        present = {t["day"] for t in tools}
        gaps = [d for d in range(min(present), max(present) + 1) if d not in present]
        for d in gaps:
            problems.append(f"day {d}: missing from sequence")
    # root README index cross-check
    root_readme = os.path.join(root, "README.md")
    if os.path.isfile(root_readme):
        text = open(root_readme, encoding="utf-8").read()
        for t in tools:
            n = text.count(f"tools/{t['folder']}/")
            if n == 0:
                problems.append(f"root README index missing {t['folder']}")
            elif n > 1:
                problems.append(f"root README index lists {t['folder']} {n} times")
    else:
        problems.append("root README.md missing")
    return tools, problems


def manifest(tools, problems, version):
    lines = [f"# Release pack {version}", "",
             f"{len(tools)} tools (day {tools[0]['day']}–{tools[-1]['day']})"
             if tools else "0 tools",
             "", "| Day | Tool | Main | Self-test | README |",
             "|---|---|---|---|---|"]
    for t in tools:
        lines.append(f"| {t['day']:02d} | {t['name']} | {', '.join(t['mains']) or '-'} "
                     f"| {', '.join(t['tests']) or '-'} | {'yes' if t['readme'] else 'NO'} |")
    lines += ["", "## Audit", ""]
    if problems:
        lines += [f"- PROBLEM: {p}" for p in problems]
        lines += ["", f"Verdict: FAIL — {len(problems)} problem(s); fix before tagging {version}."]
    else:
        lines += ["- All tools complete: main program, self-test and README present; "
                  "day sequence contiguous; root index matches; no placeholders or "
                  "hard-coded personal paths.",
                  "", f"Verdict: PASS — pack is ready to tag {version}."]
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Audit a dayNN-<name> tool collection before a release tag: "
                    "completeness, day-number gaps/duplicates, root-index match, "
                    "placeholder and hard-coded-path scan; emits a release manifest.")
    p.add_argument("--root", default=".",
                   help="repository root containing tools/ and README.md (default: .)")
    p.add_argument("--version", default="v0.5.0", help="release version label (default v0.5.0)")
    p.add_argument("--expect", type=int,
                   help="expected tool count; mismatch is a problem")
    p.add_argument("--out", help="write the manifest Markdown to this file (also printed)")
    args = p.parse_args(argv)
    try:
        tools, problems = scan(args.root)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.expect is not None and len(tools) != args.expect:
        problems.append(f"expected {args.expect} tools, found {len(tools)}")
    text = manifest(tools, problems, args.version)
    sys.stdout.write(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
