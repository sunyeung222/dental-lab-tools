#!/usr/bin/env python3
"""Pre-print check for preoperative anatomical models.

A printed anatomical model that is the wrong scale, mirrored, or too
thin-walled is worse than no model: it misleads plate bending, screw
length choice and left/right orientation in theatre. The classic causes
are unit mix-ups (inch read as mm = 25.4x, cm read as mm = 0.1x), a
deliberate 1:2 teaching scale that nobody labelled, and hollow models
with walls too thin to survive support removal and powder cleaning.

This tool checks one row per model: measured key dimension vs the
imaging/design reference dimension at the target scale, left/right
labelling, and hollow wall thickness. Exit 1 if any model FAILs.
"""
import argparse, csv, io, sys

SAMPLE = """case_id,anatomy,scale,measured_mm,reference_mm,label_left_right,hollow,wall_mm
CASE-001,mandible,1.0,98.2,98.0,yes,no,
CASE-002,skull,0.5,85.0,170.0,yes,yes,2.0
CASE-003,pelvis,1.0,152.4,6.0,yes,no,
CASE-004,femur,1.0,41.0,410.0,yes,no,
CASE-005,rib cage,1.0,210.0,211.0,no,yes,0.8
CASE-006,vertebra L3,1.0,45.1,45.0,yes,yes,0.9
"""
REQUIRED = ["case_id", "anatomy", "scale", "measured_mm", "reference_mm",
            "label_left_right", "hollow", "wall_mm"]
TRUE_WORDS = {"yes", "y", "true", "1", "left", "right", "l", "r",
              "left+right", "l+r", "both"}


def is_true(v):
    s = (v or "").strip().lower()
    return s in TRUE_WORDS or "left" in s or "right" in s


def unit_hint(factor):
    """Name the classic unit mix-ups when the size factor matches one."""
    for target, hint in [(25.4, "inch/mm unit mix-up suspected (x25.4)"),
                         (1 / 25.4, "mm/inch unit mix-up suspected (x1/25.4)"),
                         (10.0, "decimal/unit mix-up suspected (x10)"),
                         (0.1, "cm/mm unit mix-up suspected (x0.1)")]:
        if abs(factor / target - 1) <= 0.02:
            return hint
    return ""


def check(rows, tol_pct):
    results = []
    for row in rows:
        case = (row.get("case_id") or "?").strip()
        anatomy = (row.get("anatomy") or "").strip()
        fails, warns, notes = [], [], []
        try:
            scale = float(row["scale"])
            measured = float(row["measured_mm"])
            reference = float(row["reference_mm"])
        except (TypeError, ValueError):
            results.append((case, anatomy, None, None, None, "FAIL",
                            ["invalid numeric scale/measured_mm/reference_mm"]))
            continue
        if scale <= 0 or measured <= 0 or reference <= 0:
            results.append((case, anatomy, scale, None, None, "FAIL",
                            ["scale, measured_mm and reference_mm must be > 0"]))
            continue
        ratio = measured / reference
        dev_pct = (ratio / scale - 1) * 100
        if abs(dev_pct) > tol_pct:
            msg = (f"scale deviation {dev_pct:+.1f}% exceeds +/-{tol_pct:g}% "
                   f"(ratio {ratio:.3f} vs target scale {scale:g})")
            hint = unit_hint(ratio / scale) or unit_hint(ratio)
            if hint:
                msg += "; " + hint
            fails.append(msg)
        if not is_true(row.get("label_left_right")):
            fails.append("left/right label missing: mirror-image risk")
        if is_true(row.get("hollow")):
            wall_raw = (row.get("wall_mm") or "").strip()
            try:
                wall = float(wall_raw)
            except ValueError:
                warns.append("hollow model but wall_mm missing/unreadable: "
                             "cannot verify wall thickness")
            else:
                if wall < 1.2:
                    warns.append(f"hollow wall {wall:g} mm < 1.2 mm: "
                                 "fragile / powder-cleaning risk")
        if abs(scale - 1.0) > 1e-9:
            notes.append(f"scale {scale:g}: engrave scale label on the model")
        status = "FAIL" if fails else ("WARN" if warns else "PASS")
        results.append((case, anatomy, scale, ratio, dev_pct, status,
                        fails + warns + notes))
    return results


def main():
    p = argparse.ArgumentParser(
        description="Check preoperative anatomical models before printing/"
                    "release: scale accuracy, left/right label, hollow wall.")
    p.add_argument("--csv", help="input CSV: case_id,anatomy,scale,measured_mm,"
                                 "reference_mm,label_left_right,hollow,wall_mm")
    p.add_argument("--sample", action="store_true",
                   help="check built-in synthetic example")
    p.add_argument("--tol", type=float, default=2.0,
                   help="scale tolerance in percent (default 2 = +/-2%%)")
    p.add_argument("--out", help="write per-case results to this CSV")
    a = p.parse_args()
    if a.sample:
        text = SAMPLE
    elif a.csv:
        try:
            with open(a.csv, newline="", encoding="utf-8-sig") as f:
                text = f.read()
        except OSError as e:
            print(f"error: cannot read {a.csv}: {e}", file=sys.stderr)
            return 2
    else:
        p.print_help()
        return 2
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        print(f"error: CSV missing column(s): {', '.join(missing)}",
              file=sys.stderr)
        return 2
    results = check(list(reader), a.tol)
    counts = {"PASS": 0, "WARN": 0, "FAIL": 0}
    for case, anatomy, scale, ratio, dev, status, msgs in results:
        counts[status] += 1
        head = f"{case} {anatomy}".strip()
        if ratio is not None:
            head += f" scale={scale:g} ratio={ratio:.3f} dev={dev:+.1f}%"
        line = f"{head} {status}"
        if msgs:
            line += " [" + "; ".join(msgs) + "]"
        print(line)
    print(f"summary: {len(results)} cases, {counts['PASS']} PASS, "
          f"{counts['WARN']} WARN, {counts['FAIL']} FAIL")
    if a.out:
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["case_id", "anatomy", "scale", "ratio",
                        "deviation_pct", "status", "notes"])
            for case, anatomy, scale, ratio, dev, status, msgs in results:
                w.writerow([case, anatomy,
                            "" if scale is None else f"{scale:g}",
                            "" if ratio is None else f"{ratio:.4f}",
                            "" if dev is None else f"{dev:+.2f}",
                            status, "; ".join(msgs)])
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
