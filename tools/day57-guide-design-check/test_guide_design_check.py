#!/usr/bin/env python3
"""Self-test for guide_design_check.py (synthetic data only)."""
import csv
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guide_design_check as g

CFG = {
    "min_clearance": 0.02, "max_clearance": 0.15,
    "min_sleeve_height": 4.0, "warn_sleeve_height": 5.0,
    "min_thickness": 2.0, "max_thickness": 5.0,
    "fixation_warn": True,
}
CHECKS = 0


def ok(cond, label):
    global CHECKS
    CHECKS += 1
    assert cond, label


def row(**kw):
    base = {"guide_id": "G-T", "site_fdi": "36", "sleeve_id_mm": 2.22,
            "drill_mm": 2.20, "sleeve_height_mm": 5.0,
            "guide_thickness_mm": 3.0, "retention": "tooth", "note": ""}
    base.update(kw)
    return base


def check(r, seen=None, cfg=None):
    return g.check_row(r, seen if seen is not None else set(),
                       cfg or CFG)


def main():
    # Clean site passes; clearance arithmetic.
    status, clearance, issues = check(row())
    ok(status == "OK" and not issues, "clean site OK")
    ok(abs(clearance - 0.02) < 1e-9, "clearance = sleeve - drill")

    # Boundary: clearance exactly at minimum passes, just below FAILs.
    ok(check(row(sleeve_id_mm=2.219))[0] == "FAIL",
       "clearance 0.019 below min FAIL")
    # Interference: drill larger than sleeve bore.
    status, _, issues = check(row(sleeve_id_mm=2.02))
    ok(status == "FAIL" and "will not pass" in issues[0],
       "negative clearance FAIL")
    # Excess slop warns, does not fail.
    ok(check(row(sleeve_id_mm=2.45))[0] == "WARN", "slop WARN")
    ok(check(row(sleeve_id_mm=2.35))[0] == "OK",
       "clearance exactly at max OK")

    # Sleeve height / guide thickness bands.
    ok(check(row(sleeve_height_mm=3.5))[0] == "FAIL", "short sleeve FAIL")
    ok(check(row(sleeve_height_mm=4.5))[0] == "WARN", "low sleeve WARN")
    ok(check(row(guide_thickness_mm=1.6))[0] == "FAIL", "thin guide FAIL")
    ok(check(row(guide_thickness_mm=5.5))[0] == "WARN", "thick guide WARN")

    # FDI validity: permanent, deciduous, dotted form, invalid codes.
    ok(check(row(site_fdi="48"))[0] == "OK", "FDI 48 valid")
    ok(check(row(site_fdi="55"))[0] == "OK", "deciduous FDI 55 valid")
    ok(check(row(site_fdi="3.6"))[0] == "OK", "dotted FDI 3.6 valid")
    for bad in ("19", "49", "56", "99", "abc", ""):
        ok(check(row(site_fdi=bad))[0] == "FAIL", f"FDI {bad!r} invalid")

    # Duplicate site: same guide FAILs, different guide is fine.
    seen = set()
    ok(check(row(), seen)[0] == "OK", "first site OK")
    ok(check(row(), seen)[0] == "FAIL", "duplicate site same guide FAIL")
    ok(check(row(guide_id="G-OTHER"), seen)[0] == "OK",
       "same site other guide OK")

    # Retention values and fixation reminder.
    ok(check(row(retention="glued"))[0] == "FAIL", "unknown retention FAIL")
    ok(check(row(retention=""))[0] == "FAIL", "empty retention FAIL")
    ok(check(row(retention="mucosa"))[0] == "WARN",
       "mucosa without pins WARN")
    ok(check(row(retention="mucosa-pin"))[0] == "OK",
       "mucosa-pin accepted (hyphen form)")
    cfg = dict(CFG, fixation_warn=False)
    ok(check(row(retention="bone"), cfg=cfg)[0] == "OK",
       "fixation warn can be disabled")

    # Non-positive numbers FAIL (kept, not skipped).
    ok(check(row(drill_mm=0))[0] == "FAIL", "zero drill FAIL")
    ok(check(row(guide_thickness_mm=-1))[0] == "FAIL",
       "negative thickness FAIL")

    # Configurable thresholds change the verdict.
    cfg = dict(CFG, min_thickness=1.5)
    ok(check(row(guide_thickness_mm=1.6), cfg=cfg)[0] == "OK",
       "custom min thickness honoured")

    # Full CLI flow on the sample: exit 1 (FAILs present), --out written.
    here = os.path.dirname(os.path.abspath(__file__))
    script = os.path.join(here, "guide_design_check.py")
    with tempfile.TemporaryDirectory() as tmp:
        sample = subprocess.run([sys.executable, script, "--sample"],
                                capture_output=True, text=True)
        ok(sample.returncode == 0 and "guide_id,site_fdi" in sample.stdout,
           "--sample prints CSV")
        src = os.path.join(tmp, "guides.csv")
        out = os.path.join(tmp, "result.csv")
        with open(src, "w", encoding="utf-8") as fh:
            fh.write(sample.stdout)
            fh.write("G-BAD,36,abc,2.20,5.0,3.0,tooth,non-numeric sleeve\n")
            fh.write(",36,2.22,2.20,5.0,3.0,tooth,missing guide id\n")
        run = subprocess.run([sys.executable, script, src, "--out", out],
                             capture_output=True, text=True)
        ok(run.returncode == 1, "CLI exits 1 when FAIL present")
        ok("2 bad rows skipped" in run.stdout,
           "bad rows warned and skipped, batch not crashed")
        ok("warning: line 7 skipped" in run.stderr, "bad row warning text")
        with open(out, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        ok(len(rows) == 5, "--out has one row per checked site")
        ok(rows[0]["status"] == "OK" and rows[1]["status"] == "FAIL",
           "--out statuses match")
        ok(rows[4]["status"] == "FAIL"
           and "duplicate" in rows[4]["issues"], "--out duplicate flagged")

        # All-clean file exits 0; missing column exits 2 without crash.
        clean = os.path.join(tmp, "clean.csv")
        with open(clean, "w", encoding="utf-8") as fh:
            fh.write("guide_id,site_fdi,sleeve_id_mm,drill_mm,"
                     "sleeve_height_mm,guide_thickness_mm,retention\n"
                     "G-1,36,2.22,2.20,5.0,3.0,tooth\n")
        run = subprocess.run([sys.executable, script, clean],
                             capture_output=True, text=True)
        ok(run.returncode == 0 and "0 FAIL" in run.stdout,
           "clean batch exits 0")
        broken = os.path.join(tmp, "broken.csv")
        with open(broken, "w", encoding="utf-8") as fh:
            fh.write("guide_id,site_fdi\nG-1,36\n")
        run = subprocess.run([sys.executable, script, broken],
                             capture_output=True, text=True)
        ok(run.returncode == 2 and "missing column" in run.stderr,
           "missing column exits 2 with message")

    print(f"all {CHECKS} checks passed")


if __name__ == "__main__":
    main()
