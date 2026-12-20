#!/usr/bin/env python3
"""Self-test for nesting_report.py with realistic synthetic placements."""
import csv
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "nesting_report.py")
sys.path.insert(0, HERE)
import nesting_report as nr  # noqa: E402

CHECKS = 0


def check(cond, label):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(label)
    print(f"ok {CHECKS}: {label}")


def write_csv(path, rows, header=None):
    header = header or ["job_id", "platform_w_mm", "platform_d_mm",
                        "part_id", "part_w_mm", "part_d_mm",
                        "part_type", "height_mm"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        # A realistic morning: two resin jobs of aligner arches + guides.
        good = os.path.join(tmp, "good.csv")
        rows = []
        for i in range(12):  # 12 arches 60x50 on 192x120 platform
            rows.append(["JOB-A", 192, 120, f"ARCH-{i+1:02d}", 60, 50,
                         "aligner_arch", 18])
        for i in range(4):   # 4 surgical guides 45x35
            rows.append(["JOB-B", 192, 120, f"GUIDE-{i+1}", 45, 35,
                         "surgical_guide", 12])
        write_csv(good, rows)
        res = nr.analyse(nr.load_rows(good), min_util=40.0)
        check(len(res) == 2 and res[0]["n_parts"] == 12, "two jobs parsed")
        # JOB-A: 12*3000=36000 / 23040 = 156% -> must be flagged overfull
        check(res[0]["util"] > 100 and res[0]["problems"],
              "overfull job flagged (footprint exceeds platform)")
        # JOB-B: 4*1575=6300/23040=27.3% -> low-util warning, no problem
        check(abs(res[1]["util"] - 27.34) < 0.1 and res[1]["warnings"]
              and not res[1]["problems"], "low utilisation warns only")
        check(res[0]["max_height"] == 18, "max height tracked")

        # A job that genuinely fits: 6 arches = 18000/23040 = 78.1%
        fit = os.path.join(tmp, "fit.csv")
        write_csv(fit, [["JOB-C", 192, 120, f"ARCH-{i}", 60, 50,
                         "aligner_arch", 18] for i in range(6)])
        res = nr.analyse(nr.load_rows(fit), 40.0)
        check(abs(res[0]["util"] - 78.125) < 0.01
              and not res[0]["problems"] and not res[0]["warnings"],
              "well-nested job passes clean")
        md = nr.render_markdown(res)
        check("| JOB-C |" in md and "78.1%" in md and "OK" in md,
              "markdown table row rendered")

        # Edge cases: oversize part, duplicate id, mixed platform sizes.
        bad = os.path.join(tmp, "bad.csv")
        write_csv(bad, [
            ["JOB-D", 192, 120, "BIG-1", 250, 90, "splint", 20],
            ["JOB-D", 192, 120, "ARCH-1", 60, 50, "aligner_arch", 18],
            ["JOB-D", 192, 120, "ARCH-1", 60, 50, "aligner_arch", 18],
            ["JOB-E", 192, 120, "ARCH-9", 60, 50, "aligner_arch", 18],
            ["JOB-E", 145, 145, "ARCH-10", 60, 50, "aligner_arch", 18],
            # rotated fit must NOT be flagged: 110x180 fits 192x120 rotated
            ["JOB-F", 192, 120, "TRAY-1", 110, 180, "tray", 10],
        ])
        res = {r["job_id"]: r for r in nr.analyse(nr.load_rows(bad), 40.0)}
        check(any("cannot fit" in p for p in res["JOB-D"]["problems"]),
              "oversize part flagged")
        check(any("duplicate part_id ARCH-1" in p
                  for p in res["JOB-D"]["problems"]), "duplicate id flagged")
        check(any("inconsistent platform" in p
                  for p in res["JOB-E"]["problems"]),
              "mixed platform sizes flagged")
        check(not any("cannot fit" in p for p in res["JOB-F"]["problems"]),
              "rotated-fit part not flagged")

        # Bad input handling.
        broken = os.path.join(tmp, "broken.csv")
        write_csv(broken, [["JOB-X", 192, 120, "P1", "wide", 50, "", ""]])
        try:
            nr.load_rows(broken)
            check(False, "non-numeric dimension rejected")
        except ValueError:
            check(True, "non-numeric dimension rejected")
        missing = os.path.join(tmp, "missing.csv")
        write_csv(missing, [["JOB-X", "P1"]], header=["job_id", "part_id"])
        try:
            nr.load_rows(missing)
            check(False, "missing columns rejected")
        except ValueError:
            check(True, "missing columns rejected")

        # CLI: exit codes and --out.
        out_md = os.path.join(tmp, "report.md")
        r = subprocess.run([sys.executable, TOOL, fit, "--out", out_md],
                           capture_output=True, text=True)
        check(r.returncode == 0 and os.path.exists(out_md)
              and "78.1%" in open(out_md, encoding="utf-8").read(),
              "CLI clean job exits 0 and writes report")
        r = subprocess.run([sys.executable, TOOL, bad],
                           capture_output=True, text=True)
        check(r.returncode == 1 and "PROBLEM" in r.stdout,
              "CLI flagged jobs exit 1")
        r = subprocess.run([sys.executable, TOOL, broken],
                           capture_output=True, text=True)
        check(r.returncode == 2, "CLI bad input exits 2")
        r = subprocess.run([sys.executable, TOOL, "--help"],
                           capture_output=True, text=True)
        check(r.returncode == 0 and "utilisation" in r.stdout,
              "--help works")
    print(f"ALL {CHECKS} CHECKS PASSED")


if __name__ == "__main__":
    main()
