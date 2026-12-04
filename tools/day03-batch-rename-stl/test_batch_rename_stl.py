"""Self-test for batch_rename_stl.py.

Synthetic scenario: scanner exports land as scan_*.stl / final_v2 (1).stl;
they must become ALN-<case>-<jaw>-S<step>.stl. Covers dry-run (nothing
changes), apply (names change), collision (two sources -> same target),
existing target, missing source, bad jaw and bad step.
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "batch_rename_stl.py"


def write_mapping(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source", "case_id", "jaw", "step"])
        w.writerows(rows)


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def test_dry_run_then_apply():
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        for name in ["scan_20261204_001.stl", "scan_20261204_002.stl",
                     "final_v2 (1).stl"]:
            (d / name).write_text("solid x\nendsolid x\n", encoding="utf-8")
        m = d / "mapping.csv"
        write_mapping(m, [
            ["scan_20261204_001.stl", "0042", "U", "3"],
            ["scan_20261204_002.stl", "0042", "L", "3"],
            ["final_v2 (1).stl", "0043", "U", "1"],
        ])
        r = run("--dir", str(d), "--mapping", str(m))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "DRY-RUN" in r.stdout and "ALN-0042-U-S03.stl" in r.stdout, r.stdout
        assert (d / "scan_20261204_001.stl").exists()  # nothing changed
        r = run("--dir", str(d), "--mapping", str(m), "--apply")
        assert r.returncode == 0, r.stdout + r.stderr
        assert (d / "ALN-0042-U-S03.stl").exists()
        assert (d / "ALN-0042-L-S03.stl").exists()
        assert (d / "ALN-0043-U-S01.stl").exists()
        assert not (d / "scan_20261204_001.stl").exists()
    print("test_dry_run_then_apply PASS")


def test_collision_missing_and_bad_rows():
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "a.stl").write_text("x", encoding="utf-8")
        (d / "b.stl").write_text("x", encoding="utf-8")
        (d / "c.stl").write_text("x", encoding="utf-8")
        (d / "ALN-0050-U-S01.stl").write_text("existing", encoding="utf-8")
        m = d / "mapping.csv"
        write_mapping(m, [
            ["a.stl", "0050", "U", "1"],   # target already exists
            ["b.stl", "0051", "U", "2"],   # ok
            ["c.stl", "0051", "U", "2"],   # collision with b.stl
            ["gone.stl", "0052", "L", "1"],  # missing source
            ["b.stl", "0053", "X", "1"],   # bad jaw (b already claimed anyway)
            ["b.stl", "0053", "U", "0"],   # bad step
        ])
        r = run("--dir", str(d), "--mapping", str(m), "--apply")
        assert r.returncode == 1, r.stdout + r.stderr
        assert (d / "ALN-0051-U-S02.stl").exists()
        assert (d / "a.stl").exists() and (d / "c.stl").exists()
        assert "already exists" in r.stderr, r.stderr
        assert "already claimed" in r.stderr, r.stderr
        assert "not found" in r.stderr, r.stderr
        assert "jaw must be U or L" in r.stderr, r.stderr
        assert "step out of range" in r.stderr, r.stderr
    print("test_collision_missing_and_bad_rows PASS")


def test_bad_mapping_file():
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        m = d / "mapping.csv"
        m.write_text("source,case_id\nx.stl,1\n", encoding="utf-8")
        r = run("--dir", str(d), "--mapping", str(m))
        assert r.returncode == 2 and "missing column" in r.stderr, r.stderr
    print("test_bad_mapping_file PASS")


def test_help():
    r = subprocess.run([sys.executable, str(TOOL), "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "--apply" in r.stdout
    print("test_help PASS")


if __name__ == "__main__":
    test_dry_run_then_apply()
    test_collision_missing_and_bad_rows()
    test_bad_mapping_file()
    test_help()
    print("ALL PASS")
