#!/usr/bin/env python3
"""Self-test for mid_release_pack.py (synthetic trees in temp dirs)."""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mid_release_pack as m

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


def make_tool(root, folder, main=True, test=True, readme=True, extra=""):
    d = os.path.join(root, "tools", folder)
    os.makedirs(d, exist_ok=True)
    if main:
        open(os.path.join(d, "tool.py"), "w").write("print('hi')\n" + extra)
    if test:
        open(os.path.join(d, "test_tool.py"), "w").write("assert True\n")
    if readme:
        open(os.path.join(d, "README.md"), "w").write("# tool\n")


with tempfile.TemporaryDirectory() as td:
    make_tool(td, "day01-alpha")
    make_tool(td, "day02-beta")
    open(os.path.join(td, "README.md"), "w").write(
        "| 01 | [alpha](tools/day01-alpha/) |\n| 02 | [beta](tools/day02-beta/) |\n")
    tools, problems = m.scan(td)
    check("clean tree: 2 tools, no problems", len(tools) == 2 and problems == [])
    text = m.manifest(tools, problems, "v0.5.0")
    check("manifest PASS verdict + rows", "Verdict: PASS" in text and "| 01 | alpha |" in text)
    r = subprocess.run([sys.executable, os.path.join(HERE, "mid_release_pack.py"),
                        "--root", td, "--expect", "2"], capture_output=True, text=True)
    check("CLI clean exit 0", r.returncode == 0)
    r = subprocess.run([sys.executable, os.path.join(HERE, "mid_release_pack.py"),
                        "--root", td, "--expect", "3"], capture_output=True, text=True)
    check("CLI expect mismatch exit 1", r.returncode == 1 and "expected 3" in r.stdout)

with tempfile.TemporaryDirectory() as td:
    make_tool(td, "day01-alpha")
    make_tool(td, "day03-gamma", test=False)                      # gap at 02 + no test
    make_tool(td, "day03-gamma-copy")                             # duplicate day 03
    make_tool(td, "day04-delta", extra="# TODO finish later\n")   # placeholder
    open(os.path.join(td, "README.md"), "w").write("| 01 | [alpha](tools/day01-alpha/) |\n")
    tools, problems = m.scan(td)
    joined = "\n".join(problems)
    check("gap day 2 reported", "day 2: missing" in joined)
    check("missing self-test reported", "no test_*.py" in joined)
    check("duplicate day reported", "duplicate folders" in joined)
    check("placeholder reported", "unfinished TODO/FIXME" in joined)
    check("index missing rows reported", "root README index missing day03-gamma" in joined)
    r = subprocess.run([sys.executable, os.path.join(HERE, "mid_release_pack.py"),
                        "--root", td], capture_output=True, text=True)
    check("CLI dirty tree exit 1 + FAIL verdict", r.returncode == 1 and "Verdict: FAIL" in r.stdout)

with tempfile.TemporaryDirectory() as td:
    r = subprocess.run([sys.executable, os.path.join(HERE, "mid_release_pack.py"),
                        "--root", td], capture_output=True, text=True)
    check("no tools/ dir exit 2", r.returncode == 2)

print(f"\n{'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
