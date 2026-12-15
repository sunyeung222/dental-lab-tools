#!/usr/bin/env python3
"""Risk matrix (severity x probability) generator, ISO 14971 practice style.

Reads a hazard register CSV for a 3D-printed medical device (aligner, guide,
insole, denture, splint, implant...), places each hazard in a 5x5 matrix
before and after risk controls, and lists what is still unacceptable or in
the reduce-as-far-as-possible (ALARP) zone after controls. Hazards with no
control measure recorded, or whose residual risk did not move, are flagged.

Practice/learning口径: the acceptability grid below is an example policy.
A real risk management file must use the manufacturer's own approved
acceptability criteria — this tool does not replace them.
Pure Python standard library. Synthetic example data only.
"""
import argparse
import csv
import json
import sys
from collections import Counter

# Acceptability grid: rows severity 5..1, cols probability 1..5.
# A = acceptable, R = reduce as far as possible (ALARP), U = unacceptable.
GRID = {
    5: "RUUUU",
    4: "RRUUU",
    3: "ARRUU",
    2: "AAARR",
    1: "AAAAR",
}
ZONE_NAMES = {"A": "acceptable", "R": "reduce (ALARP)", "U": "unacceptable"}
SEVERITY_LABELS = {1: "negligible", 2: "minor", 3: "serious", 4: "critical", 5: "catastrophic"}
PROBABILITY_LABELS = {1: "improbable", 2: "remote", 3: "occasional", 4: "probable", 5: "frequent"}

SAMPLE = """id,device,hazard,harm,severity,probability,controls,residual_severity,residual_probability
R-01,aligner,边缘毛刺未去净,牙龈划伤出血,3,4,打磨SOP+出厂边缘检查,3,2
R-02,aligner,热成型减薄过度,矫治力不足延误治疗,3,3,膜厚抽检+成型参数锁定,3,2
R-03,surgical_guide,套筒孔位偏移,种植体位置偏差,4,3,导板设计复核+打印后孔位量测,4,1
R-04,surgical_guide,树脂固化不足残留单体,黏膜刺激过敏,4,2,后固化计时+批次记录,4,1
R-05,insole,足弓支撑过高,足底疼痛步态改变,2,4,试穿反馈+分区厚度上限,2,2
R-06,denture,基托气泡薄弱点,义齿断裂误吞碎片,4,2,注塑压力控制+透光检查,4,1
R-07,splint,咬合面支撑痕,咬合干扰颞下颌不适,2,3,支撑朝向规范+咬合纸检查,2,1
R-08,aligner,上下颌标签贴反,戴错颌延误治疗,3,3,激光打标校验位+包装核对,3,1
R-09,implant_guide,灭菌包装破损,术中污染感染,5,2,包装完整性检查+灭菌指示卡,5,1
R-10,insole,材料批次硬度漂移,支撑力不一致,2,4,,2,4
"""


def zone(severity, probability):
    """Acceptability zone letter for a (severity, probability) pair 1..5."""
    if not (1 <= severity <= 5 and 1 <= probability <= 5):
        raise ValueError(f"severity/probability must be 1..5, got {severity}/{probability}")
    return GRID[severity][probability - 1]


def render_matrix(cells, title):
    """cells: Counter of (severity, probability) -> count. Returns text lines."""
    lines = [title, "        P1        P2        P3        P4        P5"]
    for s in range(5, 0, -1):
        row = []
        for p in range(1, 6):
            n = cells.get((s, p), 0)
            row.append(f"{zone(s, p)}:{n:<7}" if n else f"{zone(s, p)}:.      ")
        lines.append(f"  S{s}  " + " ".join(row))
    return lines


def _int15(value):
    try:
        v = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return v if 1 <= v <= 5 else None


def analyse(rows):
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
        s, p = _int15(row.get("severity")), _int15(row.get("probability"))
        if s is None or p is None:
            warnings.append(f"{rid}: severity/probability must be integers 1..5 "
                            f"(got {row.get('severity')!r}/{row.get('probability')!r}), row skipped")
            continue
        rs = _int15(row.get("residual_severity"))
        rp = _int15(row.get("residual_probability"))
        controls = (row.get("controls") or "").strip()
        if rs is None or rp is None:
            warnings.append(f"{rid}: residual severity/probability missing or invalid; "
                            "residual risk treated as unchanged")
            rs, rp = s, p
        if rs > s:
            warnings.append(f"{rid}: residual severity ({rs}) higher than initial ({s}) — check entry")
        flags = []
        if not controls:
            flags.append("no control measure recorded")
        if (rs, rp) == (s, p) and zone(s, p) != "A":
            flags.append("residual risk unchanged and not acceptable")
        records.append({
            "id": rid, "device": (row.get("device") or "").strip() or "unknown",
            "hazard": (row.get("hazard") or "").strip(),
            "harm": (row.get("harm") or "").strip(),
            "severity": s, "probability": p, "zone": zone(s, p),
            "controls": controls,
            "residual_severity": rs, "residual_probability": rp,
            "residual_zone": zone(rs, rp), "flags": flags,
        })
    report = {
        "total": len(records),
        "initial_zones": dict(Counter(r["zone"] for r in records)),
        "residual_zones": dict(Counter(r["residual_zone"] for r in records)),
        "residual_unacceptable": [r["id"] for r in records if r["residual_zone"] == "U"],
        "residual_alarp": [r["id"] for r in records if r["residual_zone"] == "R"],
        "flagged": {r["id"]: r["flags"] for r in records if r["flags"]},
        "records": records,
    }
    return report, warnings


def print_report(report, warnings):
    init = Counter((r["severity"], r["probability"]) for r in report["records"])
    resid = Counter((r["residual_severity"], r["residual_probability"])
                    for r in report["records"])
    print(f"hazards: {report['total']}")
    print("\n".join(render_matrix(init, "initial risk (before controls)  A=acceptable R=reduce/ALARP U=unacceptable")))
    print("\n".join(render_matrix(resid, "residual risk (after controls)")))
    for label, key in [("initial", "initial_zones"), ("residual", "residual_zones")]:
        z = report[key]
        print(f"{label} zones: " + ", ".join(
            f"{ZONE_NAMES[k]}={z.get(k, 0)}" for k in "ARU"))
    for r in report["records"]:
        if r["residual_zone"] in "RU" or r["flags"]:
            print(f"  {r['id']} [{r['device']}] {r['hazard']} -> {r['harm']}: "
                  f"S{r['severity']}xP{r['probability']}({r['zone']}) -> "
                  f"S{r['residual_severity']}xP{r['residual_probability']}"
                  f"({r['residual_zone']})"
                  + (f"  FLAG: {'; '.join(r['flags'])}" if r["flags"] else ""))
    if report["residual_unacceptable"]:
        print("RESIDUAL UNACCEPTABLE — do not release: "
              + ", ".join(report["residual_unacceptable"]))
    print("note: example acceptability grid (practice口径); use your approved "
          "risk-acceptability criteria for a real risk file.")
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="5x5 severity x probability risk matrix from a hazard CSV "
                    "(id,device,hazard,harm,severity,probability,controls,"
                    "residual_severity,residual_probability), ISO 14971 practice style.")
    p.add_argument("csv", nargs="?", help="hazard register CSV")
    p.add_argument("--sample", action="store_true", help="print a synthetic sample CSV and exit")
    p.add_argument("--matrix-only", action="store_true",
                   help="print the blank acceptability matrix with S/P labels and exit")
    p.add_argument("--json", action="store_true", help="output JSON instead of text")
    args = p.parse_args(argv)

    if args.sample:
        sys.stdout.write(SAMPLE)
        return 0
    if args.matrix_only:
        print("\n".join(render_matrix(Counter(), "acceptability matrix (example policy)")))
        print("severity: " + ", ".join(f"S{k}={v}" for k, v in SEVERITY_LABELS.items()))
        print("probability: " + ", ".join(f"P{k}={v}" for k, v in PROBABILITY_LABELS.items()))
        return 0
    if not args.csv:
        p.error("give a CSV file, --sample or --matrix-only")
    try:
        with open(args.csv, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
    except OSError as exc:
        print(f"error: cannot read {args.csv}: {exc}", file=sys.stderr)
        return 2
    report, warnings = analyse(rows)
    if args.json:
        print(json.dumps({"warnings": warnings, **report}, ensure_ascii=False, indent=2))
    else:
        print_report(report, warnings)
    return 1 if report["residual_unacceptable"] else 0


if __name__ == "__main__":
    sys.exit(main())
