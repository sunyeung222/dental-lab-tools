#!/usr/bin/env python3
"""Self-test for doc_expiry_radar.py — synthetic register only."""
import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "doc_expiry_radar.py")
FAILURES = []


def run(args, cwd):
    return subprocess.run([sys.executable, TOOL] + args, cwd=cwd,
                          capture_output=True, text=True)


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(name)


with tempfile.TemporaryDirectory() as tmp:
    tpl = run(["--template"], tmp)
    check("template prints", tpl.returncode == 0 and "SOP-PR-014" in tpl.stdout)
    src = os.path.join(tmp, "register.csv")
    with open(src, "w", encoding="utf-8") as fh:
        fh.write(tpl.stdout)
    # As of 2026-12-23: SOP-QC-003 expired 23d ago; COA-FILM-55 +2d (<=7);
    # SOP-PR-014 +5d (<=7); CERT-CAL-221 +23d (<=30); LIC-SUP-08 +68d (<=90);
    # TRN-104 >90; SOP-PR-009 superseded excluded; CERT-EQ-077 no date.
    out_csv = os.path.join(tmp, "action.csv")
    r = run([src, "--as-of", "2026-12-23", "--out", out_csv, "--json"], tmp)
    data = json.loads(r.stdout)
    check("exit 1 with expired/urgent", r.returncode == 1, r.stdout + r.stderr)
    check("band counts", data["band_counts"] == {"EXPIRED": 1, "<=7d": 2, "<=30d": 1,
          "<=90d": 1, ">90d": 1, "NO-DATE": 1}, str(data["band_counts"]))
    check("superseded excluded but counted", data["inactive_excluded"] == 1)
    check("action soonest first, no-date last",
          [a["doc_id"] for a in data["action"]] ==
          ["SOP-QC-003", "COA-FILM-55", "SOP-PR-014", "CERT-CAL-221",
           "LIC-SUP-08", "CERT-EQ-077"], str(data["action"]))
    check("expired flag names owner",
          any("SOP-QC-003" in f and "quality" in f for f in data["flags"]),
          str(data["flags"]))
    check("no-date is a problem", any("CERT-EQ-077" in p for p in data["problems"]),
          str(data["problems"]))
    with open(out_csv, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    check("action CSV", len(rows) == 6 and rows[0]["band"] == "EXPIRED")

    # Horizon narrows the action list but expired/no-date always listed.
    r = run([src, "--as-of", "2026-12-23", "--horizon", "7", "--json"], tmp)
    data = json.loads(r.stdout)
    check("horizon 7", [a["doc_id"] for a in data["action"]] ==
          ["SOP-QC-003", "COA-FILM-55", "SOP-PR-014", "CERT-EQ-077"],
          str(data["action"]))

    # Clean register far from expiry exits 0; boundary day 0 and day 7/30/90.
    clean = os.path.join(tmp, "clean.csv")
    with open(clean, "w", encoding="utf-8") as fh:
        fh.write("doc_id,title,category,owner,expiry_date,status\n"
                 "A,Doc A,sop,quality,2027-12-23,current\n")
    r = run([clean, "--as-of", "2026-12-23"], tmp)
    check("clean exits 0", r.returncode == 0 and ">90d: 1" in r.stdout, r.stdout)
    edge = os.path.join(tmp, "edge.csv")
    with open(edge, "w", encoding="utf-8") as fh:
        fh.write("doc_id,title,category,owner,expiry_date,status\n"
                 "D0,expires today,sop,quality,2026-12-23,current\n"
                 "D7,in 7,sop,quality,2026-12-30,current\n"
                 "D30,in 30,sop,quality,2027-01-22,current\n"
                 "D90,in 90,sop,,2027-03-23,current\n"
                 "D91,in 91,sop,quality,2027-03-24,current\n")
    r = run([edge, "--as-of", "2026-12-23", "--json"], tmp)
    data = json.loads(r.stdout)
    check("band boundaries", data["band_counts"]["<=7d"] == 2
          and data["band_counts"]["<=30d"] == 1
          and data["band_counts"]["<=90d"] == 1
          and data["band_counts"][">90d"] == 1, str(data["band_counts"]))
    check("unassigned owner flagged",
          any("no owner" in f for f in data["flags"]), str(data["flags"]))

    # Input errors exit 2.
    check("missing file exits 2", run([os.path.join(tmp, "nope.csv")], tmp).returncode == 2)
    check("bad horizon exits 2", run([src, "--horizon", "-1"], tmp).returncode == 2)
    bad = os.path.join(tmp, "bad.csv")
    with open(bad, "w", encoding="utf-8") as fh:
        fh.write("doc_id,title\nX,Y\n")
    r = run([bad], tmp)
    check("missing columns exit 2", r.returncode == 2 and "missing required" in r.stderr)
    r = run(["--help"], tmp)
    check("--help", r.returncode == 0 and "radar" in r.stdout.lower())

print(f"\n{'ALL PASS' if not FAILURES else 'FAILURES: ' + ', '.join(FAILURES)}")
sys.exit(1 if FAILURES else 0)
