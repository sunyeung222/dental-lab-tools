#!/usr/bin/env python3
"""STL size vs. target size check -- catch scale/unit errors pre-print.

The most expensive silent error in dental/medical 3D printing is a
scale factor: an STL exported in inches opened as millimetres (25.4x
too small), centimetres read as millimetres (10x), a model scaled
110% for thermoforming compensation applied twice, or one axis
stretched by a bad transform.  The part prints fine and is simply
the wrong size -- an aligner model that fits nobody, a surgical
guide that does not seat, an anatomical model that misleads.

Give this tool the STL and the size it *should* be (from the order,
the scan report, or the design spec) and it reports, per axis:
actual size, target, deviation in mm and %, and the ratio
actual/target.  It then names the likely cause when the ratio
matches a classic factor (25.4 / 2.54 / 10 / 100 / 1000 and their
inverses, or a round percentage like 110%), and flags non-uniform
scaling when the axis ratios disagree with each other.

Verdict: PASS within tolerance (default 0.5% or 0.2 mm, whichever is
larger), WARN within 2%, FAIL beyond.  Exit code 1 on FAIL so it can
gate a print queue.  Axis order matters: STL bounding box X/Y/Z is
compared to --target X Y Z as given; if your export swaps axes,
pass the target in the file's axis order.

Supports binary and ASCII STL.  Pure Python standard library.
No company or patient data.
"""

import argparse
import json
import struct
import sys
from pathlib import Path

# Classic scale-error factors: ratio -> explanation.
KNOWN_FACTORS = [
    (25.4, "inches read as millimetres (25.4x too large)"),
    (1 / 25.4, "millimetres read as inches (25.4x too small)"),
    (2.54, "cm/inch confusion (2.54x)"),
    (1 / 2.54, "inch/cm confusion (1/2.54x)"),
    (10.0, "centimetres read as millimetres (10x)"),
    (0.1, "millimetres read as centimetres (0.1x)"),
    (100.0, "metres read as centimetres (100x)"),
    (0.01, "centimetres read as metres (0.01x)"),
    (1000.0, "metres read as millimetres (1000x)"),
    (0.001, "millimetres read as metres (0.001x)"),
]


def stl_bbox(path):
    """Return ((minx,miny,minz),(maxx,maxy,maxz), n_triangles)."""
    data = Path(path).read_bytes()
    verts = []
    if len(data) >= 84:
        (count,) = struct.unpack_from("<I", data, 80)
        if 84 + count * 50 == len(data) and count > 0:
            off = 84
            for _ in range(count):
                vals = struct.unpack_from("<12fH", data, off)
                verts += [(vals[3], vals[4], vals[5]),
                          (vals[6], vals[7], vals[8]),
                          (vals[9], vals[10], vals[11])]
                off += 50
            return _bbox(verts), count
    # ASCII fallback
    text = data.decode("utf-8", errors="replace")
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] == "vertex":
            try:
                verts.append(tuple(float(v) for v in parts[1:4]))
            except ValueError:
                continue
    if not verts:
        raise ValueError(f"no triangles found in {path} "
                         "(not a binary or ASCII STL?)")
    return _bbox(verts), len(verts) // 3


def _bbox(verts):
    lo = tuple(min(v[i] for v in verts) for i in range(3))
    hi = tuple(max(v[i] for v in verts) for i in range(3))
    return lo, hi


def _diagnose(ratio):
    """Name a classic scale factor if the ratio matches one closely."""
    for factor, label in KNOWN_FACTORS:
        if abs(ratio - factor) / factor < 0.01:
            return label
    pct = ratio * 100
    if abs(pct - round(pct)) < 0.2 and round(pct) not in (100,):
        return f"uniform {round(pct)}% scale applied"
    return None


def check_size(actual, target, tol_pct=0.5, tol_mm=0.2, warn_pct=2.0):
    """Compare actual vs target dims (3-tuples, mm). Returns a dict."""
    if any(t <= 0 for t in target):
        raise ValueError(f"target dimensions must be > 0, got {target}")
    if any(a <= 0 for a in actual):
        raise ValueError(f"actual dimensions must be > 0, got {actual}")
    axes = []
    worst = "PASS"
    for name, a, t in zip("XYZ", actual, target):
        dev_mm = a - t
        dev_pct = dev_mm / t * 100.0
        if abs(dev_mm) <= tol_mm or abs(dev_pct) <= tol_pct:
            verdict = "PASS"
        elif abs(dev_pct) <= warn_pct:
            verdict = "WARN"
        else:
            verdict = "FAIL"
        if verdict == "FAIL" or (verdict == "WARN" and worst == "PASS"):
            worst = verdict
        axes.append({
            "axis": name, "actual_mm": round(a, 3),
            "target_mm": round(t, 3), "deviation_mm": round(dev_mm, 3),
            "deviation_pct": round(dev_pct, 3),
            "ratio": round(a / t, 5), "verdict": verdict,
        })
    ratios = [a["ratio"] for a in axes]
    spread = (max(ratios) - min(ratios)) / (sum(ratios) / 3) * 100
    uniform = spread <= max(tol_pct, 0.5)
    diagnosis = None
    if worst != "PASS":
        if uniform:
            diagnosis = _diagnose(sum(ratios) / 3) or \
                "uniform scale error (no classic factor match)"
        else:
            diagnosis = ("non-uniform scaling: axis ratios disagree "
                         f"(spread {spread:.2f}%) -- check for a "
                         "stretched axis or swapped target axes")
    return {
        "actual_mm": [round(a, 3) for a in actual],
        "target_mm": [round(t, 3) for t in target],
        "axes": axes,
        "uniform": uniform,
        "ratio_spread_pct": round(spread, 3),
        "verdict": worst,
        "diagnosis": diagnosis,
    }


def _fmt(name, r, n_tri):
    lines = [f"{name}: {n_tri} triangles, verdict {r['verdict']}"]
    for a in r["axes"]:
        lines.append(
            f"  {a['axis']}: actual {a['actual_mm']} mm vs target "
            f"{a['target_mm']} mm  ({a['deviation_mm']:+} mm, "
            f"{a['deviation_pct']:+}%, ratio {a['ratio']}) {a['verdict']}")
    if r["diagnosis"]:
        lines.append(f"  likely cause: {r['diagnosis']}")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Compare an STL bounding box against its target "
                    "size and diagnose scale/unit errors (25.4x, 10x, "
                    "110%, stretched axis) before printing.")
    p.add_argument("stl", nargs="+", help="STL file(s), binary or ASCII")
    p.add_argument("--target", nargs=3, type=float, required=True,
                   metavar=("X", "Y", "Z"),
                   help="target bounding-box size in mm, in the file's "
                        "axis order")
    p.add_argument("--tol-pct", type=float, default=0.5,
                   help="PASS tolerance in percent (default 0.5)")
    p.add_argument("--tol-mm", type=float, default=0.2,
                   help="PASS tolerance in mm (default 0.2; "
                        "whichever of pct/mm is larger applies)")
    p.add_argument("--warn-pct", type=float, default=2.0,
                   help="WARN band in percent (default 2.0)")
    p.add_argument("--json", action="store_true", help="JSON output")
    a = p.parse_args(argv)

    results, any_fail = [], False
    for f in a.stl:
        try:
            (lo, hi), n_tri = stl_bbox(f)
            actual = tuple(hi[i] - lo[i] for i in range(3))
            r = check_size(actual, tuple(a.target), a.tol_pct,
                           a.tol_mm, a.warn_pct)
        except (OSError, ValueError) as e:
            print(f"ERROR: {f}: {e}", file=sys.stderr)
            return 2
        r = {"file": f, "triangles": n_tri, **r}
        results.append(r)
        any_fail = any_fail or r["verdict"] == "FAIL"
        if not a.json:
            print(_fmt(f, r, n_tri))
    if a.json:
        print(json.dumps(results, indent=2))
    return 1 if any_fail else 0


if __name__ == "__main__":
    sys.exit(main())
