#!/usr/bin/env python3
"""Post-op brace / external-fixation splint size grid from limb circumference.

Sizes a printed or thermoformed brace from a measured circumference:
assigns XS..XXL, computes the print scale factor against the base model
circumference, and flags between-sizes, out-of-range, unit slips and
left/right asymmetry. Default bands are a starting grid for wrist/forearm
style braces -- override with --bands for your own validated sizing.
Screening aid only; final fit is a clinical decision.
"""
import argparse, csv, io, sys
from collections import defaultdict

DEFAULT_BANDS = [  # (size, min_cm inclusive, max_cm exclusive)
    ("XS", 12.0, 15.0), ("S", 15.0, 18.0), ("M", 18.0, 21.0),
    ("L", 21.0, 24.0), ("XL", 24.0, 27.0), ("XXL", 27.0, 30.0),
]
SAMPLE = """case_id,site,side,circumference_cm,length_cm
BR-001,wrist,L,16.4,22.0
BR-001,wrist,R,16.1,22.0
BR-002,forearm,L,20.8,26.5
BR-003,ankle,R,24.6,24.0
BR-004,calf,L,31.5,30.0
BR-005,wrist,L,179,21.0
BR-006,forearm,L,17.9,25.0
BR-006,forearm,R,19.6,25.0
"""

def parse_bands(text):
    bands = []
    for part in text.split(","):
        name, rng = part.split(":")
        lo, hi = rng.split("-")
        bands.append((name.strip(), float(lo), float(hi)))
    bands.sort(key=lambda b: b[1])
    for (n1, _, h1), (n2, l2, _) in zip(bands, bands[1:]):
        if abs(h1 - l2) > 1e-9:
            raise ValueError(f"bands not contiguous: {n1} ends {h1}, {n2} starts {l2}")
    return bands

def assign(circ, bands, base_cm, edge_cm):
    flags = []
    if circ > 60:  # almost certainly mm typed into a cm column
        flags.append("UNIT-SUSPECT(mm?)")
        return "", "", flags
    for name, lo, hi in bands:
        if lo <= circ < hi:
            if min(circ - lo, hi - circ) <= edge_cm:
                flags.append("BETWEEN-SIZES")
            scale = circ / base_cm if base_cm else circ / ((lo + hi) / 2)
            return name, f"{scale:.3f}", flags
    flags.append("OUT-OF-RANGE")
    return "", "", flags

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("csv", nargs="?", help="measurements CSV: case_id,site,side,circumference_cm[,length_cm]")
    p.add_argument("--circumference", type=float, help="single circumference in cm (no CSV)")
    p.add_argument("--bands", help="custom bands, e.g. 'S:14-17,M:17-20,L:20-23'")
    p.add_argument("--base-cm", type=float, default=0,
                   help="base model circumference cm; scale = measured/base (default: band midpoint)")
    p.add_argument("--edge-cm", type=float, default=0.5, help="between-sizes margin (default 0.5)")
    p.add_argument("--asymmetry-cm", type=float, default=1.5, help="left/right diff flag (default 1.5)")
    p.add_argument("--out", help="write result CSV here")
    p.add_argument("--sample", action="store_true", help="run on built-in synthetic sample")
    a = p.parse_args(argv)
    try:
        bands = parse_bands(a.bands) if a.bands else DEFAULT_BANDS
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr); return 2
    if a.circumference is not None:
        rows = [{"case_id": "-", "site": "-", "side": "-", "circumference_cm": a.circumference, "length_cm": ""}]
    elif a.sample:
        rows = list(csv.DictReader(io.StringIO(SAMPLE)))
    elif a.csv:
        try:
            with open(a.csv, newline="", encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
        except OSError as e:
            print(f"error: cannot read {a.csv}: {e}", file=sys.stderr); return 2
    else:
        p.print_help(); return 2
    if not rows or "circumference_cm" not in rows[0]:
        print("error: CSV needs a circumference_cm column", file=sys.stderr); return 2

    out_rows, problems = [], 0
    pairs = defaultdict(dict)
    for r in rows:
        try:
            circ = float(r["circumference_cm"])
        except (TypeError, ValueError):
            circ = float("nan")
        if circ != circ or circ <= 0:
            size, scale, flags = "", "", ["BAD-VALUE"]
        else:
            size, scale, flags = assign(circ, bands, a.base_cm, a.edge_cm)
        key = (r.get("case_id", ""), r.get("site", ""))
        side = (r.get("side") or "").strip().upper()
        if side in ("L", "R") and circ == circ and circ <= 60:
            pairs[key][side] = circ
        out_rows.append({**{k: r.get(k, "") for k in ("case_id", "site", "side", "circumference_cm", "length_cm")},
                         "size": size, "print_scale": scale, "flags": flags})
    for (case, site), sides in pairs.items():
        if len(sides) == 2 and abs(sides["L"] - sides["R"]) > a.asymmetry_cm:
            for r in out_rows:
                if r["case_id"] == case and r["site"] == site:
                    r["flags"].append(f"ASYMMETRY({abs(sides['L']-sides['R']):.1f}cm)")
    for r in out_rows:
        if r["flags"]:
            problems += 1
        print(f"{r['case_id']} {r['site']} {r['side']} circ={r['circumference_cm']}cm "
              f"-> {r['size'] or '??'} scale={r['print_scale'] or '-'}"
              + (f"  [{', '.join(r['flags'])}]" if r["flags"] else ""))
    counts = defaultdict(int)
    for r in out_rows:
        if r["size"]:
            counts[r["size"]] += 1
    print(f"\n{len(out_rows)} measurement(s), sizes: " +
          (", ".join(f"{k}={counts[k]}" for k in sorted(counts)) or "none") +
          f"; {problems} flagged")
    if a.out:
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["case_id", "site", "side", "circumference_cm",
                                              "length_cm", "size", "print_scale", "flags"])
            w.writeheader()
            for r in out_rows:
                w.writerow({**r, "flags": ";".join(r["flags"])})
        print(f"wrote {a.out}")
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main())
