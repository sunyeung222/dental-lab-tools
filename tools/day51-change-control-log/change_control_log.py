#!/usr/bin/env python3
"""Change-control log for a 3D-printed medical-device production line.

变更控制台账：换膜片供应商、改热成型温度、升级切片软件、换树脂牌号——
这些变更在 ISO 13485 下都要走变更控制：评估影响、批准、必要时验证、
实施后做有效性确认。本工具读一份变更台账 CSV，一次答清：
还有几条没关、哪条实施超期、哪条实施了却没做有效性确认、
高风险变更有没有验证，并揪出"没批准就实施""已关闭没有效性确认日期"
这类审核必查的假关闭。还能按现有台账推下一个变更编号。

Reads a change-request ledger CSV and reports: open changes by
status/category/risk, overdue implementation, implemented changes whose
effectiveness check is overdue or missing, high-risk changes implemented
without validation, and fake-closure rows (implemented before approval,
closed without an effectiveness-check date). Also suggests the next
change number (CC-YYYY-NNN) from the existing ledger.

Pure stdlib. Synthetic example data only.
"""
import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date

CATEGORIES = {"process", "material", "equipment", "software", "document", "supplier"}
RISKS = {"high", "medium", "low"}
STATUSES = {"draft", "under_review", "approved", "implemented",
            "pending_effectiveness", "closed", "rejected"}
OPEN_STATUSES = {"draft", "under_review", "approved", "implemented",
                 "pending_effectiveness"}
FIELDS = ["id", "request_date", "category", "title", "reason", "risk",
          "validation_required", "approver", "approval_date", "status",
          "planned_date", "implemented_date", "effectiveness_due",
          "effectiveness_date", "effectiveness_result"]

SAMPLE = """\
id,request_date,category,title,reason,risk,validation_required,approver,approval_date,status,planned_date,implemented_date,effectiveness_due,effectiveness_date,effectiveness_result
CC-2026-001,2026-09-02,material,Aligner film supplier change,Original film discontinued,high,yes,qa_mgr,2026-09-20,closed,2026-10-05,2026-10-03,2026-11-03,2026-11-01,pass
CC-2026-002,2026-10-11,process,Thermoforming dwell 45s to 50s,Reduce incomplete forming on molars,medium,yes,qa_mgr,2026-10-25,pending_effectiveness,2026-11-02,2026-11-01,2026-12-01,,
CC-2026-003,2026-11-03,software,Slicer upgrade 4.2 to 4.3,Vendor end of support,medium,no,eng_lead,2026-11-15,implemented,2026-11-20,2026-11-19,2026-12-19,,
CC-2026-004,2026-11-18,equipment,New UV curing box qualification,Replace aging curing unit,high,yes,qa_mgr,2026-12-01,approved,2026-12-10,,,,
CC-2026-005,2026-11-25,document,SOP-QC-014 thickness sampling revision,Align sampling points with new gauge,low,no,doc_ctrl,,under_review,2026-12-20,,,,
CC-2026-006,2026-12-01,supplier,Resin second-source qualification,Single-source risk,high,yes,,,draft,2027-01-15,,,,
CC-2026-007,2026-10-28,process,Laser-mark power tweak,Mark legibility complaints,low,no,eng_lead,2026-11-05,closed,2026-11-10,2026-11-08,2026-12-08,,pass
"""


def parse_date(s):
    s = (s or "").strip()
    if not s:
        return None
    return date.fromisoformat(s)


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in rows]


def truthy(s):
    return s.strip().lower() in {"yes", "y", "true", "1", "是"}


def next_id(rows, year):
    """Next CC-YYYY-NNN given existing ids; ignores malformed ids."""
    best = 0
    prefix = f"CC-{year}-"
    for r in rows:
        rid = r.get("id", "")
        if rid.startswith(prefix):
            tail = rid[len(prefix):]
            if tail.isdigit():
                best = max(best, int(tail))
    return f"{prefix}{best + 1:03d}"


def analyse(rows, today):
    warnings = []
    seen = Counter(r["id"] for r in rows if r["id"])
    for rid, n in seen.items():
        if n > 1:
            warnings.append(f"duplicate id {rid} x{n}")

    parsed = []
    for r in rows:
        rid = r["id"] or "(no id)"
        if r["category"] and r["category"] not in CATEGORIES:
            warnings.append(f"{rid}: unknown category '{r['category']}'")
        if r["risk"] and r["risk"] not in RISKS:
            warnings.append(f"{rid}: unknown risk '{r['risk']}'")
        if r["status"] and r["status"] not in STATUSES:
            warnings.append(f"{rid}: unknown status '{r['status']}'")
        d = {}
        for col in ("request_date", "approval_date", "planned_date",
                    "implemented_date", "effectiveness_due", "effectiveness_date"):
            try:
                d[col] = parse_date(r[col])
            except ValueError:
                warnings.append(f"{rid}: bad {col} '{r[col]}'")
                d[col] = None
        # fake-closure / sequence checks an auditor looks for first
        if d["implemented_date"] and not d["approval_date"]:
            warnings.append(f"{rid}: implemented {d['implemented_date']} with no approval date")
        elif d["implemented_date"] and d["approval_date"] and \
                d["implemented_date"] < d["approval_date"]:
            warnings.append(f"{rid}: implemented before approval "
                            f"({d['implemented_date']} < {d['approval_date']})")
        if r["status"] == "closed" and not d["effectiveness_date"]:
            warnings.append(f"{rid}: closed but no effectiveness-check date")
        if r["status"] == "closed" and r["effectiveness_result"].lower() == "fail":
            warnings.append(f"{rid}: closed although effectiveness result is FAIL")
        if d["effectiveness_date"] and d["implemented_date"] and \
                d["effectiveness_date"] < d["implemented_date"]:
            warnings.append(f"{rid}: effectiveness checked before implementation")
        parsed.append({**r, "_d": d})

    open_rows = [r for r in parsed if r["status"] in OPEN_STATUSES]
    closed = [r for r in parsed if r["status"] == "closed"]
    overdue_impl = [r for r in open_rows
                    if r["status"] in {"approved", "under_review", "draft"}
                    and r["_d"]["planned_date"] and r["_d"]["planned_date"] < today]
    overdue_eff = [r for r in open_rows
                   if r["_d"]["implemented_date"] and r["_d"]["effectiveness_due"]
                   and r["_d"]["effectiveness_due"] < today
                   and not r["_d"]["effectiveness_date"]]
    eff_missing_due = [r for r in open_rows
                       if r["_d"]["implemented_date"]
                       and not r["_d"]["effectiveness_due"]
                       and not r["_d"]["effectiveness_date"]]
    high_no_val = [r for r in parsed
                   if r["risk"] == "high" and not truthy(r["validation_required"])
                   and r["status"] not in {"draft", "rejected"}]
    return {
        "total": len(parsed), "open": len(open_rows), "closed": len(closed),
        "rejected": sum(1 for r in parsed if r["status"] == "rejected"),
        "open_by_status": dict(Counter(r["status"] for r in open_rows)),
        "open_by_category": dict(Counter(r["category"] for r in open_rows)),
        "open_by_risk": dict(Counter(r["risk"] for r in open_rows)),
        "overdue_implementation": [
            {"id": r["id"], "title": r["title"], "status": r["status"],
             "planned_date": str(r["_d"]["planned_date"]),
             "days_overdue": (today - r["_d"]["planned_date"]).days}
            for r in sorted(overdue_impl, key=lambda r: r["_d"]["planned_date"])],
        "overdue_effectiveness": [
            {"id": r["id"], "title": r["title"],
             "implemented_date": str(r["_d"]["implemented_date"]),
             "effectiveness_due": str(r["_d"]["effectiveness_due"]),
             "days_overdue": (today - r["_d"]["effectiveness_due"]).days}
            for r in sorted(overdue_eff, key=lambda r: r["_d"]["effectiveness_due"])],
        "effectiveness_due_missing": [r["id"] for r in eff_missing_due],
        "high_risk_without_validation": [r["id"] for r in high_no_val],
        "warnings": warnings,
    }


def fmt_counter(c):
    return ", ".join(f"{k}={v}" for k, v in sorted(c.items(), key=lambda kv: -kv[1])) or "-"


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Change-control ledger summary: open/overdue changes, "
                    "effectiveness-check gaps, next change number.")
    ap.add_argument("csv", nargs="?", help="change ledger CSV")
    ap.add_argument("--today", help="reference date YYYY-MM-DD (default: today)")
    ap.add_argument("--sample", action="store_true", help="print a sample ledger CSV")
    ap.add_argument("--next-id", action="store_true",
                    help="print the next CC-YYYY-NNN id for the ledger and exit")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    if args.sample:
        sys.stdout.write(SAMPLE)
        return 0
    if not args.csv:
        ap.error("a ledger CSV is required (or use --sample)")
    today = parse_date(args.today) if args.today else date.today()
    rows = load(args.csv)

    if args.next_id:
        print(next_id(rows, today.year))
        return 0

    rep = analyse(rows, today)
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(f"changes: {rep['total']}  open={rep['open']}  closed={rep['closed']}"
              f"  rejected={rep['rejected']}  (today {today})")
        print(f"open by status: {fmt_counter(rep['open_by_status'])}")
        print(f"open by category: {fmt_counter(rep['open_by_category'])}")
        print(f"open by risk: {fmt_counter(rep['open_by_risk'])}")
        if rep["overdue_implementation"]:
            print("OVERDUE implementation (planned date passed, not implemented):")
            for r in rep["overdue_implementation"]:
                print(f"  {r['id']} [{r['status']}] planned {r['planned_date']}"
                      f" ({r['days_overdue']}d overdue)  {r['title']}")
        if rep["overdue_effectiveness"]:
            print("OVERDUE effectiveness check (implemented, check date passed):")
            for r in rep["overdue_effectiveness"]:
                print(f"  {r['id']} implemented {r['implemented_date']},"
                      f" check due {r['effectiveness_due']}"
                      f" ({r['days_overdue']}d overdue)  {r['title']}")
        if rep["effectiveness_due_missing"]:
            print("implemented but no effectiveness-check due date set: "
                  + ", ".join(rep["effectiveness_due_missing"]))
        if rep["high_risk_without_validation"]:
            print("HIGH-risk changes without validation required: "
                  + ", ".join(rep["high_risk_without_validation"]))
        for w in rep["warnings"]:
            print(f"warning: {w}", file=sys.stderr)
    bad = bool(rep["overdue_effectiveness"] or rep["high_risk_without_validation"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
