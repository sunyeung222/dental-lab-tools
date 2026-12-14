#!/usr/bin/env python3
"""Batch unit conversion for 3D-printed-device QC measurement CSVs.

The same aligner/orthosis measurement arrives in different units from
different sources: film thickness in mil from the supplier datasheet,
mm on the drawing, inches on a US micrometer; plantar pressure in psi
from one plate, kPa from another. Hand-converting in a spreadsheet is
where the classic 25.4x error is born. This tool converts named CSV
columns between units of the same dimension, renames the header to the
new unit, leaves every other column untouched, and refuses
cross-dimension conversions (mm -> kPa) instead of producing nonsense.

Units: length mil/mm/cm/inch/um; pressure psi/kPa/MPa/bar;
force N/lbf/kgf. Factors are exact definitions (1 inch = 25.4 mm,
1 psi = 6.894757293168 kPa). Pure standard library.
"""
import argparse, csv, io, json, sys

# unit -> (dimension, factor to SI base: mm / kPa / N)
UNITS = {
    "mil":  ("length", 0.0254),
    "mm":   ("length", 1.0),
    "cm":   ("length", 10.0),
    "inch": ("length", 25.4),
    "in":   ("length", 25.4),
    "um":   ("length", 0.001),
    "psi":  ("pressure", 6.894757293168),
    "kpa":  ("pressure", 1.0),
    "mpa":  ("pressure", 1000.0),
    "bar":  ("pressure", 100.0),
    "n":    ("force", 1.0),
    "lbf":  ("force", 4.4482216152605),
    "kgf":  ("force", 9.80665),
}
CANON = {"in": "inch", "kpa": "kPa", "mpa": "MPa", "n": "N"}

SAMPLE = """part_id,film_thickness_mil,peak_pressure_psi,trim_force_lbf
ALN-001,30,43.5,2.1
ALN-002,30,41.2,2.0
ALN-003,40,38.9,2.4
ALN-004,40,44.1,2.3
"""

def canon(u):
    return CANON.get(u.lower(), u.lower())

def parse_spec(spec):
    """'film_thickness_mil:mil->mm' -> (column, from_unit, to_unit)."""
    try:
        col, conv = spec.split(":", 1)
        frm, to = conv.split("->", 1)
    except ValueError:
        raise ValueError(f"bad --col spec {spec!r}; want column:from->to, e.g. thickness_mil:mil->mm")
    frm, to = frm.strip().lower(), to.strip().lower()
    for u in (frm, to):
        if u not in UNITS:
            raise ValueError(f"unknown unit {u!r} in {spec!r}; known: {sorted(UNITS)}")
    if UNITS[frm][0] != UNITS[to][0]:
        raise ValueError(f"cross-dimension conversion in {spec!r}: "
                         f"{frm} is {UNITS[frm][0]}, {to} is {UNITS[to][0]} -- refused")
    return col.strip(), frm, to

def convert(text, specs, decimals=4):
    """Returns (out_csv_text, report dict, errors list)."""
    rdr = csv.DictReader(io.StringIO(text))
    if not rdr.fieldnames:
        return "", {}, ["empty CSV / no header"]
    fields = [f.strip() for f in rdr.fieldnames]
    errors = []
    plan = {}
    for spec in specs:
        col, frm, to = parse_spec(spec)
        if col not in fields:
            errors.append(f"column {col!r} not in CSV header {fields}")
            continue
        if col in plan:
            errors.append(f"column {col!r} specified twice")
            continue
        # new header: swap trailing _<from> for _<to>, else append _<to>
        suffix = "_" + frm
        new = col[: -len(suffix)] + "_" + canon(to) if col.lower().endswith(suffix) \
            else col + "_" + canon(to)
        plan[col] = (frm, to, new)
    if errors:
        return "", {}, errors
    out_fields = [plan[f][2] if f in plan else f for f in fields]
    if len(set(out_fields)) != len(out_fields):
        return "", {}, [f"conversion would create duplicate headers {out_fields}"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=out_fields, lineterminator="\n")
    w.writeheader()
    stats = {c: [] for c in plan}
    for i, r in enumerate(rdr, start=2):
        row = {}
        for f in fields:
            val = (r.get(f) or "").strip()
            if f not in plan:
                row[f] = val
                continue
            frm, to, new = plan[f]
            if val == "":
                errors.append(f"line {i}: empty value in converted column {f!r}")
                row[new] = ""
                continue
            try:
                x = float(val)
            except ValueError:
                errors.append(f"line {i}: {f!r} value {val!r} not numeric")
                row[new] = val
                continue
            y = x * UNITS[frm][1] / UNITS[to][1]
            stats[f].append(y)
            row[new] = f"{y:.{decimals}f}".rstrip("0").rstrip(".") if decimals else str(round(y))
        w.writerow(row)
    report = {}
    for col, (frm, to, new) in plan.items():
        vals = stats[col]
        report[col] = {"from": canon(frm), "to": canon(to), "new_column": new,
                       "factor": UNITS[frm][1] / UNITS[to][1],
                       "n": len(vals),
                       "min": round(min(vals), 4) if vals else None,
                       "max": round(max(vals), 4) if vals else None}
    return buf.getvalue(), report, errors

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Convert named CSV columns between units (mil/mm/inch, psi/kPa, lbf/N...).")
    ap.add_argument("csv", nargs="?", help="input CSV (omit with --sample)")
    ap.add_argument("--sample", action="store_true", help="print a synthetic example CSV and exit")
    ap.add_argument("--col", action="append", default=[], metavar="COL:FROM->TO",
                    help="repeatable, e.g. --col film_thickness_mil:mil->mm")
    ap.add_argument("--out", help="write converted CSV here (default: stdout)")
    ap.add_argument("--decimals", type=int, default=4)
    ap.add_argument("--json", action="store_true", help="print conversion report as JSON (CSV still goes to --out/stdout)")
    args = ap.parse_args(argv)
    if args.sample:
        sys.stdout.write(SAMPLE); return 0
    if not args.csv:
        ap.error("give a CSV path or --sample")
    if not args.col:
        print("error: give at least one --col COL:FROM->TO", file=sys.stderr); return 2
    try:
        text = open(args.csv, encoding="utf-8-sig").read()
    except OSError as e:
        print(f"error: cannot read {args.csv}: {e}", file=sys.stderr); return 2
    try:
        out, report, errors = convert(text, args.col, args.decimals)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr); return 2
    if errors and not out:
        for e in errors: print(f"error: {e}", file=sys.stderr)
        return 2
    if args.out:
        open(args.out, "w", encoding="utf-8").write(out)
    else:
        sys.stdout.write(out)
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if args.json:
        print(json.dumps(report, indent=2), file=sys.stderr)
    else:
        for col, r in report.items():
            print(f"# {col} ({r['from']}) -> {r['new_column']} ({r['to']}): "
                  f"x{r['factor']:.6g}, n={r['n']}, range {r['min']}..{r['max']} {r['to']}",
                  file=sys.stderr)
    return 1 if errors else 0

if __name__ == "__main__":
    sys.exit(main())
