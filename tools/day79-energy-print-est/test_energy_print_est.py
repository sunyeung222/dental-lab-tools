#!/usr/bin/env python3
"""Self-test: metered + default powers, idle, monthly scale, bad rows."""
import csv
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "energy_print_est.py")

JOBS = """job,machine,avg_power_w,hours,idle_hours,idle_power_w,quantity
aligner-models-batch,resin-printer,65,6.5,2,8,40
thermoform-run,thermoformer,,3,0,,40
insole-pair,fdm-printer,140,1.2,0,,2
mystery,magic-box,,2,0,,1
zero-hours,resin-printer,60,0,0,,1
negative,resin-printer,-10,2,0,,1
"""


def run(*args):
    return subprocess.run([sys.executable, TOOL, *args],
                          capture_output=True, text=True)


def main():
    with tempfile.TemporaryDirectory() as td:
        jobs = os.path.join(td, "jobs.csv")
        out_csv = os.path.join(td, "out.csv")
        with open(jobs, "w", encoding="utf-8") as fh:
            fh.write(JOBS)
        r = run(jobs, "--price-per-kwh", "0.8", "--jobs-per-month", "20",
                "--csv-out", out_csv)
        assert r.returncode == 0, r.stderr
        # resin: (65*6.5 + 8*2)/1000 = 0.4385 kWh; thermoformer default
        # 1200W*3h = 3.6 kWh -> dominant share flag; fdm 0.168 kWh
        assert "0.439" in r.stdout and "3.600" in r.stdout, r.stdout
        assert "HIGH-SHARE" in r.stdout and "*" in r.stdout, r.stdout
        assert "TOTAL 4.207 kWh" in r.stdout, r.stdout
        assert "Monthly projection x20: 84.1 kWh" in r.stdout, r.stdout
        # unknown machine + negative power warned and excluded
        assert r.stderr.count("WARN") == 2, r.stderr
        with open(out_csv, encoding="utf-8") as fh:
            rows = {row["job"]: row for row in csv.DictReader(fh)}
        assert rows["thermoform-run"]["power_assumed"] == "yes"
        assert rows["aligner-models-batch"]["kwh"] == "0.4385"
        assert "zero-hours" in rows and rows["zero-hours"]["kwh"] == "0.0000"

        r = run("--list-machines")
        assert r.returncode == 0 and "thermoformer" in r.stdout

        empty = os.path.join(td, "empty.csv")
        with open(empty, "w", encoding="utf-8") as fh:
            fh.write("job,machine,hours\n")
        r = run(empty)
        assert r.returncode == 2, r.stdout

        r = run("--help")
        assert r.returncode == 0 and "price-per-kwh" in r.stdout
    print("PASS energy-print-est")


if __name__ == "__main__":
    main()
