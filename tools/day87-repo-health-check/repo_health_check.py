#!/usr/bin/env python3
"""Repo health check: run every tool's self-test and summarise.

A growing toolbox rots silently: a tool that passed in week one can
break when a shared convention changes, and nobody notices until a
user hits it. This runner discovers tools/day*/test_*.py under a repo
root, runs each test in its own subprocess with a timeout, and prints
a PASS/FAIL/TIMEOUT/MISSING-TEST table plus a summary line. Exit 1 if
anything is not PASS, so it can gate a release or a CI step.
"""
import argparse
import csv
import subprocess
import sys
import time
from pathlib import Path


def discover(root):
    tools_dir = root / "tools"
    if not tools_dir.is_dir():
        raise SystemExit(f"error: no tools/ directory under {root}")
    found = []
    for d in sorted(p for p in tools_dir.iterdir() if p.is_dir()):
        tests = sorted(d.glob("test_*.py"))
        found.append((d.name, tests))
    return found


def run_one(test_path, timeout):
    start = time.monotonic()
    try:
        proc = subprocess.run(
            [sys.executable, str(test_path)],
            cwd=str(test_path.parent),
            capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "TIMEOUT", time.monotonic() - start, ""
    elapsed = time.monotonic() - start
    if proc.returncode == 0:
        return "PASS", elapsed, ""
    tail = (proc.stdout + proc.stderr).strip().splitlines()
    return "FAIL", elapsed, tail[-1] if tail else f"exit {proc.returncode}"


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Run all tool self-tests under tools/day*/ and "
                    "summarise PASS/FAIL/TIMEOUT.")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]),
                    help="repo root containing tools/ (default: two levels "
                         "above this script)")
    ap.add_argument("--only", default="",
                    help="only run tools whose directory name contains "
                         "this substring (e.g. day5 or stl)")
    ap.add_argument("--timeout", type=float, default=60.0,
                    help="per-test timeout in seconds (default 60)")
    ap.add_argument("--out", help="also write results as CSV to this path")
    args = ap.parse_args(argv)
    if args.timeout <= 0:
        print("error: --timeout must be positive", file=sys.stderr)
        return 2

    tools = discover(Path(args.root))
    if args.only:
        tools = [t for t in tools if args.only in t[0]]
    if not tools:
        print("error: no tool directories matched", file=sys.stderr)
        return 2

    rows = []
    for name, tests in tools:
        if not tests:
            rows.append((name, "MISSING-TEST", 0.0, "no test_*.py"))
            continue
        for test in tests:
            status, elapsed, note = run_one(test, args.timeout)
            rows.append((name, status, elapsed, note))

    width = max(len(r[0]) for r in rows)
    for name, status, elapsed, note in rows:
        line = f"{name:<{width}} {status:<12} {elapsed:5.1f}s"
        if note:
            line += f"  {note}"
        print(line)
    counts = {}
    for _, status, _, _ in rows:
        counts[status] = counts.get(status, 0) + 1
    total_time = sum(r[2] for r in rows)
    summary = ", ".join(f"{k} {counts[k]}" for k in sorted(counts))
    print(f"summary: {len(rows)} checks ({summary}), "
          f"{total_time:.1f}s total")

    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["tool", "status", "seconds", "note"])
            for name, status, elapsed, note in rows:
                w.writerow([name, status, f"{elapsed:.2f}", note])
    return 0 if counts.get("PASS", 0) == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
