#!/usr/bin/env python3
"""Search thermoforming history CSVs by case / date / machine / film.

When a complaint or a remake arrives, the first question is "what did we
actually run for that case?" -- and the answer sits in months of daily
forming logs whose case ids were typed three different ways
(CASE-000102 / case000102 / CASE_000102). This tool searches any number
of log CSVs at once, normalises ids for matching, tolerates English or
Chinese headers, and summarises the hits (count, result breakdown,
temperature and heating-time ranges) so a process drift is visible, not
just the rows. Read-only.
"""
import argparse, csv, io, re, statistics, sys
from collections import Counter
from datetime import date

ALIASES = {
    "case_id": ["case_id", "case", "model_id", "病例编号", "模型编号", "工单号"],
    "date": ["date", "forming_date", "成型日期", "日期"],
    "machine": ["machine", "machine_id", "机台", "设备"],
    "film": ["film", "film_type", "material", "膜片", "材料"],
    "operator": ["operator", "操作者", "操作员"],
    "temp_c": ["temp_c", "temperature_c", "温度", "成型温度"],
    "heat_s": ["heat_s", "heating_s", "加热时间", "加热秒"],
    "result": ["result", "qc_result", "结果", "判定"],
}
SAMPLE = """case_id,date,machine,film,operator,temp_c,heat_s,result
CASE-000102,2026-12-20,TF-1,TPU-0.75,op-a,168,42,PASS
case000102,2026-12-21,TF-1,TPU-0.75,op-a,171,44,REMAKE
CASE-000103,2026-12-21,TF-2,PETG-1.0,op-b,165,50,PASS
CASE_000104,2026-12-22,TF-1,TPU-0.75,op-b,169,43,PASS
CASE-000105,not-a-date,TF-1,TPU-0.75,op-a,170,43,PASS
CASE-000106,2026-12-23,TF-2,PETG-1.0,op-a,158,38,FAIL
"""

def norm_id(s):
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())

def canonical(row):
    out = {}
    lower = {k.strip().lower(): v for k, v in row.items() if k}
    for field, names in ALIASES.items():
        out[field] = next((lower[n.lower()] for n in names if n.lower() in lower), "")
    return out

def parse_date(s):
    try:
        return date.fromisoformat((s or "").strip()[:10])
    except ValueError:
        return None

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("csv", nargs="*", help="forming-log CSV file(s)")
    p.add_argument("--case", help="case/model id (separators and case ignored)")
    p.add_argument("--from", dest="dfrom", help="start date YYYY-MM-DD")
    p.add_argument("--to", dest="dto", help="end date YYYY-MM-DD")
    p.add_argument("--machine", help="machine id, exact (case-insensitive)")
    p.add_argument("--film", help="film/material substring")
    p.add_argument("--operator", help="operator, exact (case-insensitive)")
    p.add_argument("--result", help="result value, exact (case-insensitive)")
    p.add_argument("--out", help="write matched rows to this CSV")
    p.add_argument("--sample", action="store_true", help="run on built-in synthetic sample")
    a = p.parse_args(argv)
    dfrom, dto = parse_date(a.dfrom) if a.dfrom else None, parse_date(a.dto) if a.dto else None
    if (a.dfrom and not dfrom) or (a.dto and not dto):
        print("error: --from/--to must be YYYY-MM-DD", file=sys.stderr); return 2
    sources = []
    if a.sample:
        sources.append(("<sample>", list(csv.DictReader(io.StringIO(SAMPLE)))))
    for path in a.csv:
        try:
            with open(path, newline="", encoding="utf-8-sig") as f:
                sources.append((path, list(csv.DictReader(f))))
        except OSError as e:
            print(f"error: cannot read {path}: {e}", file=sys.stderr); return 2
    if not sources:
        p.print_help(); return 2

    hits, scanned, bad_dates = [], 0, 0
    for src, rows in sources:
        for raw in rows:
            scanned += 1
            r = canonical(raw)
            d = parse_date(r["date"])
            if r["date"] and d is None:
                bad_dates += 1
            if a.case and norm_id(a.case) not in norm_id(r["case_id"]):
                continue
            if dfrom and (d is None or d < dfrom):
                continue
            if dto and (d is None or d > dto):
                continue
            if a.machine and r["machine"].strip().lower() != a.machine.lower():
                continue
            if a.film and a.film.lower() not in r["film"].lower():
                continue
            if a.operator and r["operator"].strip().lower() != a.operator.lower():
                continue
            if a.result and r["result"].strip().lower() != a.result.lower():
                continue
            hits.append({**r, "source": src})
    hits.sort(key=lambda r: (r["date"], norm_id(r["case_id"])))
    for r in hits:
        print(f"{r['date']} {r['case_id']} {r['machine']} {r['film']} "
              f"{r['temp_c']}C {r['heat_s']}s {r['operator']} {r['result']}")
    print(f"\n{len(hits)} hit(s) of {scanned} row(s) scanned"
          + (f"; {bad_dates} row(s) with unparseable date" if bad_dates else ""))
    if hits:
        res = Counter(r["result"].strip().upper() or "(blank)" for r in hits)
        print("results: " + ", ".join(f"{k}={v}" for k, v in sorted(res.items())))
        for field, unit in (("temp_c", "C"), ("heat_s", "s")):
            vals = [float(r[field]) for r in hits if _isnum(r[field])]
            if vals:
                print(f"{field}: n={len(vals)} mean={statistics.fmean(vals):.1f}{unit} "
                      f"range={min(vals):g}-{max(vals):g}{unit}")
        machines = Counter(r["machine"] or "(blank)" for r in hits)
        print("machines: " + ", ".join(f"{k}={v}" for k, v in sorted(machines.items())))
    if a.out:
        fields = list(ALIASES) + ["source"]
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(hits)
        print(f"wrote {a.out}")
    return 0 if hits else 1

def _isnum(s):
    try:
        float(s); return True
    except (TypeError, ValueError):
        return False

if __name__ == "__main__":
    sys.exit(main())
