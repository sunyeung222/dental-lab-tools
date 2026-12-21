#!/usr/bin/env python3
"""Print-failure log classifier for dental / medical-device 3D printing.

Reads a failure register CSV (one row per failed build), classifies the
free-text cause (Chinese or English) into a fixed category set, and prints
a Pareto table plus breakdowns by machine, device type and month, with
wasted resin and lost machine time. Repeat failures of the same job and
unclassifiable causes are flagged instead of being silently buried.

Pure standard library. Synthetic example data only.
"""
import argparse
import csv
import sys
from collections import Counter, defaultdict
from datetime import date

# Order matters: first matching category wins, so specific causes come
# before generic ones (e.g. "support detached" is support, not adhesion).
CATEGORIES = [
    ("support", ["支撑", "support", "支柱", "pillar", "raft", "底座脱", "筏"]),
    ("adhesion", ["粘", "脱落", "掉板", "adhesion", "detached from plate",
                  "build plate", "平台", "翘边", "warp", "curl"]),
    ("exposure", ["曝光", "欠固化", "过固化", "exposure", "undercure",
                  "under-cure", "overcure", "over-cure", "光强", "led",
                  "光源", "离型", "peel", "fep", "膜破", "料槽膜"]),
    ("resin", ["树脂", "resin", "过期", "expired", "污染", "contamin",
               "沉淀", "sediment", "混料", "wrong material", "用错料",
               "粘度", "viscosity", "温度低", "cold resin"]),
    ("geometry", ["文件", "模型", "stl", "破面", "non-manifold", "壁厚",
                  "wall too thin", "缩放", "scale", "单位", "unit",
                  "悬垂", "overhang", "切片", "slic"]),
    ("machine", ["电机", "motor", "z轴", "z axis", "丝杆", "lead screw",
                 "限位", "limit switch", "屏幕", "lcd", "故障", "fault",
                 "异响", "卡死", "stall"]),
    ("power", ["断电", "停电", "power", "outage", "电压", "ups"]),
    ("operator", ["操作", "operator", "忘", "forgot", "误", "wrong setting",
                  "参数设错", "未调平", "level", "未清洗", "not cleaned"]),
]

REQUIRED = ("date", "machine", "cause")


def classify(cause):
    text = (cause or "").strip().lower()
    if not text:
        return "unknown"
    for name, keywords in CATEGORIES:
        if any(k.lower() in text for k in keywords):
            return name
    return "unknown"


def parse_rows(path):
    rows, errors = [], []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError("empty CSV (no header row)")
        fields = {f.strip().lower(): f for f in reader.fieldnames if f}
        missing = [c for c in REQUIRED if c not in fields]
        if missing:
            raise ValueError("missing required column(s): " + ", ".join(missing))

        def get(row, name, default=""):
            key = fields.get(name)
            return (row.get(key) or default).strip() if key else default

        for lineno, raw in enumerate(reader, start=2):
            if not any((v or "").strip() for v in raw.values()):
                continue
            dtext = get(raw, "date")
            try:
                d = date.fromisoformat(dtext[:10])
            except ValueError:
                errors.append(f"line {lineno}: bad date {dtext!r}, row skipped")
                continue
            def num(name):
                v = get(raw, name)
                if not v:
                    return 0.0
                try:
                    return float(v)
                except ValueError:
                    errors.append(f"line {lineno}: {name}={v!r} not a number, treated as 0")
                    return 0.0
            cause = get(raw, "cause")
            rows.append({
                "date": d,
                "machine": get(raw, "machine") or "(unspecified)",
                "device_type": get(raw, "device_type") or "(unspecified)",
                "material": get(raw, "material"),
                "job_id": get(raw, "job_id"),
                "cause": cause,
                "category": classify(cause),
                "wasted_resin_ml": num("wasted_resin_ml"),
                "lost_min": num("lost_min"),
            })
    return rows, errors


def pareto(rows):
    counts = Counter(r["category"] for r in rows)
    total = len(rows)
    out, cumulative = [], 0
    for cat, n in counts.most_common():
        cumulative += n
        out.append((cat, n, 100.0 * n / total, 100.0 * cumulative / total))
    return out


def breakdown(rows, key):
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(r)
    result = []
    for name, grp in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        top = Counter(r["category"] for r in grp).most_common(1)[0]
        result.append((name, len(grp), top[0], top[1],
                       sum(r["wasted_resin_ml"] for r in grp),
                       sum(r["lost_min"] for r in grp)))
    return result


def summarise(rows, total_builds=None):
    lines = []
    total = len(rows)
    lines.append(f"failed builds: {total}")
    if total_builds:
        if total_builds < total:
            lines.append(f"WARNING: --total-builds {total_builds} is less than "
                         f"the {total} failures logged; rate not computed")
        else:
            lines.append(f"failure rate: {total}/{total_builds} = "
                         f"{100.0 * total / total_builds:.1f}%")
    lines.append(f"wasted resin: {sum(r['wasted_resin_ml'] for r in rows):.0f} ml; "
                 f"lost machine time: {sum(r['lost_min'] for r in rows):.0f} min "
                 f"({sum(r['lost_min'] for r in rows) / 60:.1f} h)")
    lines.append("")
    lines.append("Pareto by cause category:")
    lines.append(f"  {'category':<12} {'n':>4} {'share':>7} {'cum.':>7}")
    for cat, n, share, cum in pareto(rows):
        lines.append(f"  {cat:<12} {n:>4} {share:>6.1f}% {cum:>6.1f}%")
    for title, key in (("By machine", "machine"), ("By device type", "device_type")):
        lines.append("")
        lines.append(title + ":")
        for name, n, top_cat, top_n, resin, lost in breakdown(rows, key):
            lines.append(f"  {name:<24} n={n:<4} top cause {top_cat} ({top_n})  "
                         f"resin {resin:.0f} ml  lost {lost:.0f} min")
    months = Counter(r["date"].strftime("%Y-%m") for r in rows)
    lines.append("")
    lines.append("By month: " + ", ".join(f"{m}={months[m]}" for m in sorted(months)))

    warnings = []
    unknown = [r for r in rows if r["category"] == "unknown"]
    if unknown:
        examples = "; ".join(sorted({r["cause"] or "(blank)" for r in unknown})[:5])
        warnings.append(f"{len(unknown)} failure(s) unclassified (cause text not "
                        f"recognised) - review wording or extend keywords: {examples}")
    jobs = Counter(r["job_id"] for r in rows if r["job_id"])
    repeats = {j: n for j, n in jobs.items() if n >= 2}
    for job, n in sorted(repeats.items()):
        warnings.append(f"job {job} failed {n} times - stop reprinting blindly, "
                        f"check file/orientation/supports first")
    return lines, warnings


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Classify a 3D-print failure register (CSV) into cause "
                    "categories with a Pareto table, per-machine/device "
                    "breakdowns, wasted resin and lost time.")
    ap.add_argument("csv", help="failure register CSV: date,machine,cause "
                                "[,device_type,material,job_id,"
                                "wasted_resin_ml,lost_min]")
    ap.add_argument("--total-builds", type=int, default=None,
                    help="total builds in the period (for failure rate)")
    args = ap.parse_args(argv)
    try:
        rows, errors = parse_rows(args.csv)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not rows:
        print("error: no valid failure rows", file=sys.stderr)
        return 2
    lines, warnings = summarise(rows, args.total_builds)
    print("\n".join(lines))
    for w in errors + warnings:
        print("WARNING: " + w)
    return 1 if warnings else 0


if __name__ == "__main__":
    sys.exit(main())
