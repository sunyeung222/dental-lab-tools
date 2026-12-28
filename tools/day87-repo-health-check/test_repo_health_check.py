#!/usr/bin/env python3
"""Self-test for repo_health_check: fake repo with pass/fail/timeout/
missing-test tools, plus --only filter and CSV output."""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "repo_health_check.py"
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
    def tool(name, body=None):
        d = root / "tools" / name
        d.mkdir(parents=True)
        if body is not None:
            (d / f"test_{name.split('-', 1)[1].replace('-', '_')}.py").write_text(body)
    tool("day01-good", "print('ok')\n")
    tool("day02-broken", "raise SystemExit('boom: thickness mismatch')\n")
    tool("day03-slow", "import time; time.sleep(30)\n")
    tool("day04-notest")

    r = run("--root", tmp, "--timeout", "2")
    check("mixed repo exits 1", r.returncode == 1)
    check("passing tool PASS", "day01-good" in r.stdout and "PASS" in r.stdout)
    check("failing tool FAIL with last line shown",
          "FAIL" in r.stdout and "boom: thickness mismatch" in r.stdout)
    check("slow tool TIMEOUT", "TIMEOUT" in r.stdout)
    check("missing test flagged", "MISSING-TEST" in r.stdout)
    check("summary counts", "4 checks" in r.stdout)

    r = run("--root", tmp, "--only", "day01")
    check("--only good tool exits 0", r.returncode == 0 and "1 checks" in r.stdout)

    out = root / "health.csv"
    r = run("--root", tmp, "--only", "day02", "--out", str(out))
    rows = list(csv.DictReader(open(out, encoding="utf-8")))
    check("csv written with FAIL row",
          len(rows) == 1 and rows[0]["status"] == "FAIL")

    r = run("--root", tmp, "--only", "no-such-tool")
    check("no match is input error exit 2", r.returncode == 2)

    r = run("--root", str(root / "nowhere"))
    check("missing tools dir is error", r.returncode != 0)

    r = run("--help")
    check("--help works", r.returncode == 0 and "--timeout" in r.stdout)

print(f"{'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
