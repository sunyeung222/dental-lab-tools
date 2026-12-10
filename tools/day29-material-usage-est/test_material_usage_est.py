#!/usr/bin/env python3
"""Self-test for material_usage_est.py (synthetic figures, hand-checked)."""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from material_usage_est import estimate_film, estimate_resin  # noqa: E402

PASS = 0


def check(name, cond):
    global PASS
    assert cond, f"FAIL: {name}"
    PASS += 1
    print(f"  ok {name}")


def close(a, b, tol=1e-6):
    return abs(a - b) <= tol


# --- resin, bounding-box basis -------------------------------------------
# bbox 60x50x20 mm = 60 ml; fill 0.25 -> part 15 ml; supports 30% -> 4.5;
# waste 5% -> per part (15+4.5)*1.05 = 20.475 ml; layers 20/0.05 = 400.
r = estimate_resin(bbox_mm=(60, 50, 20))
check("bbox volume 60 ml", close(r["bbox_volume_ml"], 60.0))
check("part 15 ml", close(r["part_volume_ml"], 15.0))
check("support 4.5 ml", close(r["support_volume_ml"], 4.5))
check("per part 20.475 ml", close(r["resin_per_part_ml"], 20.475))
check("layers 400", r["layers"] == 400)
check("grams = ml x 1.10", close(r["resin_per_part_g"], 22.52, 0.01))

# qty scaling + cost: 20 parts -> 409.5 ml; at 800/L -> 16.38/part... wait
# per part 0.020475 L x 800 = 16.38; total 327.60.
r = estimate_resin(bbox_mm=(60, 50, 20), qty=20, price_per_litre=800)
check("total 409.5 ml", close(r["resin_total_ml"], 409.5))
check("cost/part 16.38", close(r["cost_per_part"], 16.38, 0.001))
check("cost total 327.60", close(r["cost_total"], 327.60, 0.01))

# --- resin, slicer-volume basis skips fill ratio --------------------------
r = estimate_resin(volume_ml=10.0, support_ratio=0.2, waste_ratio=0.0)
check("slicer basis label", r["basis"] == "slicer volume")
check("slicer per part 12 ml", close(r["resin_per_part_ml"], 12.0))
check("fill ratio not reported", r["fill_ratio"] is None)

# layer height drives layer count only
r = estimate_resin(bbox_mm=(60, 50, 21), layer_height_mm=0.1)
check("layers ceil 210", r["layers"] == 210)

# --- film, grid nesting ----------------------------------------------------
# sheet 125x125, footprint 55x55, margin 5: (125+5)//(55+5)=2 per side -> 4.
# trim waste = 1 - 4*3025/15625 = 1 - 0.7744 = 0.2256.
f = estimate_film(sheet_mm=(125, 125), footprint_mm=(55, 55), qty=10)
check("4 models/sheet", f["models_per_sheet"] == 4)
check("sheets ceil 3", f["sheets_needed"] == 3)
check("trim waste 22.56%", close(f["trim_waste_ratio"], 0.2256, 1e-4))

# rotation wins: sheet 200x120, footprint 90x55, margin 5.
# upright: (205//95)=2 x (125//60)=2 -> 4; rotated: (205//60)=3 x (125//95)=1 -> 3
# upright wins here; use footprint 115x55: upright 1x2=2, rotated 3x1=3.
f = estimate_film(sheet_mm=(200, 120), footprint_mm=(115, 55), qty=6)
check("rotated nesting wins", f["models_per_sheet"] == 3
      and f["orientation"].startswith("rotated"))
check("sheets exact 2", f["sheets_needed"] == 2)

# models-per-sheet override + cost: 20 aligners, 1/sheet, 3.5/sheet -> 70.
f = estimate_film(sheet_mm=(125, 125), models_per_sheet=1, qty=20,
                  price_per_sheet=3.5)
check("override sheets 20", f["sheets_needed"] == 20)
check("film cost/part 3.5", close(f["cost_per_part"], 3.5))

# --- error / boundary cases ------------------------------------------------
for name, fn in [
    ("resin no input", lambda: estimate_resin()),
    ("resin negative bbox", lambda: estimate_resin(bbox_mm=(-1, 5, 5))),
    ("fill ratio > 1", lambda: estimate_resin(bbox_mm=(10, 10, 10),
                                               fill_ratio=1.5)),
    ("qty zero", lambda: estimate_resin(volume_ml=5, qty=0)),
    ("film footprint too big",
     lambda: estimate_film(sheet_mm=(100, 100), footprint_mm=(120, 50))),
    ("film no footprint",
     lambda: estimate_film(sheet_mm=(125, 125))),
]:
    try:
        fn()
        check(name, False)
    except ValueError:
        check(name, True)

# --- CLI -------------------------------------------------------------------
out = subprocess.run(
    [sys.executable, str(HERE / "material_usage_est.py"), "resin",
     "--bbox", "60", "50", "20", "--qty", "20", "--json"],
    capture_output=True, text=True)
check("CLI resin json rc=0", out.returncode == 0)
check("CLI resin json value",
      close(json.loads(out.stdout)["resin_total_ml"], 409.5))

out = subprocess.run(
    [sys.executable, str(HERE / "material_usage_est.py"), "film",
     "--sheet", "125", "125", "--footprint", "55", "55", "--qty", "10"],
    capture_output=True, text=True)
check("CLI film text", out.returncode == 0 and "sheets needed 3" in out.stdout)

out = subprocess.run(
    [sys.executable, str(HERE / "material_usage_est.py"), "resin"],
    capture_output=True, text=True)
check("CLI missing input rc=2", out.returncode == 2 and "ERROR" in out.stderr)

out = subprocess.run(
    [sys.executable, str(HERE / "material_usage_est.py"), "--help"],
    capture_output=True, text=True)
check("CLI --help", out.returncode == 0 and "resin" in out.stdout)

print(f"ALL PASS ({PASS} checks)")
