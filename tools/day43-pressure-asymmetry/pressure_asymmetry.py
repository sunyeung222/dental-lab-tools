#!/usr/bin/env python3
"""Left/right plantar-pressure asymmetry index per zone.

A pressure-plate report gives two columns of numbers; the question an
insole/orthosis maker actually asks is "which zones load unevenly, by how
much, and is the whole limb offloading?" Eyeballing L vs R columns misses
that a 30 kPa gap means little at the heel (300 kPa) and a lot under the
toes (60 kPa). This tool computes, per zone, the asymmetry index
AI = (L-R)/mean(L,R)*100% (signed: + = left heavier), each side's share
of total load, and flags zones past screening thresholds.

Screening aid for design discussion only -- not a diagnosis, and thresholds
are adjustable parameters, not clinical cut-offs.
Pure standard library. Synthetic example data only.
"""
import argparse, csv, io, json, sys

SAMPLE = """zone,left_kpa,right_kpa
heel,312,298
midfoot,96,88
metatarsal_1,264,201
metatarsal_2_3,238,232
metatarsal_4_5,176,190
hallux,148,121
toes_2_5,64,58
"""

def parse(text):
    rows, errors = [], []
    rdr = csv.DictReader(io.StringIO(text))
    need = {"zone", "left_kpa", "right_kpa"}
    if not rdr.fieldnames or not need.issubset({f.strip() for f in rdr.fieldnames}):
        return [], [f"CSV header must contain {sorted(need)}, got {rdr.fieldnames}"]
    seen = set()
    for i, r in enumerate(rdr, start=2):
        zone = (r.get("zone") or "").strip()
        if not zone:
            errors.append(f"line {i}: empty zone"); continue
        if zone in seen:
            errors.append(f"line {i}: duplicate zone {zone!r}"); continue
        seen.add(zone)
        try:
            l, rr = float(r["left_kpa"]), float(r["right_kpa"])
        except (TypeError, ValueError):
            errors.append(f"line {i}: left_kpa/right_kpa not numeric"); continue
        if l < 0 or rr < 0:
            errors.append(f"line {i}: negative pressure ({l}, {rr})"); continue
        rows.append({"zone": zone, "left": l, "right": rr})
    return rows, errors

def analyse(rows, warn_pct, flag_pct):
    zones, flags, warnings = [], [], []
    tot_l = sum(r["left"] for r in rows); tot_r = sum(r["right"] for r in rows)
    for r in rows:
        l, rr = r["left"], r["right"]
        mean = (l + rr) / 2
        ai = (l - rr) / mean * 100 if mean > 0 else 0.0
        z = {"zone": r["zone"], "left_kpa": l, "right_kpa": rr,
             "diff_kpa": round(l - rr, 1), "asymmetry_pct": round(ai, 1),
             "heavier": "L" if l > rr else ("R" if rr > l else "=")}
        zones.append(z)
        if mean == 0:
            warnings.append(f"{r['zone']}: both sides 0 kPa (sensor dropout or zone not loaded?)")
        elif abs(ai) >= flag_pct:
            flags.append(f"FLAG {r['zone']}: AI {ai:+.1f}% (L {l:.0f} vs R {rr:.0f} kPa, {z['heavier']} heavier)")
        elif abs(ai) >= warn_pct:
            warnings.append(f"{r['zone']}: AI {ai:+.1f}% (L {l:.0f} vs R {rr:.0f} kPa)")
        if (l == 0) != (rr == 0):
            flags.append(f"FLAG {r['zone']}: one side exactly 0 kPa (L {l:.0f} vs R {rr:.0f}) -- check sensor/contact before trusting AI")
    total_ai = (tot_l - tot_r) / ((tot_l + tot_r) / 2) * 100 if (tot_l + tot_r) > 0 else 0.0
    share_l = tot_l / (tot_l + tot_r) * 100 if (tot_l + tot_r) > 0 else 0.0
    worst = max(zones, key=lambda z: abs(z["asymmetry_pct"]), default=None)
    return {"zones": zones,
            "total_left_kpa": round(tot_l, 1), "total_right_kpa": round(tot_r, 1),
            "load_share_left_pct": round(share_l, 1),
            "load_share_right_pct": round(100 - share_l, 1),
            "overall_asymmetry_pct": round(total_ai, 1),
            "worst_zone": worst["zone"] if worst else None,
            "worst_asymmetry_pct": worst["asymmetry_pct"] if worst else None,
            "flags": flags, "warnings": warnings}

def main(argv=None):
    ap = argparse.ArgumentParser(description="Left/right plantar pressure CSV -> per-zone asymmetry index, load share, screening flags.")
    ap.add_argument("csv", nargs="?", help="input CSV: zone,left_kpa,right_kpa")
    ap.add_argument("--sample", action="store_true", help="print a synthetic sample CSV and exit")
    ap.add_argument("--warn-pct", type=float, default=10.0, help="|AI| warning threshold %% (default 10)")
    ap.add_argument("--flag-pct", type=float, default=20.0, help="|AI| flag threshold %% (default 20)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.sample:
        print(SAMPLE, end=""); return 0
    if not a.csv:
        ap.error("give an input CSV or --sample")
    if not (0 < a.warn_pct < a.flag_pct):
        print("ERROR: need 0 < --warn-pct < --flag-pct", file=sys.stderr); return 2
    try:
        text = open(a.csv, encoding="utf-8-sig").read()
    except OSError as e:
        print(f"ERROR: cannot read {a.csv}: {e}", file=sys.stderr); return 2
    rows, errors = parse(text)
    if errors or not rows:
        for e in errors or ["no data rows"]:
            print(f"ERROR: {e}", file=sys.stderr)
        return 2
    r = analyse(rows, a.warn_pct, a.flag_pct)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"{'zone':<16}{'L kPa':>8}{'R kPa':>8}{'diff':>8}{'AI %':>8}  heavier")
        for z in r["zones"]:
            print(f"{z['zone']:<16}{z['left_kpa']:>8.0f}{z['right_kpa']:>8.0f}"
                  f"{z['diff_kpa']:>+8.0f}{z['asymmetry_pct']:>+8.1f}  {z['heavier']}")
        print(f"load share: L {r['load_share_left_pct']}% / R {r['load_share_right_pct']}%   "
              f"overall AI {r['overall_asymmetry_pct']:+.1f}%   "
              f"worst zone: {r['worst_zone']} ({r['worst_asymmetry_pct']:+.1f}%)")
        for f in r["flags"]: print(f)
        for w in r["warnings"]: print(f"WARNING: {w}")
        print("screening aid only -- not a diagnosis; thresholds are adjustable parameters")
    return 1 if r["flags"] else 0

if __name__ == "__main__":
    sys.exit(main())
