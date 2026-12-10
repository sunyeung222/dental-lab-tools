#!/usr/bin/env python3
"""Generate (and verify) the tool index for a tools/ directory tree.

A growing collection of small production tools -- STL checks,
thermoforming logs, QC registers -- is only useful if people can find
the right one.  Hand-maintained index tables drift: a tool lands
without an index row, a renamed directory leaves a dead link, a
README title changes but the index keeps the old wording.

This tool scans a tools directory (default: ./tools) where each
subdirectory is one tool containing a README.md, and:

  generate   prints a Markdown index table (day/number, tool link,
             one-line description taken from the README), sorted by
             directory name; --out writes it to a file instead.
  --check    compares the generated index against an existing index
             file (default: ./README.md): reports tools missing from
             the index, index rows pointing at directories that no
             longer exist, and tools without a README or self-test.
             Exit code 1 when anything is off, so it can gate a push.

Description extraction: the first non-heading, non-empty line of the
tool's README, truncated to a sane length.  Directory names like
day29-material-usage-est yield day "29" and slug
"material-usage-est"; other names are used as-is.

Pure Python standard library.  No company or patient data.
"""

import argparse
import json
import re
import sys
from pathlib import Path

DAY_RE = re.compile(r"^day(\d+)-(.+)$")
LINK_RE = re.compile(r"\(tools/([^)/]+)/?\)")
MAX_DESC = 140


def describe(readme: Path) -> str:
    """One-line description from a tool README (first prose line)."""
    try:
        lines = readme.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("```"):
            continue
        # Prefer the English half of a bilingual "中文 / English" line
        # (separator may be " / " or "）/ ").
        for m in re.finditer(r"/\s+", s):
            head, tail = s[:m.start()], s[m.end():].strip()
            if (any("\u4e00" <= c <= "\u9fff" for c in head)
                    and tail and tail[0].isascii() and tail[0].isupper()):
                s = tail
                break
        s = s.rstrip("。")
        if len(s) > MAX_DESC:
            s = s[:MAX_DESC - 1].rstrip() + "…"
        return s
    return ""


def scan(tools_dir: Path):
    """Return (tools, problems): list of dicts + list of problem strings."""
    tools, problems = [], []
    if not tools_dir.is_dir():
        raise ValueError(f"tools directory not found: {tools_dir}")
    for d in sorted(p for p in tools_dir.iterdir() if p.is_dir()):
        if d.name.startswith((".", "_")) or d.name == "__pycache__":
            continue
        m = DAY_RE.match(d.name)
        day = m.group(1).zfill(2) if m else ""
        slug = m.group(2) if m else d.name
        readme = d / "README.md"
        tests = sorted(d.glob("test_*.py"))
        if not readme.is_file():
            problems.append(f"{d.name}: no README.md")
        if not tests:
            problems.append(f"{d.name}: no self-test (test_*.py)")
        tools.append({
            "dir": d.name,
            "day": day,
            "slug": slug,
            "description": describe(readme) if readme.is_file() else "",
            "has_readme": readme.is_file(),
            "has_test": bool(tests),
        })
    return tools, problems


def render_index(tools, tools_prefix="tools"):
    lines = ["| Day | Tool | What it does |", "|---|---|---|"]
    for t in tools:
        desc = t["description"].replace("|", "\\|")
        lines.append(f"| {t['day']} | [{t['slug']}]"
                     f"({tools_prefix}/{t['dir']}/) | {desc} |")
    return "\n".join(lines) + "\n"


def check_index(tools, index_text):
    """Compare scanned tools against links present in an index file."""
    linked = set(LINK_RE.findall(index_text))
    on_disk = {t["dir"] for t in tools}
    problems = [f"{d}: on disk but missing from index"
                for d in sorted(on_disk - linked)]
    problems += [f"{d}: in index but directory does not exist"
                 for d in sorted(linked - on_disk)]
    return problems


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Generate a Markdown index of a tools/ directory "
                    "from each tool's README, or --check an existing "
                    "index for missing/stale rows.")
    p.add_argument("--tools-dir", default="tools",
                   help="directory containing one subdirectory per tool "
                        "(default: tools)")
    p.add_argument("--out", help="write the generated index to this file "
                                 "instead of stdout")
    p.add_argument("--check", metavar="INDEX",
                   help="verify INDEX (e.g. README.md) against the tools "
                        "on disk; exit 1 on any mismatch")
    p.add_argument("--json", action="store_true",
                   help="JSON output (tool list + problems)")
    a = p.parse_args(argv)

    try:
        tools, problems = scan(Path(a.tools_dir))
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    if a.check:
        index_path = Path(a.check)
        if not index_path.is_file():
            print(f"ERROR: index file not found: {index_path}",
                  file=sys.stderr)
            return 2
        problems += check_index(
            tools, index_path.read_text(encoding="utf-8"))

    if a.json:
        print(json.dumps({"tools": tools, "problems": problems},
                         indent=2, ensure_ascii=False))
    elif a.check:
        if problems:
            print(f"INDEX CHECK FAILED ({len(problems)} problem(s)):")
            for pr in problems:
                print(f"  - {pr}")
        else:
            print(f"Index OK: {len(tools)} tools, all indexed, "
                  "every tool has README + self-test.")
    else:
        index = render_index(tools)
        if a.out:
            Path(a.out).write_text(index, encoding="utf-8")
            print(f"Wrote {len(tools)}-tool index to {a.out}")
        else:
            print(index, end="")
        for pr in problems:
            print(f"WARNING: {pr}", file=sys.stderr)

    return 1 if (a.check and problems) else 0


if __name__ == "__main__":
    sys.exit(main())
