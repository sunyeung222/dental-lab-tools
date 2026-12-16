#!/usr/bin/env python3
"""Equipment preventive-maintenance due list for a dental 3D-printing line.

设备保养到期清单：打印机光源/料槽、热成型机加热板与真空泵、激光打标机
振镜、固化箱灯管、清洗机——保养周期各不相同，靠脑子记必然漏，漏一次
就是批量废件或审核不符合项。本工具读设备台账 CSV，按"上次保养日 +
周期天数"（或台账里写死下次到期日）算每台设备的到期状态，输出
超期/临期清单并按紧急程度排序；停用/报废设备不进清单但计数说明；
上次保养日在未来、周期缺失、编号重复这类台账错误单独警告。

Reads an equipment ledger CSV and computes each machine's next
preventive-maintenance due date (last service + interval days, or an
explicit next_due override), then lists overdue and due-soon machines
sorted by urgency. Retired/idle units are excluded but counted; ledger
errors (future service date, missing interval, duplicate id) are warned.

Pure stdlib. Synthetic example data only.
"""
import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date, timedelta

TYPES = {"printer", "thermoformer", "laser_marker", "curing_box", "washer",
         "scanner", "compressor", "other"}
STATUSES = {"active", "idle", "retired"}

SAMPLE = """\
equipment_id,name,type,location,last_maint_date,interval_days,next_due,responsible,status
EQ-P01,Resin printer 1,printer,print_room,2026-11-20,30,,tech_a,active
EQ-P02,Resin printer 2,printer,print_room,2026-12-10,30,,tech_a,active
EQ-T01,Thermoforming machine,thermoformer,forming_area,2026-10-15,45,,tech_b,active
EQ-L01,Laser marker,laser_marker,marking_bench,2026-09-01,90,,tech_b,active
EQ-C01,UV curing box,curing_box,post_process,2026-12-01,14,,tech_a,active
EQ-W01,Ultrasonic washer,washer,post_process,2026-11-28,30,2026-12-28,tech_a,active
EQ-S01,Desktop scanner,scanner,design_desk,2026-08-20,180,,tech_c,idle
EQ-P00,Old printer (retired),printer,storage,2025-06-01,30,,tech_a,retired
"""


def parse_date(s):
    s = (s or "").strip()
    return date.fromisoformat(s) if s else None


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [{(k or "").strip(): (v or "").strip() for k, v in r.items()}
                for r in csv.DictReader(f)]


def analyse(rows, today, due_soon_days=7):
    warnings = []
    seen = Counter(r["equipment_id"] for r in rows if r["equipment_id"])
    for eid, n in seen.items():
        if n > 1:
            warnings.append(f"duplicate equipment_id {eid} x{n}")

    items, skipped = [], Counter()
    for r in rows:
        eid = r["equipment_id"] or "(no id)"
        if r["type"] and r["type"] not in TYPES:
            warnings.append(f"{eid}: unknown type '{r['type']}'")
        if r["status"] and r["status"] not in STATUSES:
            warnings.append(f"{eid}: unknown status '{r['status']}'")
        if r["status"] in {"idle", "retired"}:
            skipped[r["status"]] += 1
            continue
        try:
            last = parse_date(r["last_maint_date"])
            override = parse_date(r["next_due"])
        except ValueError as e:
            warnings.append(f"{eid}: bad date ({e})")
            continue
        interval = None
        if r["interval_days"]:
            try:
                interval = int(r["interval_days"])
                if interval <= 0:
                    warnings.append(f"{eid}: interval_days must be > 0, got {interval}")
                    interval = None
            except ValueError:
                warnings.append(f"{eid}: interval_days not an integer: '{r['interval_days']}'")
        if last and last > today:
            warnings.append(f"{eid}: last_maint_date {last} is in the future")
        if override:
            due, basis = override, "ledger next_due"
        elif last and interval:
            due, basis = last + timedelta(days=interval), f"last + {interval}d"
        else:
            warnings.append(f"{eid}: cannot compute due date "
                            "(need next_due, or last_maint_date + interval_days)")
            continue
        days = (due - today).days
        state = "OVERDUE" if days < 0 else ("DUE_SOON" if days <= due_soon_days else "ok")
        items.append({"equipment_id": eid, "name": r["name"], "type": r["type"],
                      "location": r["location"], "responsible": r["responsible"],
                      "last_maint_date": str(last) if last else "",
                      "due": str(due), "basis": basis, "days_left": days,
                      "state": state})
    items.sort(key=lambda x: x["days_left"])
    return {"today": str(today), "due_soon_days": due_soon_days,
            "active": len(items), "skipped": dict(skipped),
            "overdue": [i for i in items if i["state"] == "OVERDUE"],
            "due_soon": [i for i in items if i["state"] == "DUE_SOON"],
            "ok": [i for i in items if i["state"] == "ok"],
            "warnings": warnings}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Equipment maintenance due list: overdue / due-soon "
                    "machines from a ledger CSV (printers, thermoformer, laser...).")
    ap.add_argument("csv", nargs="?", help="equipment ledger CSV")
    ap.add_argument("--today", help="reference date YYYY-MM-DD (default: today)")
    ap.add_argument("--due-soon-days", type=int, default=7,
                    help="due-soon window in days (default 7)")
    ap.add_argument("--sample", action="store_true", help="print a sample ledger CSV")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    if args.sample:
        sys.stdout.write(SAMPLE)
        return 0
    if not args.csv:
        ap.error("an equipment ledger CSV is required (or use --sample)")
    today = parse_date(args.today) if args.today else date.today()
    rep = analyse(load(args.csv), today, args.due_soon_days)

    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        skipped = ", ".join(f"{k}={v}" for k, v in sorted(rep["skipped"].items()))
        print(f"equipment: {rep['active']} active"
              + (f"  (skipped {skipped})" if skipped else "")
              + f"  overdue={len(rep['overdue'])}  due within "
                f"{rep['due_soon_days']}d={len(rep['due_soon'])}  (today {today})")
        for label, group in (("OVERDUE maintenance:", rep["overdue"]),
                             (f"due within {rep['due_soon_days']} days:", rep["due_soon"])):
            if group:
                print(label)
                for i in group:
                    when = (f"{-i['days_left']}d overdue" if i["days_left"] < 0
                            else f"in {i['days_left']}d")
                    print(f"  {i['equipment_id']} {i['name']} [{i['type']}] "
                          f"due {i['due']} ({when}, {i['basis']}) "
                          f"owner={i['responsible']} @{i['location']}")
        if rep["ok"]:
            nxt = rep["ok"][0]
            print(f"all other active equipment ok; next due {nxt['equipment_id']} "
                  f"{nxt['name']} on {nxt['due']} (in {nxt['days_left']}d)")
        for w in rep["warnings"]:
            print(f"warning: {w}", file=sys.stderr)
    return 1 if rep["overdue"] else 0


if __name__ == "__main__":
    sys.exit(main())
