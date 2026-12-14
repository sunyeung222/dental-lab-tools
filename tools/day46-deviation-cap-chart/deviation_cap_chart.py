#!/usr/bin/env python3
"""Process capability (Cp/Cpk) from deviation measurements, with honesty guards.

A batch of thermoformed aligners / printed guides gets measured at a
check point: nominal 0.75 mm, tolerance +/-0.10 mm, thirty readings.
"All within tolerance" is not the same as "the process is capable" --
a mean hugging one limit will start failing as soon as the film lot
changes. This tool computes Cp (spread vs tolerance width) and Cpk
(spread + centring), the observed out-of-spec rate, and a text
histogram with spec limits marked, so the shape is visible.

Honesty guards, because small samples lie: n is always printed,
n < 30 raises a warning that Cpk is a rough estimate, zero variance
is refused (it means rounded/copied readings, not a perfect process),
and the normality assumption is stated, not hidden.
Pure standard library. Synthetic example data only.
"""
import argparse, csv, io, json, math, sys

SAMPLE = """part_id,thickness_mm
ALN-001,0.742
ALN-002,0.758
ALN-003,0.731
ALN-004,0.769
ALN-005,0.745
ALN-006,0.752
ALN-007,0.728
ALN-008,0.761
ALN-009,0.749
ALN-010,0.737
ALN-011,0.766
ALN-012,0.744
ALN-013,0.755
ALN-014,0.739
ALN-015,0.772
ALN-016,0.746
ALN-017,0.733
ALN-018,0.758
ALN-019,0.751
ALN-020,0.741
ALN-021,0.764
ALN-022,0.736
ALN-023,0.753
ALN-024,0.748
ALN-025,0.729
ALN-026,0.760
ALN-027,0.743
ALN-028,0.757
ALN-029,0.738
ALN-030,0.750
"""

def parse(text, col):
    vals, errors = [], []
    rdr = csv.DictReader(io.StringIO(text))
    fields = [f.strip() for f in (rdr.fieldnames or [])]
    if col not in fields:
        return [], [f"column {col!r} not in CSV header {rdr.fieldnames}"]
    for i, r in enumerate(rdr, start=2):
        raw = (r.get(col) or "").strip()
        if raw == "":
            errors.append(f"line {i}: empty {col}"); continue
        try:
            vals.append(float(raw))
        except ValueError:
            errors.append(f"line {i}: {col} value {raw!r} not numeric")
    return vals, errors

def capability(vals, lsl, usl):
    """Cp/Cpk with sample SD (n-1). Returns dict; raises ValueError on bad input."""
    n = len(vals)
    if n < 2:
        raise ValueError(f"need at least 2 measurements, got {n}")
    if usl <= lsl:
        raise ValueError(f"USL ({usl}) must exceed LSL ({lsl})")
    mean = sum(vals) / n
    var = sum((x - mean) ** 2 for x in vals) / (n - 1)
    sd = math.sqrt(var)
    if sd == 0:
        raise ValueError("zero variance: all readings identical -- that is rounded "
                         "or copied data, not a capable process; check the gauge/records")
    cp = (usl - lsl) / (6 * sd)
    cpu = (usl - mean) / (3 * sd)
    cpl = (mean - lsl) / (3 * sd)
    cpk = min(cpu, cpl)
    oos = [x for x in vals if x < lsl or x > usl]
    warnings = []
    if n < 30:
        warnings.append(f"n={n} < 30: Cp/Cpk are rough estimates with wide uncertainty; "
                        f"collect more before capability claims")
    if abs(mean - (usl + lsl) / 2) > 0.25 * (usl - lsl) / 2:
        warnings.append("mean is off-centre by >25% of half-tolerance: centring "
                        "the process gains more than tightening spread")
    verdict = ("capable (Cpk >= 1.33)" if cpk >= 1.33 else
               "marginal (1.00 <= Cpk < 1.33)" if cpk >= 1.0 else
               "not capable (Cpk < 1.00)")
    return {"n": n, "mean": round(mean, 4), "sd": round(sd, 4),
            "min": min(vals), "max": max(vals), "lsl": lsl, "usl": usl,
            "cp": round(cp, 3), "cpu": round(cpu, 3), "cpl": round(cpl, 3),
            "cpk": round(cpk, 3), "limiting_side": "upper" if cpu < cpl else "lower",
            "out_of_spec": len(oos), "out_of_spec_pct": round(len(oos) / n * 100, 1),
            "verdict": verdict, "warnings": warnings}

def histogram(vals, lsl, usl, bins=12, width=40):
    lo = min(min(vals), lsl); hi = max(max(vals), usl)
    if hi == lo:
        hi = lo + 1
    step = (hi - lo) / bins
    counts = [0] * bins
    for x in vals:
        counts[min(int((x - lo) / step), bins - 1)] += 1
    peak = max(counts) or 1
    lines = []
    for i, c in enumerate(counts):
        a, b = lo + i * step, lo + (i + 1) * step
        marks = ""
        if a <= lsl < b or (i == 0 and lsl == a): marks += " <- LSL"
        if a < usl <= b: marks += " <- USL"
        bar = "#" * round(c / peak * width)
        lines.append(f"{a:9.4f} |{bar:<{width}} {c}{marks}")
    return "\n".join(lines)

def main(argv=None):
    ap = argparse.ArgumentParser(description="Cp/Cpk process capability from a measurement CSV column.")
    ap.add_argument("csv", nargs="?", help="input CSV (omit with --sample)")
    ap.add_argument("--sample", action="store_true", help="print a synthetic example CSV and exit")
    ap.add_argument("--col", default="thickness_mm", help="measurement column (default thickness_mm)")
    ap.add_argument("--nominal", type=float, help="nominal value, with --tol")
    ap.add_argument("--tol", type=float, help="+/- tolerance around nominal")
    ap.add_argument("--lsl", type=float, help="lower spec limit (alternative to nominal/tol)")
    ap.add_argument("--usl", type=float, help="upper spec limit")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.sample:
        sys.stdout.write(SAMPLE); return 0
    if not args.csv:
        ap.error("give a CSV path or --sample")
    if args.nominal is not None and args.tol is not None:
        lsl, usl = args.nominal - args.tol, args.nominal + args.tol
    elif args.lsl is not None and args.usl is not None:
        lsl, usl = args.lsl, args.usl
    else:
        print("error: give --nominal + --tol, or --lsl + --usl", file=sys.stderr); return 2
    try:
        text = open(args.csv, encoding="utf-8-sig").read()
    except OSError as e:
        print(f"error: cannot read {args.csv}: {e}", file=sys.stderr); return 2
    vals, errors = parse(text, args.col)
    if errors:
        for e in errors: print(f"error: {e}", file=sys.stderr)
        return 2
    try:
        r = capability(vals, lsl, usl)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr); return 2
    if args.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"n={r['n']}  mean={r['mean']}  sd={r['sd']}  range {r['min']}..{r['max']}")
        print(f"spec LSL={lsl}  USL={usl}")
        print(histogram(vals, lsl, usl))
        print(f"Cp={r['cp']}  Cpu={r['cpu']}  Cpl={r['cpl']}  Cpk={r['cpk']} "
              f"(limiting: {r['limiting_side']})")
        print(f"out of spec: {r['out_of_spec']}/{r['n']} ({r['out_of_spec_pct']}%)")
        print(f"verdict: {r['verdict']}  [assumes roughly normal data; n={r['n']}]")
        for w in r["warnings"]:
            print(f"WARNING {w}")
    return 1 if r["cpk"] < 1.0 or r["out_of_spec"] else 0

if __name__ == "__main__":
    sys.exit(main())
