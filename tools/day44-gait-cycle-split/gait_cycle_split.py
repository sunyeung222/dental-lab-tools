#!/usr/bin/env python3
"""Split a plantar-pressure / force time series into gait cycles.

An insole pressure logger exports one long CSV: time vs total load.
Before you can compare cycles (did the orthosis change peak load or
stance time?) you must cut the stream into individual steps. Doing it
by eye in a spreadsheet is slow and inconsistent. This tool finds load
peaks (one per stance), cuts cycles peak-to-peak, and reports per
cycle: duration, cadence, peak load, impulse (load x time integral)
and stance fraction (share of the cycle above a contact threshold).
Cycle-to-cycle variability (CV%) is summarised so an irregular trial
is visible at a glance.

Peak rule (documented, adjustable): a sample is a peak if it is the
maximum within +/- --min-cycle-s/2, exceeds --peak-frac of the global
maximum, and is at least --min-cycle-s after the previous peak.
Screening/design aid only -- not a clinical gait analysis.
Pure standard library. Synthetic example data only.
"""
import argparse, csv, io, json, math, sys

def sample_csv():
    """Synthetic 100 Hz total-load series: 6 steps, ~1.05 s cycle."""
    lines = ["time_s,total_kpa"]
    peaks = [0.55, 1.62, 2.66, 3.74, 4.79, 5.87]
    amps = [318, 331, 309, 340, 326, 315]
    t = 0.0
    while t <= 6.60:
        v = 4.0  # baseline noise floor
        for p, a in zip(peaks, amps):
            v += a * math.exp(-((t - p) ** 2) / (2 * 0.16 ** 2))
        lines.append(f"{t:.2f},{v:.1f}")
        t += 0.01
    return "\n".join(lines) + "\n"

def parse(text, time_col, value_col):
    rows, errors = [], []
    rdr = csv.DictReader(io.StringIO(text))
    fields = [f.strip() for f in (rdr.fieldnames or [])]
    if time_col not in fields or value_col not in fields:
        return [], [f"CSV header must contain {time_col!r} and {value_col!r}, got {rdr.fieldnames}"]
    prev_t = None
    for i, r in enumerate(rdr, start=2):
        try:
            t, v = float(r[time_col]), float(r[value_col])
        except (TypeError, ValueError):
            errors.append(f"line {i}: non-numeric time/value"); continue
        if v < 0:
            errors.append(f"line {i}: negative load {v}"); continue
        if prev_t is not None and t <= prev_t:
            errors.append(f"line {i}: time not strictly increasing ({prev_t} -> {t})"); continue
        prev_t = t
        rows.append((t, v))
    if len(rows) < 10 and not errors:
        errors.append(f"only {len(rows)} samples; need at least 10")
    return rows, errors

def find_peaks(rows, min_cycle_s, peak_frac):
    """Indices of load peaks under the documented rule."""
    if not rows:
        return []
    vmax = max(v for _, v in rows)
    if vmax <= 0:
        return []
    thresh = peak_frac * vmax
    half = min_cycle_s / 2.0
    peaks = []
    for i, (t, v) in enumerate(rows):
        if v < thresh:
            continue
        window = [w for (tt, w) in rows if abs(tt - t) <= half]
        if v < max(window):
            continue
        # prominence: load must actually fall away around the peak,
        # otherwise a flat standing-still series is all "peaks"
        if v - min(window) < 0.25 * vmax:
            continue
        if peaks and t - rows[peaks[-1]][0] < min_cycle_s:
            # keep the higher of two too-close peaks
            if v > rows[peaks[-1]][1]:
                peaks[-1] = i
            continue
        peaks.append(i)
    return peaks

def split_cycles(rows, min_cycle_s=0.6, peak_frac=0.5, contact_frac=0.1):
    peaks = find_peaks(rows, min_cycle_s, peak_frac)
    warnings = []
    if len(peaks) < 2:
        return {"peaks": len(peaks), "cycles": [], "warnings":
                [f"only {len(peaks)} load peak(s) found; cannot form a cycle "
                 f"(check units, --peak-frac, or whether the trial has steps)"]}
    vmax = max(v for _, v in rows)
    contact = contact_frac * vmax
    cycles = []
    for k in range(len(peaks) - 1):
        a, b = peaks[k], peaks[k + 1]
        seg = rows[a:b + 1]
        dur = seg[-1][0] - seg[0][0]
        impulse = sum((seg[j][1] + seg[j + 1][1]) / 2 * (seg[j + 1][0] - seg[j][0])
                      for j in range(len(seg) - 1))
        above = sum(seg[j + 1][0] - seg[j][0] for j in range(len(seg) - 1)
                    if seg[j][1] >= contact)
        cycles.append({
            "cycle": k + 1,
            "start_s": round(seg[0][0], 3), "end_s": round(seg[-1][0], 3),
            "duration_s": round(dur, 3),
            "cadence_steps_min": round(60.0 / dur, 1) if dur > 0 else None,
            # exclude the closing sample: it is the NEXT cycle's peak
            "peak_load": round(max(v for _, v in seg[:-1]), 1),
            "impulse_load_s": round(impulse, 1),
            "stance_frac": round(above / dur, 3) if dur > 0 else None,
        })
    def cv(key):
        vals = [c[key] for c in cycles if c[key] is not None]
        if len(vals) < 2:
            return None
        mean = sum(vals) / len(vals)
        if mean == 0:
            return None
        sd = math.sqrt(sum((x - mean) ** 2 for x in vals) / (len(vals) - 1))
        return round(sd / mean * 100, 1)
    durs = [c["duration_s"] for c in cycles]
    if max(durs) > 1.5 * min(durs):
        warnings.append("cycle durations vary >1.5x: possible missed/extra peak "
                        "or a pause mid-trial -- inspect before averaging")
    return {"peaks": len(peaks), "cycles": cycles, "warnings": warnings,
            "summary": {"cycles": len(cycles),
                        "mean_duration_s": round(sum(durs) / len(durs), 3),
                        "mean_cadence_steps_min": round(60.0 / (sum(durs) / len(durs)), 1),
                        "duration_cv_pct": cv("duration_s"),
                        "peak_cv_pct": cv("peak_load"),
                        "impulse_cv_pct": cv("impulse_load_s")}}

def main(argv=None):
    ap = argparse.ArgumentParser(description="Split a load time-series CSV into gait cycles (peak-to-peak).")
    ap.add_argument("csv", nargs="?", help="input CSV (omit with --sample)")
    ap.add_argument("--sample", action="store_true", help="print a synthetic example CSV and exit")
    ap.add_argument("--time-col", default="time_s")
    ap.add_argument("--value-col", default="total_kpa")
    ap.add_argument("--min-cycle-s", type=float, default=0.6,
                    help="minimum seconds between peaks (default 0.6; lower for running)")
    ap.add_argument("--peak-frac", type=float, default=0.5,
                    help="peak must exceed this fraction of global max (default 0.5)")
    ap.add_argument("--contact-frac", type=float, default=0.1,
                    help="contact threshold as fraction of global max (default 0.1)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.sample:
        sys.stdout.write(sample_csv()); return 0
    if not args.csv:
        ap.error("give a CSV path or --sample")
    if not (0 < args.peak_frac <= 1 and 0 <= args.contact_frac < 1 and args.min_cycle_s > 0):
        print("error: --peak-frac in (0,1], --contact-frac in [0,1), --min-cycle-s > 0", file=sys.stderr)
        return 2
    try:
        text = open(args.csv, encoding="utf-8-sig").read()
    except OSError as e:
        print(f"error: cannot read {args.csv}: {e}", file=sys.stderr); return 2
    rows, errors = parse(text, args.time_col, args.value_col)
    if errors:
        for e in errors: print(f"error: {e}", file=sys.stderr)
        return 2
    r = split_cycles(rows, args.min_cycle_s, args.peak_frac, args.contact_frac)
    if args.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"samples {len(rows)}  peaks {r['peaks']}  cycles {len(r['cycles'])}")
        print(f"{'cyc':>3} {'start':>7} {'dur_s':>6} {'cadence':>8} {'peak':>7} {'impulse':>8} {'stance':>7}")
        for c in r["cycles"]:
            print(f"{c['cycle']:>3} {c['start_s']:>7} {c['duration_s']:>6} "
                  f"{c['cadence_steps_min']:>8} {c['peak_load']:>7} "
                  f"{c['impulse_load_s']:>8} {c['stance_frac']:>7}")
        if r["cycles"]:
            s = r["summary"]
            print(f"mean duration {s['mean_duration_s']} s  cadence {s['mean_cadence_steps_min']} steps/min  "
                  f"CV% duration {s['duration_cv_pct']} peak {s['peak_cv_pct']} impulse {s['impulse_cv_pct']}")
        for w in r["warnings"]:
            print(f"WARNING {w}")
    return 1 if not r["cycles"] else 0

if __name__ == "__main__":
    sys.exit(main())
