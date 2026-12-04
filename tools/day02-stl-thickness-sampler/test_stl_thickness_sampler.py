"""Self-test for stl_thickness_sampler.py.

Synthetic data close to a real thermoforming QC sheet: aligner film nominal
0.75 mm, tolerance +/-0.08 mm. One case passes, one case has two thin points
(gum-line over-stretch), plus edge cases: a non-numeric row, an empty value,
and an empty file.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "stl_thickness_sampler.py"

CSV_OK = """case_id,part,point_id,location,thickness_mm
ALN-0042,U03,P01,molar_cusp,0.74
ALN-0042,U03,P02,molar_cusp,0.76
ALN-0042,U03,P03,incisal_edge,0.73
ALN-0042,U03,P04,gingival_margin,0.71
ALN-0042,U03,P05,gingival_margin,0.72
ALN-0042,U03,P06,molar_cusp,0.75
ALN-0042,U03,P07,incisal_edge,0.74
ALN-0042,U03,P08,molar_cusp,0.77
ALN-0042,U03,P09,gingival_margin,0.70
ALN-0042,U03,P10,molar_cusp,0.75
ALN-0042,U03,P11,incisal_edge,0.73
ALN-0042,U03,P12,gingival_margin,0.72
ALN-0043,L01,P01,molar_cusp,0.66
ALN-0043,L01,P02,molar_cusp,0.64
ALN-0043,L01,P03,incisal_edge,0.74
ALN-0043,L01,P04,gingival_margin,0.73
ALN-0043,L01,P05,molar_cusp,0.75
ALN-0043,L01,P06,gingival_margin,0.71
"""

CSV_BAD_ROWS = """case_id,part,point_id,location,thickness_mm
ALN-0099,U01,P01,molar_cusp,0.75
ALN-0099,U01,P02,molar_cusp,abc
ALN-0099,U01,P03,incisal_edge,
ALN-0099,U01,P04,gingival_margin,0.74
"""


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def test_pass_and_fail():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "m.csv"
        p.write_text(CSV_OK, encoding="utf-8")
        r = run(str(p), "--nominal", "0.75", "--tol", "0.08", "--json")
        assert r.returncode == 1, r.stdout + r.stderr  # ALN-0043 FAILs
        import json
        data = json.loads(r.stdout)
        assert len(data) == 2, data
        ok, bad = data
        assert ok["group"] == "ALN-0042" and ok["verdict"] == "PASS", ok
        assert ok["n"] == 12 and abs(ok["mean_mm"] - 0.735) < 0.001, ok
        assert bad["group"] == "ALN-0043" and bad["verdict"] == "FAIL", bad
        assert bad["out_of_tol"] == 2, bad
        assert {x["point"] for x in bad["out_of_tol_points"]} == {"P01", "P02"}, bad
    print("test_pass_and_fail PASS")


def test_bad_rows_skipped_with_warning():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "m.csv"
        p.write_text(CSV_BAD_ROWS, encoding="utf-8")
        r = run(str(p), "--nominal", "0.75", "--tol", "0.08", "--json")
        assert r.returncode == 0, r.stdout + r.stderr
        import json
        data = json.loads(r.stdout)
        assert data[0]["n"] == 2, data
        assert "non-numeric" in r.stderr and "empty thickness" in r.stderr, r.stderr
    print("test_bad_rows_skipped_with_warning PASS")


def test_empty_file_errors():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "empty.csv"
        p.write_text("", encoding="utf-8")
        r = run(str(p), "--nominal", "0.75", "--tol", "0.08")
        assert r.returncode == 2 and "error" in r.stderr, r.stderr
        p.write_text("case_id,part,point_id,location\n", encoding="utf-8")
        r = run(str(p), "--nominal", "0.75", "--tol", "0.08")
        assert r.returncode == 2 and "missing required column" in r.stderr, r.stderr
    print("test_empty_file_errors PASS")


def test_help():
    r = subprocess.run([sys.executable, str(TOOL), "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "--nominal" in r.stdout
    print("test_help PASS")


if __name__ == "__main__":
    test_pass_and_fail()
    test_bad_rows_skipped_with_warning()
    test_empty_file_errors()
    test_help()
    print("ALL PASS")
