#!/usr/bin/env python3
"""Audit finding (nonconformity) tracker for a medical-device QMS.

Reads an audit-findings CSV (internal audit / certification audit / customer
audit of a 3D-printing device plant), and reports what management review
actually asks: how many findings are still open by grade, which are overdue
or due soon, how old the open ones are, which processes/clauses keep
recurring, and whether "closed" findings really have closure evidence.

Pure Python standard library. Synthetic example data only.
"""
import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date

GRADES = ["major", "minor", "observation"]
OPEN_STATUSES = {"open", "in_progress", "pending_verification"}
CLOSED_STATUSES = {"closed"}
# Aging buckets for open findings, by days since audit date.
AGING_BUCKETS = [(30, "0-30d"), (90, "31-90d"), (180, "91-180d"), (10**9, ">180d")]

SAMPLE = """id,audit_date,source,process,clause,grade,description,owner,due_date,status,closure_date,evidence
NC-01,2026-09-10,internal,thermoforming,7.5.1,major,热成型参数记录缺膜片批号,prod_lead,2026-10-10,closed,2026-10-08,记录模板V3+培训签到
NC-02,2026-09-10,internal,printing,7.5.1,minor,打印平台清洁记录漏签,print_op,2026-11-10,closed,2026-11-02,补签说明+班组长复核
NC-03,2026-09-10,internal,qc,8.2.4,minor,测厚千分尺校准标签过期未换,qc_lead,2026-10-25,open,,
NC-04,2026-10-20,certification,design,7.3.6,major,导板设计验证报告缺样本量依据,rd_lead,2026-12-20,in_progress,,
NC-05,2026-10-20,certification,documents,4.2.4,minor,受控文件清单与现场版本不一致,doc_ctrl,2026-12-05,open,,
NC-06,2026-10-20,certification,training,6.2,observation,新员工培训矩阵更新不及时,hr,2027-01-20,open,,
NC-07,2026-11-15,customer,packaging,7.5.5,minor,矫治器包装标签字号偏小,pack_lead,2026-12-15,pending_verification,,
NC-08,2026-11-15,customer,thermoforming,7.5.1,minor,成型机温度点检表缺周末记录,prod_lead,2026-12-30,open,,
NC-09,2026-11-15,customer,qc,8.2.4,observation,抽检记录建议增加趋势图,qc_lead,2027-02-15,open,,
NC-10,2026-08-01,internal,documents,4.2.4,major,作废SOP仍在现场使用,doc_ctrl,2026-09-01,closed,2026-08-28,
NC-11,2026-12-01,internal,printing,7.5.1,minor,树脂开封日期未标注,print_op,2027-01-01,open,,
NC-12,2026-12-01,internal,design,7.3.6,observation,鞋垫设计输入评审记录可更完整,rd_lead,2027-03-01,open,,
"""


def parse_date(value):
    try:
        return date.fromisoformat((value or "").strip())
    except ValueError:
        return None


def aging_bucket(days):
    for limit, label in AGING_BUCKETS:
        if days <= limit:
            return label
    return AGING_BUCKETS[-1][1]


def analyse(rows, today, due_soon_days=14):
    """Returns (report, warnings)."""
    warnings, records, seen = [], [], set()
    for i, row in enumerate(rows, start=2):
        rid = (row.get("id") or "").strip()
        if not rid:
            warnings.append(f"line {i}: missing id, row skipped")
            continue
        if rid in seen:
            warnings.append(f"line {i}: duplicate id {rid}")
        seen.add(rid)
        grade = (row.get("grade") or "").strip().lower()
        if grade not in GRADES:
            warnings.append(f"{rid}: unknown grade {grade!r}, treated as minor")
            grade = "minor"
        status = (row.get("status") or "").strip().lower() or "open"
        if status not in OPEN_STATUSES | CLOSED_STATUSES:
            warnings.append(f"{rid}: unknown status {status!r}, treated as open")
            status = "open"
        audit_date = parse_date(row.get("audit_date"))
        due_date = parse_date(row.get("due_date"))
        closure_date = parse_date(row.get("closure_date"))
        if audit_date is None:
            warnings.append(f"{rid}: invalid/missing audit_date")
        if due_date is None:
            warnings.append(f"{rid}: invalid/missing due_date — cannot judge overdue")
        if audit_date and due_date and due_date < audit_date:
            warnings.append(f"{rid}: due_date {due_date} before audit_date {audit_date}")
        evidence = (row.get("evidence") or "").strip()
        if status in CLOSED_STATUSES:
            if closure_date is None:
                warnings.append(f"{rid}: closed but no closure_date")
            if not evidence:
                warnings.append(f"{rid}: closed but no closure evidence recorded")
            if closure_date and audit_date and closure_date < audit_date:
                warnings.append(f"{rid}: closure_date before audit_date")
        elif closure_date is not None:
            warnings.append(f"{rid}: has closure_date but status is {status}")
        is_open = status in OPEN_STATUSES
        records.append({
            "id": rid, "grade": grade, "status": status,
            "process": (row.get("process") or "").strip() or "unknown",
            "clause": (row.get("clause") or "").strip() or "unknown",
            "source": (row.get("source") or "").strip() or "unknown",
            "owner": (row.get("owner") or "").strip() or "unassigned",
            "description": (row.get("description") or "").strip(),
            "audit_date": audit_date.isoformat() if audit_date else None,
            "due_date": due_date.isoformat() if due_date else None,
            "age_days": (today - audit_date).days if audit_date and is_open else None,
            "overdue": bool(is_open and due_date and today > due_date),
            "due_soon": bool(is_open and due_date and today <= due_date
                             and (due_date - today).days <= due_soon_days),
            "days_overdue": (today - due_date).days
                            if is_open and due_date and today > due_date else 0,
        })
    open_recs = [r for r in records if r["status"] in OPEN_STATUSES]
    report = {
        "total": len(records),
        "open": len(open_recs),
        "closed": len(records) - len(open_recs),
        "closure_rate_pct": round(100 * (len(records) - len(open_recs)) / len(records), 1)
                            if records else 0.0,
        "open_by_grade": dict(Counter(r["grade"] for r in open_recs)),
        "open_by_process": dict(Counter(r["process"] for r in open_recs).most_common()),
        "open_by_clause": dict(Counter(r["clause"] for r in open_recs).most_common()),
        "open_by_owner": dict(Counter(r["owner"] for r in open_recs).most_common()),
        "aging": dict(Counter(aging_bucket(r["age_days"]) for r in open_recs
                              if r["age_days"] is not None)),
        "overdue": sorted([r for r in open_recs if r["overdue"]],
                          key=lambda r: -r["days_overdue"]),
        "due_soon": sorted([r for r in open_recs if r["due_soon"]],
                           key=lambda r: r["due_date"]),
        "major_open": [r["id"] for r in open_recs if r["grade"] == "major"],
        "records": records,
    }
    return report, warnings


def print_report(report, warnings, today, due_soon_days):
    print(f"findings: {report['total']}  open={report['open']}  "
          f"closed={report['closed']}  closure rate {report['closure_rate_pct']}%  "
          f"(today {today})")
    for title, key in [("open by grade", "open_by_grade"),
                       ("open by process", "open_by_process"),
                       ("open by clause", "open_by_clause"),
                       ("open by owner", "open_by_owner"),
                       ("open aging", "aging")]:
        items = ", ".join(f"{k}={v}" for k, v in report[key].items()) or "-"
        print(f"{title}: {items}")
    if report["overdue"]:
        print("OVERDUE open findings:")
        for r in report["overdue"]:
            print(f"  {r['id']} [{r['grade']}] {r['process']}/{r['clause']} "
                  f"owner={r['owner']} due {r['due_date']} "
                  f"({r['days_overdue']}d overdue) {r['description']}")
    else:
        print("overdue open: none")
    if report["due_soon"]:
        print(f"due within {due_soon_days} days:")
        for r in report["due_soon"]:
            print(f"  {r['id']} [{r['grade']}] {r['process']} owner={r['owner']} "
                  f"due {r['due_date']}")
    if report["major_open"]:
        print("MAJOR findings still open: " + ", ".join(report["major_open"]))
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Audit finding tracker: open/overdue/aging/recurring-process "
                    "summary from a findings CSV (id,audit_date,source,process,"
                    "clause,grade,description,owner,due_date,status,"
                    "closure_date,evidence).")
    p.add_argument("csv", nargs="?", help="audit findings CSV")
    p.add_argument("--sample", action="store_true", help="print a synthetic sample CSV and exit")
    p.add_argument("--today", help="reference date YYYY-MM-DD (default: today)")
    p.add_argument("--due-soon-days", type=int, default=14,
                   help="due-soon window in days (default 14)")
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
    report, warnings = analyse(rows, today, args.due_soon_days)
    if args.json:
        print(json.dumps({"today": today.isoformat(), "warnings": warnings, **report},
                         ensure_ascii=False, indent=2))
    else:
        print_report(report, warnings, today, args.due_soon_days)
    # Gate: any overdue finding, or any major still open past due, fails.
    return 1 if report["overdue"] else 0


if __name__ == "__main__":
    sys.exit(main())
