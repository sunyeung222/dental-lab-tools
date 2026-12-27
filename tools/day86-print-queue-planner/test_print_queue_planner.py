#!/usr/bin/env python3
import csv, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
def run(*args):
    return subprocess.run([sys.executable, os.path.join(HERE, "print_queue_planner.py"), *args],
                          capture_output=True, text=True)
def run_csv(text, *args):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "in.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return run("--csv", path, *args)
HEADER = "job_id,machine,est_minutes,due,priority\n"

r = run("--help")
assert r.returncode == 0 and "--machines" in r.stdout, r.stdout
r = run("--sample")
assert r.returncode == 1, r.stdout
for token in ["J-101 P1 08:00-09:30 due 10:00 OK",
              "J-102 P2 08:00-09:00 due 09:30 OK",
              "J-103 P2 09:00-12:00 due 11:00 LATE by 60 min",
              "J-104 P2 12:00-12:45 due 13:00 OK",
              "summary: 4 jobs, 1 LATE, latest finish 12:45"]:
    assert token in r.stdout, (token, r.stdout)
# feasible queue exits 0; priority beats file order on the same machine
r = run_csv(HEADER + "J-1,P1,60,12:00,2\nJ-2,P1,30,12:00,1\n",
            "--machines", "P1", "--start", "08:00")
assert r.returncode == 0 and "0 LATE" in r.stdout, r.stdout
assert r.stdout.index("J-2 P1 08:00-08:30") < r.stdout.index("J-1 P1 08:30-09:30"), r.stdout
# 'any' goes to the earliest-free machine, not always the first listed
r = run_csv(HEADER + "J-1,P1,120,12:00,1\nJ-2,any,60,12:00,1\nJ-3,any,60,12:00,2\n",
            "--machines", "P1,P2", "--start", "08:00")
assert "J-2 P2 08:00-09:00" in r.stdout and "J-3 P2 09:00-10:00" in r.stdout, r.stdout
# boundary: unknown machine is a usage error (exit 2) naming job and machine
r = run_csv(HEADER + "J-9,P9,60,12:00,1\n", "--machines", "P1,P2")
assert r.returncode == 2 and "J-9" in r.stderr and "P9" in r.stderr, r.stderr
# boundary: zero estimate rejected; full-datetime due crossing midnight works
r = run_csv(HEADER + "J-1,any,0,12:00,1\n")
assert r.returncode == 2 and "est_minutes" in r.stderr, r.stderr
r = run_csv(HEADER + "J-1,any,120,2026-12-28 01:00,1\n",
            "--start", "2026-12-27 23:30")
assert r.returncode == 1 and "LATE by 30 min" in r.stdout, r.stdout
# --out writes schedule CSV
with tempfile.TemporaryDirectory() as d:
    out = os.path.join(d, "out.csv")
    r = run("--sample", "--out", out)
    assert r.returncode == 1
    with open(out, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 4 and rows[2]["status"] == "LATE", rows
    assert rows[2]["late_minutes"] == "60", rows[2]
print("PASS print-queue-planner")
