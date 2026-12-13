#!/usr/bin/env python3
"""Foot-scan point cloud -> bounding box + insole blank-size suggestion.

A foot scan exported as CSV points (x,y,z) is where insole jobs quietly go
wrong: the scanner exported inches, the foot lies across the Y axis instead
of X, or the blank is cut to the exact foot outline with no trim margin and
the printed shell comes out short. This tool measures the cloud, sanity-
checks units and orientation, and suggests a blank (毛坯) length x width
with explicit margins, rounded up to a stock increment.

Convention: x = heel->toe length, y = width, z = height, units mm
(--unit inch converts). Pure standard library. Synthetic data only.
"""
import argparse, csv, io, json, math, random, statistics, sys

def sample_csv(n=600, seed=42):
    """Synthetic right-foot-ish cloud: 262 mm long, 98 mm wide, arch raised."""
    rng = random.Random(seed)
    out = io.StringIO(); w = csv.writer(out); w.writerow(["x", "y", "z"])
    for _ in range(n):
        x = rng.uniform(0, 262)
        # width profile: narrow heel, wide forefoot, taper at toes
        t = x / 262
        half = 26 + 30 * math.sin(math.pi * min(t * 1.15, 1)) ** 1.5
        if t > 0.88: half *= max(0.35, 1 - (t - 0.88) * 4)
        y = rng.uniform(-half, half)
        arch = 22 * math.exp(-((x - 110) / 45) ** 2) * max(0.0, 1 - abs(y) / 60)
        z = max(0.0, rng.gauss(2, 1.5)) + arch * rng.uniform(0.4, 1.0)
        w.writerow([f"{x:.2f}", f"{y:.2f}", f"{z:.2f}"])
    return out.getvalue()

def parse(text):
    pts, errors = [], []
    rdr = csv.DictReader(io.StringIO(text))
    if not rdr.fieldnames or not {"x", "y", "z"}.issubset({f.strip().lower() for f in rdr.fieldnames}):
        return [], [f"CSV header must contain x,y,z; got {rdr.fieldnames}"]
    key = {f.strip().lower(): f for f in rdr.fieldnames}
    for i, r in enumerate(rdr, start=2):
        try:
            pts.append(tuple(float(r[key[a]]) for a in "xyz"))
        except (TypeError, ValueError):
            errors.append(f"line {i}: non-numeric coordinate")
            if len(errors) > 5: break
    return pts, errors

def percentile(vals, q):
    s = sorted(vals); k = (len(s) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] if lo == hi else s[lo] + (s[hi] - s[lo]) * (k - lo)

def analyse(pts, unit, margin_len, margin_wid, increment):
    f = 25.4 if unit == "inch" else 1.0
    xs = [p[0] * f for p in pts]; ys = [p[1] * f for p in pts]; zs = [p[2] * f for p in pts]
    # Robust extents (0.5-99.5 pct) so one stray scan point cannot size the blank.
    def ext(v):
        return percentile(v, 0.005), percentile(v, 0.995), min(v), max(v)
    x0, x1, xmin, xmax = ext(xs); y0, y1, ymin, ymax = ext(ys); z0, z1, zmin, zmax = ext(zs)
    length, width, height = x1 - x0, y1 - y0, z1 - z0
    warnings, flags = [], []
    if unit == "mm" and 5 < length < 16:
        flags.append(f"length {length:.1f} looks like INCHES, not mm (x25.4 = {length*25.4:.0f} mm); re-run with --unit inch if so")
    if width > length:
        flags.append(f"width {width:.0f} mm > length {length:.0f} mm: foot probably lies along Y, rotate/swap axes before design")
    if not (180 <= length <= 340):
        warnings.append(f"foot length {length:.0f} mm outside adult screening range 180-340 mm (child foot, partial scan, or wrong units?)")
    if height > 0.6 * length:
        warnings.append(f"height {height:.0f} mm is >60% of length: ankle/leg included in scan, or Z is not up")
    stray = (xmax - xmin) - length
    if stray > 15:
        warnings.append(f"raw X extent exceeds robust extent by {stray:.0f} mm: stray scan points present (blank sized on robust extent)")
    # Arch-zone height: max z in the middle third of length (screening only).
    mid = [z for x, z in zip(xs, zs) if x0 + length / 3 <= x <= x0 + 2 * length / 3]
    arch_h = min(percentile(mid, 0.99) - z0, height) if mid else None
    def blank(v, margin):
        return math.ceil((v + 2 * margin) / increment) * increment
    return {
        "points": len(pts),
        "length_mm": round(length, 1), "width_mm": round(width, 1), "height_mm": round(height, 1),
        "raw_extent_mm": [round(xmax - xmin, 1), round(ymax - ymin, 1), round(zmax - zmin, 1)],
        "arch_zone_height_mm": round(arch_h, 1) if arch_h is not None else None,
        "blank_length_mm": blank(length, margin_len),
        "blank_width_mm": blank(width, margin_wid),
        "margins_mm": {"length_each_end": margin_len, "width_each_side": margin_wid},
        "increment_mm": increment,
        "flags": flags, "warnings": warnings,
    }

def main(argv=None):
    ap = argparse.ArgumentParser(description="Foot-scan point cloud CSV -> bounding box, unit/orientation checks, insole blank size.")
    ap.add_argument("csv", nargs="?", help="point-cloud CSV with x,y,z columns")
    ap.add_argument("--sample", action="store_true", help="print a synthetic foot-scan CSV and exit")
    ap.add_argument("--unit", choices=["mm", "inch"], default="mm")
    ap.add_argument("--margin-length", type=float, default=8.0, help="trim margin each end, mm (default 8)")
    ap.add_argument("--margin-width", type=float, default=6.0, help="trim margin each side, mm (default 6)")
    ap.add_argument("--increment", type=float, default=5.0, help="round blank up to this stock increment, mm (default 5)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.sample:
        print(sample_csv(), end=""); return 0
    if not a.csv:
        ap.error("give a point-cloud CSV or --sample")
    if a.increment <= 0 or a.margin_length < 0 or a.margin_width < 0:
        print("ERROR: increment must be > 0 and margins >= 0", file=sys.stderr); return 2
    try:
        text = open(a.csv, encoding="utf-8-sig").read()
    except OSError as e:
        print(f"ERROR: cannot read {a.csv}: {e}", file=sys.stderr); return 2
    pts, errors = parse(text)
    if errors or len(pts) < 10:
        for e in errors or [f"only {len(pts)} points; need at least 10"]:
            print(f"ERROR: {e}", file=sys.stderr)
        return 2
    r = analyse(pts, a.unit, a.margin_length, a.margin_width, a.increment)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"points: {r['points']}")
        print(f"foot (robust bbox): length {r['length_mm']} mm  width {r['width_mm']} mm  height {r['height_mm']} mm")
        print(f"arch-zone height (screening): {r['arch_zone_height_mm']} mm")
        print(f"blank suggestion: {r['blank_length_mm']} x {r['blank_width_mm']} mm "
              f"(margins {a.margin_length} mm/end, {a.margin_width} mm/side, rounded up to {a.increment} mm)")
        for f in r["flags"]: print(f"FLAG: {f}")
        for w in r["warnings"]: print(f"WARNING: {w}")
    return 1 if r["flags"] else 0

if __name__ == "__main__":
    sys.exit(main())
