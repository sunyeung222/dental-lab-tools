#!/usr/bin/env python3
"""Self-test: templates, custom steps validation, edge cases."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "batch_record_pack.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def main():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        # aligner template end-to-end
        out = td / "batch.md"
        r = run("--device", "aligner", "--batch-id", "AL-2026-1208-01",
                "--quantity", "24", "--date", "2026-12-08", "--out", str(out))
        assert r.returncode == 0, r.stderr
        md = out.read_text(encoding="utf-8")
        assert "AL-2026-1208-01" in md and "Quantity: 24" in md, md
        for needle in ("Thermoforming", "film_lot", "Laser marking",
                       "Cleaning & disinfection", "Final QC", "Batch release",
                       "Deviations / rework"):
            assert needle in md, needle
        # order: printing before thermoforming before release
        assert md.index("Model 3D printing") < md.index("Thermoforming") \
            < md.index("Batch release"), md

        # every template renders and ends with release
        for dev in ("guide", "insole", "denture", "splint", "model"):
            r = run("--device", dev, "--json")
            data = json.loads(r.stdout)
            assert data["steps"][-1]["step"] == "Batch release", (dev, data)
            assert len(data["steps"]) >= 7, dev

        # custom steps CSV, out-of-order rows get sorted by seq
        steps = td / "steps.csv"
        r = run("--template", "--out", str(steps))
        assert r.returncode == 0, r.stderr
        r = run("--steps-csv", str(steps), "--product", "Custom aligner line",
                "--batch-id", "X-1")
        assert r.returncode == 0 and "Custom aligner line" in r.stdout, r.stdout
        assert r.stderr == "", r.stderr  # example has QC + release, no warnings

        # edge: missing QC/release -> warnings on stderr, still generates
        noqc = td / "noqc.csv"
        noqc.write_text("seq,step,fields\n20,Printing,printer_id\n"
                        "10,Intake,case_id\n20,Packing,label_check\n",
                        encoding="utf-8")
        r = run("--steps-csv", str(noqc))
        assert r.returncode == 0, r.stderr
        assert "duplicate seq 20" in r.stderr, r.stderr
        assert "no QC / inspection step" in r.stderr, r.stderr
        assert "no batch release step" in r.stderr, r.stderr
        assert r.stdout.index("Intake") < r.stdout.index("Printing"), r.stdout

        # edge: bad seq / missing column / bad quantity / no mode = errors
        bad = td / "bad.csv"
        bad.write_text("seq,step\nA,Printing\n", encoding="utf-8")
        r = run("--steps-csv", str(bad))
        assert r.returncode == 2 and "not an integer" in r.stderr, r.stderr
        r = run("--device", "aligner", "--quantity", "0")
        assert r.returncode == 2, r.stderr
        r = run()
        assert r.returncode == 2, r.stderr
        r = run("--list-devices")
        assert r.returncode == 0 and "aligner" in r.stdout and "guide" in r.stdout
        r = run("--help")
        assert r.returncode == 0 and "batch-record" in r.stdout
    print("test_batch_record_pack: ALL PASS")


if __name__ == "__main__":
    main()
