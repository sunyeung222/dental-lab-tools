"""Self-test for thermoforming_log.py.

Synthetic batch, realistic for an aligner thermoforming station:
- a normal PETG 0.75 mm batch (2 cases) writes one log row
- an out-of-reference recipe (PETG at 230 °C) still logs but warns
- duplicate case IDs are rejected
- an unknown film is rejected by argparse
- --template writes a header + example row
- --list-films prints the reference table
- appending a second row to an existing log works; re-creating without
  --append is refused
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "thermoforming_log.py"

BASE = ["--machine", "PRESS-01", "--film", "PETG", "--thickness", "0.75",
        "--temp", "165", "--heat-time", "30", "--pressure-time", "15",
        "--cooling-time", "20", "--operator", "sunyeung222",
        "--date", "2026-12-04"]


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


def test_normal_batch_logs_one_row():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "log.csv"
        r = run(*BASE, "--cases", "U2026120401,U2026120402", "--out", str(out))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "logged 2 case(s)" in r.stdout, r.stdout
        assert "WARNING" not in r.stdout, r.stdout
        rows = read_rows(out)
        assert rows[0][0] == "date" and rows[0][3] == "thickness_mm", rows
        assert rows[1][1] == "PRESS-01" and rows[1][2] == "PETG", rows
        assert rows[1][9] == "U2026120401;U2026120402", rows
        assert rows[1][10] == "2" and rows[1][11] == "OK", rows
    print("test_normal_batch_logs_one_row PASS")


def test_out_of_range_warns_but_logs():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "log.csv"
        r = run(*BASE, "--temp", "230", "--cases", "U2026120403",
                "--out", str(out))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "WARNING" in r.stdout and "230" in r.stdout, r.stdout
        assert "outside reference" in r.stdout, r.stdout
        assert len(read_rows(out)) == 2, "row must still be logged"
    print("test_out_of_range_warns_but_logs PASS")


def test_duplicate_cases_rejected():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "log.csv"
        r = run(*BASE, "--cases", "U2026120401,U2026120401",
                "--out", str(out))
        assert r.returncode == 2 and "duplicate" in r.stderr, r.stderr
        assert not out.exists(), "no log file on rejected input"
    print("test_duplicate_cases_rejected PASS")


def test_unknown_film_rejected():
    r = run(*BASE, "--film", "MYSTERY", "--cases", "U1",
            "--out", "x.csv")
    assert r.returncode == 2 and "invalid choice" in r.stderr, r.stderr
    print("test_unknown_film_rejected PASS")


def test_template_and_list_films():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "template.csv"
        r = run("--template", "--out", str(out))
        assert r.returncode == 0, r.stdout + r.stderr
        rows = read_rows(out)
        assert rows[0][0] == "date" and len(rows) == 2, rows
        r = run("--list-films")
        assert r.returncode == 0 and "PETG" in r.stdout and "TPU" in r.stdout
    print("test_template_and_list_films PASS")


def test_append_and_no_overwrite():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "log.csv"
        r = run(*BASE, "--cases", "U2026120401", "--out", str(out))
        assert r.returncode == 0, r.stdout + r.stderr
        r = run(*BASE, "--cases", "U2026120402", "--out", str(out))
        assert r.returncode == 2 and "already exists" in r.stderr, r.stderr
        r = run(*BASE, "--cases", "U2026120402", "--out", str(out), "--append")
        assert r.returncode == 0, r.stdout + r.stderr
        rows = read_rows(out)
        assert len(rows) == 3, rows  # header + 2 rows, header not repeated
        assert rows[2][9] == "U2026120402", rows
    print("test_append_and_no_overwrite PASS")


def test_missing_required_options():
    r = run("--machine", "PRESS-01", "--out", "x.csv")
    assert r.returncode == 2 and "missing required" in r.stderr, r.stderr
    print("test_missing_required_options PASS")


def test_help():
    r = subprocess.run([sys.executable, str(TOOL), "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "--thermoforming" not in r.stdout
    assert "--list-films" in r.stdout
    print("test_help PASS")


if __name__ == "__main__":
    test_normal_batch_logs_one_row()
    test_out_of_range_warns_but_logs()
    test_duplicate_cases_rejected()
    test_unknown_film_rejected()
    test_template_and_list_films()
    test_append_and_no_overwrite()
    test_missing_required_options()
    test_help()
    print("ALL PASS")
