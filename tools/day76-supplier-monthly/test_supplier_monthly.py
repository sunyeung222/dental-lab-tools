#!/usr/bin/env python3
"""Self-test for supplier_monthly.py - synthetic resin/film deliveries."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "supplier_monthly.py")

# FilmCo Nov: perfect month (score 100). FilmCo Dec: 1 of 2 late, short
# shipment, rejects -> fill 180/200=90%, on-time 50%, reject 9/180=5%
# score = 100*(0.3*0.9 + 0.3*0.5 + 0.4*0.95) = 80.0 -> below 85, DROPPING.
# ResinCo Dec: on time, full, no rejects -> 100.
DATA = """supplier,material,order_date,promised_date,delivered_date,ordered_qty,delivered_qty,rejected_qty,complaints
FilmCo,TPU film 0.75mm,2026-11-02,2026-11-09,2026-11-09,100,100,0,0
FilmCo,TPU film 0.75mm,2026-11-16,2026-11-23,2026-11-20,100,100,0,0
FilmCo,TPU film 0.75mm,2026-12-01,2026-12-08,2026-12-08,100,100,0,0
FilmCo,TPU film 0.50mm,2026-12-10,2026-12-17,2026-12-21,100,80,9,1
ResinCo,model resin,2026-12-03,2026-12-10,2026-12-09,50,50,0,0
"""


def run(tmp, data=DATA, extra=()):
    p = os.path.join(tmp, "deliveries.csv")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(data)
    return subprocess.run([sys.executable, TOOL, p, *extra],
                          capture_output=True, text=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        r = run(tmp)
        assert r.returncode == 0, r.stderr
        out = r.stdout
        assert "| FilmCo | 2026-11 | 2 | 100.0 | 100.0 | 0.00 | 100.0 | - |" in out, out
        assert "| FilmCo | 2026-12 | 2 | 90.0 | 50.0 | 5.00 | 80.0 | -20.0 | 1 |" in out, out
        assert "BELOW-THRESHOLD DROPPING" in out, out
        assert "total late 4 d" in out, out

        # strict + csv export
        csv_out = os.path.join(tmp, "rollup.csv")
        r = run(tmp, extra=("--strict", "--csv-out", csv_out))
        assert r.returncode == 1, (r.returncode, r.stdout)
        with open(csv_out, encoding="utf-8") as fh:
            rows = fh.read().strip().splitlines()
        assert len(rows) == 4 and "FilmCo,2026-12,2,90.0,50.0,5.00,80.0,-20.0,1" in rows[2], rows

        # boundary: delivered exactly on promised date is on time (Nov row 1);
        # over-delivery caps fill contribution at 100 in the score
        over = DATA.replace("50,50,0,0", "50,60,0,0")
        r = run(tmp, data=over)
        assert "| ResinCo | 2026-12 | 1 | 120.0 | 100.0 | 0.00 | 100.0 |" in r.stdout, r.stdout

        # custom weights: quality-only makes FilmCo Dec = 95.0
        r = run(tmp, extra=("--weights", "0,0,1"))
        assert "| 95.0 |" in r.stdout, r.stdout

        # error paths
        r = run(tmp, data=DATA.replace(",9,1", ",99,1"))  # rejected > delivered
        assert r.returncode == 2 and "exceeds" in r.stderr, r.stderr
        r = run(tmp, extra=("--weights", "0.5,0.5,0.5"))
        assert r.returncode == 2 and "summing to 1" in r.stderr, r.stderr
        r = run(tmp, data="supplier,material\nFilmCo,film\n")
        assert r.returncode == 2 and "missing column" in r.stderr, r.stderr

        r = subprocess.run([sys.executable, TOOL, "--help"],
                           capture_output=True, text=True)
        assert r.returncode == 0 and "--threshold" in r.stdout
    print("PASS supplier-monthly: rollup math, trend/threshold flags, "
          "over-delivery cap, weights, 3 error paths")
    return 0


if __name__ == "__main__":
    sys.exit(main())
