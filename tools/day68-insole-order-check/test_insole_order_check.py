#!/usr/bin/env python3
"""Self-test for insole_order_check.py (synthetic orders only)."""
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import insole_order_check as m

CHECKS = 0
TODAY = date(2026, 12, 21)


def check(cond, label):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(label)


HEADER = ("order_id,side,foot_length_mm,shoe_size_eu,material,"
          "hardness_shore_a,thickness_heel_mm,thickness_forefoot_mm,"
          "arch_height_mm,heel_cup_mm,due_date,pair\n")
GOOD_PAIR = (HEADER
             + "INS-1,L,262,42,TPU,85,8,3.5,28,18,2026-12-28,y\n"
             + "INS-1,R,260,42,TPU,85,8,3.5,27,18,2026-12-28,y\n")


def run_cli(csv_text, *extra):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "orders.csv"
        p.write_text(csv_text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(HERE / "insole_order_check.py"), str(p),
             "--today", "2026-12-21", *extra],
            capture_output=True, text=True)


def main():
    check(abs(m.eu_from_foot_mm(262) - 41.3) < 0.2, "EU approx for 262mm")

    r = run_cli(GOOD_PAIR)
    check(r.returncode == 0, f"good pair exit 0: {r.stdout}")
    check("INS-1: READY" in r.stdout, "good pair READY")
    check("READY 1; HOLD 0" in r.stdout, "summary")

    bad = (HEADER
           # cm instead of mm + swapped thickness + soft TPU + past due
           + "INS-2,L,26.2,42,TPU,40,3,9,28,18,2026-12-01,y\n"
           # pair missing right foot is INS-2; INS-3 size mismatch
           + "INS-3,left,262,36,EVA,50,8,3,28,18,2026-12-28,n\n"
           + "INS-3,left,262,42,EVA,50,8,3,28,18,2026-12-28,n\n"
           # L/R length gap > 15mm
           + "INS-4,L,262,42,PA12,80,8,3,28,18,2026-12-28,y\n"
           + "INS-4,R,240,39,PA12,80,8,3,28,18,2026-12-28,y\n")
    r = run_cli(bad)
    check(r.returncode == 1, f"bad orders exit 1: {r.stdout}")
    check("looks like cm or inches" in r.stdout, "unit slip hint")
    check("no taper" in r.stdout, "swapped thickness flag")
    check("outside TPU band" in r.stdout, "hardness band flag")
    check("already past" in r.stdout, "past due flag")
    check("pair order but only" in r.stdout, "missing foot flag")
    check("duplicate L foot" in r.stdout, "duplicate side flag")
    check("wrong foot or unit slip" in r.stdout, "EU mismatch flag")
    check("differs by 22 mm" in r.stdout, "L/R gap flag")
    check("HOLD 3" in r.stdout, "all three held")

    # Missing required value in a row -> HOLD, named field.
    r = run_cli(HEADER + "INS-5,R,255,41,,70,8,3,25,15,2026-12-28,n\n")
    check("missing material" in r.stdout and r.returncode == 1,
          "missing material held")

    # Boundary: foot length exactly at band edges passes range check.
    edge = (HEADER + "INS-6,L,150,25,EVA,40,5,2,10,8,2026-12-28,n\n"
            + "INS-7,L,330,52,EVA,40,5,2,10,8,2026-12-28,n\n")
    r = run_cli(edge)
    check("outside sane band" not in r.stdout, "band edges accepted")

    # Bad input handling.
    r = run_cli("order_id,side\nINS-1,L\n")
    check(r.returncode == 2 and "missing required" in r.stderr,
          "missing columns exit 2")
    r = subprocess.run([sys.executable, str(HERE / "insole_order_check.py"),
                        "--help"], capture_output=True, text=True)
    check(r.returncode == 0 and "READY or HOLD" in r.stdout, "--help works")

    print(f"OK {CHECKS} checks")


if __name__ == "__main__":
    main()
