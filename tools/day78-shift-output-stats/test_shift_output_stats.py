#!/usr/bin/env python3
"""Self-test: realistic two-shift log, reconciliation flags, bad rows."""
import csv
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "shift_output_stats.py")

LOG = """date,shift,process,operator,planned_qty,good_qty,scrap_qty,rework_qty,minutes
2026-12-22,day,print,op-a,120,118,2,1,420
2026-12-22,day,thermoform,op-a,120,112,5,3,300
2026-12-22,night,print,op-b,100,99,1,0,400
2026-12-23,day,print,op-a,120,121,2,0,430
2026-12-23,day,cut,op-c,50,0,0,0,60
2026-12-23,day,polish,op-c,80,70,2,4,
bad-date,day,print,op-a,10,10,0,0,60
2026-12-23,day,pack,op-c,-5,0,0,0,30
"""


def run(*args):
    return subprocess.run([sys.executable, TOOL, *args],
                          capture_output=True, text=True)


def main():
    with tempfile.TemporaryDirectory() as td:
        log = os.path.join(td, "log.csv")
        out_csv = os.path.join(td, "summary.csv")
        with open(log, "w", encoding="utf-8") as fh:
            fh.write(LOG)

        r = run(log, "--csv-out", out_csv)
        assert r.returncode == 0, r.stderr
        # thermoform yield 112/117 = 95.7% < 98% target
        assert "BELOW-TARGET" in r.stdout, r.stdout
        # print/day: good+scrap 243 > planned 240
        assert "OVERCOUNT" in r.stdout, r.stdout
        # cut made nothing; polish short of plan (72 of 80)
        assert "NO-OUTPUT" in r.stdout and "SHORT" in r.stdout, r.stdout
        # bad date + negative qty warned, not silently dropped
        assert r.stderr.count("WARN") == 2, r.stderr
        assert "TOTAL" in r.stdout and "operator" in r.stdout

        with open(out_csv, encoding="utf-8") as fh:
            rows = {row["process"] + "/" + row["shift"]: row
                    for row in csv.DictReader(fh)}
        assert rows["thermoform/day"]["yield_pct"] == "95.73", rows
        assert rows["print/night"]["good_per_hour"] == "14.85", rows

        r = run(log, "--strict")
        assert r.returncode == 1, "strict must fail when flags exist"

        clean = os.path.join(td, "clean.csv")
        with open(clean, "w", encoding="utf-8") as fh:
            fh.write("date,shift,process,planned_qty,good_qty,scrap_qty\n"
                     "2026-12-22,day,print,100,100,0\n")
        r = run(clean, "--strict")
        assert r.returncode == 0 and "100.0%" in r.stdout, r.stdout

        r = run("--help")
        assert r.returncode == 0 and "target-yield" in r.stdout
    print("PASS shift-output-stats")


if __name__ == "__main__":
    main()
