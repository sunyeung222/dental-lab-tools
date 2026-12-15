#!/usr/bin/env python3
"""Self-test for complaint_log_class.py — synthetic data only."""
import io
import csv
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from complaint_log_class import analyse, classify, SAMPLE

CHECKS = 0


def check(cond, label):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(label)
    print(f"ok {CHECKS}: {label}")


# Keyword classification, bilingual, safety category wins over cosmetic.
check(classify("矫治器边缘毛刺") == "surface", "burr -> surface")
check(classify("毛刺划伤导致出血") == "injury_irritation", "bleeding beats burr")
check(classify("aligner cracked at stage 12") == "crack_break", "english crack")
check(classify("导板无法就位") == "fit", "seating -> fit")
check(classify("上下颌标签贴反") == "labeling", "label swap -> labeling")
check(classify("客户说颜色不好看") == "other", "no keyword -> other")
check(classify("") == "other", "empty description -> other, no crash")

rows = list(csv.DictReader(io.StringIO(SAMPLE)))
report, warnings = analyse(rows, date(2026, 12, 15))
check(report["total"] == 12, "sample has 12 complaints")
check(not warnings, f"sample has no warnings ({warnings})")
check(report["auto_classified"] == 11, "11 of 12 auto-classified (one pre-labelled)")
check(report["by_category"]["crack_break"] == 2, "two crack/break")
check(report["by_category"]["injury_irritation"] == 2, "two injury/irritation (pain + ulcer/bleeding)")
check(report["by_device"]["aligner"] == 5, "five aligner complaints")
check(report["vigilance_screen"] == ["CMP-004", "CMP-008"],
      "injury reports flagged for vigilance screening")
overdue_ids = [r["id"] for r in report["overdue_open"]]
check("CMP-008" in overdue_ids, "critical open past 1-day target is overdue")
check("CMP-001" not in overdue_ids, "closed complaint never overdue")
check("CMP-011" not in overdue_ids, "minor within 30 days not overdue")

# Boundary / bad data: duplicate id, bad date, unknown severity/status/category.
bad = [
    {"id": "X1", "date": "2026-13-40", "device": "aligner", "category": "weird",
     "description": "开裂", "severity": "huge", "status": "limbo"},
    {"id": "X1", "date": "2027-01-01", "device": "", "category": "",
     "description": "", "severity": "minor", "status": "closed"},
    {"id": "", "date": "2026-12-01", "device": "insole", "category": "",
     "description": "松动", "severity": "minor", "status": "open"},
]
rep2, warn2 = analyse(bad, date(2026, 12, 15))
check(rep2["total"] == 2, "row without id skipped")
check(any("duplicate id X1" in w for w in warn2), "duplicate id warned")
check(any("invalid/missing date" in w for w in warn2), "bad date warned")
check(any("in the future" in w for w in warn2), "future date warned")
check(any("unknown severity" in w for w in warn2), "unknown severity warned")
check(rep2["records"][0]["category"] == "crack_break", "unknown category auto-classified")

# CLI end-to-end: --sample, gate exit code, --help.
here = Path(__file__).parent
out = subprocess.run([sys.executable, str(here / "complaint_log_class.py"), "--sample"],
                     capture_output=True, text=True)
check(out.returncode == 0 and "CMP-001" in out.stdout, "--sample prints CSV")
sample_csv = here / "_sample_tmp.csv"
sample_csv.write_text(SAMPLE, encoding="utf-8")
try:
    run = subprocess.run([sys.executable, str(here / "complaint_log_class.py"),
                          str(sample_csv), "--today", "2026-12-15"],
                         capture_output=True, text=True)
    check(run.returncode == 1, "overdue/critical-open sample exits 1 (gate)")
    check("VIGILANCE SCREEN" in run.stdout and "CMP-008" in run.stdout,
          "CLI prints vigilance screen list")
    run_json = subprocess.run([sys.executable, str(here / "complaint_log_class.py"),
                               str(sample_csv), "--today", "2026-12-15", "--json"],
                              capture_output=True, text=True)
    check('"total": 12' in run_json.stdout, "--json output parses shape")
finally:
    sample_csv.unlink(missing_ok=True)
help_run = subprocess.run([sys.executable, str(here / "complaint_log_class.py"), "--help"],
                          capture_output=True, text=True)
check(help_run.returncode == 0 and "complaint" in help_run.stdout.lower(), "--help works")

print(f"\nall {CHECKS} checks passed")
