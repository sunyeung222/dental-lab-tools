"""Self-test for plantar_zone_map.py.

Synthetic plantar clouds, realistic adult foot (length 264 mm,
width 101 mm), y offset by +500 mm to prove normalisation does not
need a zero origin:
- left foot zone counts heel/midfoot/forefoot/toes = 300/200/400/100
  (30/20/40/10%), right foot = 200/100/600/100 (20/10/60/10%):
  forefoot share differs by 20 percentage points -> FLAG, heel and
  midfoot differ by exactly 10 -> no FLAG (threshold is > 10)
- pressure column with planted zone peaks; count % and pressure %
  each sum to ~100 per side, JSON/CSV values match an independent
  recomputation from the generated rows
- boundary: cm units mixed in (length 26.4 mm) warn; narrow cloud
  warns on width/length; missing y_mm column, header-only and empty
  files rejected; 5 bad rows (non-numeric, blank, negative pressure,
  NaN pressure, bad side) skipped and counted, totals unchanged
- custom --zones 25,50,80 recomputed exactly; invalid zone cuts
  rejected; >=95% of points in one zone gives a NOTE, still exits 0
- no-pressure/no-side file, --side filter, --template round-trip
  (template right foot is forefoot-heavy, so its FLAG shows), --help
"""
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "plantar_zone_map.py"

FOOT_LEN = 264.0
# zone -> (y_from_mm, y_to_mm, half_width_mm, base_pressure_kpa, peak)
ZONES = [
    (0.0, 79.2, 31.0, 250.0, 320.0),      # heel    0-30%
    (79.2, 145.2, 27.0, 60.0, 95.0),      # midfoot 30-55%
    (145.2, 224.4, 50.5, 320.0, 450.0),   # forefoot 55-85%
    (224.4, 264.0, 40.0, 140.0, 180.0),   # toes    85-100%
]
COUNTS = {"L": [300, 200, 400, 100], "R": [200, 100, 600, 100]}


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def make_foot(side):
    """Rows (x, y, pressure, side, zone_index) for one synthetic foot."""
    rows = []
    for zi, (y0, y1, half, base, peak) in enumerate(ZONES):
        n = COUNTS[side][zi]
        zone_base = base + (40.0 if side == "R" and zi == 2 else 0.0)
        zone_peak = peak + (70.0 if side == "R" and zi == 2 else 0.0)
        for i in range(n):
            frac = (i + 0.5) / n
            y = y0 + 2.0 + frac * (y1 - y0 - 4.0)   # strict interior
            x = -half + 2 * half * ((i * 37) % 100) / 99.0
            pressure = zone_base + (i % 10) * 3.0
            rows.append([x, y, pressure, side, zi])
        rows[-n][2] = zone_peak                      # planted peak
    rows[0][1] = 0.0                                 # heel tip
    rows[-1][1] = FOOT_LEN                           # toe tip
    fore = [r for r in rows if r[4] == 2]
    fore[0][0], fore[1][0] = -50.5, 50.5             # width = 101 mm
    return rows


def write_csv(path, rows, header=("x_mm", "y_mm", "pressure_kpa", "side"),
              y_offset=500.0, scale=1.0):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for x, y, pressure, side, _zi in rows:
            values = {"x_mm": f"{x * scale:.3f}",
                      "y_mm": f"{y * scale + y_offset:.3f}",
                      "pressure_kpa": f"{pressure:.1f}",
                      "side": side}
            w.writerow([values[c] for c in header])


def expected(rows):
    """Independent recomputation of zone stats from generated rows."""
    out = {}
    for side in ("L", "R"):
        mine = [r for r in rows if r[3] == side]
        if not mine:
            continue
        total_p = sum(r[2] for r in mine)
        zones = []
        for zi in range(4):
            z = [r for r in mine if r[4] == zi]
            zones.append({
                "count": len(z),
                "count_pct": len(z) / len(mine) * 100.0,
                "pressure_pct": sum(r[2] for r in z) / total_p * 100.0,
                "peak": max(r[2] for r in z),
            })
        out[side] = zones
    return out


def test_both_feet_flag_and_shares():
    rows = make_foot("L") + make_foot("R")
    exp = expected(rows)
    with tempfile.TemporaryDirectory() as td:
        points = Path(td) / "points.csv"
        summary = Path(td) / "zones.csv"
        write_csv(points, rows)

        r = run(str(points), "--out", str(summary))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "heel 0-30%" in r.stdout and "toes 85-100%" in r.stdout
        assert "side L: 1000 points, foot length 264.0 mm" in r.stdout
        assert "width 101.0 mm" in r.stdout, r.stdout
        assert "WARNING" not in r.stdout, r.stdout
        # Forefoot 40% vs 60% -> FLAG; heel/midfoot exactly 10 pp -> none.
        assert "FLAG: forefoot point share differs" in r.stdout, r.stdout
        assert "FLAG: forefoot pressure share differs" in r.stdout
        assert "heel point share differs" not in r.stdout, r.stdout
        assert "midfoot point share differs" not in r.stdout, r.stdout

        with open(summary, encoding="utf-8", newline="") as f:
            out_rows = list(csv.DictReader(f))
        assert len(out_rows) == 8, out_rows
        for side in ("L", "R"):
            mine = [x for x in out_rows if x["side"] == side]
            assert abs(sum(float(x["count_pct"]) for x in mine)
                       - 100.0) < 0.05, mine
            assert abs(sum(float(x["pressure_pct"]) for x in mine)
                       - 100.0) < 0.05, mine
            for zi, row in enumerate(mine):
                e = exp[side][zi]
                assert int(row["count"]) == e["count"], row
                assert abs(float(row["count_pct"])
                           - e["count_pct"]) < 0.01, row
                assert abs(float(row["pressure_pct"])
                           - e["pressure_pct"]) < 0.01, row
                assert abs(float(row["peak_pressure_kpa"])
                           - e["peak"]) < 0.01, row

        r = run(str(points), "--json")
        assert r.returncode == 0, r.stdout + r.stderr
        payload = json.loads(r.stdout)
        assert payload["zone_convention_pct"]["heel"] == [0.0, 30.0]
        assert payload["zone_convention_pct"]["toes"] == [85.0, 100.0]
        assert payload["has_pressure"] is True
        assert payload["skipped_rows"] == 0
        assert any("forefoot" in f for f in payload["flags"]), payload
        for side in ("L", "R"):
            zones = payload["sides"][side]["zones"]
            assert abs(sum(z["count_pct"] for z in zones) - 100) < 0.05
            assert abs(sum(z["pressure_pct"] for z in zones) - 100) < 0.05
            assert [z["count"] for z in zones] == COUNTS[side], zones
        assert payload["sides"]["L"]["zones"][2][
            "peak_pressure_kpa"] == 450.0
        assert payload["sides"]["R"]["zones"][2][
            "peak_pressure_kpa"] == 520.0
    print("test_both_feet_flag_and_shares PASS")


def test_unit_and_shape_warnings():
    rows = make_foot("L")
    with tempfile.TemporaryDirectory() as td:
        cm = Path(td) / "cm.csv"
        write_csv(cm, rows, scale=0.1, y_offset=0.0)   # cm mixed in
        r = run(str(cm))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "WARNING" in r.stdout and "26.4 mm" in r.stdout, r.stdout
        assert "check units" in r.stdout, r.stdout

        narrow = Path(td) / "narrow.csv"
        narrow_rows = [[x * 0.3, y, p, s, zi] for x, y, p, s, zi in rows]
        write_csv(narrow, narrow_rows)
        r = run(str(narrow))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "width/length ratio" in r.stdout, r.stdout
    print("test_unit_and_shape_warnings PASS")


def test_bad_input_handling():
    rows = make_foot("L")
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        missing = td / "missing.csv"
        missing.write_text("x_mm,pressure_kpa\n1,200\n2,210\n",
                           encoding="utf-8")
        r = run(str(missing))
        assert r.returncode != 0 and "y_mm" in r.stderr, r.stdout + r.stderr

        header_only = td / "header_only.csv"
        header_only.write_text("x_mm,y_mm,pressure_kpa,side\n",
                               encoding="utf-8")
        r = run(str(header_only))
        assert r.returncode != 0 and "no valid data rows" in r.stderr

        empty = td / "empty.csv"
        empty.write_text("", encoding="utf-8")
        r = run(str(empty))
        assert r.returncode != 0 and "empty" in r.stderr, r.stdout + r.stderr

        dirty = td / "dirty.csv"
        write_csv(dirty, rows)
        with open(dirty, "a", encoding="utf-8") as f:
            f.write("abc,600,200,L\n")      # non-numeric x
            f.write("10,,200,L\n")          # blank y
            f.write("10,600,-5,L\n")        # negative pressure
            f.write("10,600,nan,L\n")       # NaN pressure
            f.write("10,600,200,X\n")       # bad side
        r = run(str(dirty), "--json")
        assert r.returncode == 0, r.stdout + r.stderr
        payload = json.loads(r.stdout)
        assert payload["skipped_rows"] == 5, payload
        assert payload["sides"]["L"]["points"] == 1000, payload
        r = run(str(dirty))
        assert "skipped 5 bad row(s)" in r.stdout, r.stdout
    print("test_bad_input_handling PASS")


def test_custom_and_invalid_zones():
    rows = make_foot("L")
    with tempfile.TemporaryDirectory() as td:
        points = Path(td) / "points.csv"
        summary = Path(td) / "zones.csv"
        write_csv(points, rows)
        r = run(str(points), "--zones", "25,50,80",
                "--out", str(summary))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "heel 0-25%" in r.stdout and "toes 80-100%" in r.stdout
        # Independent recount under the custom cuts.
        want = [0, 0, 0, 0]
        for _x, y, _p, _s, _zi in rows:
            pct = y / FOOT_LEN * 100.0
            want[0 if pct < 25 else 1 if pct < 50
                 else 2 if pct < 80 else 3] += 1
        with open(summary, encoding="utf-8", newline="") as f:
            out_rows = list(csv.DictReader(f))
        assert [int(x["count"]) for x in out_rows] == want, out_rows
        assert [(x["y_from_pct"], x["y_to_pct"]) for x in out_rows] == \
            [("0", "25"), ("25", "50"), ("50", "80"), ("80", "100")]
        assert abs(sum(float(x["count_pct"]) for x in out_rows)
                   - 100.0) < 0.05

        for bad in ("55,30,85", "30,55", "30,55,100", "0,55,85", "a,b,c"):
            r = run(str(points), "--zones", bad)
            assert r.returncode != 0, (bad, r.stdout, r.stderr)
            assert "--zones" in r.stderr, (bad, r.stderr)
    print("test_custom_and_invalid_zones PASS")


def test_concentration_note():
    rows = []
    for i in range(200):                     # crowded under the heel
        rows.append([-45.0 + 90.0 * (i % 20) / 19.0,
                     20.0 * (i // 20) / 9.0, 300.0, "L", 0])
    rows.append([0.0, FOOT_LEN, 120.0, "L", 3])
    rows.append([10.0, FOOT_LEN, 110.0, "L", 3])
    with tempfile.TemporaryDirectory() as td:
        points = Path(td) / "points.csv"
        write_csv(points, rows)
        r = run(str(points))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "NOTE" in r.stdout and "heel zone" in r.stdout, r.stdout
        assert "99.0%" in r.stdout, r.stdout
    print("test_concentration_note PASS")


def test_no_pressure_side_filter_template_help():
    rows = make_foot("L") + make_foot("R")
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        plain = td / "plain.csv"
        write_csv(plain, make_foot("L"), header=("x_mm", "y_mm"))
        r = run(str(plain))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "side all: 1000 points" in r.stdout, r.stdout
        assert "peak kPa" not in r.stdout, r.stdout
        r = run(str(plain), "--side", "L", "--json")
        payload = json.loads(r.stdout)
        assert list(payload["sides"]) == ["L"], payload
        assert payload["has_pressure"] is False
        assert payload["sides"]["L"]["zones"][0]["pressure_pct"] is None

        both = td / "both.csv"
        write_csv(both, rows)
        r = run(str(both), "--side", "R")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "side R:" in r.stdout and "side L:" not in r.stdout
        assert "FLAG" not in r.stdout, r.stdout

        template = td / "template.csv"
        r = run("--template", "--out", str(template))
        assert r.returncode == 0, r.stdout + r.stderr
        r = run(str(template))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "side L:" in r.stdout and "side R:" in r.stdout
        assert "foot length 264.0 mm" in r.stdout, r.stdout
        assert "WARNING" not in r.stdout, r.stdout
        assert "FLAG: forefoot" in r.stdout, r.stdout

    r = run("--help")
    assert r.returncode == 0 and "--zones" in r.stdout, r.stdout
    print("test_no_pressure_side_filter_template_help PASS")


if __name__ == "__main__":
    test_both_feet_flag_and_shares()
    test_unit_and_shape_warnings()
    test_bad_input_handling()
    test_concentration_note()
    test_no_pressure_side_filter_template_help()
    print("ALL TESTS PASSED")
