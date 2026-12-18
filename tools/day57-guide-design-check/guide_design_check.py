#!/usr/bin/env python3
"""Surgical guide design parameter check from a CSV export.

手术导板设计参数核对：导板打印出来才发现钻针穿不过套筒（套筒内径
小于钻针直径）、套筒太矮导向不足、导板本体太薄一掰就裂或太厚就位
/钻针长度不够、同一导板两个植入位点写了同一个 FDI 牙位、固位方式
写错（牙支持写成黏膜支持，核查口径完全不同）——这些都是设计导出表
里一眼能查、却常靠人眼逐行看漏掉的错误。本工具批量核对：套筒-
钻针间隙、套筒高度、导板厚度、FDI 牙位合法性、同导板牙位重复、
固位方式取值、数值非正；黏膜/骨支持且无固位钉时另给稳定性提醒。

阈值只是可配置的筛查默认值，不是通用标准：不同导板系统（套筒规格、
钻针公差、树脂与打印工艺）的合格区间不同，使用前必须按所用导板
系统的说明书（IFU）/设计规范核对并用参数改成本单位口径。

Batch-check surgical-guide design exports before printing: sleeve bore
vs drill diameter clearance (interference = the drill will not pass;
excess = slop and angular error), sleeve height, guide body thickness,
FDI tooth-site validity, duplicate implant sites within one guide,
retention-type values, and non-positive numbers. Mucosa/bone-supported
guides without fixation pins get a stability reminder.

Thresholds are configurable screening defaults, NOT a universal
standard: sleeve/drill tolerances and resin/process limits differ by
guide system, so verify them against your guide system's IFU / design
specification and pass your own values as flags.

Pure stdlib. Synthetic example data only.
"""
import argparse
import csv
import sys

SAMPLE = """\
guide_id,site_fdi,sleeve_id_mm,drill_mm,sleeve_height_mm,guide_thickness_mm,retention,note
G-2601,36,2.22,2.20,5.0,3.0,tooth,lower left first molar pilot
G-2601,46,2.02,2.20,5.0,3.0,tooth,sleeve bore smaller than drill
G-2602,11,2.45,2.20,3.5,1.6,tooth_pin,sloppy sleeve short and thin
G-2603,26,3.02,3.00,5.0,3.2,mucosa,full-arch mucosa supported no pins
G-2603,26,3.02,3.00,5.0,3.2,mucosa,duplicate site in same guide
"""

RETENTION_TYPES = {
    "tooth", "mucosa", "bone", "pin",
    "tooth_pin", "mucosa_pin", "bone_pin",
}
# FDI: permanent quadrants 1-4 x teeth 1-8; deciduous 5-8 x teeth 1-5.
VALID_FDI = ({q * 10 + t for q in (1, 2, 3, 4) for t in range(1, 9)} |
             {q * 10 + t for q in (5, 6, 7, 8) for t in range(1, 6)})

REQUIRED = ("guide_id", "site_fdi", "sleeve_id_mm", "drill_mm",
            "sleeve_height_mm", "guide_thickness_mm", "retention")


def parse_fdi(text):
    """Return int FDI code from '36' or '3.6', else None."""
    s = text.strip().replace(".", "")
    if len(s) == 2 and s.isdigit():
        return int(s)
    return None


def check_row(row, seen_sites, cfg):
    """Return (status, clearance, issues) for one parsed row.

    row values are already floats for the numeric fields; seen_sites is
    a set of (guide_id, fdi) mutated to flag duplicates within a guide.
    """
    fails, warns = [], []

    for field in ("sleeve_id_mm", "drill_mm", "sleeve_height_mm",
                  "guide_thickness_mm"):
        if row[field] <= 0:
            fails.append(f"{field}={row[field]:g} is not positive")

    clearance = row["sleeve_id_mm"] - row["drill_mm"]
    if row["sleeve_id_mm"] > 0 and row["drill_mm"] > 0:
        if clearance < 0:
            fails.append(
                f"clearance {clearance:+.3f} mm: sleeve bore "
                f"{row['sleeve_id_mm']:g} < drill {row['drill_mm']:g}, "
                "drill will not pass")
        elif clearance < cfg["min_clearance"]:
            fails.append(
                f"clearance {clearance:+.3f} mm below minimum "
                f"{cfg['min_clearance']:g} mm (binding risk)")
        elif clearance > cfg["max_clearance"]:
            warns.append(
                f"clearance {clearance:+.3f} mm above "
                f"{cfg['max_clearance']:g} mm (drill slop / angular error)")

    h = row["sleeve_height_mm"]
    if 0 < h < cfg["min_sleeve_height"]:
        fails.append(
            f"sleeve height {h:g} mm below minimum "
            f"{cfg['min_sleeve_height']:g} mm (poor drill guidance)")
    elif 0 < h < cfg["warn_sleeve_height"]:
        warns.append(
            f"sleeve height {h:g} mm below "
            f"{cfg['warn_sleeve_height']:g} mm (check guidance length)")

    t = row["guide_thickness_mm"]
    if 0 < t < cfg["min_thickness"]:
        fails.append(
            f"guide thickness {t:g} mm below minimum "
            f"{cfg['min_thickness']:g} mm (fracture / flex risk)")
    elif t > cfg["max_thickness"]:
        warns.append(
            f"guide thickness {t:g} mm above "
            f"{cfg['max_thickness']:g} mm (seating / drill-length check)")

    fdi = parse_fdi(row["site_fdi"])
    if fdi is None or fdi not in VALID_FDI:
        fails.append(f"invalid FDI site '{row['site_fdi']}'")
    else:
        key = (row["guide_id"], fdi)
        if key in seen_sites:
            fails.append(
                f"duplicate implant site FDI {fdi} in guide "
                f"{row['guide_id']}")
        seen_sites.add(key)

    retention = row["retention"].strip().lower().replace("-", "_") \
        .replace(" ", "_")
    if retention not in RETENTION_TYPES:
        fails.append(
            f"unknown retention '{row['retention']}' (expected one of "
            + "/".join(sorted(RETENTION_TYPES)) + ")")
    elif (cfg["fixation_warn"] and retention in ("mucosa", "bone")):
        warns.append(
            f"{retention}-supported guide without fixation pins "
            "(check stability / fixation plan)")

    status = "FAIL" if fails else ("WARN" if warns else "OK")
    return status, clearance, fails + warns


def load_rows(path):
    """Yield (lineno, row-dict) or (lineno, error-string) per data row."""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError("empty file: no header row")
        missing = [c for c in REQUIRED if c not in reader.fieldnames]
        if missing:
            raise ValueError("missing column(s): " + ", ".join(missing))
        for lineno, raw in enumerate(reader, start=2):
            row = {c: (raw.get(c) or "").strip() for c in REQUIRED}
            row["note"] = (raw.get("note") or "").strip()
            if not any(row.values()):
                continue
            if not row["guide_id"]:
                yield lineno, "empty guide_id"
                continue
            bad = None
            for field in ("sleeve_id_mm", "drill_mm", "sleeve_height_mm",
                          "guide_thickness_mm"):
                try:
                    row[field] = float(row[field])
                except ValueError:
                    bad = f"{field}='{row[field]}' is not a number"
                    break
            yield lineno, bad if bad else row


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Check surgical guide design parameters "
                    "(sleeve/drill clearance, sleeve height, guide "
                    "thickness, FDI sites, retention) from a CSV. "
                    "Thresholds are screening defaults - verify "
                    "against your guide system IFU/design spec.")
    p.add_argument("csv", nargs="?",
                   help="input CSV: guide_id,site_fdi,sleeve_id_mm,"
                        "drill_mm,sleeve_height_mm,guide_thickness_mm,"
                        "retention[,note]")
    p.add_argument("--sample", action="store_true",
                   help="print a sample CSV and exit")
    p.add_argument("--out", metavar="CSV",
                   help="also write per-site results to this CSV")
    p.add_argument("--min-clearance", type=float, default=0.02,
                   help="minimum sleeve-drill clearance mm, FAIL below "
                        "(default 0.02)")
    p.add_argument("--max-clearance", type=float, default=0.15,
                   help="clearance mm above which WARN slop "
                        "(default 0.15)")
    p.add_argument("--min-sleeve-height", type=float, default=4.0,
                   help="minimum sleeve height mm, FAIL below "
                        "(default 4.0)")
    p.add_argument("--warn-sleeve-height", type=float, default=5.0,
                   help="sleeve height mm below which WARN (default 5.0)")
    p.add_argument("--min-thickness", type=float, default=2.0,
                   help="minimum guide thickness mm, FAIL below "
                        "(default 2.0)")
    p.add_argument("--max-thickness", type=float, default=5.0,
                   help="guide thickness mm above which WARN "
                        "(default 5.0)")
    p.add_argument("--no-fixation-warn", action="store_true",
                   help="do not warn on mucosa/bone guides without pins")
    args = p.parse_args(argv)

    if args.sample:
        sys.stdout.write(SAMPLE)
        return 0
    if not args.csv:
        p.error("give an input CSV (or --sample)")

    cfg = {
        "min_clearance": args.min_clearance,
        "max_clearance": args.max_clearance,
        "min_sleeve_height": args.min_sleeve_height,
        "warn_sleeve_height": args.warn_sleeve_height,
        "min_thickness": args.min_thickness,
        "max_thickness": args.max_thickness,
        "fixation_warn": not args.no_fixation_warn,
    }

    try:
        rows = list(load_rows(args.csv))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    seen_sites = set()
    results, skipped = [], 0
    for lineno, item in rows:
        if isinstance(item, str):
            print(f"warning: line {lineno} skipped: {item}",
                  file=sys.stderr)
            skipped += 1
            continue
        status, clearance, issues = check_row(item, seen_sites, cfg)
        results.append((item, status, clearance, issues))

    print(f"screening defaults: clearance {cfg['min_clearance']:g}-"
          f"{cfg['max_clearance']:g} mm, sleeve height >= "
          f"{cfg['min_sleeve_height']:g} mm, guide thickness "
          f"{cfg['min_thickness']:g}-{cfg['max_thickness']:g} mm "
          "(verify against guide system IFU)")
    for row, status, clearance, issues in results:
        line = (f"{status:4s} {row['guide_id']} FDI {row['site_fdi']} "
                f"sleeve {row['sleeve_id_mm']:g}/drill "
                f"{row['drill_mm']:g} clearance {clearance:+.3f} mm "
                f"height {row['sleeve_height_mm']:g} "
                f"thickness {row['guide_thickness_mm']:g} "
                f"{row['retention']}")
        if row["note"]:
            line += f"  {row['note']}"
        print(line)
        for issue in issues:
            print(f"     - {issue}")

    n_fail = sum(1 for _, s, _, _ in results if s == "FAIL")
    n_warn = sum(1 for _, s, _, _ in results if s == "WARN")
    print(f"{len(results)} sites checked, {n_fail} FAIL, {n_warn} WARN, "
          f"{skipped} bad rows skipped")

    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["guide_id", "site_fdi", "sleeve_id_mm",
                        "drill_mm", "clearance_mm", "sleeve_height_mm",
                        "guide_thickness_mm", "retention", "status",
                        "issues", "note"])
            for row, status, clearance, issues in results:
                w.writerow([row["guide_id"], row["site_fdi"],
                            row["sleeve_id_mm"], row["drill_mm"],
                            f"{clearance:.3f}", row["sleeve_height_mm"],
                            row["guide_thickness_mm"], row["retention"],
                            status, "; ".join(issues), row["note"]])
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
