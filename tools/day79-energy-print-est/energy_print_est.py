#!/usr/bin/env python3
"""Electricity estimate for dental 3D-printing / thermoforming jobs.

Turns a job list (machine, average power, hours) into kWh and cost per
job, per unit and in total, so energy can be priced into a batch-of-one
quote instead of guessed. Built-in machine powers are labelled rough
defaults - measure your own machines and override per row.
Pure standard library.
"""
import argparse
import csv
import sys

# Rough average draw while working, watts. Screening defaults only:
# nameplate power is a peak, not an average; a plug-in meter on your
# own machine beats every number in this table.
DEFAULT_POWER_W = {
    "resin-printer": 60,     # desktop SLA/MSLA, UV array + motion
    "fdm-printer": 150,      # heated bed + nozzle, PLA/PETG class
    "sls-printer": 2500,     # powder-bed, chamber heaters dominate
    "thermoformer": 1200,    # IR heater cycling over a sheet
    "postcure": 80,          # UV chamber
    "wash": 40,              # alcohol wash station
    "laser-marker": 300,     # fibre laser + extraction
    "dryer": 400,            # filament/resin drying oven
    "scanner": 50,           # desktop dental scanner + PC share
}


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="打印/成型用电粗估：按机台平均功率×时长算每单 kWh 与电费、"
                    "单件分摊与月度推算。 / kWh and cost per print/forming job.")
    p.add_argument("csv_file", nargs="?",
                   help="job list CSV (see README for columns)")
    p.add_argument("--price-per-kwh", type=float, default=0.8,
                   help="electricity price per kWh in your currency (default 0.8)")
    p.add_argument("--jobs-per-month", type=float,
                   help="scale the list to a month: this many repetitions of the list")
    p.add_argument("--csv-out", help="also write per-job results to this CSV")
    p.add_argument("--list-machines", action="store_true",
                   help="print built-in default powers and exit")
    return p.parse_args(argv)


def load(path):
    rows, errors = [], []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        for col in ("job", "machine", "hours"):
            if col not in (reader.fieldnames or []):
                raise SystemExit(f"missing required column: {col}")
        for lineno, row in enumerate(reader, start=2):
            if not any((v or "").strip() for v in row.values()):
                continue
            job = (row.get("job") or "").strip() or f"line{lineno}"
            machine = (row.get("machine") or "").strip().lower()
            try:
                hours = float(row.get("hours") or "")
                idle_hours = float(row.get("idle_hours") or 0)
                qty = float(row.get("quantity") or 1)
                power_raw = (row.get("avg_power_w") or "").strip()
                idle_w_raw = (row.get("idle_power_w") or "").strip()
                power = float(power_raw) if power_raw else None
                idle_w = float(idle_w_raw) if idle_w_raw else None
            except ValueError:
                errors.append(f"line {lineno} ({job}): non-numeric hours/power/quantity")
                continue
            if hours < 0 or idle_hours < 0 or qty <= 0:
                errors.append(f"line {lineno} ({job}): hours/idle_hours must be >= 0, quantity > 0")
                continue
            assumed = False
            if power is None:
                if machine not in DEFAULT_POWER_W:
                    errors.append(
                        f"line {lineno} ({job}): no avg_power_w and machine "
                        f"{machine!r} has no built-in default (see --list-machines)")
                    continue
                power = DEFAULT_POWER_W[machine]
                assumed = True
            if power <= 0:
                errors.append(f"line {lineno} ({job}): avg_power_w must be > 0")
                continue
            if idle_hours and idle_w is None:
                idle_w = power * 0.1  # standby guess, labelled in output
                assumed = True
            kwh = (power * hours + (idle_w or 0) * idle_hours) / 1000.0
            rows.append({"job": job, "machine": machine, "hours": hours,
                         "idle_hours": idle_hours, "power_w": power,
                         "quantity": qty, "kwh": kwh, "assumed": assumed})
    return rows, errors


def main(argv=None):
    args = parse_args(argv)
    if args.list_machines:
        for name, w in sorted(DEFAULT_POWER_W.items()):
            print(f"{name:<16} {w:>6} W  (rough average, measure yours)")
        return 0
    if not args.csv_file:
        print("csv_file is required (or use --list-machines)", file=sys.stderr)
        return 2
    rows, errors = load(args.csv_file)
    for e in errors:
        print(f"WARN {e}", file=sys.stderr)
    if not rows:
        print("no valid rows", file=sys.stderr)
        return 2
    total_kwh = sum(r["kwh"] for r in rows)
    print(f"{'job':<24}{'machine':<16}{'h':>7}{'W':>7}{'kWh':>9}"
          f"{'cost':>9}{'kWh/unit':>10}{'share':>8}")
    for r in rows:
        share = r["kwh"] / total_kwh * 100 if total_kwh else 0
        mark = " *" if r["assumed"] else ""
        flag = "  HIGH-SHARE" if share > 40 else ""
        print(f"{r['job']:<24}{r['machine']:<16}{r['hours']:>7.2f}"
              f"{r['power_w']:>7.0f}{r['kwh']:>9.3f}"
              f"{r['kwh'] * args.price_per_kwh:>9.2f}"
              f"{r['kwh'] / r['quantity']:>10.4f}{share:>7.1f}%{mark}{flag}")
    total_cost = total_kwh * args.price_per_kwh
    units = sum(r["quantity"] for r in rows)
    print(f"\nTOTAL {total_kwh:.3f} kWh, cost {total_cost:.2f} "
          f"at {args.price_per_kwh}/kWh; {units:.0f} unit(s), "
          f"{total_kwh / units:.4f} kWh/unit, {total_cost / units:.2f}/unit")
    if any(r["assumed"] for r in rows):
        print("* power from built-in default or idle=10% guess - "
              "replace with metered values before quoting.")
    if args.jobs_per_month:
        m_kwh = total_kwh * args.jobs_per_month
        print(f"Monthly projection x{args.jobs_per_month:g}: "
              f"{m_kwh:.1f} kWh, cost {m_kwh * args.price_per_kwh:.2f}")
    if args.csv_out:
        with open(args.csv_out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["job", "machine", "hours", "idle_hours", "avg_power_w",
                        "quantity", "kwh", "cost", "kwh_per_unit", "power_assumed"])
            for r in rows:
                w.writerow([r["job"], r["machine"], r["hours"], r["idle_hours"],
                            r["power_w"], r["quantity"], f"{r['kwh']:.4f}",
                            f"{r['kwh'] * args.price_per_kwh:.4f}",
                            f"{r['kwh'] / r['quantity']:.5f}",
                            "yes" if r["assumed"] else "no"])
        print(f"wrote {args.csv_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
