#!/usr/bin/env python3
"""Self-test for barcode_text_verify with synthetic data."""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import barcode_text_verify as bv

HERE = os.path.dirname(os.path.abspath(__file__))
checks = 0

def ok(cond, msg):
    global checks
    checks += 1
    assert cond, msg

# known-good GS1 examples
ok(bv.verify("5901234123457", "ean13")[0], "valid EAN-13 passes")
ok(bv.verify("036000291452", "upca")[0], "valid UPC-A passes")
ok(bv.verify("10012345000017", "itf14")[0], "valid ITF-14 passes")
ok(bv.gs1_check_digit("590123412345") == "7", "check digit recomputed")

ok_, probs, sugg = bv.verify("5901234123458", "ean13")
ok(not ok_ and sugg == "5901234123457", "wrong EAN check digit corrected")
ok_, probs, sugg = bv.verify("590123412345", "ean13")
ok(not ok_ and sugg == "5901234123457", "12-digit body gets check appended")

ok(bv.verify("WO2601-U-03", "code39")[0], "valid Code 39 passes")
ok_, probs, sugg = bv.verify("wo2602-l-01", "code39")
ok(not ok_ and sugg == "WO2602-L-01", "lowercase Code 39 flagged + fixed")
ok(not bv.verify("*WO2601*", "code39")[0], "start/stop * rejected")
# Mod-43: body WO2601 -> check char computed independently here
vals = {c: i for i, c in enumerate("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%")}
chk = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%"[
    sum(vals[c] for c in "WO2601") % 43]
ok(bv.verify("WO2601" + chk, "code39", code39_check=True)[0],
   "correct Mod-43 passes")
ok(not bv.verify("WO2601X", "code39", code39_check=True)[0]
   if chk != "X" else True, "wrong Mod-43 fails")

ok(bv.verify("CASE A01", "code128")[0], "Code 128 space ok")
ok(not bv.verify("病例A01", "code128")[0], "CJK in Code 128 rejected")
ok(not bv.verify("", "code39")[0], "empty rejected (boundary)")
ok(not bv.verify(" WO2601", "code39")[0], "leading space flagged")
ok(not bv.verify("12345", "itf14")[0], "short ITF-14 rejected")
ok(not bv.verify("ABC", "qr")[0], "unknown symbology rejected")

with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "labels.csv")
    open(f, "w").write(bv.SAMPLE)
    proc = subprocess.run([sys.executable,
                           os.path.join(HERE, "barcode_text_verify.py"), f],
                          capture_output=True, text=True)
    ok(proc.returncode == 1, "sample batch fails -> exit 1")
    ok("DUPLICATE barcode text 'WO2601-U-03'" in proc.stdout,
       "duplicate label text caught")
    ok("8 labels checked, 3 failed, 1 duplicate" in proc.stdout,
       f"summary counts: {proc.stdout.splitlines()[-1]}")
    proc = subprocess.run([sys.executable,
                           os.path.join(HERE, "barcode_text_verify.py"),
                           "--text", "5901234123457", "--symbology", "ean13"],
                          capture_output=True, text=True)
    ok(proc.returncode == 0 and proc.stdout.startswith("PASS"),
       "single --text pass exit 0")
    proc = subprocess.run([sys.executable,
                           os.path.join(HERE, "barcode_text_verify.py"),
                           "--help"], capture_output=True, text=True)
    ok(proc.returncode == 0 and "--code39-check" in proc.stdout, "--help")

print(f"PASS {checks} checks")
