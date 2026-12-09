#!/usr/bin/env python3
"""Self-test for sop_word_count.py — synthetic SOP text only."""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sop_word_count as sw

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ok  {name}")
    else:
        FAIL += 1
        print(f"FAIL  {name}  {detail}")


# clean template: no issues, clause structure as written
r = sw.analyse(sw.TEMPLATE)
check("template no issues", r["issues"] == [], str(r["issues"]))
check("template 11 clauses", len(r["clauses"]) == 11, str(len(r["clauses"])))
check("template counts CJK and Latin separately",
      r["cjk_chars"] > 0 and r["latin_words"] > 0
      and r["total_words"] == r["cjk_chars"] + r["latin_words"])

# word count hand-check: 4 CJK + 3 Latin
r2 = sw.analyse("热成型规程\nHeat the film now.\n", required=[])
check("hand count CJK=5? 热成型规程=5, Latin=4",
      r2["cjk_chars"] == 5 and r2["latin_words"] == 4,
      f"{r2['cjk_chars']} {r2['latin_words']}")

BROKEN = """# SOP-XX Cleaning 清洗规程

## 1 Purpose 目的
Clean printed parts before disinfection.

## 2 Scope 范围
All resin-printed guides and models.

## 4 Procedure 程序
### 4.1 Wash
Wash in IPA. TODO confirm concentration.
### 4.3 Dry
Dry with filtered air.
### 4.3 Dry again
Duplicate heading from a bad edit.

## 5 Records 记录

## 7.1 Orphan clause
Parent section 7 was deleted.
"""
r3 = sw.analyse(BROKEN)
joined = "\n".join(r3["issues"])
check("gap: missing clause 3", "missing clause 3" in joined, joined)
check("gap: missing clause 4.2", "missing clause 4.2" in joined)
check("duplicate clause 4.3", "duplicate clause 4.3" in joined)
check("orphan clause 7.1", "orphan clause 7.1" in joined)
check("placeholder TODO with line", "placeholder 'TODO'" in joined)
check("empty section Records", "empty section '5 Records 记录'" in joined)
check("missing responsibilities+references",
      "missing required section: responsibilities" in joined
      and "missing required section: references" in joined)
check("present sections not reported missing",
      "missing required section: purpose" not in joined
      and "missing required section: records" not in joined)

# out of order
r4 = sw.analyse("## 2 Scope 范围\nx\n\n## 1 Purpose 目的\ny\n", required=[])
check("out-of-order detected", any("out of order" in i for i in r4["issues"]))

# plain-text clauses vs numbered steps: sentence-like lines ignored
plain = "1 Purpose\nText.\n2 Scope\n1. Open the lid and remove the part carefully.\n"
r5 = sw.analyse(plain, required=[])
check("plain clauses found, step sentence ignored",
      [c[0] for c in r5["clauses"]] == [(1,), (2,)], str(r5["clauses"]))
r6 = sw.analyse(plain, required=[], headings_only=True)
check("headings-only ignores plain clauses", r6["clauses"] == [])

# custom --require semantics via analyse()
r7 = sw.analyse(sw.TEMPLATE, required=[("safety", ["safety", "安全"])])
check("custom required section missing", r7["missing_sections"] == ["safety"])

# CLI: strict exit codes + JSON
with tempfile.TemporaryDirectory() as td:
    good = os.path.join(td, "good.md")
    bad = os.path.join(td, "bad.md")
    open(good, "w", encoding="utf-8").write(sw.TEMPLATE)
    open(bad, "w", encoding="utf-8").write(BROKEN)
    exe = os.path.join(os.path.dirname(__file__), "sop_word_count.py")
    r = subprocess.run([sys.executable, exe, good, "--strict"],
                       capture_output=True, text=True)
    check("CLI clean SOP strict exit 0", r.returncode == 0, r.stdout + r.stderr)
    r = subprocess.run([sys.executable, exe, bad, "--strict"],
                       capture_output=True, text=True)
    check("CLI broken SOP strict exit 1", r.returncode == 1)
    r = subprocess.run([sys.executable, exe, bad, "--json"],
                       capture_output=True, text=True)
    data = json.loads(r.stdout)
    check("CLI JSON issues listed", len(data) == 1 and len(data[0]["issues"]) >= 7,
          str(data))

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
