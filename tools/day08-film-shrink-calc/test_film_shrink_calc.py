"""Self-test for film_shrink_calc.py.

Synthetic but realistic aligner thermoforming cases:
- single zone: 0.75 mm PETG, flat 1200 mm^2 drawn to 1850 mm^2
  -> draw ratio 1.542x, thickness 0.486 mm (below the 0.50 mm minimum)
- cup draw: radius 8 mm, depth 12 mm, 0.75 mm film
  -> formed area pi*64 + 2*pi*8*12 = 804.25 mm^2, thickness 0.187 mm
- zone table: three zones, one of them thin, CSV report written
- boundary: formed area smaller than flat area is rejected; zero or
  negative areas are rejected; missing --thickness is rejected
- template: writes a 3-zone example CSV
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "film_shrink_calc.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def test_single_zone_below_minimum():
    r = run("--thickness", "0.75", "--flat-area", "1200",
            "--formed-area", "1850")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "draw  1.542x" in r.stdout, r.stdout
    assert "0.486 mm" in r.stdout, r.stdout
    assert "THIN" in r.stdout and "WARNING" in r.stdout, r.stdout
    print("test_single_zone_below_minimum PASS")


def test_single_zone_ok():
    r = run("--thickness", "1.0", "--flat-area", "1200",
            "--formed-area", "1500", "--min-thickness", "0.5")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "0.800 mm" in r.stdout, r.stdout
    assert "all zones at or above" in r.stdout, r.stdout
    print("test_single_zone_ok PASS")


def test_cup_draw():
    r = run("--thickness", "0.75", "--radius", "8", "--depth", "12")
    assert r.returncode == 0, r.stdout + r.stderr
    # flat pi*64 = 201.06, formed 201.06 + 603.19 = 804.25, ratio 4.000
    assert "draw  4.000x" in r.stdout, r.stdout
    assert "0.188 mm" in r.stdout, r.stdout
    assert "THIN" in r.stdout, r.stdout
    print("test_cup_draw PASS")


def test_zone_table_and_csv_report():
    with tempfile.TemporaryDirectory() as td:
        zones = Path(td) / "zones.csv"
        zones.write_text(
            "zone,flat_area_mm2,formed_area_mm2\n"
            "incisor_flat,900,1150\n"
            "canine_wall,700,1230\n"
            "molar_cusp,600,1480\n", encoding="utf-8")
        out = Path(td) / "report.csv"
        r = run("--thickness", "0.75", "--zones", str(zones),
                "--min-thickness", "0.5", "--out", str(out))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "molar_cusp" in r.stdout and "THIN" in r.stdout, r.stdout
        assert "incisor_flat" in r.stdout and "OK" in r.stdout, r.stdout
        assert "WARNING: 2 zone(s) below minimum" in r.stdout, r.stdout
        with open(out, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        assert rows[0] == ["zone", "draw_ratio", "est_thickness_mm",
                           "min_thickness_mm", "status"], rows
        assert rows[1][1] == "1.278" and rows[1][2] == "0.587", rows
        assert rows[3][4].startswith("THIN"), rows
    print("test_zone_table_and_csv_report PASS")


def test_formed_smaller_than_flat_rejected():
    r = run("--thickness", "0.75", "--flat-area", "1850",
            "--formed-area", "1200")
    assert r.returncode != 0, r.stdout + r.stderr
    assert "smaller than flat area" in r.stderr, r.stderr
    print("test_formed_smaller_than_flat_rejected PASS")


def test_zero_area_rejected():
    r = run("--thickness", "0.75", "--flat-area", "0",
            "--formed-area", "1200")
    assert r.returncode != 0, r.stdout + r.stderr
    assert "must be positive" in r.stderr, r.stderr
    print("test_zero_area_rejected PASS")


def test_negative_radius_rejected():
    r = run("--thickness", "0.75", "--radius", "-5", "--depth", "10")
    assert r.returncode != 0, r.stdout + r.stderr
    assert "must be positive" in r.stderr, r.stderr
    print("test_negative_radius_rejected PASS")


def test_missing_thickness_rejected():
    r = run("--flat-area", "1200", "--formed-area", "1850")
    assert r.returncode != 0, r.stdout + r.stderr
    assert "--thickness is required" in r.stderr, r.stderr
    print("test_missing_thickness_rejected PASS")


def test_bad_zone_file_rejected():
    with tempfile.TemporaryDirectory() as td:
        bad = Path(td) / "bad.csv"
        bad.write_text("zone,flat,formed\nA,100,200\n", encoding="utf-8")
        r = run("--thickness", "0.75", "--zones", str(bad))
        assert r.returncode != 0, r.stdout + r.stderr
        assert "expected columns" in r.stderr, r.stderr
    print("test_bad_zone_file_rejected PASS")


def test_template():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "template.csv"
        r = run("--template", "--out", str(out))
        assert r.returncode == 0, r.stdout + r.stderr
        with open(out, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        assert len(rows) == 4 and rows[0][0] == "zone", rows
    print("test_template PASS")


def test_help():
    r = run("--help")
    assert r.returncode == 0 and "--thickness" in r.stdout, r.stdout
    print("test_help PASS")


if __name__ == "__main__":
    test_single_zone_below_minimum()
    test_single_zone_ok()
    test_cup_draw()
    test_zone_table_and_csv_report()
    test_formed_smaller_than_flat_rejected()
    test_zero_area_rejected()
    test_negative_radius_rejected()
    test_missing_thickness_rejected()
    test_bad_zone_file_rejected()
    test_template()
    test_help()
    print("ALL TESTS PASSED")
