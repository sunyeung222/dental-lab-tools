#!/usr/bin/env python3
"""Self-test for tools_index_gen.py on a synthetic tools tree + this repo."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
from tools_index_gen import check_index, describe, render_index, scan  # noqa: E402

PASS = 0


def check(name, cond):
    global PASS
    assert cond, f"FAIL: {name}"
    PASS += 1
    print(f"  ok {name}")


def make_tool(root, name, readme=None, test=True):
    d = root / name
    d.mkdir(parents=True)
    if readme is not None:
        (d / "README.md").write_text(readme, encoding="utf-8")
    if test:
        (d / f"test_{name}.py").write_text("# test\n", encoding="utf-8")
    return d


with tempfile.TemporaryDirectory() as td:
    tools_dir = Path(td) / "tools"
    tools_dir.mkdir()
    make_tool(tools_dir, "day01-alpha",
              "# Day 01 — alpha\n\n阿尔法工具 / Alpha tool does X.\n")
    make_tool(tools_dir, "day02-beta",
              "# Day 02 — beta\n\nBeta tool does Y | with a pipe.\n")
    make_tool(tools_dir, "day03-no-readme", readme=None)
    make_tool(tools_dir, "day04-no-test",
              "# Day 04\n\nDelta tool.\n", test=False)
    (tools_dir / "__pycache__").mkdir()
    (tools_dir / ".hidden").mkdir()

    tools, problems = scan(tools_dir)
    check("scans 4 tools, skips cache/hidden", len(tools) == 4)
    check("day/slug parsed", tools[0]["day"] == "01"
          and tools[0]["slug"] == "alpha")
    check("bilingual desc prefers English",
          tools[0]["description"] == "Alpha tool does X.")
    check("missing README flagged",
          any("day03-no-readme: no README" in p for p in problems))
    check("missing test flagged",
          any("day04-no-test: no self-test" in p for p in problems))

    index = render_index(tools)
    check("index rows", index.count("\n| ") == 4)  # 4 tool rows
    check("pipe escaped in desc", "Y \\| with" in index)
    check("link format", "[alpha](tools/day01-alpha/)" in index)

    # check_index: complete, missing, stale
    check("complete index passes", check_index(tools, index) == [])
    partial = index.replace("[beta](tools/day02-beta/)", "beta")
    probs = check_index(tools, partial)
    check("missing row detected",
          probs == ["day02-beta: on disk but missing from index"])
    stale = index + "| 99 | [ghost](tools/day99-ghost/) | x |\n"
    probs = check_index(tools, stale)
    check("stale row detected",
          probs == ["day99-ghost: in index but directory does not exist"])

    # CLI generate + check exit codes
    out = subprocess.run(
        [sys.executable, str(HERE / "tools_index_gen.py"),
         "--tools-dir", str(tools_dir)],
        capture_output=True, text=True)
    check("CLI generate rc=0", out.returncode == 0
          and "[alpha](tools/day01-alpha/)" in out.stdout)
    idx = Path(td) / "README.md"
    idx.write_text(index, encoding="utf-8")
    out = subprocess.run(
        [sys.executable, str(HERE / "tools_index_gen.py"),
         "--tools-dir", str(tools_dir), "--check", str(idx)],
        capture_output=True, text=True)
    check("CLI check fails on missing README/test", out.returncode == 1
          and "FAILED" in out.stdout)

# description truncation
with tempfile.TemporaryDirectory() as td:
    r = Path(td) / "README.md"
    r.write_text("# T\n\n" + "x" * 300 + "\n", encoding="utf-8")
    check("long desc truncated", len(describe(r)) <= 140
          and describe(r).endswith("…"))

# missing tools dir is an error, not a crash
out = subprocess.run(
    [sys.executable, str(HERE / "tools_index_gen.py"),
     "--tools-dir", "/nonexistent-xyz"],
    capture_output=True, text=True)
check("CLI bad dir rc=2", out.returncode == 2 and "ERROR" in out.stderr)

# real repo: every tool on disk is in the root README index.
# (This tool itself is added to the index when pushed; tolerate exactly
# that one pending row when running pre-push.)
tools, problems = scan(REPO / "tools")
root_index = (REPO / "README.md").read_text(encoding="utf-8")
probs = [p for p in check_index(tools, root_index)
         if "day30-tools-index-gen" not in p]
check(f"real repo index complete ({len(tools)} tools)", probs == [])
check("real repo all tools have README+test", problems == [])

out = subprocess.run(
    [sys.executable, str(HERE / "tools_index_gen.py"), "--help"],
    capture_output=True, text=True)
check("CLI --help", out.returncode == 0 and "--check" in out.stdout)

print(f"ALL PASS ({PASS} checks)")
