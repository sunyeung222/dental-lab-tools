"""Self-test for laser_mark_text.py.

Synthetic aligner marking batch, realistic for a production bench:
- generate one mark (AL, 2026-12-06, seq 1, upper, stage 12) and
  verify it back; the check character must round-trip
- boundary: a transposed stage (U12 read back as U21) and a wrong-arch
  reading must fail verification; a malformed mark must fail too
- batch: 4 cases (incl. same case upper+lower) -> 4 unique marks with
  sequential sequence numbers, CSV out re-verified row by row
- duplicate case/arch/stage row in a batch is rejected
- invalid fields rejected: seq 0, seq 1000, arch Q, stage 100,
  3-letter prefix, mark longer than --max-len
- --template writes a usable batch input; --help works
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "laser_mark_text.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def generate(prefix="AL", date="2026-12-06", seq=1, arch="U", stage=12,
             extra=()):
    return run("--generate", "--prefix", prefix, "--date", date,
               "--seq", str(seq), "--arch", arch, "--stage", str(stage),
               *extra)


def test_generate_and_verify_roundtrip():
    r = generate()
    assert r.returncode == 0, r.stdout + r.stderr
    mark = r.stdout.splitlines()[0].strip()
    assert mark.startswith("AL261206001-U12-"), mark
    assert len(mark) == 17, mark
    r = run("--verify", mark)
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"VALID: {mark}" in r.stdout, r.stdout
    assert "arch U (upper)" in r.stdout, r.stdout
    print("test_generate_and_verify_roundtrip PASS")


def test_misread_rejected():
    mark = generate().stdout.splitlines()[0].strip()
    # Transposed stage digits: U12 read back as U21.
    bad = mark.replace("-U12-", "-U21-")
    r = run("--verify", bad)
    assert r.returncode != 0, r.stdout + r.stderr
    assert "INVALID" in r.stderr, r.stderr
    # Wrong arch letter.
    bad = mark.replace("-U12-", "-L12-")
    r = run("--verify", bad)
    assert r.returncode != 0, r.stdout + r.stderr
    # Malformed: free-text mark.
    r = run("--verify", "CASE 2601 UPPER 12")
    assert r.returncode != 0, r.stdout + r.stderr
    assert "does not match the mark format" in r.stderr, r.stderr
    print("test_misread_rejected PASS")


def test_batch_unique_sequential_marks():
    with tempfile.TemporaryDirectory() as td:
        cases = Path(td) / "cases.csv"
        marks = Path(td) / "marks.csv"
        cases.write_text(
            "case_id,arch,stage\n"
            "CASE-2601,U,12\n"
            "CASE-2601,L,12\n"
            "CASE-2602,U,3\n"
            "CASE-2603,L,21\n", encoding="utf-8")
        r = run("--batch", str(cases), "--out", str(marks),
                "--prefix", "AL", "--date", "2026-12-06",
                "--seq-start", "41")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "4 mark(s) written" in r.stdout, r.stdout
        with open(marks, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        assert [row["seq"] for row in rows] == ["041", "042", "043", "044"]
        texts = [row["mark_text"] for row in rows]
        assert len(set(texts)) == 4, texts
        assert texts[0].startswith("AL261206041-U12-"), texts
        assert texts[1].startswith("AL261206042-L12-"), texts
        assert "-U03-" in texts[2], texts
        for text in texts:  # every generated mark verifies
            assert run("--verify", text).returncode == 0, text
    print("test_batch_unique_sequential_marks PASS")


def test_batch_duplicate_rejected():
    with tempfile.TemporaryDirectory() as td:
        cases = Path(td) / "cases.csv"
        marks = Path(td) / "marks.csv"
        cases.write_text(
            "case_id,arch,stage\n"
            "CASE-2601,U,12\n"
            "CASE-2602,U,3\n"
            "CASE-2601,U,12\n", encoding="utf-8")
        r = run("--batch", str(cases), "--out", str(marks),
                "--prefix", "AL", "--date", "2026-12-06")
        assert r.returncode != 0, r.stdout + r.stderr
        assert "duplicate case/arch/stage" in r.stderr, r.stderr
        assert not marks.exists(), "no output file on a rejected batch"
    print("test_batch_duplicate_rejected PASS")


def test_invalid_fields_rejected():
    for kwargs, needle in [
            ({"seq": 0}, "sequence must be 1-999"),
            ({"seq": 1000}, "sequence must be 1-999"),
            ({"arch": "Q"}, "arch must be one of"),
            ({"stage": 100}, "stage must be 0-99"),
            ({"prefix": "ALX"}, "prefix must be exactly 2 letters")]:
        r = generate(**kwargs)
        assert r.returncode != 0, (kwargs, r.stdout + r.stderr)
        assert needle in r.stderr, (kwargs, r.stderr)
    # Marking window too small: error, never silent truncation.
    r = generate(extra=("--max-len", "12"))
    assert r.returncode != 0, r.stdout + r.stderr
    assert "over the --max-len 12" in r.stderr, r.stderr
    print("test_invalid_fields_rejected PASS")


def test_guide_and_brace_prefixes():
    r = generate(prefix="GD", seq=7, arch="X", stage=0)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("GD261206007-X00-"), r.stdout
    assert "surgical guide" in r.stdout, r.stdout
    r = generate(prefix="BR", seq=8, arch="L", stage=0)
    assert r.stdout.startswith("BR261206008-L00-"), r.stdout
    print("test_guide_and_brace_prefixes PASS")


def test_template_and_help():
    with tempfile.TemporaryDirectory() as td:
        cases = Path(td) / "cases.csv"
        marks = Path(td) / "marks.csv"
        r = run("--template", "--out", str(cases))
        assert r.returncode == 0, r.stdout + r.stderr
        r = run("--batch", str(cases), "--out", str(marks),
                "--prefix", "AL", "--date", "2026-12-06")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "4 mark(s)" in r.stdout, r.stdout
    r = run("--help")
    assert r.returncode == 0 and "--generate" in r.stdout, r.stdout
    print("test_template_and_help PASS")


if __name__ == "__main__":
    test_generate_and_verify_roundtrip()
    test_misread_rejected()
    test_batch_unique_sequential_marks()
    test_batch_duplicate_rejected()
    test_invalid_fields_rejected()
    test_guide_and_brace_prefixes()
    test_template_and_help()
    print("ALL TESTS PASSED")
