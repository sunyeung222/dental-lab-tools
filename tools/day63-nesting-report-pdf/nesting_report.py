#!/usr/bin/env python3
"""Nesting utilisation report for dental model print jobs.

Reads a placement CSV exported from the nesting step (one row per placed
part) and writes a Markdown report per print job: platform area, summed
part footprint area, area utilisation, part count, and the checks that
matter before pressing print -- parts that cannot fit the platform in
either orientation, duplicate part ids inside one job, inconsistent
platform sizes inside one job, and jobs whose summed footprint exceeds
the platform (overlap or wrong units).  The Markdown report converts to
PDF with any Markdown renderer; this tool itself stays dependency-free.

CSV columns (header required):
    job_id, platform_w_mm, platform_d_mm, part_id, part_w_mm, part_d_mm
Optional: part_type, height_mm (reported as max height per job).

Usage:
    python3 nesting_report.py placements.csv
    python3 nesting_report.py placements.csv --out report.md --min-util 40
Exit codes: 0 = all jobs OK, 1 = at least one job flagged, 2 = bad input.
"""
import argparse
import csv
import sys
from collections import defaultdict

REQUIRED = ["job_id", "platform_w_mm", "platform_d_mm",
            "part_id", "part_w_mm", "part_d_mm"]


def load_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError("empty CSV (no header row)")
        missing = [c for c in REQUIRED if c not in reader.fieldnames]
        if missing:
            raise ValueError(f"missing column(s): {', '.join(missing)}")
        rows = []
        for lineno, raw in enumerate(reader, start=2):
            if not any((v or "").strip() for v in raw.values()):
                continue
            try:
                row = {
                    "job_id": (raw["job_id"] or "").strip(),
                    "part_id": (raw["part_id"] or "").strip(),
                    "part_type": (raw.get("part_type") or "").strip(),
                    "platform_w": float(raw["platform_w_mm"]),
                    "platform_d": float(raw["platform_d_mm"]),
                    "part_w": float(raw["part_w_mm"]),
                    "part_d": float(raw["part_d_mm"]),
                    "height": float(raw["height_mm"]) if (raw.get("height_mm") or "").strip() else None,
                    "lineno": lineno,
                }
            except (TypeError, ValueError):
                raise ValueError(f"line {lineno}: non-numeric dimension")
            if not row["job_id"] or not row["part_id"]:
                raise ValueError(f"line {lineno}: empty job_id or part_id")
            for key in ("platform_w", "platform_d", "part_w", "part_d"):
                if row[key] <= 0:
                    raise ValueError(f"line {lineno}: {key} must be > 0")
            rows.append(row)
    if not rows:
        raise ValueError("no placement rows")
    return rows


def analyse(rows, min_util):
    jobs = {}
    order = []
    for r in rows:
        if r["job_id"] not in jobs:
            jobs[r["job_id"]] = {"rows": [], "platforms": set()}
            order.append(r["job_id"])
        jobs[r["job_id"]]["rows"].append(r)
        jobs[r["job_id"]]["platforms"].add((r["platform_w"], r["platform_d"]))
    results = []
    for job_id in order:
        job = jobs[job_id]
        parts = job["rows"]
        pw, pd = sorted(job["platforms"])[0]
        platform_area = pw * pd
        part_area = sum(p["part_w"] * p["part_d"] for p in parts)
        util = 100.0 * part_area / platform_area
        problems = []
        if len(job["platforms"]) > 1:
            problems.append(
                "inconsistent platform sizes in one job: "
                + ", ".join(f"{a:g}x{b:g}" for a, b in sorted(job["platforms"])))
        seen = defaultdict(int)
        for p in parts:
            seen[p["part_id"]] += 1
        for pid, n in sorted(seen.items()):
            if n > 1:
                problems.append(f"duplicate part_id {pid} x{n} in this job")
        for p in parts:
            fits = (p["part_w"] <= pw and p["part_d"] <= pd) or \
                   (p["part_w"] <= pd and p["part_d"] <= pw)
            if not fits:
                problems.append(
                    f"part {p['part_id']} {p['part_w']:g}x{p['part_d']:g} mm "
                    f"cannot fit platform {pw:g}x{pd:g} mm in either orientation")
        if util > 100.0:
            problems.append(
                f"footprint area {part_area:.0f} mm2 exceeds platform "
                f"{platform_area:.0f} mm2 (overlap, or cm/inch units mixed in)")
        warnings = []
        if util < min_util:
            warnings.append(
                f"utilisation {util:.1f}% below {min_util:g}% floor "
                f"(consider merging jobs or a smaller platform)")
        heights = [p["height"] for p in parts if p["height"] is not None]
        types = defaultdict(int)
        for p in parts:
            if p["part_type"]:
                types[p["part_type"]] += 1
        results.append({
            "job_id": job_id, "platform": (pw, pd), "n_parts": len(parts),
            "platform_area": platform_area, "part_area": part_area,
            "util": util, "max_height": max(heights) if heights else None,
            "types": dict(types), "problems": problems, "warnings": warnings,
        })
    return results


def render_markdown(results):
    lines = ["# Nesting utilisation report", ""]
    lines.append("| Job | Platform (mm) | Parts | Footprint (mm2) | Utilisation | Max height (mm) | Verdict |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in results:
        verdict = "FAIL" if r["problems"] else ("WARN" if r["warnings"] else "OK")
        height = f"{r['max_height']:g}" if r["max_height"] is not None else "-"
        lines.append(
            f"| {r['job_id']} | {r['platform'][0]:g}x{r['platform'][1]:g} "
            f"| {r['n_parts']} | {r['part_area']:.0f} | {r['util']:.1f}% "
            f"| {height} | {verdict} |")
    lines.append("")
    for r in results:
        if r["types"]:
            mix = ", ".join(f"{k} x{v}" for k, v in sorted(r["types"].items()))
            lines.append(f"- {r['job_id']} part mix: {mix}")
        for p in r["problems"]:
            lines.append(f"- {r['job_id']} PROBLEM: {p}")
        for w in r["warnings"]:
            lines.append(f"- {r['job_id']} warning: {w}")
    total_parts = sum(r["n_parts"] for r in results)
    mean_util = sum(r["util"] for r in results) / len(results)
    lines += ["", f"Jobs: {len(results)}; parts: {total_parts}; "
                  f"mean utilisation: {mean_util:.1f}%."]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Nesting utilisation report (Markdown) from a placement CSV.")
    ap.add_argument("csv", help="placement CSV (job_id, platform_w_mm, "
                                "platform_d_mm, part_id, part_w_mm, part_d_mm)")
    ap.add_argument("--out", help="write Markdown report to this file "
                                  "(default: print to stdout)")
    ap.add_argument("--min-util", type=float, default=40.0,
                    help="warn below this utilisation %% (default 40)")
    args = ap.parse_args(argv)
    try:
        rows = load_rows(args.csv)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    results = analyse(rows, args.min_util)
    report = render_markdown(results)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(report)
        for r in results:
            verdict = "FAIL" if r["problems"] else ("WARN" if r["warnings"] else "OK")
            print(f"[{verdict}] {r['job_id']}: {r['n_parts']} parts, "
                  f"utilisation {r['util']:.1f}%")
        print(f"report written to {args.out}")
    else:
        sys.stdout.write(report)
    return 1 if any(r["problems"] for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
