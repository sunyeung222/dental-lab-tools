#!/usr/bin/env python3
"""SOP completeness check: word count, clause numbering, required sections.

A controlled SOP for a 3D-printing process (thermoforming, post-cure,
cleaning/disinfection, packaging) fails review for boring mechanical
reasons far more often than for technical ones: clause 4.2 deleted in an
edit but 4.3 never renumbered, a "Records" section that exists in the
template but was never filled in, a TODO left by the drafter that survives
into the approved version, cross-references pointing at clauses that no
longer exist. Reviewers catch these late; a script catches them before
the document enters the approval workflow. This tool checks a Markdown or
plain-text SOP for:

- Size: CJK characters + Latin words (counted separately, summed), lines,
  clause count — so "is this SOP complete or a stub?" has a number.
- Clause numbering integrity: gaps (1, 2, 4), duplicates, out-of-order
  clauses, orphans (2.1 without 2), level jumps (1 then 1.1.1).
- Required sections present as headings (default bilingual set:
  purpose/scope/responsibilities/procedure/records/references —
  目的/范围/职责/程序/记录/引用文件), configurable with --require.
- Empty sections (heading with no body) and leftover placeholders
  (TODO / TBD / XXX / 待定 / 待补充 / 待填写), with line numbers.

Exit code 0 normally; --strict exits 1 when any issue is found, for use
in a document-release checklist.

SOP 字数/条款号完整性检查（缺号/重号/孤儿条款/空章节/占位符/必备章节）。
纯标准库。
"""
import argparse
import json
import re
import sys

TEMPLATE = """# SOP-TF-001 Thermoforming of clear aligners 热成型操作规程

## 1 Purpose 目的
Define the thermoforming process so aligner thickness and fit stay within
specification from batch to batch.

## 2 Scope 范围
Applies to single-layer TPU film thermoformed over 3D-printed models.

## 3 Responsibilities 职责
### 3.1 Operator
Runs forming, trimming and first-piece check.
### 3.2 QC
Releases or rejects the batch.

## 4 Procedure 程序
### 4.1 Model check
Verify model ID against the work order before forming.
### 4.2 Forming
Heat film to the recipe temperature, form, cool before removal.
### 4.3 Trimming and finishing
Trim to the marked line, polish edges, laser-mark the aligner.

## 5 Records 记录
Batch record with film lot, machine ID, temperature and operator sign-off.

## 6 References 引用文件
ISO 13485; equipment manual for the forming machine.
"""

DEFAULT_REQUIRED = [
    ("purpose", ["purpose", "目的"]),
    ("scope", ["scope", "范围", "适用范围"]),
    ("responsibilities", ["responsibilities", "responsibility", "职责"]),
    ("procedure", ["procedure", "程序", "操作步骤", "流程"]),
    ("records", ["records", "记录"]),
    ("references", ["references", "引用", "参考文件"]),
]

PLACEHOLDERS = ["TODO", "TBD", "XXX", "待定", "待补充", "待填写"]

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
CLAUSE_RE = re.compile(r"^(\d+(?:\.\d+){0,3})[\s.、:：]+(\S.*)$")
CJK_RE = re.compile(r"[一-鿿]")
LATIN_RE = re.compile(r"[A-Za-z][A-Za-z0-9'_-]*")


def parse(text, headings_only=False):
    """Return dict with counts, clauses [(num_tuple, title, line)], headings,
    empty sections, placeholders."""
    lines = text.splitlines()
    cjk = len(CJK_RE.findall(text))
    latin = len(LATIN_RE.findall(text))
    headings = []      # (level, text, line_no)
    clauses = []       # (tuple, title, line_no)
    placeholders = []  # (token, line_no)
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        m = HEADING_RE.match(stripped)
        if m:
            level, htext = len(m.group(1)), m.group(2)
            headings.append((level, htext, i))
            cm = CLAUSE_RE.match(htext)
            if cm:
                clauses.append((tuple(int(x) for x in cm.group(1).split(".")),
                                cm.group(2), i))
        elif not headings_only:
            cm = CLAUSE_RE.match(stripped)
            # plain-text clause: number + title, not a sentence (no trailing
            # period, reasonably short) to avoid catching numbered steps
            if cm and len(stripped) <= 80 and not stripped.endswith(("。", ".")):
                clauses.append((tuple(int(x) for x in cm.group(1).split(".")),
                                cm.group(2), i))
        for tok in PLACEHOLDERS:
            if tok in line:
                placeholders.append((tok, i))
    # empty sections: heading with no body text and no sub-headings before
    # the next heading of the same or higher level
    empty = []
    for idx, (level, htext, line_no) in enumerate(headings):
        end = len(lines)
        has_sub = False
        for level2, _, line_no2 in headings[idx + 1:]:
            if level2 <= level:
                end = line_no2 - 1
                break
            has_sub = True
        body = [l for l in lines[line_no:end]
                if l.strip() and not HEADING_RE.match(l.strip())]
        if not body and not has_sub:
            empty.append((htext, line_no))
    return {"lines": len(lines), "cjk_chars": cjk, "latin_words": latin,
            "total_words": cjk + latin, "headings": headings,
            "clauses": clauses, "empty_sections": empty,
            "placeholders": placeholders}


def check_numbering(clauses):
    """Return list of issue strings."""
    issues = []
    seen = {}
    prev = None
    for num, title, line_no in clauses:
        key = ".".join(map(str, num))
        if num in seen:
            issues.append(f"duplicate clause {key} (lines {seen[num]} and {line_no})")
        seen[num] = line_no
        if prev is not None and num < prev:
            issues.append(f"clause {key} out of order at line {line_no} "
                          f"(after {'.'.join(map(str, prev))})")
        if len(num) > 1 and num[:-1] not in seen:
            issues.append(f"orphan clause {key} at line {line_no}: "
                          f"parent {'.'.join(map(str, num[:-1]))} missing")
        prev = num
    # gaps within each parent group
    groups = {}
    for num, _, _ in clauses:
        groups.setdefault(num[:-1], set()).add(num[-1])
    for parent, kids in sorted(groups.items()):
        for n in range(min(kids), max(kids) + 1):
            if n not in kids:
                prefix = ".".join(map(str, parent))
                label = f"{prefix}.{n}" if prefix else str(n)
                issues.append(f"missing clause {label} (gap in sequence)")
    return issues


def check_required(headings, required):
    """required: list of (label, [keywords]). Search heading texts."""
    texts = [h[1].lower() for h in headings]
    missing = []
    for label, keywords in required:
        if not any(kw.lower() in t for t in texts for kw in keywords):
            missing.append(label)
    return missing


def analyse(text, required=DEFAULT_REQUIRED, headings_only=False):
    p = parse(text, headings_only)
    issues = check_numbering(p["clauses"])
    for htext, line_no in p["empty_sections"]:
        issues.append(f"empty section '{htext}' at line {line_no}")
    for tok, line_no in p["placeholders"]:
        issues.append(f"placeholder '{tok}' at line {line_no}")
    missing = check_required(p["headings"], required) if required else []
    for label in missing:
        issues.append(f"missing required section: {label}")
    return {**p, "issues": issues, "missing_sections": missing}


def render(name, r):
    lines = [f"{name}: {r['total_words']} words "
             f"(CJK {r['cjk_chars']} + Latin {r['latin_words']}), "
             f"{r['lines']} lines, {len(r['clauses'])} clauses, "
             f"{len(r['headings'])} headings"]
    if r["issues"]:
        lines.append(f"  {len(r['issues'])} issue(s):")
        lines += [f"  - {i}" for i in r["issues"]]
    else:
        lines.append("  no issues found")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Check an SOP (Markdown/text): word count, clause "
                    "numbering integrity, required sections, placeholders.")
    p.add_argument("files", nargs="*", help="SOP file(s) to check")
    p.add_argument("--template", action="store_true",
                   help="print a clean example SOP and exit")
    p.add_argument("--require",
                   help="comma-separated required heading keywords "
                        "(replaces the default bilingual set)")
    p.add_argument("--no-require", action="store_true",
                   help="skip required-section check")
    p.add_argument("--headings-only", action="store_true",
                   help="only treat Markdown headings as clauses "
                        "(ignore plain-text numbered lines)")
    p.add_argument("--strict", action="store_true",
                   help="exit 1 if any issue is found")
    p.add_argument("--json", action="store_true", help="JSON output")
    args = p.parse_args(argv)

    if args.template:
        print(TEMPLATE, end="")
        return 0
    if not args.files:
        p.error("at least one SOP file required (or --template)")
    if args.no_require:
        required = []
    elif args.require:
        required = [(kw.strip(), [kw.strip()])
                    for kw in args.require.split(",") if kw.strip()]
    else:
        required = DEFAULT_REQUIRED

    results, any_issues = [], False
    for path in args.files:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
        r = analyse(text, required, args.headings_only)
        any_issues = any_issues or bool(r["issues"])
        results.append((path, r))
    if args.json:
        print(json.dumps([{
            "file": path, "total_words": r["total_words"],
            "cjk_chars": r["cjk_chars"], "latin_words": r["latin_words"],
            "lines": r["lines"], "clauses": len(r["clauses"]),
            "issues": r["issues"],
        } for path, r in results], ensure_ascii=False, indent=2))
    else:
        for path, r in results:
            print(render(path, r))
    return 1 if (args.strict and any_issues) else 0


if __name__ == "__main__":
    sys.exit(main())
