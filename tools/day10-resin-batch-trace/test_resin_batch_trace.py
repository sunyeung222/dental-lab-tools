"""Self-test for resin_batch_trace.py.

Synthetic resin lots and print jobs, realistic for a dental print shop:
- register two lots (one healthy, one expiring within 30 days of the
  test date 2026-12-05); report shows OK vs EXPIRING + LOW
- record usage: 85 g + 120 g against the healthy lot; report shows
  795 g left and both model numbers listed
- boundary: usage exceeding the remaining grams is rejected; usage
  against an unknown lot is rejected; usage against an expired lot
  (checked with --today past its expiry) is rejected
- duplicate lot registration is rejected; open-before-received and
  expiry-before-open dates are rejected
- --template writes example lots + usage files
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "resin_batch_trace.py"
TODAY = "2026-12-05"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def add_lot(lots, usage, lot, resin, supplier, received, opened, expiry,
            initial):
    return run("--lots", str(lots), "--usage", str(usage), "--add-lot",
               "--lot", lot, "--resin", resin, "--supplier", supplier,
               "--received", received, "--opened", opened, "--expiry", expiry,
               "--initial", str(initial))


def use(lots, usage, lot, job, model, grams, today=TODAY):
    return run("--lots", str(lots), "--usage", str(usage), "--use",
               "--lot", lot, "--job", job, "--model", model,
               "--grams", str(grams), "--today", today)


def report(lots, usage, today=TODAY, extra=None):
    return run("--lots", str(lots), "--usage", str(usage), "--report",
               "--today", today, *(extra or []))


def test_register_and_report():
    with tempfile.TemporaryDirectory() as td:
        lots = Path(td) / "lots.csv"
        usage = Path(td) / "usage.csv"
        r = add_lot(lots, usage, "RES-2026-1201-A", "Model Resin Grey",
                    "ACME Resins", "2026-12-01", "2026-12-02",
                    "2027-06-01", 1000)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "registered lot RES-2026-1201-A" in r.stdout, r.stdout
        assert "1000 g" in r.stdout, r.stdout
        # Expiring soon: expiry 2026-12-20 is 15 days after 2026-12-05,
        # and 500 - 430 = 70 g left is below the 100 g LOW threshold.
        r = add_lot(lots, usage, "RES-2026-1120-B", "Surgical Guide Resin",
                    "ACME Resins", "2026-11-20", "2026-11-21",
                    "2026-12-20", 500)
        assert r.returncode == 0, r.stdout + r.stderr
        r = use(lots, usage, "RES-2026-1120-B", "J-1204-02", "U2026120405",
                430)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "70 g left" in r.stdout, r.stdout
        r = report(lots, usage)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "RES-2026-1201-A" in r.stdout, r.stdout
        assert "OK" in r.stdout, r.stdout
        assert "RES-2026-1120-B" in r.stdout, r.stdout
        assert "LOW + EXPIRING" in r.stdout, r.stdout
        assert "U2026120405" in r.stdout, r.stdout
        assert "ATTENTION: 1 lot(s) need action" in r.stdout, r.stdout
    print("test_register_and_report PASS")


def test_usage_tracking_and_models():
    with tempfile.TemporaryDirectory() as td:
        lots = Path(td) / "lots.csv"
        usage = Path(td) / "usage.csv"
        assert add_lot(lots, usage, "RES-2026-1201-A", "Model Resin Grey",
                        "ACME Resins", "2026-12-01", "2026-12-02",
                        "2027-06-01", 1000).returncode == 0
        r = use(lots, usage, "RES-2026-1201-A", "J-1205-01", "U2026120501", 85)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "915 g left" in r.stdout, r.stdout
        r = use(lots, usage, "RES-2026-1201-A", "J-1205-02", "U2026120502",
                120)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "795 g left" in r.stdout, r.stdout
        r = report(lots, usage)
        assert "795" in r.stdout, r.stdout
        assert "U2026120501" in r.stdout and "U2026120502" in r.stdout, r.stdout
        with open(usage, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        assert len(rows) == 3 and rows[0][0] == "date", rows
        assert rows[1][2] == "U2026120501" and rows[2][4] == "120", rows
    print("test_usage_tracking_and_models PASS")


def test_overuse_rejected():
    with tempfile.TemporaryDirectory() as td:
        lots = Path(td) / "lots.csv"
        usage = Path(td) / "usage.csv"
        assert add_lot(lots, usage, "RES-2026-1201-A", "Model Resin Grey",
                        "ACME Resins", "2026-12-01", "2026-12-02",
                        "2027-06-01", 100).returncode == 0
        r = use(lots, usage, "RES-2026-1201-A", "J-1205-01", "U2026120501",
                150)
        assert r.returncode != 0, r.stdout + r.stderr
        assert "only 100 g left" in r.stderr, r.stderr
    print("test_overuse_rejected PASS")


def test_unknown_lot_rejected():
    with tempfile.TemporaryDirectory() as td:
        lots = Path(td) / "lots.csv"
        usage = Path(td) / "usage.csv"
        r = use(lots, usage, "RES-9999-99", "J-1205-01", "U2026120501", 10)
        assert r.returncode != 0, r.stdout + r.stderr
        assert "not registered" in r.stderr, r.stderr
    print("test_unknown_lot_rejected PASS")


def test_expired_lot_rejected():
    with tempfile.TemporaryDirectory() as td:
        lots = Path(td) / "lots.csv"
        usage = Path(td) / "usage.csv"
        assert add_lot(lots, usage, "RES-2026-1101-X", "Model Resin Grey",
                        "ACME Resins", "2026-11-01", "2026-11-02",
                        "2026-12-01", 500).returncode == 0
        # Today 2026-12-05 is past the 2026-12-01 expiry.
        r = use(lots, usage, "RES-2026-1101-X", "J-1205-01", "U2026120501",
                50)
        assert r.returncode != 0, r.stdout + r.stderr
        assert "expired on 2026-12-01" in r.stderr, r.stderr
        # The same lot reports EXPIRED.
        r = report(lots, usage)
        assert "EXPIRED" in r.stdout, r.stdout
    print("test_expired_lot_rejected PASS")


def test_duplicate_lot_rejected():
    with tempfile.TemporaryDirectory() as td:
        lots = Path(td) / "lots.csv"
        usage = Path(td) / "usage.csv"
        assert add_lot(lots, usage, "RES-2026-1201-A", "Model Resin Grey",
                        "ACME Resins", "2026-12-01", "2026-12-02",
                        "2027-06-01", 1000).returncode == 0
        r = add_lot(lots, usage, "RES-2026-1201-A", "Model Resin Grey",
                    "ACME Resins", "2026-12-01", "2026-12-02",
                    "2027-06-01", 1000)
        assert r.returncode != 0, r.stdout + r.stderr
        assert "already registered" in r.stderr, r.stderr
    print("test_duplicate_lot_rejected PASS")


def test_bad_dates_rejected():
    with tempfile.TemporaryDirectory() as td:
        lots = Path(td) / "lots.csv"
        usage = Path(td) / "usage.csv"
        r = add_lot(lots, usage, "RES-2026-1201-A", "Model Resin Grey",
                    "ACME Resins", "2026-12-02", "2026-12-01",
                    "2027-06-01", 1000)
        assert r.returncode != 0, r.stdout + r.stderr
        assert "open date is before received date" in r.stderr, r.stderr
        r = add_lot(lots, usage, "RES-2026-1201-A", "Model Resin Grey",
                    "ACME Resins", "2026-12-01", "2026-12-02",
                    "2026-12-01", 1000)
        assert r.returncode != 0, r.stdout + r.stderr
        assert "expiry date must be after open date" in r.stderr, r.stderr
    print("test_bad_dates_rejected PASS")


def test_template():
    with tempfile.TemporaryDirectory() as td:
        lots = Path(td) / "lots.csv"
        usage = Path(td) / "usage.csv"
        r = run("--template", "--lots", str(lots), "--usage", str(usage))
        assert r.returncode == 0, r.stdout + r.stderr
        r = report(lots, usage)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "RES-2026-1201-A" in r.stdout, r.stdout
        assert "U2026120301" in r.stdout, r.stdout
        # The template's second lot expires 2026-12-20: EXPIRING on 2026-12-05.
        assert "EXPIRING" in r.stdout, r.stdout
    print("test_template PASS")


def test_help():
    r = run("--help")
    assert r.returncode == 0 and "--add-lot" in r.stdout, r.stdout
    print("test_help PASS")


if __name__ == "__main__":
    test_register_and_report()
    test_usage_tracking_and_models()
    test_overuse_rejected()
    test_unknown_lot_rejected()
    test_expired_lot_rejected()
    test_duplicate_lot_rejected()
    test_bad_dates_rejected()
    test_template()
    test_help()
    print("ALL TESTS PASSED")
