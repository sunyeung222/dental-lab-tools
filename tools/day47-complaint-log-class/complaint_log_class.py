#!/usr/bin/env python3
"""Complaint log classifier for custom 3D-printed medical devices.

Reads a complaint register CSV (clear aligners, surgical guides, insoles,
dentures, splints), auto-classifies rows whose category is blank by bilingual
keyword rules, and reports counts by category / device / severity / month,
overdue open complaints (response target depends on severity), and rows that
must be screened for vigilance reportability.

This tool only *flags* rows for human vigilance review; it never decides
reportability. Pure Python standard library. Synthetic example data only.
"""
import argparse
import csv
import io
import json
import sys
from collections import Counter
from datetime import date, timedelta

# Category -> keywords (Chinese + English). Order matters: first match wins,
# so put safety-relevant categories before cosmetic ones.
CATEGORY_RULES = [
    ("injury_irritation", ["过敏", "刺激", "疼痛", "出血", "溃疡", "红肿", "受伤",
                           "allergy", "irritation", "pain", "bleeding", "ulcer", "injury"]),
    ("crack_break", ["开裂", "断裂", "裂纹", "破损", "碎", "crack", "broken", "fracture", "split"]),
    ("fit", ["不贴合", "松动", "太紧", "戴不上", "脱落", "就位", "fit", "loose", "tight", "seating"]),
    ("labeling", ["标签", "编号错", "错标", "说明书", "label", "mislabel", "wrong id"]),
    ("delivery", ["延期", "错发", "漏发", "破损包装", "late", "wrong shipment", "missing item"]),
    ("surface", ["毛刺", "划痕", "变色", "粗糙", "气泡", "burr", "scratch", "discolor", "rough", "bubble"]),
]
CATEGORIES = [c for c, _ in CATEGORY_RULES] + ["other"]
SEVERITIES = ["critical", "major", "minor"]
# Days to first response / closure target by severity (internal SOP example).
RESPONSE_DAYS = {"critical": 1, "major": 7, "minor": 30}
OPEN_STATUSES = {"open", "investigating", "pending"}
CLOSED_STATUSES = {"closed", "resolved", "rejected"}

SAMPLE = """id,date,device,category,description,severity,status
CMP-001,2026-11-03,aligner,,矫治器边缘毛刺划伤牙龈,minor,closed
CMP-002,2026-11-05,aligner,,第12副矫治器开裂,major,investigating
CMP-003,2026-11-08,surgical_guide,,导板套筒孔位不贴合无法就位,major,open
CMP-004,2026-11-12,insole,,鞋垫足弓处太紧疼痛,major,open
CMP-005,2026-11-15,denture,,义齿基托变色,minor,closed
CMP-006,2026-11-18,aligner,labeling,上下颌标签贴反,major,closed
CMP-007,2026-11-20,splint,,咬合板断裂碎片,major,investigating
CMP-008,2026-11-25,aligner,,患者佩戴后口腔溃疡出血,critical,open
CMP-009,2026-12-01,insole,,鞋垫延期交付一周,minor,closed
CMP-010,2026-12-03,denture,,义齿松动脱落,minor,open
CMP-011,2026-12-05,aligner,,矫治器表面气泡,minor,open
CMP-012,2026-12-08,surgical_guide,,导板编号错标,major,open
"""


def classify(description):
    """Return category by keyword rules; 'other' when nothing matches."""
    text = (description or "").lower()
    for category, keywords in CATEGORY_RULES:
        if any(kw.lower() in text for kw in keywords):
            return category
    return "other"


def parse_date(value):
    try:
        return date.fromisoformat((value or "").strip())
    except ValueError:
        return None


def analyse(rows, today):
    """rows: list of dicts. Returns (report_dict, warnings list)."""
    warnings = []
    seen_ids = set()
    records = []
    for i, row in enumerate(rows, start=2):  # CSV line number (header = 1)
        rid = (row.get("id") or "").strip()
        if not rid:
            warnings.append(f"line {i}: missing id, row skipped")
            continue
        if rid in seen_ids:
            warnings.append(f"line {i}: duplicate id {rid}")
        seen_ids.add(rid)
        rdate = parse_date(row.get("date"))
        if rdate is None:
            warnings.append(f"{rid}: invalid/missing date {row.get('date')!r}")
        elif rdate > today:
            warnings.append(f"{rid}: date {rdate} is in the future")
        severity = (row.get("severity") or "").strip().lower()
        if severity not in SEVERITIES:
            warnings.append(f"{rid}: unknown severity {severity!r}, treated as minor")
            severity = "minor"
        status = (row.get("status") or "").strip().lower() or "open"
        if status not in OPEN_STATUSES | CLOSED_STATUSES:
            warnings.append(f"{rid}: unknown status {status!r}, treated as open")
            status = "open"
        category = (row.get("category") or "").strip().lower()
        auto = False
        if category not in CATEGORIES:
            if category:
                warnings.append(f"{rid}: unknown category {category!r}, auto-classified")
            category = classify(row.get("description"))
            auto = True
        device = (row.get("device") or "").strip().lower() or "unknown"
        due = rdate + timedelta(days=RESPONSE_DAYS[severity]) if rdate else None
        overdue = bool(due and status in OPEN_STATUSES and today > due)
        # Vigilance screening flag: critical, or any injury/irritation report.
        screen = severity == "critical" or category == "injury_irritation"
        records.append({
            "id": rid, "date": rdate.isoformat() if rdate else None,
            "device": device, "category": category, "auto_classified": auto,
            "severity": severity, "status": status,
            "due": due.isoformat() if due else None, "overdue": overdue,
            "vigilance_screen": screen,
        })

    def counts(key):
        return dict(Counter(r[key] for r in records).most_common())

    months = Counter(r["date"][:7] for r in records if r["date"])
    report = {
        "total": len(records),
        "by_category": counts("category"),
        "by_device": counts("device"),
        "by_severity": counts("severity"),
        "by_status": counts("status"),
        "by_month": dict(sorted(months.items())),
        "auto_classified": sum(r["auto_classified"] for r in records),
        "open": [r["id"] for r in records if r["status"] in OPEN_STATUSES],
        "overdue_open": [r for r in records if r["overdue"]],
        "vigilance_screen": [r["id"] for r in records if r["vigilance_screen"]],
        "records": records,
    }
    return report, warnings


def print_report(report, warnings, today):
    print(f"complaints: {report['total']}  (today {today}, "
          f"{report['auto_classified']} auto-classified)")
    for title, key in [("by category", "by_category"), ("by device", "by_device"),
                       ("by severity", "by_severity"), ("by status", "by_status"),
                       ("by month", "by_month")]:
        items = ", ".join(f"{k}={v}" for k, v in report[key].items()) or "-"
        print(f"{title}: {items}")
    if report["overdue_open"]:
        print("OVERDUE open (past severity response target):")
        for r in report["overdue_open"]:
            print(f"  {r['id']} [{r['severity']}] {r['device']}/{r['category']} "
                  f"reported {r['date']}, due {r['due']}")
    else:
        print("overdue open: none")
    if report["vigilance_screen"]:
        print("VIGILANCE SCREEN (human review decides reportability): "
              + ", ".join(report["vigilance_screen"]))
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Classify and summarise a medical-device complaint log CSV "
                    "(columns: id,date,device,category,description,severity,status).")
    p.add_argument("csv", nargs="?", help="complaint register CSV")
    p.add_argument("--sample", action="store_true", help="print a synthetic sample CSV and exit")
    p.add_argument("--today", help="reference date YYYY-MM-DD (default: today)")
    p.add_argument("--json", action="store_true", help="output JSON instead of text")
    args = p.parse_args(argv)

    if args.sample:
        sys.stdout.write(SAMPLE)
        return 0
    if not args.csv:
        p.error("give a CSV file or --sample")
    today = parse_date(args.today) if args.today else date.today()
    if today is None:
        p.error(f"invalid --today {args.today!r}")
    try:
        with open(args.csv, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
    except OSError as exc:
        print(f"error: cannot read {args.csv}: {exc}", file=sys.stderr)
        return 2
    if rows and not {"id", "description"} <= set(rows[0]):
        print("error: CSV must have at least id and description columns", file=sys.stderr)
        return 2
    report, warnings = analyse(rows, today)
    if args.json:
        print(json.dumps({"today": today.isoformat(), "warnings": warnings, **report},
                         ensure_ascii=False, indent=2))
    else:
        print_report(report, warnings, today)
    # Gate: any overdue open complaint, or a critical one still open, fails.
    critical_open = any(r["severity"] == "critical" and r["status"] in OPEN_STATUSES
                        for r in report["records"])
    return 1 if (report["overdue_open"] or critical_open) else 0


if __name__ == "__main__":
    sys.exit(main())
