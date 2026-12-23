#!/usr/bin/env python3
"""Self-test for capa_aging_chart.py — synthetic register only."""
import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "capa_aging_chart.py")
FAILURES = []


def run(args, cwd):
    return subprocess.run([sys.executable, TOOL] + args, cwd=cwd,
                          capture_output=True, text=True)


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(name)


with tempfile.TemporaryDirectory() as tmp:
    tpl = run(["--template"], tmp)
    check("template prints", tpl.returncode == 0 and "CAPA-2026-001" in tpl.stdout)
    src = os.path.join(tmp, "capa.csv")
    with open(src, "w", encoding="utf-8") as fh:
        fh.write(tpl.stdout)
    # As of 2026-12-23 open ages: 001=13d, 002=33d, 003=113d, 005=222d, 007=3d
    # buckets 0-30:2, 31-60:1, 61-90:0, 91-180:1, >180:1; stale(>90): 003,005
    # closed cycles: 004=26d, 006=75d -> median 50.5
    out_csv = os.path.join(tmp, "aging.csv")
    r = run([src, "--as-of", "2026-12-23", "--out", out_csv, "--json"], tmp)
    data = json.loads(r.stdout)
    check("exit 1 with stale CAPAs", r.returncode == 1, r.stdout + r.stderr)
    check("bucket counts", data["bucket_counts"] == [2, 1, 0, 1, 1], str(data))
    check("open/closed totals", data["open_total"] == 5 and data["closed_total"] == 2)
    check("median open age", data["open_age_median_days"] == 33, str(data))
    check("closed cycle median", data["closed_cycle_median_days"] == 50.5, str(data))
    check("stale list oldest first", data["stale"] == ["CAPA-2026-005", "CAPA-2026-003"],
          str(data["stale"]))
    check("by owner", data["by_owner"]["quality"]["91-180d"] == 1, str(data["by_owner"]))
    with open(out_csv, encoding="utf-8") as fh:
        rows = {row["capa_id"]: row for row in csv.DictReader(fh)}
    check("aging CSV", rows["CAPA-2026-005"]["bucket"] == ">180d"
          and rows["CAPA-2026-004"]["cycle_days"] == "26", str(rows))

    # ASCII chart renders and is paste-able.
    r = run([src, "--as-of", "2026-12-23"], tmp)
    check("ASCII chart", "0-30d |" in r.stdout and ">180d |" in r.stdout
          and "FLAG" in r.stdout, r.stdout)

    # Custom buckets + higher stale threshold can clear the flag.
    r = run([src, "--as-of", "2026-12-23", "--buckets", "14,45,365",
             "--stale-days", "365", "--json"], tmp)
    data = json.loads(r.stdout)
    check("custom buckets", data["buckets"] == ["0-14d", "15-45d", "46-365d", ">365d"]
          and data["bucket_counts"] == [2, 1, 2, 0], str(data))
    check("no stale -> exit 0", r.returncode == 0, r.stdout)

    # Boundary/data-quality: duplicate id, future opened, closed w/o date,
    # unassigned owner.
    messy = os.path.join(tmp, "messy.csv")
    with open(messy, "w", encoding="utf-8") as fh:
        fh.write("capa_id,source,owner,opened_date,status,closed_date\n"
                 "CAPA-1,ncr,,2026-12-01,open,\n"
                 "CAPA-1,ncr,quality,2026-12-02,open,\n"
                 "CAPA-2,ncr,quality,2027-01-01,open,\n"
                 "CAPA-3,ncr,quality,2026-11-01,closed,\n")
    r = run([messy, "--as-of", "2026-12-23", "--json"], tmp)
    data = json.loads(r.stdout)
    check("messy exits 1", r.returncode == 1)
    check("problems named", len(data["problems"]) == 3, str(data["problems"]))
    check("unassigned flagged", any("no owner" in f for f in data["flags"]),
          str(data["flags"]))
    check("only usable open counted", data["open_total"] == 1, str(data))

    # Input errors exit 2.
    check("missing file exits 2", run([os.path.join(tmp, "nope.csv")], tmp).returncode == 2)
    check("bad buckets exit 2", run([src, "--buckets", "60,30"], tmp).returncode == 2)
    check("bad as-of exits 2", run([src, "--as-of", "23-12-2026"], tmp).returncode == 2)
    r = run(["--help"], tmp)
    check("--help", r.returncode == 0 and "aging" in r.stdout)

print(f"\n{'ALL PASS' if not FAILURES else 'FAILURES: ' + ', '.join(FAILURES)}")
sys.exit(1 if FAILURES else 0)
