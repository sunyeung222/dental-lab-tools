"""Self-test for qc_sampling_plan.py.

Known ISO 2859-1 / ANSI/ASQ Z1.4 normal-inspection single-sampling
plans (general level II) used as the oracle:
- lot 850 -> code J, n=80; AQL 2.5 Ac5/Re6, AQL 1.0 Ac2/Re3
- lot 2400 -> code K, n=125; AQL 1.0 Ac3/Re4 (4 defectives = REJECT)
- lot 120 -> code F, n=20; AQL 1.5 Ac0/Re1
- arrow rule: lot 60 -> code E, AQL 0.65 has a down-arrow, so the
  plan is H, n=50, Ac0/Re1
- level I / III shift the code letter one step down / up
- boundary: lot 10 at AQL 2.5 needs n=13 >= lot -> 100% inspection;
  defects > sample size rejected; unsupported AQL rejected;
  lot size 1 rejected
- batch CSV: film/resin/aligner/guide lots -> plans + verdicts,
  blank defects = not yet inspected
- --table and --template and --help
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "qc_sampling_plan.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def single(lot, aql, extra=()):
    return run("--lot", str(lot), "--aql", str(aql), *extra)


def test_known_plans():
    r = single(850, 2.5)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "code letter J" in r.stdout, r.stdout
    assert "pull 80 pieces" in r.stdout, r.stdout
    assert "ACCEPT if defectives <= 5 (Ac)" in r.stdout, r.stdout
    assert "REJECT if defectives >= 6 (Re)" in r.stdout, r.stdout
    r = single(850, 1.0)
    assert "ACCEPT if defectives <= 2 (Ac)" in r.stdout, r.stdout
    r = single(120, 1.5)
    assert "code letter F" in r.stdout, r.stdout
    assert "pull 20 pieces" in r.stdout, r.stdout
    assert "ACCEPT if defectives <= 0 (Ac)" in r.stdout, r.stdout
    print("test_known_plans PASS")


def test_verdicts():
    r = single(850, 2.5, ("--defects", "5"))
    assert "defectives found: 5 -> ACCEPT" in r.stdout, r.stdout
    r = single(850, 2.5, ("--defects", "6"))
    assert "defectives found: 6 -> REJECT" in r.stdout, r.stdout
    r = single(2400, 1.0, ("--defects", "4"))
    assert "code letter K" in r.stdout, r.stdout
    assert "pull 125 pieces" in r.stdout, r.stdout
    assert "-> REJECT" in r.stdout, r.stdout
    print("test_verdicts PASS")


def test_arrow_rule_and_critical_note():
    r = single(60, 0.65)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "code letter E -> arrow rule -> plan H" in r.stdout, r.stdout
    assert "pull 50 pieces" in r.stdout, r.stdout
    assert "ACCEPT if defectives <= 0 (Ac)" in r.stdout, r.stdout
    assert "Ac=0" in r.stdout and "risk file" in r.stdout, r.stdout
    print("test_arrow_rule_and_critical_note PASS")


def test_levels_shift_code_letter():
    r = single(850, 2.5, ("--level", "I"))
    assert "code letter H" in r.stdout, r.stdout
    assert "pull 50 pieces" in r.stdout, r.stdout
    r = single(850, 2.5, ("--level", "III"))
    assert "code letter K" in r.stdout, r.stdout
    assert "pull 125 pieces" in r.stdout, r.stdout
    print("test_levels_shift_code_letter PASS")


def test_hundred_percent_and_invalid():
    r = single(10, 2.5)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "inspect 100% (10 pieces)" in r.stdout, r.stdout
    r = single(850, 2.5, ("--defects", "81"))
    assert r.returncode != 0, r.stdout + r.stderr
    assert "exceeds sample size 80" in r.stderr, r.stderr
    r = single(850, 3.0)
    assert r.returncode != 0, r.stdout + r.stderr
    assert "AQL must be one of" in r.stderr, r.stderr
    r = single(1, 2.5)
    assert r.returncode != 0, r.stdout + r.stderr
    assert "lot size must be at least 2" in r.stderr, r.stderr
    print("test_hundred_percent_and_invalid PASS")


def test_batch():
    with tempfile.TemporaryDirectory() as td:
        lots = Path(td) / "lots.csv"
        plans = Path(td) / "plans.csv"
        r = run("--template", "--out", str(lots))
        assert r.returncode == 0, r.stdout + r.stderr
        r = run("--batch", str(lots), "--out", str(plans))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "4 plan(s) written" in r.stdout, r.stdout
        with open(plans, encoding="utf-8", newline="") as f:
            rows = {row["lot_id"]: row for row in csv.DictReader(f)}
        film = rows["FILM-2026-1201"]      # 850 @2.5, 3 defects
        assert (film["code_letter"], film["sample_size"],
                film["ac"], film["re"], film["verdict"]) == \
            ("J", "80", "5", "6", "ACCEPT"), film
        resin = rows["RESIN-2026-1203"]    # 120 @1.5, not inspected
        assert (resin["sample_size"], resin["ac"],
                resin["verdict"]) == ("20", "0", ""), resin
        aligner = rows["ALIGNER-W49"]      # 2400 @1.0, 4 defects
        assert (aligner["sample_size"], aligner["ac"],
                aligner["verdict"]) == ("125", "3", "REJECT"), aligner
        guide = rows["GUIDE-W49"]          # 60 @0.65 arrow -> H n=50
        assert (guide["code_letter"], guide["effective_letter"],
                guide["sample_size"], guide["verdict"]) == \
            ("E", "H", "50", "ACCEPT"), guide
    print("test_batch PASS")


def test_table_and_help():
    r = run("--table", "--aql", "2.5")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "501-1200" in r.stdout and "1201-3200" in r.stdout, r.stdout
    assert "ISO 2859-1" in r.stdout, r.stdout
    r = run("--help")
    assert r.returncode == 0 and "--lot" in r.stdout, r.stdout
    print("test_table_and_help PASS")


if __name__ == "__main__":
    test_known_plans()
    test_verdicts()
    test_arrow_rule_and_critical_note()
    test_levels_shift_code_letter()
    test_hundred_percent_and_invalid()
    test_batch()
    test_table_and_help()
    print("ALL TESTS PASSED")
