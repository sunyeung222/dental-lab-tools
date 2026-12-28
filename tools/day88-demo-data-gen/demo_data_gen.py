#!/usr/bin/env python3
"""Synthetic demo-data generator for the dental-lab toolbox.

Every tool in this repo ships a --sample, but trying a tool on your
own line needs data shaped like a real shift: several models, a
temperature that ran hot, a lot past expiry, a job that will miss its
courier. This generator writes a small, deterministic, fully
synthetic dataset (no company or patient data) whose files plug
straight into sibling tools:

  forming.csv       -> day64 thermoform-qc-join (first argument)
  thickness.csv     -> day64 thermoform-qc-join (second argument)
  material_lots.csv -> day85 material-expiry-alert --csv
  print_jobs.csv    -> day86 print-queue-planner --csv
  arch_model.stl    -> day01 stl-inspect / day50 stl-printability-batch
  MANIFEST.md       -> what was generated, seed, planted anomalies

Same seed + same base date = byte-identical files, so a demo or a
training exercise is reproducible.
"""
import argparse
import csv
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

POINTS = ["occlusal_L", "occlusal_R", "buccal_L", "buccal_R",
          "incisal", "gingival_L", "gingival_R", "palatal"]


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def gen_forming(rng, models):
    forming, thickness = [], []
    for i in range(1, models + 1):
        mid = f"M-{100 + i}"
        film = rng.choice([("TPU", 0.75), ("TPU", 0.75), ("PETG", 1.0)])
        # Plant one overheated model so the QC join has something to flag.
        temp = 228 if i == 2 else rng.randint(195, 215)
        forming.append([mid, rng.choice(["TF-1", "TF-2"]), film[0],
                        film[1], temp])
        base = film[1] * (0.48 if i == 2 else rng.uniform(0.78, 0.86))
        for pt in POINTS:
            t = base * rng.uniform(0.88, 1.08)
            thickness.append([mid, pt, f"{t:.2f}"])
    return forming, thickness


def gen_lots(rng, base):
    lots = []
    specs = [("TPU film 0.75", "sheets", 120), ("PETG film 1.0", "sheets", 60),
             ("Model resin", "kg", 8), ("Support resin", "kg", 3)]
    for idx, (mat, unit, qty) in enumerate(specs):
        for j in range(2):
            # Plant one expired lot (first TPU lot) for the alert tool.
            expiry = base - timedelta(days=12) if (idx, j) == (0, 0) \
                else base + timedelta(days=rng.randint(20, 300))
            opened = base - timedelta(days=rng.randint(1, 40)) if j == 0 else ""
            lots.append([mat, f"LOT-{idx}{j}-SYN", qty - j * 10, unit,
                         expiry.isoformat(),
                         opened.isoformat() if opened else "",
                         90 if opened else ""])
    return lots


def gen_jobs(rng, models):
    jobs = []
    for i in range(1, models + 1):
        jobs.append([f"J-{100 + i}", rng.choice(["P1", "P2", "any"]),
                     rng.choice([45, 60, 90, 120, 180]),
                     f"{rng.randint(10, 16):02d}:{rng.choice([0, 30]):02d}",
                     rng.choice([1, 2, 3])])
    # Plant one job that cannot make its due time.
    jobs.append(["J-999", "P1", 300, "09:30", 1])
    return jobs


def arch_stl(segments=28):
    """ASCII STL of a U-shaped dental-arch band (synthetic geometry)."""
    r_out, r_in, h = 32.0, 24.0, 14.0
    tris = []

    def pt(r, a, z):
        return (r * math.cos(a), r * math.sin(a), z)

    def quad(a, b, c, d):
        tris.append((a, b, c))
        tris.append((a, c, d))

    for i in range(segments):
        a0 = math.pi * i / segments
        a1 = math.pi * (i + 1) / segments
        quad(pt(r_out, a0, 0), pt(r_out, a1, 0), pt(r_out, a1, h), pt(r_out, a0, h))
        quad(pt(r_in, a1, 0), pt(r_in, a0, 0), pt(r_in, a0, h), pt(r_in, a1, h))
        quad(pt(r_out, a0, h), pt(r_out, a1, h), pt(r_in, a1, h), pt(r_in, a0, h))
        quad(pt(r_out, a1, 0), pt(r_out, a0, 0), pt(r_in, a0, 0), pt(r_in, a1, 0))
    for a, flip in ((0.0, False), (math.pi, True)):
        corners = [pt(r_out, a, 0), pt(r_in, a, 0), pt(r_in, a, h), pt(r_out, a, h)]
        if flip:
            corners.reverse()
        quad(*corners)

    lines = ["solid synthetic_arch"]
    for a, b, c in tris:
        u = [b[k] - a[k] for k in range(3)]
        v = [c[k] - a[k] for k in range(3)]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2],
             u[0] * v[1] - u[1] * v[0]]
        norm = math.sqrt(sum(x * x for x in n)) or 1.0
        lines.append(f" facet normal {n[0]/norm:.6f} {n[1]/norm:.6f} {n[2]/norm:.6f}")
        lines.append("  outer loop")
        for p in (a, b, c):
            lines.append(f"   vertex {p[0]:.4f} {p[1]:.4f} {p[2]:.4f}")
        lines.append("  endloop")
        lines.append(" endfacet")
    lines.append("endsolid synthetic_arch")
    return "\n".join(lines) + "\n", len(tris)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Generate a deterministic synthetic demo dataset "
                    "for the dental-lab tools (forming/thickness/lots/"
                    "jobs CSV + arch STL + manifest).")
    ap.add_argument("--outdir", default="demo-data",
                    help="output directory (default demo-data)")
    ap.add_argument("--seed", type=int, default=42,
                    help="random seed; same seed = identical files")
    ap.add_argument("--models", type=int, default=6,
                    help="number of aligner models / print jobs (default 6)")
    ap.add_argument("--base-date", default="2026-01-05",
                    help="reference date YYYY-MM-DD for lot expiry "
                         "(default 2026-01-05, fixed for reproducibility)")
    args = ap.parse_args(argv)
    if args.models < 2:
        print("error: --models must be >= 2 (one model is the planted "
              "overheated case)", file=sys.stderr)
        return 2
    try:
        base = date.fromisoformat(args.base_date)
    except ValueError:
        print(f"error: --base-date {args.base_date!r} is not YYYY-MM-DD",
              file=sys.stderr)
        return 2

    rng = random.Random(args.seed)
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)

    forming, thickness = gen_forming(rng, args.models)
    write_csv(out / "forming.csv",
              ["model_id", "machine", "film_type", "film_thickness_mm",
               "temp_c"], forming)
    write_csv(out / "thickness.csv",
              ["model_id", "point", "thickness_mm"], thickness)
    lots = gen_lots(rng, base)
    write_csv(out / "material_lots.csv",
              ["material", "lot", "qty", "unit", "expiry", "opened_date",
               "opened_life_days"], lots)
    jobs = gen_jobs(rng, args.models)
    write_csv(out / "print_jobs.csv",
              ["job_id", "machine", "est_minutes", "due", "priority"], jobs)
    stl_text, n_tri = arch_stl()
    (out / "arch_model.stl").write_text(stl_text, encoding="utf-8")

    manifest = f"""# Synthetic demo dataset / 合成示例数据

Generated by demo-data-gen, seed {args.seed}, base date {base.isoformat()},
{args.models} models. Fully synthetic: no company or patient data.
全合成数据，无公司/患者数据；同种子同基准日生成字节一致。

| file | rows | feeds |
|---|---|---|
| forming.csv | {len(forming)} | day64 thermoform-qc-join (1st arg) |
| thickness.csv | {len(thickness)} | day64 thermoform-qc-join (2nd arg) |
| material_lots.csv | {len(lots)} | day85 material-expiry-alert --csv (--today {base.isoformat()}) |
| print_jobs.csv | {len(jobs)} | day86 print-queue-planner --csv |
| arch_model.stl | {n_tri} triangles | day01 stl-inspect / day50 stl-printability-batch |

Planted anomalies (so the QC tools have something to catch):
M-102 formed at 228 C with heavy thinning; LOT-00-SYN expired
12 days before the base date; job J-999 cannot meet its 09:30 due.
"""
    (out / "MANIFEST.md").write_text(manifest, encoding="utf-8")
    print(f"wrote {len(forming)} forming, {len(thickness)} thickness, "
          f"{len(lots)} lots, {len(jobs)} jobs, arch STL "
          f"({n_tri} triangles) + MANIFEST.md to {out}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
