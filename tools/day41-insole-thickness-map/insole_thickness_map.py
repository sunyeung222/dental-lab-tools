#!/usr/bin/env python3
"""Insole zone-thickness table -> heatmap-ready CSV + design sanity checks.

Design intent for a 3D-printed orthotic insole usually lives as a scattered
table (heel 6 mm, arch 4 mm, metatarsal pad 3 mm ...). Before it goes into
CAD/FEBio you want three things: a tidy grid a spreadsheet can colour as a
heatmap, a check that no zone is implausibly thin/thick for printing, and a
warning where neighbouring zones step abruptly (a hard ridge underfoot and
a stress riser in the printed shell).

Input CSV columns: side,zone,thickness_mm
  side: L or R (left/right also accepted)
  zone: one of ZONES below (heel, arch_medial, ...)
Output: summary on stdout; with --out, a heatmap CSV (zone rows in
anatomical heel->toe order, L/R columns, plus normalised 0-1 values).
Pure standard library. Synthetic example data only.
"""
import argparse, csv, io, json, statistics, sys

ZONES = ["heel", "arch_medial", "arch_lateral", "midfoot",
         "metatarsal_1", "metatarsal_2_3", "metatarsal_4_5",
         "toe_1", "toes_2_5"]
# Neighbours whose step a foot (and a printed shell) actually feels.
ADJACENT = [("heel", "arch_medial"), ("heel", "arch_lateral"),
            ("arch_medial", "midfoot"), ("arch_lateral", "midfoot"),
            ("midfoot", "metatarsal_1"), ("midfoot", "metatarsal_2_3"),
            ("midfoot", "metatarsal_4_5"), ("metatarsal_1", "toe_1"),
            ("metatarsal_2_3", "toes_2_5"), ("metatarsal_4_5", "toes_2_5")]

SAMPLE = """side,zone,thickness_mm
L,heel,6.0
L,arch_medial,4.5
L,arch_lateral,3.5
L,midfoot,3.0
L,metatarsal_1,3.2
L,metatarsal_2_3,2.8
L,metatarsal_4_5,2.6
L,toe_1,2.0
L,toes_2_5,1.8
R,heel,6.0
R,arch_medial,5.2
R,arch_lateral,3.5
R,midfoot,3.0
R,metatarsal_1,3.2
R,metatarsal_2_3,3.4
R,metatarsal_4_5,2.6
R,toe_1,2.0
R,toes_2_5,1.8
"""

def norm_side(s):
    s = (s or "").strip().lower()
    if s in ("l", "left"): return "L"
    if s in ("r", "right"): return "R"
    return None

def parse(text):
    rows, errors = {}, []
    rdr = csv.DictReader(io.StringIO(text))
    need = {"side", "zone", "thickness_mm"}
    if not rdr.fieldnames or not need.issubset({f.strip() for f in rdr.fieldnames}):
        return {}, [f"CSV header must contain {sorted(need)}, got {rdr.fieldnames}"]
    for i, r in enumerate(rdr, start=2):
        side, zone = norm_side(r.get("side")), (r.get("zone") or "").strip()
        if side is None:
            errors.append(f"line {i}: bad side {r.get('side')!r} (want L/R)"); continue
        if zone not in ZONES:
            errors.append(f"line {i}: unknown zone {zone!r} (want one of {ZONES})"); continue
        try:
            t = float(r["thickness_mm"])
        except (TypeError, ValueError):
            errors.append(f"line {i}: thickness_mm not a number: {r.get('thickness_mm')!r}"); continue
        if t <= 0:
            errors.append(f"line {i}: thickness must be > 0, got {t}"); continue
        if (side, zone) in rows:
            errors.append(f"line {i}: duplicate {side}/{zone}"); continue
        rows[(side, zone)] = t
    return rows, errors

def analyse(rows, t_min, t_max, step_max, asym_max):
    flags, warnings = [], []
    vals = list(rows.values())
    for (side, zone), t in sorted(rows.items()):
        if t < t_min:
            flags.append(f"THIN {side}/{zone} {t:.2f} mm < {t_min} mm print minimum")
        if t > t_max:
            flags.append(f"THICK {side}/{zone} {t:.2f} mm > {t_max} mm (shoe-fit / stiffness check)")
    for side in ("L", "R"):
        present = [z for z in ZONES if (side, z) in rows]
        if present and len(present) < len(ZONES):
            missing = [z for z in ZONES if (side, z) not in rows]
            warnings.append(f"{side} missing zone(s): {', '.join(missing)}")
        for a, b in ADJACENT:
            if (side, a) in rows and (side, b) in rows:
                step = abs(rows[(side, a)] - rows[(side, b)])
                if step > step_max:
                    warnings.append(f"STEP {side} {a}->{b} {step:.2f} mm > {step_max} mm (ridge / stress riser)")
    asym = {}
    for z in ZONES:
        if ("L", z) in rows and ("R", z) in rows:
            d = rows[("L", z)] - rows[("R", z)]
            asym[z] = round(d, 3)
            if abs(d) > asym_max:
                warnings.append(f"ASYM {z} L-R {d:+.2f} mm > {asym_max} mm (intended correction, or a typo?)")
    stats = {}
    if vals:
        stats = {"n": len(vals), "min_mm": min(vals), "max_mm": max(vals),
                 "mean_mm": round(statistics.fmean(vals), 3),
                 "stdev_mm": round(statistics.pstdev(vals), 3) if len(vals) > 1 else 0.0}
    return {"stats": stats, "flags": flags, "warnings": warnings, "asymmetry_mm": asym}

def heatmap_csv(rows):
    vals = list(rows.values())
    lo, hi = (min(vals), max(vals)) if vals else (0.0, 1.0)
    span = (hi - lo) or 1.0
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["zone", "L_mm", "R_mm", "L_norm_0_1", "R_norm_0_1", "L_minus_R_mm"])
    for z in ZONES:
        l, r = rows.get(("L", z)), rows.get(("R", z))
        if l is None and r is None:
            continue
        w.writerow([z,
                    f"{l:.2f}" if l is not None else "",
                    f"{r:.2f}" if r is not None else "",
                    f"{(l-lo)/span:.3f}" if l is not None else "",
                    f"{(r-lo)/span:.3f}" if r is not None else "",
                    f"{l-r:+.2f}" if l is not None and r is not None else ""])
    return out.getvalue()

def main(argv=None):
    ap = argparse.ArgumentParser(description="Insole zone-thickness table -> heatmap CSV + thin/thick/step/asymmetry checks.")
    ap.add_argument("csv", nargs="?", help="input CSV: side,zone,thickness_mm")
    ap.add_argument("--sample", action="store_true", help="print a synthetic sample CSV and exit")
    ap.add_argument("--out", help="write heatmap CSV here (zone x L/R, mm + 0-1 normalised)")
    ap.add_argument("--min-mm", type=float, default=1.2, help="printable minimum thickness (default 1.2)")
    ap.add_argument("--max-mm", type=float, default=8.0, help="shoe-fit maximum thickness (default 8.0)")
    ap.add_argument("--step-max-mm", type=float, default=2.0, help="max step between adjacent zones (default 2.0)")
    ap.add_argument("--asym-max-mm", type=float, default=0.5, help="max |L-R| per zone before warning (default 0.5)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    a = ap.parse_args(argv)
    if a.sample:
        print(SAMPLE, end=""); return 0
    if not a.csv:
        ap.error("give an input CSV or --sample")
    try:
        text = open(a.csv, encoding="utf-8-sig").read()
    except OSError as e:
        print(f"ERROR: cannot read {a.csv}: {e}", file=sys.stderr); return 2
    rows, errors = parse(text)
    if errors or not rows:
        for e in errors or ["no data rows"]:
            print(f"ERROR: {e}", file=sys.stderr)
        return 2
    res = analyse(rows, a.min_mm, a.max_mm, a.step_max_mm, a.asym_max_mm)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="") as f:
            f.write(heatmap_csv(rows))
    if a.json:
        print(json.dumps({"rows": {f"{s}/{z}": t for (s, z), t in sorted(rows.items())},
                          **res, "heatmap_out": a.out}, indent=2))
    else:
        s = res["stats"]
        print(f"zones: {s['n']}  thickness mm: min {s['min_mm']:.2f}  max {s['max_mm']:.2f}  "
              f"mean {s['mean_mm']:.2f}  sd {s['stdev_mm']:.2f}")
        for z in ZONES:
            l, r = rows.get(("L", z)), rows.get(("R", z))
            if l is None and r is None: continue
            print(f"  {z:<16} L {l if l is None else format(l,'.2f'):>6}  R {r if r is None else format(r,'.2f'):>6}")
        for f in res["flags"]: print(f"FLAG: {f}")
        for w in res["warnings"]: print(f"WARNING: {w}")
        if a.out: print(f"heatmap CSV -> {a.out}")
        print(f"TOTAL: {len(res['flags'])} flag(s), {len(res['warnings'])} warning(s)")
    return 1 if res["flags"] else 0

if __name__ == "__main__":
    sys.exit(main())
