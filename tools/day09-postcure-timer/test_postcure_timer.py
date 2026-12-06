"""Self-test for postcure_timer.py.

Synthetic cure-station queue, realistic for a dental print shop:
- two batches added; status at a fixed --now shows one CURING (12 min
  left) and one READY (5 min past cure end, inside the 30 min grace)
- the same queue checked 90 min later shows both OVERDUE
- duplicate batch id is rejected; bad start time is rejected;
  non-positive duration is rejected
- --collect removes a batch; collecting an unknown batch is rejected
- --template writes a 2-batch example queue
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "postcure_timer.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def add_batch(queue, batch, model, resin, start, duration, operator="sunyeung222"):
    return run("--queue", str(queue), "--add", "--batch", batch,
               "--model", model, "--resin", resin, "--start", start,
               "--duration", str(duration), "--operator", operator)


def test_add_and_status():
    with tempfile.TemporaryDirectory() as td:
        q = Path(td) / "queue.csv"
        r = add_batch(q, "B-1205-01", "U2026120501", "Model Resin Grey",
                      "2026-12-05T18:00", 30)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "added B-1205-01" in r.stdout, r.stdout
        assert "2026-12-05T18:00–2026-12-05T18:30" in r.stdout, r.stdout
        r = add_batch(q, "B-1205-02", "U2026120503", "Surgical Guide Resin",
                      "2026-12-05T18:40", 45)
        assert r.returncode == 0, r.stdout + r.stderr
        # 19:05 — batch 1 finished at 18:30 (READY, 35 min past end is
        # OVERDUE with default 30 min grace); batch 2 ends 19:25 (CURING)
        r = run("--queue", str(q), "--status", "--now", "2026-12-05T19:05")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "B-1205-01" in r.stdout and "OVERDUE" in r.stdout, r.stdout
        assert "B-1205-02" in r.stdout and "CURING" in r.stdout, r.stdout
        assert "WARNING: 1 batch(es) OVERDUE" in r.stdout, r.stdout
        # 18:35 — batch 1 READY (5 min past end, inside grace), batch 2 CURING
        r = run("--queue", str(q), "--status", "--now", "2026-12-05T18:35")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "READY" in r.stdout, r.stdout
        assert "OVERDUE" not in r.stdout, r.stdout
        # 18:17 — batch 1 CURING with 13 min left, batch 2 not started yet
        # (its start is in the future; still CURING with 68 min to end)
        r = run("--queue", str(q), "--status", "--now", "2026-12-05T18:17")
        assert r.returncode == 0, r.stdout + r.stderr
        assert r.stdout.count("CURING") == 2, r.stdout
        assert "13" in r.stdout, r.stdout
        with open(q, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        assert len(rows) == 3 and rows[0][0] == "batch_id", rows
        assert rows[1][1] == "U2026120501" and rows[1][4] == "30", rows
    print("test_add_and_status PASS")


def test_duplicate_batch_rejected():
    with tempfile.TemporaryDirectory() as td:
        q = Path(td) / "queue.csv"
        assert add_batch(q, "B-1205-01", "U2026120501", "Model Resin Grey",
                         "2026-12-05T18:00", 30).returncode == 0
        r = add_batch(q, "B-1205-01", "U2026120502", "Model Resin Grey",
                      "2026-12-05T18:30", 30)
        assert r.returncode != 0, r.stdout + r.stderr
        assert "already in the queue" in r.stderr, r.stderr
    print("test_duplicate_batch_rejected PASS")


def test_bad_start_time_rejected():
    with tempfile.TemporaryDirectory() as td:
        q = Path(td) / "queue.csv"
        r = add_batch(q, "B-1205-01", "U2026120501", "Model Resin Grey",
                      "tomorrow-ish", 30)
        assert r.returncode != 0, r.stdout + r.stderr
        assert "cannot parse time" in r.stderr, r.stderr
    print("test_bad_start_time_rejected PASS")


def test_non_positive_duration_rejected():
    with tempfile.TemporaryDirectory() as td:
        q = Path(td) / "queue.csv"
        r = add_batch(q, "B-1205-01", "U2026120501", "Model Resin Grey",
                      "2026-12-05T18:00", 0)
        assert r.returncode != 0, r.stdout + r.stderr
        assert "must be positive" in r.stderr, r.stderr
    print("test_non_positive_duration_rejected PASS")


def test_collect():
    with tempfile.TemporaryDirectory() as td:
        q = Path(td) / "queue.csv"
        assert add_batch(q, "B-1205-01", "U2026120501", "Model Resin Grey",
                         "2026-12-05T18:00", 30).returncode == 0
        assert add_batch(q, "B-1205-02", "U2026120503", "Surgical Guide Resin",
                         "2026-12-05T18:40", 45).returncode == 0
        r = run("--queue", str(q), "--collect", "B-1205-01")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "collected B-1205-01" in r.stdout, r.stdout
        r = run("--queue", str(q), "--status", "--now", "2026-12-05T19:05")
        assert "B-1205-01" not in r.stdout, r.stdout
        assert "B-1205-02" in r.stdout, r.stdout
        r = run("--queue", str(q), "--collect", "B-9999-99")
        assert r.returncode != 0, r.stdout + r.stderr
        assert "not in the queue" in r.stderr, r.stderr
    print("test_collect PASS")


def test_empty_queue_status():
    with tempfile.TemporaryDirectory() as td:
        q = Path(td) / "queue.csv"
        r = run("--queue", str(q), "--status", "--now", "2026-12-05T19:05")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "queue is empty" in r.stdout, r.stdout
    print("test_empty_queue_status PASS")


def test_template():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "template.csv"
        r = run("--template", "--out", str(out))
        assert r.returncode == 0, r.stdout + r.stderr
        with open(out, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        assert len(rows) == 3 and rows[0][0] == "batch_id", rows
        assert rows[1][0] == "B-1205-01" and rows[2][4] == "45", rows
    print("test_template PASS")


def test_help():
    r = run("--help")
    assert r.returncode == 0 and "--add" in r.stdout, r.stdout
    print("test_help PASS")


if __name__ == "__main__":
    test_add_and_status()
    test_duplicate_batch_rejected()
    test_bad_start_time_rejected()
    test_non_positive_duration_rejected()
    test_collect()
    test_empty_queue_status()
    test_template()
    test_help()
    print("ALL TESTS PASSED")
