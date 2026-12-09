#!/usr/bin/env python3
"""Self-test: synthetic case-ID batch, corruption, duplicates, CSV column."""
import csv
import io
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from case_id_checkdigit import make_id, verify_id, check_char, ALPHABET

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "case_id_checkdigit.py")


def run(*argv):
    return subprocess.run([sys.executable, SCRIPT, *argv],
                          capture_output=True, text=True)


def main():
    # A realistic morning batch: 40 aligner cases + guides + insoles.
    batch = ([make_id("CA", 1000 + i, "261209") for i in range(40)]
             + [make_id("SG", 50 + i, "261209") for i in range(5)]
             + [make_id("IN", 7 + i, "261209", width=4) for i in range(5)])
    assert len(set(batch)) == 50, "issued IDs must be unique"
    for case_id in batch:
        assert verify_id(case_id)["ok"], case_id

    # Every single-character substitution in the payload must be caught.
    victim = batch[3]                      # CA-261209-01003-X
    payload_positions = [i for i, c in enumerate(victim) if c != "-"][:-1]
    for pos in payload_positions:
        for repl in ALPHABET:
            if repl == victim[pos]:
                continue
            corrupted = victim[:pos] + repl + victim[pos + 1:]
            assert not verify_id(corrupted)["ok"], corrupted

    # Adjacent transposition of two different digits (classic hand-copy).
    swapped = victim.replace("01003", "01030")
    assert swapped != victim and not verify_id(swapped)["ok"], swapped

    # Wrong check char, bad date, lowercase, garbage format.
    assert not verify_id(victim[:-1] + ("0" if victim[-1] != "0" else "1"))["ok"]
    bad_date = make_id("CA", 1, "261332")  # month 13
    assert not verify_id(bad_date)["ok"]
    assert "date" in verify_id(bad_date)["reason"]
    assert not verify_id(victim.lower())["ok"]
    assert not verify_id("CA/2026/0042")["ok"]
    assert not verify_id("")["ok"]

    # Boundary: sequence overflow must refuse, not wrap.
    try:
        make_id("CA", 100000, "261209", width=5)
        raise AssertionError("overflow not rejected")
    except ValueError:
        pass
    assert verify_id(make_id("CA", 99999, "261209", width=5))["ok"]
    assert verify_id(make_id("CA", 0, None))["ok"]  # no-date form

    # CLI: gen then verify round-trip, strict exit codes.
    out = run("gen", "--prefix", "CA", "--date", "2026-12-09",
              "--start", "2001", "--count", "3")
    assert out.returncode == 0, out.stderr
    ids = out.stdout.strip().splitlines()
    assert ids[0].startswith("CA-261209-02001-"), ids
    ok = run("verify", *ids, "--strict")
    assert ok.returncode == 0 and "3 ok, 0 failed" in ok.stdout, ok.stdout
    typo = ids[1].replace("02002", "02020")
    bad = run("verify", ids[0], typo, ids[0], "--strict")
    assert bad.returncode == 1, bad.stdout
    assert "check character mismatch" in bad.stdout
    assert "duplicate" in bad.stdout

    # CLI: CSV column from an order export, one mistyped row.
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "orders.csv")
        with open(path, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["case_id", "device", "stage"])
            for i, cid in enumerate(batch[:6]):
                w.writerow([cid, "aligner", i + 1])
            w.writerow([batch[6].replace("01006", "01060"),
                        "aligner", 7])
        out = run("verify", "--csv", path, "--strict", "--json")
        assert out.returncode == 1, out.stdout
        report = json.loads(out.stdout)
        assert report["checked"] == 7 and report["bad"] == 1, report

    # CLI errors: bad prefix / overflow are clean exit-2, no traceback.
    for argv in (("gen", "--prefix", "C4"),
                 ("gen", "--start", "99999", "--count", "2"),
                 ("verify",)):
        out = run(*argv)
        assert out.returncode == 2 and "Traceback" not in out.stderr, argv

    print("OK case-id-checkdigit: 50-ID batch, all single-char corruptions "
          "caught, transposition/duplicate/bad-date/overflow handled")


if __name__ == "__main__":
    main()
