#!/usr/bin/env python3
"""Removable denture-base thickness point-measurement statistics.

活动义齿基托厚度测点统计：基托打磨抛光后，腭侧中线、牙槽嵴顶、翼缘
等测点厚度全靠卡尺逐点量、记在本子上。薄了是断裂高风险区（尤其上颌
腭中缝、系带切迹附近），厚了影响舒适、发音与舌空间；但一页手写数字
没人算均值、找最薄点、逐点对规格。本工具按病例+牙弓汇总：测点数、
均值/最小/最大/标准差、最薄测点、低于下限的薄点清单（断裂风险）、
高于上限的厚点清单（舒适/发音），逐弓给出 PASS/WARN/FAIL。
默认规格 1.5-3.0 mm 只是筛查默认值，必须按本实验室规格/处方核对，
可用 --min-mm/--max-mm 改。

Per case+arch statistics for denture-base thickness point measurements
(caliper readings at palate, ridge crest, flange, etc.): count,
mean/min/max/SD, the thinnest point, thin points below the lower limit
(fracture risk) and thick points above the upper limit (comfort/speech),
with a PASS/WARN/FAIL verdict per arch. Default limits 1.5-3.0 mm are
screening defaults only -- always verify against the lab specification
or the prescription, and override with --min-mm/--max-mm.

Pure stdlib. Synthetic example data only.
"""
import argparse
import csv
import statistics
import sys
from collections import defaultdict

SAMPLE = """\
case_id,arch,point,thickness_mm
D-2601,upper,palate_midline,2.42
D-2601,upper,palate_left,2.35
D-2601,upper,palate_right,2.51
D-2601,upper,ridge_left,2.18
D-2601,upper,ridge_right,2.24
D-2601,upper,flange_front,1.86
D-2601,lower,ridge_left,2.05
D-2601,lower,ridge_right,1.97
D-2601,lower,lingual_left,2.31
D-2601,lower,lingual_right,2.28
D-2602,upper,palate_midline,1.32
D-2602,upper,palate_left,1.94
D-2602,upper,palate_right,2.08
D-2602,upper,ridge_left,2.12
D-2602,upper,flange_front,1.71
D-2603,lower,ridge_left,2.44
D-2603,lower,ridge_right,2.39
D-2603,lower,lingual_left,3.42
D-2603,lower,lingual_right,2.66
D-2603,lower,flange_front,2.21
"""

# Accepted arch spellings -> canonical name.
ARCH_ALIASES = {
    "upper": "upper", "u": "upper", "maxillary": "upper", "maxilla": "upper",
    "上颌": "upper", "上": "upper",
    "lower": "lower", "l": "lower", "mandibular": "lower", "mandible": "lower",
    "下颌": "lower", "下": "lower",
}

# Above this a denture-base reading is almost certainly a unit slip
# (cm typed as mm, or the caliper read on the teeth), not a real base.
MAX_PLAUSIBLE_MM = 10.0


def load(path):
    """Read the CSV ('-' for stdin) into a list of stripped dicts."""
    if path == "-":
        rows = list(csv.DictReader(sys.stdin))
    else:
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
    return [{(k or "").strip().lower(): (v or "").strip()
             for k, v in r.items()} for r in rows]


def analyse(rows, min_mm=1.5, max_mm=3.0):
    """Group readings by (case_id, arch) and compute per-arch statistics.

    Thin point: thickness < min_mm (fracture risk) -> arch FAIL.
    Thick point: thickness > max_mm (comfort/speech) -> arch WARN
    unless it also has a thin point. Values exactly on a limit pass.
    Duplicate (case, arch, point) rows keep the first reading and warn;
    invalid rows are warned about and skipped, never silently dropped.
    """
    warnings = []
    groups = defaultdict(list)   # (case_id, arch) -> [{point, mm}, ...]
    seen = set()
    for i, r in enumerate(rows, start=2):  # CSV line no. (header is 1)
        case = r.get("case_id", "")
        point = r.get("point", "")
        arch_raw = r.get("arch", "")
        arch = ARCH_ALIASES.get(arch_raw.lower())
        if not case or not point:
            warnings.append(f"line {i}: skipped, missing case_id or point")
            continue
        if arch is None:
            warnings.append(
                f"line {i}: skipped, invalid arch '{arch_raw}' "
                f"(case {case}, point {point}; use upper/lower)")
            continue
        try:
            mm = float(r.get("thickness_mm", ""))
        except ValueError:
            warnings.append(
                f"line {i}: skipped, thickness_mm "
                f"'{r.get('thickness_mm', '')}' is not a number "
                f"(case {case}, {arch} {point})")
            continue
        if mm <= 0:
            warnings.append(
                f"line {i}: skipped, non-positive thickness {mm:g} mm "
                f"(case {case}, {arch} {point})")
            continue
        if mm > MAX_PLAUSIBLE_MM:
            warnings.append(
                f"line {i}: skipped, implausible thickness {mm:g} mm "
                f"(> {MAX_PLAUSIBLE_MM:g} mm, unit error? "
                f"case {case}, {arch} {point})")
            continue
        key = (case, arch, point)
        if key in seen:
            warnings.append(
                f"line {i}: duplicate point {case} {arch} {point} "
                f"({mm:g} mm) ignored, first reading kept")
            continue
        seen.add(key)
        groups[(case, arch)].append({"point": point, "mm": mm})

    arches = []
    for (case, arch), pts in sorted(groups.items()):
        vals = [p["mm"] for p in pts]
        thin = sorted((p for p in pts if p["mm"] < min_mm),
                      key=lambda p: p["mm"])
        thick = sorted((p for p in pts if p["mm"] > max_mm),
                       key=lambda p: -p["mm"])
        thinnest = min(pts, key=lambda p: p["mm"])
        thickest = max(pts, key=lambda p: p["mm"])
        verdict = "FAIL" if thin else ("WARN" if thick else "PASS")
        arches.append({
            "case_id": case,
            "arch": arch,
            "n": len(pts),
            "mean_mm": round(statistics.fmean(vals), 3),
            "min_mm": thinnest["mm"],
            "max_mm": thickest["mm"],
            # Sample SD; a single point has no spread, report n/a.
            "sd_mm": round(statistics.stdev(vals), 3) if len(vals) > 1 else None,
            "thinnest_point": thinnest["point"],
            "thickest_point": thickest["point"],
            "thin_points": [{"point": p["point"], "mm": p["mm"]} for p in thin],
            "thick_points": [{"point": p["point"], "mm": p["mm"]} for p in thick],
            "verdict": verdict,
        })

    cases = {a["case_id"] for a in arches}
    fail_cases = {a["case_id"] for a in arches if a["verdict"] == "FAIL"}
    warn_cases = ({a["case_id"] for a in arches if a["verdict"] == "WARN"}
                  - fail_cases)
    overall_thinnest = min(arches, key=lambda a: a["min_mm"], default=None)
    return {
        "limits_mm": [min_mm, max_mm],
        "arches": arches,
        "warnings": warnings,
        "summary": {
            "cases": len(cases),
            "arches": len(arches),
            "points": sum(a["n"] for a in arches),
            "pass_cases": len(cases - fail_cases - warn_cases),
            "warn_cases": len(warn_cases),
            "fail_cases": len(fail_cases),
            "thin_points": sum(len(a["thin_points"]) for a in arches),
            "thick_points": sum(len(a["thick_points"]) for a in arches),
            "overall_thinnest": (
                {"case_id": overall_thinnest["case_id"],
                 "arch": overall_thinnest["arch"],
                 "point": overall_thinnest["thinnest_point"],
                 "mm": overall_thinnest["min_mm"]}
                if overall_thinnest else None),
        },
        "any_fail": bool(fail_cases),
    }


def write_out_csv(path, rep):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "arch", "n_points", "mean_mm", "min_mm",
                    "max_mm", "sd_mm", "thinnest_point", "thin_points",
                    "thick_points", "verdict"])
        for a in rep["arches"]:
            w.writerow([
                a["case_id"], a["arch"], a["n"], f"{a['mean_mm']:.3f}",
                f"{a['min_mm']:g}", f"{a['max_mm']:g}",
                "" if a["sd_mm"] is None else f"{a['sd_mm']:.3f}",
                a["thinnest_point"],
                ";".join(f"{p['point']}={p['mm']:g}" for p in a["thin_points"]),
                ";".join(f"{p['point']}={p['mm']:g}" for p in a["thick_points"]),
                a["verdict"],
            ])


def print_report(rep, min_mm, max_mm):
    print(f"spec {min_mm:g}-{max_mm:g} mm (screening defaults; verify "
          f"against lab spec / prescription)")
    for a in rep["arches"]:
        sd = "n/a" if a["sd_mm"] is None else f"{a['sd_mm']:.3f}"
        print(f"{a['case_id']} {a['arch']}: {a['n']} points, "
              f"mean {a['mean_mm']:.3f} / min {a['min_mm']:g} / "
              f"max {a['max_mm']:g} / SD {sd} mm, "
              f"thinnest {a['thinnest_point']} ({a['min_mm']:g} mm) "
              f"[{a['verdict']}]")
        for p in a["thin_points"]:
            print(f"  THIN {p['point']} {p['mm']:g} mm "
                  f"(< {min_mm:g} mm, fracture risk)")
        for p in a["thick_points"]:
            print(f"  THICK {p['point']} {p['mm']:g} mm "
                  f"(> {max_mm:g} mm, comfort/speech)")
    s = rep["summary"]
    if s["overall_thinnest"]:
        t = s["overall_thinnest"]
        print(f"overall: {s['cases']} cases, {s['arches']} arches, "
              f"{s['points']} points; PASS {s['pass_cases']} / "
              f"WARN {s['warn_cases']} / FAIL {s['fail_cases']} cases; "
              f"thin points {s['thin_points']}, thick points "
              f"{s['thick_points']}; thinnest overall {t['case_id']} "
              f"{t['arch']} {t['point']} {t['mm']:g} mm")
    else:
        print("overall: no valid measurements")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Removable denture-base thickness statistics: "
                    "per case/arch mean/min/max/SD, thinnest point, "
                    "thin (fracture-risk) and thick (comfort/speech) "
                    "points against a configurable spec.")
    ap.add_argument("csv", nargs="?",
                    help="measurements CSV (case_id,arch,point,"
                         "thickness_mm); '-' reads stdin")
    ap.add_argument("--min-mm", type=float, default=1.5,
                    help="lower spec limit in mm (default 1.5, screening "
                         "default -- verify vs lab spec/prescription)")
    ap.add_argument("--max-mm", type=float, default=3.0,
                    help="upper spec limit in mm (default 3.0, screening "
                         "default -- verify vs lab spec/prescription)")
    ap.add_argument("--out", metavar="CSV",
                    help="also write the per-case/arch summary to this CSV")
    ap.add_argument("--sample", action="store_true",
                    help="print a sample measurements CSV and exit")
    args = ap.parse_args(argv)

    if args.sample:
        sys.stdout.write(SAMPLE)
        return 0
    if not args.csv:
        ap.error("a measurements CSV is required (or use --sample)")
    if args.min_mm <= 0:
        ap.error("--min-mm must be positive")
    if args.min_mm >= args.max_mm:
        ap.error("--min-mm must be below --max-mm")

    try:
        rows = load(args.csv)
    except OSError as e:
        print(f"error: cannot read {args.csv}: {e}", file=sys.stderr)
        return 2
    rep = analyse(rows, args.min_mm, args.max_mm)
    print_report(rep, args.min_mm, args.max_mm)
    for w in rep["warnings"]:
        print(f"warning: {w}", file=sys.stderr)
    if args.out:
        try:
            write_out_csv(args.out, rep)
        except OSError as e:
            print(f"error: cannot write {args.out}: {e}", file=sys.stderr)
            return 2
        print(f"summary written to {args.out}")
    # FAIL = at least one point below the minimum (fracture risk).
    return 1 if rep["any_fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
