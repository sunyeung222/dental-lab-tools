"""Self-test for insole_size_grid.py.

Synthetic feet, realistic adult range:
- foot 264 mm / width 101 -> EU 42, Mondopoint 265, insole 274 mm
  (10 mm toe allowance), blank 284 x 113 mm (5 mm end / 6 mm side trim)
- EU 42 alone -> same foot/insole/blank length, width estimated and
  labelled as an estimate
- conversion round-trip across EU 35-46: EU -> foot mm -> EU (half
  size) returns the starting size; grading table rows are monotonic
- boundary: implausible foot length (90 mm, 400 mm) rejected;
  width/foot ratio 0.20 warns to re-measure; toe allowance 25 mm warns
- batch: two cases, one with 8 mm left/right asymmetry -> FLAG,
  one foot without measured width -> width_estimated=yes
- --grid CSV out, --template, --help
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "insole_size_grid.py"
sys.path.insert(0, str(HERE))
import insole_size_grid as grid  # noqa: E402


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def test_single_measured_foot():
    r = run("--foot-mm", "264", "--width-mm", "101")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "EU 42" in r.stdout, r.stdout
    assert "Mondopoint 265" in r.stdout, r.stdout
    assert "finished insole length 274 mm" in r.stdout, r.stdout
    assert "blank to cut/print: 284 x 113 mm" in r.stdout, r.stdout
    assert "WARNING" not in r.stdout, r.stdout
    print("test_single_measured_foot PASS")


def test_eu_only_estimates_width():
    r = run("--eu", "42")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "foot length 264 mm" in r.stdout, r.stdout
    assert "finished insole length 274 mm" in r.stdout, r.stdout
    assert "estimated, 0.38 x foot length" in r.stdout, r.stdout
    print("test_eu_only_estimates_width PASS")


def test_conversion_roundtrip_and_monotonic_grid():
    for eu in range(35, 47):
        foot = grid.foot_mm_for_eu(eu)
        assert grid.eu_for_foot_mm(foot) == eu, (eu, foot)
        assert grid.mondopoint(foot) % 5 == 0
    lengths = [grid.size_one(grid.foot_mm_for_eu(eu), None, 10, 5, 6)
               ["insole_length_mm"] for eu in range(35, 47)]
    assert lengths == sorted(lengths) and len(set(lengths)) == 12
    # One EU size is one Paris point: ~6.67 mm of insole length.
    steps = [b - a for a, b in zip(lengths, lengths[1:])]
    assert all(6.5 < s < 6.9 for s in steps), steps
    print("test_conversion_roundtrip_and_monotonic_grid PASS")


def test_implausible_and_warnings():
    for foot in ("90", "400"):
        r = run("--foot-mm", foot)
        assert r.returncode != 0, r.stdout + r.stderr
        assert "outside the plausible range" in r.stderr, r.stderr
    r = run("--foot-mm", "264", "--width-mm", "53")  # ratio 0.20
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARNING" in r.stdout and "re-measure" in r.stdout, r.stdout
    r = run("--foot-mm", "264", "--toe-allowance", "25")
    assert "toe allowance 25 mm outside" in r.stdout, r.stdout
    r = run("--foot-mm", "264", "--eu", "42")
    assert r.returncode != 0, r.stdout + r.stderr
    print("test_implausible_and_warnings PASS")


def test_batch_with_asymmetry_flag():
    with tempfile.TemporaryDirectory() as td:
        feet = Path(td) / "feet.csv"
        sized = Path(td) / "sized.csv"
        r = run("--template", "--out", str(feet))
        assert r.returncode == 0, r.stdout + r.stderr
        r = run("--batch", str(feet), "--out", str(sized))
        assert r.returncode == 0, r.stdout + r.stderr
        # CASE-2602: 251 vs 243 mm = 8 mm asymmetry -> flagged.
        assert "FLAG: CASE-2602" in r.stdout, r.stdout
        assert "do not average" in r.stdout, r.stdout
        # CASE-2601: 264 vs 262 mm = 2 mm -> not flagged.
        assert "FLAG: CASE-2601" not in r.stdout, r.stdout
        with open(sized, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 4, rows
        first = rows[0]
        assert (first["case_id"], first["side"], first["eu"],
                first["insole_length_mm"], first["blank_length_mm"],
                first["blank_width_mm"]) == \
            ("CASE-2601", "L", "42", "274", "284", "113"), first
        estimated = [r for r in rows if r["width_estimated"] == "yes"]
        assert len(estimated) == 1, rows
        assert estimated[0]["case_id"] == "CASE-2602", rows
    print("test_batch_with_asymmetry_flag PASS")


def test_grid_csv_and_help():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "grid.csv"
        r = run("--grid", "--from-eu", "35", "--to-eu", "46",
                "--out", str(out))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "12 size(s) written" in r.stdout, r.stdout
        with open(out, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        assert [r["eu"] for r in rows] == [str(e) for e in range(35, 47)]
        eu42 = rows[7]
        assert (eu42["foot_mm"], eu42["insole_length_mm"],
                eu42["blank_length_mm"]) == ("264", "274", "284"), eu42
    r = run("--help")
    assert r.returncode == 0 and "--foot-mm" in r.stdout, r.stdout
    print("test_grid_csv_and_help PASS")


if __name__ == "__main__":
    test_single_measured_foot()
    test_eu_only_estimates_width()
    test_conversion_roundtrip_and_monotonic_grid()
    test_implausible_and_warnings()
    test_batch_with_asymmetry_flag()
    test_grid_csv_and_help()
    print("ALL TESTS PASSED")
