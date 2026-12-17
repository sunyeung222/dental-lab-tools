#!/usr/bin/env python3
"""Merge work-order CSVs from several sources, deduplicating safely.

多工单 CSV 合并去重：矫治器/导板/义齿等单件生产常同时从接单系统、
Excel 排产表、返工单三处导出工单，手工拼表最怕两件事——同一工单
重复排产（多打一副），和同号工单内容不一致被静默覆盖（交期/阶段数
改了没人知道）。本工具按工单号合并多个 CSV：完全相同的重复行去重
并计数；同号但字段不同的行不覆盖、不丢弃，整组列入冲突清单等人
裁决；缺工单号的行警告后跳过。列取各文件并集，输出按交期、工单号
排序，可直接当今日排产底表。

Merges work-order CSV exports (order system, planning sheet, rework
list) by work-order id: exact duplicates are dropped and counted,
same-id rows that disagree are never silently overwritten - the whole
group goes to a conflict list for a human decision - and rows without
an id are warned about and skipped. Columns are the union of inputs;
output is sorted by due date then id, ready as a planning base table.

Pure stdlib. Synthetic example data only.
"""
import argparse
import csv
import json
import sys
from collections import OrderedDict

SAMPLE_A = """\
work_order_id,device_type,case_ref,stages,due_date,status,priority
WO-2601,aligner,CASE-A01,12,2026-12-20,printing,normal
WO-2602,surgical_guide,CASE-B07,1,2026-12-19,design,high
WO-2603,denture,CASE-C12,1,2026-12-22,polishing,normal
WO-2604,aligner,CASE-A02,20,2026-12-21,queued,normal
"""

SAMPLE_B = """\
work_order_id,device_type,case_ref,stages,due_date,status,priority,note
WO-2603,denture,CASE-C12,1,2026-12-22,polishing,normal,
WO-2604,aligner,CASE-A02,18,2026-12-21,queued,normal,stages corrected by clinic
WO-2605,insole,CASE-D03,1,2026-12-20,printing,high,left foot only
,aligner,CASE-X99,8,2026-12-20,queued,normal,missing id row
"""


def load(path, warnings):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            warnings.append(f"{path}: empty file, skipped")
            return [], []
        fields = [(c or "").strip() for c in reader.fieldnames]
        rows = []
        for lineno, raw in enumerate(reader, start=2):
            row = {(k or "").strip(): (v or "").strip()
                   for k, v in raw.items() if k is not None}
            if not any(row.values()):
                continue
            row["_source"] = f"{path}:{lineno}"
            rows.append(row)
        return fields, rows


def merge(paths, key="work_order_id"):
    warnings = []
    columns = []
    groups = OrderedDict()          # key value -> list of distinct rows
    exact_dupes = 0
    total_in = 0
    for path in paths:
        fields, rows = load(path, warnings)
        for c in fields:
            if c and c not in columns:
                columns.append(c)
        if rows and key not in fields:
            warnings.append(f"{path}: no '{key}' column, all rows skipped")
            continue
        for row in rows:
            total_in += 1
            kval = row.get(key, "")
            if not kval:
                warnings.append(f"{row['_source']}: missing {key}, skipped")
                continue
            group = groups.setdefault(kval, [])
            fingerprint = tuple(row.get(c, "") for c in columns)
            if any(tuple(r.get(c, "") for c in columns) == fingerprint
                   for r in group):
                exact_dupes += 1
            else:
                group.append(row)
    merged, conflicts = [], []
    for kval, group in groups.items():
        if len(group) == 1:
            merged.append(group[0])
        else:
            diff = [c for c in columns
                    if len({r.get(c, "") for r in group}) > 1]
            conflicts.append({"key": kval, "differing_fields": diff,
                              "rows": group})
    merged.sort(key=lambda r: (r.get("due_date") or "9999-99-99",
                               r.get(key, "")))
    return {"columns": columns, "merged": merged, "conflicts": conflicts,
            "exact_dupes": exact_dupes, "total_in": total_in,
            "warnings": warnings}


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Merge work-order CSVs by id; exact dupes dropped, "
                    "conflicting same-id rows listed, never overwritten.")
    p.add_argument("files", nargs="*", help="work-order CSV files to merge")
    p.add_argument("--key", default="work_order_id",
                   help="id column (default work_order_id)")
    p.add_argument("--out", help="write merged CSV here (default stdout "
                                 "summary only)")
    p.add_argument("--conflicts-out",
                   help="write conflict rows to this CSV")
    p.add_argument("--json", action="store_true", help="JSON report")
    p.add_argument("--sample-a", action="store_true",
                   help="print synthetic sample file A and exit")
    p.add_argument("--sample-b", action="store_true",
                   help="print synthetic sample file B and exit")
    args = p.parse_args(argv)
    if args.sample_a:
        sys.stdout.write(SAMPLE_A); return 0
    if args.sample_b:
        sys.stdout.write(SAMPLE_B); return 0
    if len(args.files) < 2:
        p.error("give at least two CSV files to merge")
    try:
        result = merge(args.files, key=args.key)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr); return 2
    for w in result["warnings"]:
        print(f"warning: {w}", file=sys.stderr)
    cols = result["columns"]
    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader(); w.writerows(result["merged"])
    if args.conflicts_out:
        with open(args.conflicts_out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols + ["_source"],
                               extrasaction="ignore")
            w.writeheader()
            for c in result["conflicts"]:
                w.writerows(c["rows"])
    if args.json:
        print(json.dumps({
            "files": args.files, "rows_in": result["total_in"],
            "merged": len(result["merged"]),
            "exact_dupes_dropped": result["exact_dupes"],
            "conflicts": [{"key": c["key"],
                           "differing_fields": c["differing_fields"],
                           "sources": [r["_source"] for r in c["rows"]]}
                          for c in result["conflicts"]],
            "warnings": result["warnings"]}, ensure_ascii=False, indent=2))
    else:
        print(f"{len(args.files)} files, {result['total_in']} rows in -> "
              f"{len(result['merged'])} merged work orders, "
              f"{result['exact_dupes']} exact duplicates dropped, "
              f"{len(result['conflicts'])} conflicting ids held out")
        for r in result["merged"]:
            print(f"  {r.get(args.key,'')}  due {r.get('due_date','-')}  "
                  f"{r.get('device_type','')}  {r.get('status','')}")
        for c in result["conflicts"]:
            print(f"CONFLICT {c['key']}: differing "
                  f"{', '.join(c['differing_fields'])} "
                  f"({len(c['rows'])} versions, sources "
                  f"{', '.join(r['_source'] for r in c['rows'])}) - "
                  f"decide manually, not merged")
    return 1 if result["conflicts"] else 0


if __name__ == "__main__":
    sys.exit(main())
