#!/usr/bin/env python3
"""thermoforming-log — Day 07 of dental-lab-tools.

Thermoforming parameter log for clear-aligner production.

Real pain point: every aligner sheet is thermoformed over a printed
model, and the result depends on the exact recipe — machine, film type
and thickness, heating temperature, heating / pressure / cooling time.
When a batch comes out cloudy, under-formed, or with a loose fit, the
first question is always "what parameters did we run?". Paper notes get
lost; a one-command log row per batch keeps the traceability chain
intact for the batch record and for CAPA investigations.

The tool also sanity-checks the recipe against a built-in reference
table of common aligner films. The ranges are starting points taken
from typical supplier guidance — always verify against your film
supplier's datasheet and your machine manual; out-of-range values are
flagged as warnings, never silently accepted.

Usage:
    python3 thermoforming_log.py --machine BIO-ART-01 --film PETG \
        --thickness 0.75 --temp 165 --heat-time 30 --pressure-time 15 \
        --cooling-time 20 --operator "sunyeung222" \
        --cases U2026120401,U2026120402 --out log-2026-12-04.csv
    python3 thermoforming_log.py --template --out template.csv
    python3 thermoforming_log.py --list-films
    python3 thermoforming_log.py ... --append   # add rows to an existing log
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import date
from pathlib import Path

# Reference ranges for common aligner thermoforming films.
# STARTING POINTS ONLY — verify against the film supplier's datasheet
# and the machine manual before production use.
FILMS = {
    "PETG": {
        "thickness_mm": (0.5, 0.75, 1.0, 1.25),
        "temp_c": (150, 190),
        "heat_time_s": (25, 55),
        "pressure_time_s": (10, 30),
        "cooling_time_s": (15, 40),
        "note": "Most common aligner film; clear, easy to form.",
    },
    "TPU": {
        "thickness_mm": (0.5, 0.75, 1.0),
        "temp_c": (140, 175),
        "heat_time_s": (30, 55),
        "pressure_time_s": (10, 30),
        "cooling_time_s": (15, 40),
        "note": "More elastic; watch for over-heating (yellowing).",
    },
    "PC": {
        "thickness_mm": (0.75, 1.0),
        "temp_c": (190, 220),
        "heat_time_s": (45, 70),
        "pressure_time_s": (15, 40),
        "cooling_time_s": (20, 60),
        "note": "Stiffer; needs higher temperature, longer cooling.",
    },
    "PP": {
        "thickness_mm": (0.75, 1.0),
        "temp_c": (160, 190),
        "heat_time_s": (30, 50),
        "pressure_time_s": (10, 25),
        "cooling_time_s": (15, 30),
        "note": "Retainer-type sheets; check clarity after forming.",
    },
}

HEADER = ["date", "machine", "film", "thickness_mm", "temp_c",
          "heat_time_s", "pressure_time_s", "cooling_time_s",
          "operator", "case_ids", "case_count", "result", "notes"]


def check_recipe(film: str, thickness: float, temp: float,
                 heat: float, pressure: float, cooling: float) -> list[str]:
    """Return warning strings for any out-of-reference value."""
    spec = FILMS[film]
    warnings = []
    if thickness not in spec["thickness_mm"]:
        warnings.append(
            f"thickness {thickness:g} mm is not a listed size for {film} "
            f"(listed: {', '.join(str(t) for t in spec['thickness_mm'])} mm)")
    lo, hi = spec["temp_c"]
    if not lo <= temp <= hi:
        warnings.append(f"temperature {temp:g} °C outside reference "
                        f"{lo}–{hi} °C for {film}")
    lo, hi = spec["heat_time_s"]
    if not lo <= heat <= hi:
        warnings.append(f"heat time {heat:g} s outside reference "
                        f"{lo}–{hi} s for {film}")
    lo, hi = spec["pressure_time_s"]
    if not lo <= pressure <= hi:
        warnings.append(f"pressure time {pressure:g} s outside reference "
                        f"{lo}–{hi} s for {film}")
    lo, hi = spec["cooling_time_s"]
    if not lo <= cooling <= hi:
        warnings.append(f"cooling time {cooling:g} s outside reference "
                        f"{lo}–{hi} s for {film}")
    return warnings


def parse_cases(text: str) -> list[str]:
    if text is None:
        return []
    cases = [c.strip() for c in text.replace(";", ",").split(",")]
    cases = [c for c in cases if c]
    if len(cases) != len(set(cases)):
        dupes = sorted({c for c in cases if cases.count(c) > 1})
        raise ValueError(f"duplicate case IDs: {', '.join(dupes)}")
    return cases


def load_cases_csv(path: Path) -> list[str]:
    cases = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.reader(f):
            if not row or not any(c.strip() for c in row):
                continue
            if row[0].strip().lower() in ("case_id", "case", "id"):
                continue
            cases.append(row[0].strip())
    if not cases:
        raise ValueError(f"{path}: no case IDs found")
    if len(cases) != len(set(cases)):
        dupes = sorted({c for c in cases if cases.count(c) > 1})
        raise ValueError(f"duplicate case IDs in {path}: {', '.join(dupes)}")
    return cases


def write_template(path: Path) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerow(["2026-12-04", "PRESS-01", "PETG", "0.75", "165",
                    "30", "15", "20", "Operator", "U2026120401", "1",
                    "OK", "example row — replace before use"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Log one thermoforming batch (machine / film / "
                    "temperature / times / cases) to a CSV batch record.")
    ap.add_argument("--machine", help="thermoforming machine ID, e.g. PRESS-01")
    ap.add_argument("--film", choices=sorted(FILMS),
                    help="film type: " + ", ".join(sorted(FILMS)))
    ap.add_argument("--thickness", type=float, help="film thickness in mm")
    ap.add_argument("--temp", type=float, help="heating temperature in °C")
    ap.add_argument("--heat-time", type=float, dest="heat_time",
                    help="heating time in seconds")
    ap.add_argument("--pressure-time", type=float, dest="pressure_time",
                    help="pressure / vacuum time in seconds")
    ap.add_argument("--cooling-time", type=float, dest="cooling_time",
                    help="cooling time in seconds")
    ap.add_argument("--operator", help="operator name")
    ap.add_argument("--cases",
                    help="comma-separated case IDs, e.g. U2026120401,U2026120402")
    ap.add_argument("--cases-file",
                    help="CSV file with one case ID per row (first column)")
    ap.add_argument("--date", default=None,
                    help="log date YYYY-MM-DD (default: today)")
    ap.add_argument("--result", default="OK",
                    help="batch result: OK / REWORK / SCRAP (default OK)")
    ap.add_argument("--notes", default="", help="free-text notes")
    ap.add_argument("--out", help="log CSV file to write")
    ap.add_argument("--append", action="store_true",
                    help="append to an existing log file instead of "
                         "creating a new one")
    ap.add_argument("--template", action="store_true",
                    help="write an empty log template (with one example row) "
                         "and exit")
    ap.add_argument("--list-films", action="store_true",
                    help="print the built-in film reference table and exit")
    args = ap.parse_args(argv)

    if args.list_films:
        for name in sorted(FILMS):
            s = FILMS[name]
            print(f"{name}: thickness {s['thickness_mm']} mm, "
                  f"temp {s['temp_c'][0]}–{s['temp_c'][1]} °C, "
                  f"heat {s['heat_time_s'][0]}–{s['heat_time_s'][1]} s, "
                  f"pressure {s['pressure_time_s'][0]}–"
                  f"{s['pressure_time_s'][1]} s, "
                  f"cooling {s['cooling_time_s'][0]}–"
                  f"{s['cooling_time_s'][1]} s — {s['note']}")
        print("Reference ranges only — verify against the film supplier's "
              "datasheet and the machine manual.")
        return 0

    if args.template:
        if not args.out:
            print("error: --template needs --out <file>", file=sys.stderr)
            return 2
        write_template(Path(args.out))
        print(f"template written to {args.out}")
        return 0

    missing = [f"--{n}" for n, v in (
        ("machine", args.machine), ("film", args.film),
        ("thickness", args.thickness), ("temp", args.temp),
        ("heat-time", args.heat_time),
        ("pressure-time", args.pressure_time),
        ("cooling-time", args.cooling_time),
        ("operator", args.operator), ("out", args.out),
    ) if v is None]
    if missing:
        print(f"error: missing required options: {', '.join(missing)}",
              file=sys.stderr)
        return 2
    if args.result not in ("OK", "REWORK", "SCRAP"):
        print(f"error: --result must be OK, REWORK or SCRAP, "
              f"got {args.result!r}", file=sys.stderr)
        return 2
    try:
        log_date = args.date or date.today().isoformat()
        date.fromisoformat(log_date)
        cases = parse_cases(args.cases)
        if args.cases_file:
            cases += load_cases_csv(Path(args.cases_file))
        if not cases:
            raise ValueError("no cases given: pass --cases or --cases-file")
        if len(cases) != len(set(cases)):
            dupes = sorted({c for c in cases if cases.count(c) > 1})
            raise ValueError(f"duplicate case IDs: {', '.join(dupes)}")
        for name, val in (("thickness", args.thickness), ("temp", args.temp),
                          ("heat-time", args.heat_time),
                          ("pressure-time", args.pressure_time),
                          ("cooling-time", args.cooling_time)):
            if val <= 0:
                raise ValueError(f"{name} must be > 0, got {val:g}")
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    warnings = check_recipe(args.film, args.thickness, args.temp,
                            args.heat_time, args.pressure_time,
                            args.cooling_time)
    out = Path(args.out)
    exists = out.exists()
    if exists and not args.append:
        print(f"error: {out} already exists — pass --append to add rows",
              file=sys.stderr)
        return 2
    with open(out, "a" if args.append else "w",
              encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if not exists or not args.append:
            w.writerow(HEADER)
        w.writerow([log_date, args.machine, args.film,
                    f"{args.thickness:g}", f"{args.temp:g}",
                    f"{args.heat_time:g}", f"{args.pressure_time:g}",
                    f"{args.cooling_time:g}", args.operator,
                    ";".join(cases), len(cases), args.result, args.notes])
    print(f"logged {len(cases)} case(s) to {out}: {args.machine} / "
          f"{args.film} {args.thickness:g} mm @ {args.temp:g} °C, "
          f"heat {args.heat_time:g} s, pressure {args.pressure_time:g} s, "
          f"cooling {args.cooling_time:g} s — {args.result}")
    for warn in warnings:
        print(f"  WARNING: {warn}")
    if warnings:
        print("  (reference ranges only — confirm against the film "
              "supplier's datasheet)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
