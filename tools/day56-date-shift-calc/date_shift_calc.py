#!/usr/bin/env python3
"""Batch production/expiry date calculation for device manufacturing.

生产日期/到期日批量推算：标签上要印的生产日期、灭菌有效期、膜片/
树脂货架期到期日、校准/保养下次日期，全是"基准日 + N 天/月"的推算，
手工数日历最容易错在月末（1 月 31 日 + 1 个月是 2 月 28 还是 3 月
3）、闰年、和"5 个工作日交货"要跳周末。本工具批量推算：按天、按月
（月末钳制：1/31+1月=2/28，闰年 2/29）、按工作日（跳周六日，可加
节假日清单），并对照今天标出已过期/临期（默认 30 天内），输出可
直接贴标签或排计划的 CSV。日期口径只做日历推算，货架期/有效期
以产品技术要求与说明书为准。

Batch date arithmetic for labels and planning: manufacture date,
sterility expiry, film/resin shelf life, next calibration - all are
"base date + N days/months", and hand-counting fails at month ends
(Jan 31 + 1 month), leap years, and business-day promises that skip
weekends. This tool computes by days, by months (month-end clamped:
Jan 31 + 1mo = Feb 28, Feb 29 in leap years), or by business days
(weekends skipped, optional holiday list), flags expired / due-soon
against today, and writes a label-ready CSV. Shelf-life values
themselves come from the product specification/IFU.

Pure stdlib. Synthetic example data only.
"""
import argparse
import calendar
import csv
import json
import sys
from datetime import date, timedelta

SAMPLE = """\
item_id,base_date,offset,unit,note
LBL-2601,2026-12-17,5,business_days,aligner delivery promise
FILM-A,2026-01-31,12,months,thermoforming film shelf life
RESIN-B,2025-12-20,12,months,guide resin shelf life
STERILE-C,2026-06-15,180,days,sterile barrier expiry
CAL-D,2026-11-30,3,months,next micrometer calibration
"""


def parse_date(s):
    return date.fromisoformat(s.strip())


def add_months(d, months):
    total = (d.year * 12 + d.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def add_business_days(d, n, holidays=frozenset()):
    step = 1 if n >= 0 else -1
    remaining, cur = abs(n), d
    while remaining:
        cur += timedelta(days=step)
        if cur.weekday() < 5 and cur not in holidays:
            remaining -= 1
    return cur


def shift(base, offset, unit, holidays=frozenset()):
    unit = unit.strip().lower()
    if unit in ("days", "day", "d"):
        return base + timedelta(days=offset)
    if unit in ("weeks", "week", "w"):
        return base + timedelta(weeks=offset)
    if unit in ("months", "month", "m"):
        return add_months(base, offset)
    if unit in ("years", "year", "y"):
        return add_months(base, offset * 12)
    if unit in ("business_days", "business", "bd"):
        return add_business_days(base, offset, holidays)
    raise ValueError(f"unknown unit '{unit}' "
                     f"(days/weeks/months/years/business_days)")


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Batch production/expiry date calculation "
                    "(days/months/business days, month-end clamped).")
    p.add_argument("file", nargs="?",
                   help="CSV: item_id,base_date,offset,unit[,note]")
    p.add_argument("--today", help="reference date YYYY-MM-DD "
                                   "(default: today)")
    p.add_argument("--warn-days", type=int, default=30,
                   help="flag DUE-SOON within this many days (default 30)")
    p.add_argument("--holidays",
                   help="file with one holiday date per line, skipped "
                        "by business_days")
    p.add_argument("--out", help="write result CSV here")
    p.add_argument("--json", action="store_true", help="JSON report")
    p.add_argument("--sample", action="store_true",
                   help="print synthetic sample CSV and exit")
    args = p.parse_args(argv)
    if args.sample:
        sys.stdout.write(SAMPLE); return 0
    if not args.file:
        p.error("give a CSV file (or --sample)")
    today = parse_date(args.today) if args.today else date.today()
    holidays = frozenset()
    if args.holidays:
        try:
            holidays = frozenset(parse_date(line) for line in
                                 open(args.holidays, encoding="utf-8")
                                 if line.strip() and not line.startswith("#"))
        except (OSError, ValueError) as e:
            print(f"error: holidays: {e}", file=sys.stderr); return 2
    try:
        with open(args.file, newline="", encoding="utf-8-sig") as f:
            rows = [{(k or "").strip(): (v or "").strip()
                     for k, v in r.items() if k}
                    for r in csv.DictReader(f)]
    except OSError as e:
        print(f"error: {e}", file=sys.stderr); return 2
    results, errors = [], []
    for i, r in enumerate(rows, start=2):
        if not any(r.values()):
            continue
        try:
            base = parse_date(r["base_date"])
            offset = int(r["offset"])
            target = shift(base, offset, r["unit"], holidays)
        except (KeyError, ValueError) as e:
            errors.append(f"line {i} ({r.get('item_id','?')}): {e}")
            continue
        days_left = (target - today).days
        status = ("EXPIRED" if days_left < 0 else
                  "DUE-SOON" if days_left <= args.warn_days else "OK")
        results.append({"item_id": r.get("item_id", ""),
                        "base_date": base.isoformat(), "offset": offset,
                        "unit": r["unit"], "target_date": target.isoformat(),
                        "weekday": target.strftime("%a"),
                        "days_left": days_left, "status": status,
                        "note": r.get("note", "")})
    results.sort(key=lambda x: x["target_date"])
    for e in errors:
        print(f"warning: {e}", file=sys.stderr)
    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(results[0].keys())
                               if results else ["item_id"])
            w.writeheader(); w.writerows(results)
    expired = [r for r in results if r["status"] == "EXPIRED"]
    if args.json:
        print(json.dumps({"today": today.isoformat(), "results": results,
                          "errors": errors}, ensure_ascii=False, indent=2))
    else:
        print(f"reference date {today.isoformat()}; "
              f"due-soon window {args.warn_days} days")
        for r in results:
            print(f"{r['status']:8s} {r['item_id']:10s} "
                  f"{r['base_date']} +{r['offset']} {r['unit']} -> "
                  f"{r['target_date']} ({r['weekday']}, "
                  f"{r['days_left']} days left) {r['note']}")
        print(f"{len(results)} dates calculated, {len(expired)} expired, "
              f"{sum(1 for r in results if r['status']=='DUE-SOON')} "
              f"due-soon, {len(errors)} bad rows skipped")
    return 1 if expired else 0


if __name__ == "__main__":
    sys.exit(main())
