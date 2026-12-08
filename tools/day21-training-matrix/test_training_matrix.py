#!/usr/bin/env python3
"""Self-test: synthetic matrix + requirements, expiry math, edge cases."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "training_matrix.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def main():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        mat, req = td / "matrix.csv", td / "req.csv"
        r = run("--template", "--out", str(mat), "--requirements", str(req))
        assert r.returncode == 0, r.stderr
        r = run(str(mat), "--requirements", str(req), "--today", "2026-12-08",
                "--out", str(td / "actions.csv"))
        assert r.returncode == 0, r.stderr
        out = r.stdout
        assert "4 people, 8 person-topic pairs" in out, out
        # operator-a thermoforming trained 2025-11-20 +12m -> due 2026-11-20, overdue
        assert "operator-a" in out and "overdue 18d" in out, out
        # inspector-c failed thermoforming, never retrained
        assert "failed-not-retrained" in out, out
        # operator-b laser marking due 2026-12-20 -> 12d left, due-soon
        assert "due 2026-12-20  12d left" in out, out
        # operator-b never trained cleaning -> gap never-trained
        assert "missing current: cleaning & disinfection" in out, out
        assert "[never-trained]" in out, out
        actions = (td / "actions.csv").read_text(encoding="utf-8")
        assert "never-trained" in actions and "overdue" in actions, actions

        r = run(str(mat), "--requirements", str(req), "--today", "2026-12-08",
                "--json")
        data = json.loads(r.stdout)
        assert len(data["overdue"]) == 2 and len(data["due_soon"]) == 1, data
        assert any(g["state"] == "never-trained" for g in data["gaps"]), data

        # edge: retraining supersedes an old lapsed record (latest wins)
        retrain = td / "retrain.csv"
        retrain.write_text(
            "person,role,topic,trained_date,validity_months\n"
            "op-x,production,thermoforming,2024-01-01,12\n"
            "op-x,production,thermoforming,2026-11-01,12\n",
            encoding="utf-8")
        r = run(str(retrain), "--today", "2026-12-08")
        assert "OVERDUE / FAILED (0)" in r.stdout, r.stdout

        # edge: month-end clamp 2026-01-31 + 1 month -> 2026-02-28 due
        clamp = td / "clamp.csv"
        clamp.write_text(
            "person,role,topic,trained_date,validity_months\n"
            "op-y,qc,inspection,2026-01-31,1\n", encoding="utf-8")
        r = run(str(clamp), "--today", "2026-02-15", "--window", "30")
        assert "due 2026-02-28" in r.stdout, r.stdout

        # edge: bad date warned, missing column / empty are hard errors
        bad = td / "bad.csv"
        bad.write_text("person,role,topic,trained_date\n"
                       "op-z,qc,inspection,not-a-date\n", encoding="utf-8")
        r = run(str(bad), "--today", "2026-12-08")
        assert "bad trained_date" in r.stdout, r.stdout
        broken = td / "broken.csv"
        broken.write_text("person,topic\nop-z,x\n", encoding="utf-8")
        r = run(str(broken))
        assert r.returncode == 2 and "missing required columns" in r.stderr
        r = run("--help")
        assert r.returncode == 0 and "training matrix" in r.stdout
    print("test_training_matrix: ALL PASS")


if __name__ == "__main__":
    main()
