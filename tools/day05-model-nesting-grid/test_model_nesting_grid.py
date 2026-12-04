"""Self-test for model_nesting_grid.py.

Synthetic batch, realistic for a dental print room:
- 3 upper arches (62x48 mm) + 3 lower arches (60x46 mm) on a 192x120 mm
  platform with 3 mm gap — all 6 fit (3 per row, 2 rows).
- A 10-arch batch on the same platform: only 6 fit, 4 left over.
- One oversize part (300x300 mm) that can never fit (boundary case).
- A zero-gap platform edge case and a bad-CSV error path.
- Overlap check: no two placed rectangles may intersect.
"""
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "model_nesting_grid.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "width_mm", "depth_mm", "count", "allow_rotate"])
        w.writerows(rows)


def no_overlap(placements, gap):
    for i, a in enumerate(placements):
        for b in placements[i + 1:]:
            ax2, ay2 = a["x_mm"] + a["width_mm"], a["y_mm"] + a["depth_mm"]
            bx2, by2 = b["x_mm"] + b["width_mm"], b["y_mm"] + b["depth_mm"]
            overlap_x = a["x_mm"] < bx2 and b["x_mm"] < ax2
            overlap_y = a["y_mm"] < by2 and b["y_mm"] < ay2
            assert not (overlap_x and overlap_y), f"overlap: {a} vs {b}"
            if overlap_x:
                assert abs(a["y_mm"] - by2) >= gap - 1e-6 or \
                    abs(b["y_mm"] - ay2) >= gap - 1e-6, f"gap violated: {a} vs {b}"


def test_full_batch_fits():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "models.csv"
        write_csv(p, [["upper-arch", 62, 48, 3, "yes"],
                      ["lower-arch", 60, 46, 3, "yes"]])
        r = run("--platform", "192x120", "--gap", "3", str(p), "--json")
        assert r.returncode == 0, r.stdout + r.stderr
        data = json.loads(r.stdout)
        assert data["placed_total"] == 6 and data["leftover_total"] == 0, data
        assert data["utilization_pct"] >= 50.0, data
        no_overlap(data["placements"], 3.0)
        for pl in data["placements"]:
            assert pl["x_mm"] + pl["width_mm"] <= 192 + 1e-9
            assert pl["y_mm"] + pl["depth_mm"] <= 120 + 1e-9
    print("test_full_batch_fits PASS")


def test_partial_batch_leftover():
    # 10 upper arches: 3 per row x 2 rows = 6 fit, 4 left over.
    r = run("--platform", "192x120", "--gap", "3",
            "--part", "upper-arch,62,48,10", "--json")
    assert r.returncode == 1, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["placed_total"] == 6 and data["leftover_total"] == 4, data
    no_overlap(data["placements"], 3.0)
    print("test_partial_batch_leftover PASS")


def test_oversize_part_leftover():
    r = run("--platform", "192x120", "--gap", "3",
            "--part", "giant-guide,300,300,1", "--json")
    assert r.returncode == 1, r.stdout + r.stderr  # leftover -> exit 1
    data = json.loads(r.stdout)
    assert data["placed_total"] == 0 and data["leftover_total"] == 1, data
    print("test_oversize_part_leftover PASS")


def test_rotation_and_gap_zero():
    # 120x60 part on a 120x120 platform: without rotation two fit stacked;
    # with gap 0 the shelf math must still hold.
    r = run("--platform", "120x120", "--gap", "0",
            "--part", "wide-model,120,60,2", "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["placed_total"] == 2, data
    no_overlap(data["placements"], 0.0)
    print("test_rotation_and_gap_zero PASS")


def test_norotate_respected():
    # 100x40 part, rotation forbidden, platform 90 wide: never fits.
    r = run("--platform", "90x200", "--gap", "2",
            "--part", "long-splint,100,40,1,norotate", "--json")
    assert r.returncode == 1, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data["leftover_total"] == 1, data
    print("test_norotate_respected PASS")


def test_bad_csv_errors():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "bad.csv"
        p.write_text("name,width_mm,depth_mm,count\nbroken,xx,40,2\n",
                     encoding="utf-8")
        r = run("--platform", "192x120", str(p))
        assert r.returncode == 2 and "error" in r.stderr, r.stderr
    print("test_bad_csv_errors PASS")


def test_help():
    r = subprocess.run([sys.executable, str(TOOL), "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "--platform" in r.stdout
    print("test_help PASS")


if __name__ == "__main__":
    test_full_batch_fits()
    test_partial_batch_leftover()
    test_oversize_part_leftover()
    test_rotation_and_gap_zero()
    test_norotate_respected()
    test_bad_csv_errors()
    test_help()
    print("ALL PASS")
