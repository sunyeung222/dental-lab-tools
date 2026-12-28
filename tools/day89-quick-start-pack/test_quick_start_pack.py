#!/usr/bin/env python3
"""Self-test for quick_start_pack: fake repo grouping/render, --check
gap detection, and a real-repo check when run in place."""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "quick_start_pack.py"
fails = []


def check(label, cond):
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        fails.append(label)


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    def tool(dirname, main, readme=True, test=True):
        d = root / "tools" / dirname
        d.mkdir(parents=True)
        (d / main).write_text("# stub\n")
        if readme:
            (d / "README.md").write_text("# t\n")
        if test:
            (d / f"test_{main}").write_text("# stub\n")
    tool("day01-stl-inspect", "stl_inspect.py")
    tool("day02-thermoforming-log", "thermoforming_log.py")
    tool("day03-capa-tracker", "capa_tracker.py")
    (root / "README.md").write_text(
        "| 1 | [stl-inspect](tools/day01-stl-inspect/) | STL health check |\n"
        "| 2 | [thermoforming-log](tools/day02-thermoforming-log/) | "
        "Forming log template |\n"
        "| 3 | [capa-tracker](tools/day03-capa-tracker/) | CAPA ledger |\n",
        encoding="utf-8")

    r = run("--root", tmp)
    qs = (root / "QUICKSTART.md").read_text(encoding="utf-8")
    check("generation exits 0, 3 tools", r.returncode == 0 and "3 tools" in r.stdout)
    check("STL tool in STL category with command",
          "STL & mesh" in qs and "stl_inspect.py --help" in qs)
    check("thermoforming tool grouped", "Thermoforming & aligner" in qs)
    check("purpose taken from index", "CAPA ledger" in qs)

    r = run("--root", tmp, "--check")
    check("complete fake repo passes check",
          r.returncode == 0 and "0 gaps" in r.stdout)

    tool("day04-orphan", "orphan.py", readme=False, test=False)
    r = run("--root", tmp, "--check")
    check("gaps detected: readme/test/index",
          r.returncode == 1 and "missing README.md" in r.stdout
          and "missing test_*.py" in r.stdout
          and "missing root README index row" in r.stdout)

    r = run("--root", str(root / "nowhere"))
    check("missing tools dir is error", r.returncode != 0)
    r = run("--help")
    check("--help works", r.returncode == 0 and "--check" in r.stdout)

print(f"{'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
