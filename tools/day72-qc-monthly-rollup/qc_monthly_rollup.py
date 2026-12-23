#!/usr/bin/env python3
"""Monthly QC rollup for batch-of-one dental-device production.

Daily QC sheets say how many aligners / guides / insoles were inspected and
why units failed, but the month-end management-review question is different:
is first-pass yield drifting, which defect code drives the loss, and did a
process change actually move the number? Hand-built pivot tables answer that
differently every month and quietly drop rows whose counts do not add up.

This tool reads one row per inspection lot (or per day x device x process),
validates the arithmetic, and rolls it up by month: inspected / passed /
failed, first-pass yield, defect rate in ppm, month-over-month yield change,
a defect-code Pareto, and per-device / per-process breakdowns. Rows that do
not reconcile are named, never silently dropped or "fixed".

月度质检汇总：按月一次合格率、缺陷 ppm、环比、缺陷代码 Pareto 与分器械/
分工序拆分；账目对不上的行逐条点名，不悄悄丢弃。纯标准库。
"""
import argparse
import csv
import datetime
import json
import sys
from collections import Counter, defaultdict

REQUIRED = ["date", "device_type", "process", "inspected", "passed", "failed"]
OPTIONAL = ["defect_code", "defect_count", "reworked"]


def parse_args(argv):
    p = argparse.ArgumentParser(
        description="Roll daily QC inspection rows up by month: first-pass "
                    "yield, defect ppm, month-over-month change, defect Pareto.")
    p.add_argument("csv", nargs="?", help="QC rows CSV (see --template)")
    p.add_argument("--yield-target", type=float, default=98.0,
                   help="first-pass-yield target %% (default %(default)s); "
                        "months below it are flagged")
    p.add_argument("--out", help="write the monthly rollup as CSV to this path")
    p.add_argument("--md", help="write a Markdown month-end report to this path")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON")
    p.add_argument("--template", action="store_true",
                   help="print a synthetic example CSV and exit")
    return p.parse_args(argv)


TEMPLATE = """date,device_type,process,inspected,passed,failed,defect_code,defect_count,reworked
2026-10-06,aligner,thermoforming,120,117,3,edge-roughness,2,2
2026-10-06,aligner,thermoforming,80,79,1,thickness-thin,1,0
2026-10-07,surgical-guide,printing,24,24,0,,0,0
2026-11-03,aligner,thermoforming,150,143,7,edge-roughness,5,4
2026-11-04,aligner,cutting,150,148,2,cut-line-deviation,2,1
2026-11-05,insole,printing,40,39,1,support-scar,1,1
2026-12-01,aligner,thermoforming,160,159,1,edge-roughness,1,1
2026-12-02,splint,printing,30,30,0,,0,0
"""


def _int(row, field, lineno, problems, required=True):
    raw = (row.get(field) or "").strip()
    if raw == "":
        if required:
            problems.append(f"line {lineno}: {field} is empty")
        return None
    try:
        value = int(raw)
    except ValueError:
        problems.append(f"line {lineno}: {field}={raw!r} is not an integer")
        return None
    if value < 0:
        problems.append(f"line {lineno}: {field}={value} is negative")
        return None
    return value


def load(path):
    rows, problems = [], []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        fields = [f.strip() for f in (reader.fieldnames or [])]
        missing = [c for c in REQUIRED if c not in fields]
        if missing:
            raise ValueError(f"missing required column(s): {', '.join(missing)} "
                             f"(run --template for the expected shape)")
        for lineno, raw in enumerate(reader, start=2):
            row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
            if not any(row.values()):
                continue
            try:
                day = datetime.date.fromisoformat(row["date"])
            except ValueError:
                problems.append(f"line {lineno}: date={row['date']!r} is not YYYY-MM-DD")
                continue
            inspected = _int(row, "inspected", lineno, problems)
            passed = _int(row, "passed", lineno, problems)
            failed = _int(row, "failed", lineno, problems)
            defect_count = _int(row, "defect_count", lineno, problems, required=False)
            reworked = _int(row, "reworked", lineno, problems, required=False) or 0
            if None in (inspected, passed, failed):
                continue
            if inspected == 0:
                problems.append(f"line {lineno}: inspected=0 (no units, row kept out of rates)")
                continue
            if passed + failed != inspected:
                problems.append(
                    f"line {lineno}: passed({passed}) + failed({failed}) "
                    f"!= inspected({inspected}) — row excluded from rollup")
                continue
            if defect_count is not None and defect_count > failed:
                problems.append(
                    f"line {lineno}: defect_count({defect_count}) > failed({failed}) "
                    f"for code {row.get('defect_code') or '?'} — count capped in Pareto")
                defect_count = failed
            if reworked > failed:
                problems.append(f"line {lineno}: reworked({reworked}) > failed({failed})")
            rows.append({
                "month": f"{day.year:04d}-{day.month:02d}",
                "device_type": row["device_type"] or "(blank)",
                "process": row["process"] or "(blank)",
                "inspected": inspected, "passed": passed, "failed": failed,
                "defect_code": row.get("defect_code") or "",
                "defect_count": defect_count if defect_count is not None
                                else (failed if row.get("defect_code") else 0),
                "reworked": reworked,
            })
    if not rows and not problems:
        problems.append("no data rows found")
    return rows, problems


def summarise(rows):
    def bucket():
        return {"inspected": 0, "passed": 0, "failed": 0, "reworked": 0}
    months, devices, processes = defaultdict(bucket), defaultdict(bucket), defaultdict(bucket)
    pareto = Counter()
    for r in rows:
        for table, key in ((months, r["month"]), (devices, r["device_type"]),
                           (processes, r["process"])):
            b = table[key]
            for f in ("inspected", "passed", "failed", "reworked"):
                b[f] += r[f]
        if r["defect_code"] and r["defect_count"]:
            pareto[r["defect_code"]] += r["defect_count"]
    return months, devices, processes, pareto


def rate_rows(table):
    out = []
    for key in sorted(table):
        b = table[key]
        fpy = 100.0 * b["passed"] / b["inspected"] if b["inspected"] else None
        ppm = 1_000_000 * b["failed"] / b["inspected"] if b["inspected"] else None
        out.append({"key": key, **b, "fpy_pct": round(fpy, 2) if fpy is not None else None,
                    "defect_ppm": round(ppm) if ppm is not None else None})
    return out


def main(argv=None):
    args = parse_args(argv)
    if args.template:
        sys.stdout.write(TEMPLATE)
        return 0
    if not args.csv:
        print("error: give a QC CSV path (or --template)", file=sys.stderr)
        return 2
    if not 0 < args.yield_target <= 100:
        print("error: --yield-target must be in (0, 100]", file=sys.stderr)
        return 2
    try:
        rows, problems = load(args.csv)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not rows:
        for p in problems:
            print(f"PROBLEM {p}", file=sys.stderr)
        print("error: no usable rows", file=sys.stderr)
        return 2

    months, devices, processes, pareto = summarise(rows)
    month_rows = rate_rows(months)
    prev_fpy = None
    flags = []
    for m in month_rows:
        m["fpy_delta_pp"] = (round(m["fpy_pct"] - prev_fpy, 2)
                             if prev_fpy is not None else None)
        prev_fpy = m["fpy_pct"]
        m["below_target"] = m["fpy_pct"] < args.yield_target
        if m["below_target"]:
            flags.append(f"{m['key']} FPY {m['fpy_pct']:.2f}% below target "
                          f"{args.yield_target:.2f}% ({m['failed']}/{m['inspected']} failed)")
    total_failed = sum(m["failed"] for m in month_rows)
    pareto_rows, cumulative = [], 0
    for code, count in pareto.most_common():
        cumulative += count
        pareto_rows.append({
            "defect_code": code, "count": count,
            "share_pct": round(100.0 * count / total_failed, 1) if total_failed else 0.0,
            "cumulative_pct": round(100.0 * cumulative / total_failed, 1) if total_failed else 0.0})
    uncoded = total_failed - sum(pareto.values())
    if uncoded > 0:
        flags.append(f"{uncoded} failed unit(s) carry no defect_code — Pareto is incomplete")

    result = {"months": month_rows, "by_device": rate_rows(devices),
              "by_process": rate_rows(processes), "pareto": pareto_rows,
              "uncoded_failures": uncoded, "flags": flags, "problems": problems}

    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["month", "inspected", "passed", "failed", "reworked",
                        "fpy_pct", "defect_ppm", "fpy_delta_pp", "below_target"])
            for m in month_rows:
                w.writerow([m["key"], m["inspected"], m["passed"], m["failed"],
                            m["reworked"], m["fpy_pct"], m["defect_ppm"],
                            "" if m["fpy_delta_pp"] is None else m["fpy_delta_pp"],
                            "yes" if m["below_target"] else ""])
    if args.md:
        lines = ["# Monthly QC rollup", "",
                 "| Month | Inspected | Passed | Failed | FPY % | Defect ppm | ΔFPY (pp) |",
                 "|---|---:|---:|---:|---:|---:|---:|"]
        for m in month_rows:
            delta = "—" if m["fpy_delta_pp"] is None else f"{m['fpy_delta_pp']:+.2f}"
            lines.append(f"| {m['key']} | {m['inspected']} | {m['passed']} | {m['failed']} "
                         f"| {m['fpy_pct']:.2f} | {m['defect_ppm']} | {delta} |")
        lines += ["", "## Defect Pareto", "",
                  "| Defect code | Count | Share % | Cumulative % |", "|---|---:|---:|---:|"]
        for p in pareto_rows:
            lines.append(f"| {p['defect_code']} | {p['count']} | {p['share_pct']} "
                         f"| {p['cumulative_pct']} |")
        if flags or problems:
            lines += ["", "## Flags & data problems", ""]
            lines += [f"- FLAG: {f}" for f in flags]
            lines += [f"- PROBLEM: {p}" for p in problems]
        lines += ["", "First-pass yield = passed / inspected. Synthetic/example data only "
                      "unless you fed it real records; keep patient identifiers out."]
        with open(args.md, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{'month':<9}{'insp':>7}{'pass':>7}{'fail':>6}{'FPY%':>9}{'ppm':>9}{'dFPYpp':>9}")
        for m in month_rows:
            delta = "—" if m["fpy_delta_pp"] is None else f"{m['fpy_delta_pp']:+.2f}"
            mark = "  <-- below target" if m["below_target"] else ""
            print(f"{m['key']:<9}{m['inspected']:>7}{m['passed']:>7}{m['failed']:>6}"
                  f"{m['fpy_pct']:>9.2f}{m['defect_ppm']:>9}{delta:>9}{mark}")
        if pareto_rows:
            print("\ndefect Pareto:")
            for p in pareto_rows:
                print(f"  {p['defect_code']:<24}{p['count']:>5}  {p['share_pct']:>5.1f}%"
                      f"  cum {p['cumulative_pct']:.1f}%")
        for f in flags:
            print(f"FLAG {f}")
        for p in problems:
            print(f"PROBLEM {p}")
        if args.out:
            print(f"rollup CSV -> {args.out}")
        if args.md:
            print(f"report -> {args.md}")
    return 1 if (flags or problems) else 0


if __name__ == "__main__":
    sys.exit(main())
