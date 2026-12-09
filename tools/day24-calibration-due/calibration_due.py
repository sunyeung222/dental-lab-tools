#!/usr/bin/env python3
"""Calibration due list for measuring equipment on a 3D-printing line.

Thickness micrometers, calipers, scales, temperature loggers, torque
drivers: every measurement that ends up in a batch record or QC report is
only as good as the instrument's calibration status on that day. The
classic audit finding is not a broken instrument — it is an instrument
whose calibration expired three weeks ago, still in daily use, with
measurements in released batch records that now need impact assessment.
The register usually lives in a spreadsheet nobody sorts until the audit
is announced. This tool reads the register CSV and answers, any day you
run it:

- OVERDUE: due date passed, still in service -> stop-use / assess impact.
- DUE SOON: due within the window (default 30 days) -> book the lab now,
  calibration lead time is real.
- OK: everything else, with days remaining.
- Data-quality warnings instead of silent acceptance: duplicate asset IDs,
  missing last-calibration date, future calibration date, non-positive
  interval, missing certificate number (a calibration without a cert on
  file is an audit finding by itself).
- Out-of-service instruments are listed separately and never counted as
  overdue — but if one is past due, it is flagged so it is not quietly
  returned to the line.

Due date = last calibration + interval months, month-end clamped
(Jan 31 + 1 month -> Feb 28/29, never Mar 3).

量具校准到期清单（逾期停用/临期预约/证书缺失警告）。纯标准库。
"""
import argparse
import csv
import io
import json
import sys
from calendar import monthrange
from datetime import date

TEMPLATE = """asset_id,name,type,location,last_cal_date,interval_months,cert_no,status
MIC-01,Outside micrometer 0-25mm,thickness,QC bench,2026-06-15,12,CAL-2026-0615,in_service
MIC-02,Outside micrometer 0-25mm,thickness,Forming line,2025-11-20,12,CAL-2025-1120,in_service
CAL-01,Digital caliper 150mm,length,Printing room,2026-01-05,12,CAL-2026-0105,in_service
SCL-01,Bench scale 5kg,mass,Resin store,2026-09-01,6,,in_service
TMP-01,Temperature logger,temperature,Resin store,2026-03-10,12,CAL-2026-0310,in_service
TRQ-01,Torque driver 0.5Nm,torque,Assembly,2025-08-01,12,CAL-2025-0801,out_of_service
"""

REQUIRED = ["asset_id", "name", "type", "location", "last_cal_date",
            "interval_months", "cert_no", "status"]


def add_months(d, months):
    """d + months, clamping the day to the target month's last day."""
    total = (d.year * 12 + d.month - 1) + months
    year, month = total // 12, total % 12 + 1
    day = min(d.day, monthrange(year, month)[1])
    return date(year, month, day)


def load_rows(text, today):
    """Return (rows, warnings). Unusable rows skipped+counted; usable rows
    with gaps kept and flagged."""
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise ValueError("empty CSV (no header row)")
    missing = [c for c in REQUIRED if c not in reader.fieldnames]
    if missing:
        raise ValueError("missing column(s): " + ", ".join(missing))
    rows, warnings, seen = [], [], {}
    for i, raw in enumerate(reader, start=2):
        asset = (raw.get("asset_id") or "").strip()
        if not asset:
            continue
        if asset in seen:
            warnings.append(f"line {i}: duplicate asset_id {asset} "
                            f"(first on line {seen[asset]}), row skipped")
            continue
        seen[asset] = i
        try:
            interval = int(raw["interval_months"])
        except (TypeError, ValueError):
            warnings.append(f"line {i} ({asset}): interval_months not a number, row skipped")
            continue
        if interval <= 0:
            warnings.append(f"line {i} ({asset}): interval_months<=0, row skipped")
            continue
        last_raw = (raw.get("last_cal_date") or "").strip()
        last = None
        if not last_raw:
            warnings.append(f"line {i} ({asset}): no last_cal_date - "
                            "calibration status unknown, treat as overdue")
        else:
            try:
                last = date.fromisoformat(last_raw)
            except ValueError:
                warnings.append(f"line {i} ({asset}): bad last_cal_date "
                                f"'{last_raw}', treated as unknown")
        flags = []
        if last is not None and last > today:
            flags.append("last-cal-in-future")
            warnings.append(f"line {i} ({asset}): last_cal_date {last} is in the future")
        cert = (raw.get("cert_no") or "").strip()
        if not cert:
            flags.append("no-cert-on-file")
        status = (raw.get("status") or "in_service").strip().lower()
        if status not in ("in_service", "out_of_service"):
            warnings.append(f"line {i} ({asset}): unknown status '{status}', "
                            "treated as in_service")
            status = "in_service"
        rows.append({
            "asset_id": asset,
            "name": (raw.get("name") or "").strip(),
            "type": (raw.get("type") or "").strip(),
            "location": (raw.get("location") or "").strip(),
            "last_cal_date": last, "interval_months": interval,
            "cert_no": cert, "status": status, "flags": flags,
        })
    return rows, warnings


def evaluate(rows, today, window_days=30):
    out = []
    for r in rows:
        due = add_months(r["last_cal_date"], r["interval_months"]) \
            if r["last_cal_date"] else None
        days = (due - today).days if due else None
        if r["status"] == "out_of_service":
            state = "OUT-OF-SERVICE"
        elif due is None or days < 0:
            state = "OVERDUE"
        elif days <= window_days:
            state = "DUE-SOON"
        else:
            state = "OK"
        flags = list(r["flags"])
        if state == "OUT-OF-SERVICE" and due is not None and days < 0:
            flags.append(f"past due {-days}d - recalibrate before return to line")
        out.append({**r, "due_date": due, "days_left": days,
                    "state": state, "flags": flags})
    order = {"OVERDUE": 0, "DUE-SOON": 1, "OK": 2, "OUT-OF-SERVICE": 3}
    out.sort(key=lambda r: (order[r["state"]],
                            r["days_left"] if r["days_left"] is not None else -10**9,
                            r["asset_id"]))
    return out


def render(items, today, window_days):
    counts = {s: sum(1 for r in items if r["state"] == s)
              for s in ("OVERDUE", "DUE-SOON", "OK", "OUT-OF-SERVICE")}
    lines = [f"Calibration due list  (today {today.isoformat()}, "
             f"due-soon window {window_days}d)",
             f"OVERDUE {counts['OVERDUE']}  DUE-SOON {counts['DUE-SOON']}  "
             f"OK {counts['OK']}  OUT-OF-SERVICE {counts['OUT-OF-SERVICE']}",
             f"{'state':<15}{'asset':<9}{'due':<12}{'days':>6}  name / location / flags"]
    for r in items:
        due = r["due_date"].isoformat() if r["due_date"] else "unknown"
        days = str(r["days_left"]) if r["days_left"] is not None else "-"
        flag_txt = ("  [" + "; ".join(r["flags"]) + "]") if r["flags"] else ""
        lines.append(f"{r['state']:<15}{r['asset_id']:<9}{due:<12}{days:>6}  "
                     f"{r['name']} @ {r['location']}{flag_txt}")
    if counts["OVERDUE"]:
        lines.append("Action: stop-use overdue instruments, assess impact on "
                     "measurements taken since the due date, book calibration.")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Calibration due list: overdue / due-soon / OK from a "
                    "measuring-equipment register CSV.")
    p.add_argument("csv", nargs="?", help="register CSV (see --template)")
    p.add_argument("--template", action="store_true", help="print example CSV and exit")
    p.add_argument("--today", help="reference date YYYY-MM-DD (default: today)")
    p.add_argument("--window", type=int, default=30,
                   help="due-soon window in days (default 30)")
    p.add_argument("--out", help="also write action-list CSV (overdue+due-soon)")
    p.add_argument("--json", action="store_true", help="JSON output")
    args = p.parse_args(argv)

    if args.template:
        print(TEMPLATE, end="")
        return 0
    if not args.csv:
        p.error("csv path required (or --template)")
    today = date.fromisoformat(args.today) if args.today else date.today()
    with open(args.csv, encoding="utf-8-sig") as f:
        text = f.read()
    try:
        rows, warnings = load_rows(text, today)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    if not rows:
        print("error: no valid register rows", file=sys.stderr)
        return 2

    items = evaluate(rows, today, args.window)
    if args.json:
        print(json.dumps([{
            "asset_id": r["asset_id"], "name": r["name"], "type": r["type"],
            "location": r["location"], "state": r["state"],
            "due_date": r["due_date"].isoformat() if r["due_date"] else None,
            "days_left": r["days_left"], "cert_no": r["cert_no"],
            "flags": r["flags"],
        } for r in items], ensure_ascii=False, indent=2))
    else:
        print(render(items, today, args.window))
    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["state", "asset_id", "name", "type", "location",
                        "due_date", "days_left", "cert_no", "flags"])
            for r in items:
                if r["state"] in ("OVERDUE", "DUE-SOON"):
                    w.writerow([r["state"], r["asset_id"], r["name"], r["type"],
                                r["location"],
                                r["due_date"].isoformat() if r["due_date"] else "",
                                r["days_left"] if r["days_left"] is not None else "",
                                r["cert_no"], "; ".join(r["flags"])])
    return 0


if __name__ == "__main__":
    sys.exit(main())
