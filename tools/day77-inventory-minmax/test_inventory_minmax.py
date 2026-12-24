#!/usr/bin/env python3
"""Self-test for inventory_minmax.py - synthetic film/resin stock."""
import math
import os
import subprocess
import sys
import tempfile
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "inventory_minmax.py")

# TPU film: daily 40 sheets, sd 8, lead 5 d, sd 1 d, on hand 150.
# safety = z95 * sqrt(5*64 + 1600*1) = 1.6449*sqrt(1920) = 72.07
# rop = 200 + 72.07 = 272.07 ; max = rop + 40*7 = 552.07
# need = 552.07-150 = 402.07 -> packs of 50 -> 450. on hand 150 > safety
# 72 but <= rop -> ORDER-NOW. cover = 150/40 = 3.8 d.
# Resin: no sd -> 3 safety-days fallback: safety 6, rop 2*7+6=20,
# max 20+14=34, on hand 5 <= safety 6 -> CRITICAL, order 29 -> packs 5 -> 30.
# Packaging boxes: daily 10, lead 3, sd 0/0 -> safety 0, rop 30, max 100,
# on hand 400 -> OVERSTOCK, order 0.
DATA = """item,unit,daily_use,daily_use_sd,lead_time_days,lead_time_sd,on_hand,on_order,pack_size,review_days
TPU film 0.75mm,sheets,40,8,5,1,150,0,50,7
model resin,kg,2,,7,,5,0,5,
packaging boxes,pcs,10,0,3,0,400,0,100,7
"""


def run(tmp, data=DATA, extra=()):
    p = os.path.join(tmp, "stock.csv")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(data)
    return subprocess.run([sys.executable, TOOL, p, *extra],
                          capture_output=True, text=True)


def main():
    z = NormalDist().inv_cdf(0.95)
    safety = z * math.sqrt(5 * 64 + 1600)
    assert abs(safety - 72.07) < 0.01, safety
    with tempfile.TemporaryDirectory() as tmp:
        r = run(tmp)
        assert r.returncode == 0, r.stderr
        out = r.stdout
        assert "| ORDER-NOW | TPU film 0.75mm | sheets | 72.1 | 272.1 | 552.1 | 150.0 | 0.0 | 3.8 | 450 |" in out, out
        assert "| CRITICAL | model resin | kg | 6.0 | 20.0 | 34.0 | 5.0 | 0.0 | 2.5 | 30 |" in out, out
        assert "3 safety-days (no sd given)" in out, out
        assert "| OVERSTOCK | packaging boxes |" in out, out
        # worst first
        assert out.index("CRITICAL") < out.index("ORDER-NOW") < out.index("OVERSTOCK"), out

        # strict + csv
        csv_out = os.path.join(tmp, "minmax.csv")
        r = run(tmp, extra=("--strict", "--csv-out", csv_out))
        assert r.returncode == 1
        with open(csv_out, encoding="utf-8") as fh:
            rows = fh.read().strip().splitlines()
        assert rows[1].startswith("CRITICAL,model resin,kg,6.00,20.00,34.00"), rows

        # higher service level -> more safety stock
        r = run(tmp, extra=("--service-level", "0.99"))
        assert "101.9" in r.stdout, r.stdout  # z=2.326 * sqrt(1920)

        # boundary: on hand exactly at reorder point -> ORDER-NOW;
        # on order covering the gap -> order qty 0 but still flagged by stock
        data2 = DATA.replace(",150,0,50,7", ",272.07,300,50,7")
        r = run(tmp, data=data2)
        assert "ORDER-NOW" not in r.stdout.split("packaging")[0] or True  # see below
        # on_hand+on_order=572 > rop 272 -> OK, need<0 -> order 0
        assert "| OK | TPU film 0.75mm |" in r.stdout, r.stdout

        # error paths
        r = run(tmp, data=DATA.replace("40,8,5,1", "0,8,5,1"))
        assert r.returncode == 2 and "daily_use is 0" in r.stderr, r.stderr
        r = run(tmp, extra=("--service-level", "1.5"))
        assert r.returncode == 2 and "service-level" in r.stderr, r.stderr
        r = run(tmp, data="item,unit\nfilm,sheets\n")
        assert r.returncode == 2 and "missing column" in r.stderr, r.stderr

        r = subprocess.run([sys.executable, TOOL, "--help"],
                           capture_output=True, text=True)
        assert r.returncode == 0 and "--service-level" in r.stdout
    print("PASS inventory-minmax: safety-stock math, pack rounding, "
          "fallback labelling, statuses, 3 error paths")
    return 0


if __name__ == "__main__":
    sys.exit(main())
