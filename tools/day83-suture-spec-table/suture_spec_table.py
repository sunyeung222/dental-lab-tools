#!/usr/bin/env python3
"""Surgical suture spec lookup: USP size <-> metric gauge <-> diameter.

USP numbering runs backwards (more zeros = finer) and the same USP size
means a different diameter in collagen/gut than in synthetic material --
the classic picking and incoming-inspection error. This tool prints the
reference table, looks up by USP size, metric gauge or measured diameter
(including the metric-2.5 gap that has no synthetic USP size), and checks
an inventory CSV for USP/metric/diameter mismatches and expired stock.

Diameter limits are the pharmacopoeial average-diameter ranges for
synthetic/non-absorbable sutures; older editions cap 2-0 at 0.339 mm
(current 0.349). Needle lengths are typical pairing ranges only --
always confirm against the manufacturer's label. Reference aid, not a
clinical selection guide.
"""
import argparse, csv, io, re, sys
from datetime import date

# usp, metric, dia_min_mm, dia_max_mm, typical needle length mm, typical field
TABLE = [
    ("11-0", 0.1, 0.010, 0.019, "4-6", "ophthalmic microsurgery"),
    ("10-0", 0.2, 0.020, 0.029, "4-7", "ophthalmic / microvascular"),
    ("9-0",  0.3, 0.030, 0.039, "5-8", "microvascular / nerve"),
    ("8-0",  0.4, 0.040, 0.049, "5-9", "microvascular / fine ophthalmic"),
    ("7-0",  0.5, 0.050, 0.069, "6-10", "fine vascular / plastic"),
    ("6-0",  0.7, 0.070, 0.099, "8-13", "face / eyelid / hand microsurgery"),
    ("5-0",  1.0, 0.100, 0.149, "11-16", "face / neck / hand"),
    ("4-0",  1.5, 0.150, 0.199, "13-19", "hand / scalp / extremity skin"),
    ("3-0",  2.0, 0.200, 0.249, "16-26", "skin trunk / GI / fascia"),
    ("2-0",  3.0, 0.300, 0.349, "19-31", "fascia / ligation / GI"),
    ("0",    3.5, 0.350, 0.399, "26-37", "fascia / muscle"),
    ("1",    4.0, 0.400, 0.499, "31-48", "heavy fascia / orthopaedic"),
    ("2",    5.0, 0.500, 0.599, "37-55", "orthopaedic / very heavy fascia"),
    ("3",    6.0, 0.600, 0.699, "48-65", "heavy orthopaedic"),
    ("5",    7.0, 0.700, 0.799, "55-75", "heavy orthopaedic / sternal"),
    ("6",    8.0, 0.800, 0.899, "65-90", "sternal / heavy orthopaedic"),
    ("7",    9.0, 0.900, 0.999, "75-100", "heavy orthopaedic"),
]
SAMPLE = """sku,usp,metric,diameter_mm,expiry
SUT-001,3-0,2,0.22,2027-06-30
SUT-002,3-0,3,0.32,2027-06-30
SUT-003,5-0,1,0.27,2027-01-31
SUT-004,2-0,3,0.32,2026-01-01
SUT-005,4-0,1.5,0.18,2028-03-31
"""

def norm_usp(s):
    s = (s or "").strip().upper().replace("USP", "").strip().lstrip("#").strip()
    s = s.replace("–", "-").replace("—", "-")
    if s in ("1-0",):  # some labels write USP 0 as 1-0
        return "0"
    return s

def by_usp(usp):
    return next((t for t in TABLE if t[0] == norm_usp(usp)), None)

def by_metric(m):
    return next((t for t in TABLE if abs(t[1] - m) < 1e-9), None)

def by_diameter(d):
    for t in TABLE:
        if t[2] <= d <= t[3]:
            return t, ""
    if 0.250 <= d <= 0.299:
        return None, "metric 2.5 range: no synthetic USP size (between 3-0 and 2-0)"
    return None, "outside tabulated synthetic ranges"

def show(t):
    print(f"USP {t[0]}  metric {t[1]:g}  diameter {t[2]:.3f}-{t[3]:.3f} mm  "
          f"typical needle {t[4]} mm  ({t[5]})")

def check_inventory(rows, today):
    problems = 0
    for r in rows:
        flags = []
        t = by_usp(r.get("usp", ""))
        if t is None:
            flags.append(f"UNKNOWN-USP({r.get('usp','')})")
        else:
            try:
                if abs(float(r["metric"]) - t[1]) > 1e-9:
                    flags.append(f"METRIC-MISMATCH(label {r['metric']}, USP {t[0]} = metric {t[1]:g})")
            except (TypeError, ValueError, KeyError):
                if (r.get("metric") or "").strip():
                    flags.append("METRIC-UNPARSEABLE")
            try:
                d = float(r["diameter_mm"])
                if not (t[2] <= d <= t[3]):
                    hit, note = by_diameter(d)
                    flags.append(f"DIAMETER-OUT-OF-RANGE({d:g}mm not in {t[2]:.3f}-{t[3]:.3f}"
                                 + (f"; fits USP {hit[0]}" if hit else f"; {note}") + ")")
            except (TypeError, ValueError, KeyError):
                pass
        exp = (r.get("expiry") or "").strip()
        if exp:
            try:
                if date.fromisoformat(exp[:10]) < today:
                    flags.append(f"EXPIRED({exp})")
            except ValueError:
                flags.append(f"EXPIRY-UNPARSEABLE({exp})")
        if flags:
            problems += 1
        print(f"{r.get('sku','?')} USP {r.get('usp','?')} metric {r.get('metric','?')} "
              f"d={r.get('diameter_mm','?')}mm exp={exp or '-'}"
              + (f"  [{'; '.join(flags)}]" if flags else "  OK"))
    print(f"\n{len(rows)} item(s), {problems} flagged")
    return 1 if problems else 0

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--usp", help="look up a USP size, e.g. 3-0")
    p.add_argument("--metric", type=float, help="look up a metric gauge, e.g. 2")
    p.add_argument("--diameter", type=float, help="find the size for a diameter in mm")
    p.add_argument("--inventory", help="inventory CSV: sku,usp,metric,diameter_mm,expiry")
    p.add_argument("--today", help="reference date YYYY-MM-DD for expiry (default today)")
    p.add_argument("--sample", action="store_true", help="check built-in synthetic inventory")
    a = p.parse_args(argv)
    today = date.fromisoformat(a.today) if a.today else date.today()
    if a.usp:
        t = by_usp(a.usp)
        if not t:
            print(f"error: unknown USP size {a.usp!r}", file=sys.stderr); return 2
        show(t); return 0
    if a.metric is not None:
        t = by_metric(a.metric)
        if not t:
            note = " (metric 2.5 has no synthetic USP size)" if abs(a.metric - 2.5) < 1e-9 else ""
            print(f"error: no synthetic USP size for metric {a.metric:g}{note}", file=sys.stderr); return 2
        show(t); return 0
    if a.diameter is not None:
        t, note = by_diameter(a.diameter)
        if t:
            show(t); return 0
        print(f"{a.diameter:g} mm: {note}"); return 1
    if a.sample or a.inventory:
        if a.sample:
            rows = list(csv.DictReader(io.StringIO(SAMPLE)))
        else:
            try:
                with open(a.inventory, newline="", encoding="utf-8-sig") as f:
                    rows = list(csv.DictReader(f))
            except OSError as e:
                print(f"error: cannot read {a.inventory}: {e}", file=sys.stderr); return 2
        return check_inventory(rows, today)
    print(f"{'USP':<6}{'metric':<8}{'diameter mm':<16}{'typical needle':<16}typical field")
    for t in TABLE:
        print(f"{t[0]:<6}{t[1]:<8g}{t[2]:.3f}-{t[3]:.3f}   {t[4]+' mm':<16}{t[5]}")
    print("\nNote: synthetic/non-absorbable limits; collagen/gut runs one size "
          "coarser at the same USP number. Older editions cap 2-0 at 0.339 mm.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
