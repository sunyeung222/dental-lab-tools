#!/usr/bin/env python3
"""Self-test for print_failure_log.py (synthetic data only)."""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import print_failure_log as m

CHECKS = 0


def check(cond, label):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(label)


def run_cli(csv_text, *extra):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "failures.csv"
        p.write_text(csv_text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(HERE / "print_failure_log.py"), str(p), *extra],
            capture_output=True, text=True)


def main():
    # bilingual classification, specific-before-generic ordering
    check(m.classify("支撑柱断裂，件掉进料槽") == "support", "zh support")
    check(m.classify("support detached from plate") == "support",
          "support wins over adhesion wording")
    check(m.classify("底座粘不住平台，翘边") == "adhesion", "zh adhesion")
    check(m.classify("FEP 膜破，树脂漏") == "exposure", "fep before resin")
    check(m.classify("树脂过期沉淀") == "resin", "zh resin")
    check(m.classify("STL 破面 non-manifold") == "geometry", "geometry")
    check(m.classify("Z轴电机卡死") == "machine", "machine")
    check(m.classify("夜间断电") == "power", "power")
    check(m.classify("操作者忘调平") == "operator", "operator")
    check(m.classify("") == "unknown", "blank cause unknown")
    check(m.classify("原因不明待查") == "unknown", "unrecognised unknown")

    csv_text = (
        "date,machine,device_type,job_id,cause,wasted_resin_ml,lost_min\n"
        "2026-12-01,PRN-1,aligner model,J-101,支撑不足掉件,45,180\n"
        "2026-12-02,PRN-1,aligner model,J-101,support pillars snapped,40,170\n"
        "2026-12-03,PRN-2,surgical guide,J-102,曝光不足欠固化,30,120\n"
        "2026-12-15,PRN-2,surgical guide,J-103,底座粘不住平台,25,90\n"
        "2027-01-05,PRN-1,denture base,J-104,原因不明,10,60\n"
    )
    r = run_cli(csv_text, "--total-builds", "50")
    check(r.returncode == 1, f"warnings exit 1, got {r.returncode}: {r.stdout}")
    check("failed builds: 5" in r.stdout, "count")
    check("failure rate: 5/50 = 10.0%" in r.stdout, "rate")
    check("wasted resin: 150 ml" in r.stdout, "resin sum")
    check("lost machine time: 620 min" in r.stdout, "lost sum")
    check("support" in r.stdout and "40.0%" in r.stdout, "pareto top share")
    check("job J-101 failed 2 times" in r.stdout, "repeat job flag")
    check("1 failure(s) unclassified" in r.stdout, "unknown flag")
    check("2026-12=4" in r.stdout and "2027-01=1" in r.stdout, "months")
    check("PRN-1" in r.stdout and "top cause support" in r.stdout, "machine top")

    # clean register exits 0
    clean = ("date,machine,cause\n"
             "2026-12-01,PRN-1,支撑断裂\n"
             "2026-12-02,PRN-1,断电\n")
    r = run_cli(clean)
    check(r.returncode == 0, f"clean exit 0, got {r.returncode}: {r.stdout}")

    # boundary: total-builds smaller than failures -> warning, no fake rate
    r = run_cli(clean, "--total-builds", "1")
    check("rate not computed" in r.stdout, "impossible rate refused")

    # bad input handling
    r = run_cli("machine,cause\nPRN-1,x\n")
    check(r.returncode == 2 and "missing required" in r.stderr, "missing column")
    r = run_cli("date,machine,cause\nnot-a-date,PRN-1,支撑断\n")
    check(r.returncode == 2, "no valid rows exit 2")
    r = subprocess.run([sys.executable, str(HERE / "print_failure_log.py"),
                        "--help"], capture_output=True, text=True)
    check(r.returncode == 0 and "Pareto" in r.stdout, "--help works")

    print(f"OK {CHECKS} checks")


if __name__ == "__main__":
    main()
