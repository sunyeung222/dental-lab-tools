#!/usr/bin/env python3
"""febio-run-plan — Day 69 of dental-lab-tools.

Turn a parameter-sweep spec into an explicit FEBio run list before
anything is launched: every combination gets a run id, its own .feb
and .log filename, and the exact command to run it.

Real pain point: insole/aligner FEA sweeps (arch height x thickness x
material modulus ...) are usually launched from an ad-hoc loop. The
combination count explodes silently (4x4x4x4 = 256 runs discovered
hours later), two runs write the same log and overwrite each other,
and afterwards nobody can say which log belongs to which parameter
set. This tool expands the grid up front, refuses grids over a cap,
checks that every parameter actually appears as a {placeholder} in
the .feb template, and emits a plan CSV you can diff, archive with
the batch record, and hand to any runner.

Input params CSV (one parameter per row, values separated by ';'):
    param,values
    arch_mm,20;24;28
    heel_mm,6;8
    E_MPa,10;25

Output plan CSV columns: run_id, one column per parameter, feb_file,
log_file, command. With --template, also writes one substituted .feb
per run into --out-dir (placeholder {param} replaced by its value).

Exit codes: 0 = plan written; 1 = grid over cap / placeholder missing
(nothing written); 2 = input error.

Usage:
    python3 febio_run_plan.py params.csv --prefix insole --est-min 12
    python3 febio_run_plan.py params.csv --template model.feb --out-dir runs/
"""
from __future__ import annotations
import argparse, csv, itertools, re, sys
from pathlib import Path

def load_params(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if any((v or "").strip() for v in r.values())]
    if not rows or "param" not in rows[0] or "values" not in rows[0]:
        raise ValueError("params CSV needs header: param,values")
    params, seen = [], set()
    for r in rows:
        name = (r["param"] or "").strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError(f"bad param name: {name!r} (letters/digits/underscore)")
        if name in seen:
            raise ValueError(f"duplicate param: {name}")
        seen.add(name)
        vals = [v.strip() for v in (r["values"] or "").split(";") if v.strip()]
        if not vals:
            raise ValueError(f"param {name} has no values")
        if len(set(vals)) != len(vals):
            raise ValueError(f"param {name} has duplicate values: {vals}")
        params.append((name, vals))
    return params

def main(argv=None):
    ap = argparse.ArgumentParser(description="Expand a FEBio parameter sweep into an explicit run plan (run ids, per-run .feb/.log names, commands) with a grid-size cap and template placeholder check.")
    ap.add_argument("params", help="params CSV: param,values (';'-separated values)")
    ap.add_argument("--prefix", default="run", help="run id / filename prefix (default run)")
    ap.add_argument("--out", default="run-plan.csv", help="plan CSV to write (default run-plan.csv)")
    ap.add_argument("--max-runs", type=int, default=200, help="refuse grids larger than this (default 200)")
    ap.add_argument("--est-min", type=float, default=None, help="estimated minutes per run; prints total wall time")
    ap.add_argument("--template", help=".feb template containing {param} placeholders; one substituted .feb per run is written")
    ap.add_argument("--out-dir", default=".", help="directory for substituted .feb files (with --template)")
    ap.add_argument("--febio-cmd", default="febio4", help="solver command name used in the command column (default febio4)")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", a.prefix):
        print("error: --prefix may only contain letters/digits/-/_", file=sys.stderr); return 2
    try:
        params = load_params(a.params)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    total = 1
    for _, vals in params: total *= len(vals)
    if total > a.max_runs:
        print(f"REFUSED: grid is {total} runs ({' x '.join(str(len(v)) for _, v in params)}), over --max-runs {a.max_runs}. "
              "Trim values or raise the cap deliberately; nothing written.", file=sys.stderr)
        return 1
    template_text = None
    if a.template:
        try:
            template_text = Path(a.template).read_text(encoding="utf-8", errors="strict")
        except OSError as e:
            print(f"error: cannot read template: {e}", file=sys.stderr); return 2
        missing = [n for n, _ in params if "{" + n + "}" not in template_text]
        if missing:
            print(f"REFUSED: template has no placeholder for {missing} - those parameters would silently not vary. Nothing written.", file=sys.stderr)
            return 1
        extra = sorted(set(re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", template_text)) - {n for n, _ in params})
        if extra:
            print(f"warning: template placeholders not in params CSV (left as-is): {extra}", file=sys.stderr)
    width = max(3, len(str(total)))
    names = [n for n, _ in params]
    rows = []
    for i, combo in enumerate(itertools.product(*[v for _, v in params]), 1):
        rid = f"{a.prefix}-{i:0{width}d}"
        feb, log = f"{rid}.feb", f"{rid}.log"
        row = {"run_id": rid, **dict(zip(names, combo)), "feb_file": feb, "log_file": log,
               "command": f"{a.febio_cmd} -i {feb} -o {log}"}
        rows.append(row)
        if template_text is not None:
            text = template_text
            for n, v in zip(names, combo):
                text = text.replace("{" + n + "}", v)
            out_dir = Path(a.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / feb).write_text(text, encoding="utf-8")
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["run_id", *names, "feb_file", "log_file", "command"])
        w.writeheader(); w.writerows(rows)
    print(f"plan: {total} run(s) ({' x '.join(f'{n}={len(v)}' for n, v in params)}) -> {a.out}")
    if a.est_min is not None:
        print(f"estimated wall time: {total * a.est_min:.0f} min ({total * a.est_min / 60:.1f} h) serial at {a.est_min:g} min/run")
    if template_text is not None:
        print(f"substituted .feb files: {total} in {a.out_dir}/")
    return 0

if __name__ == "__main__":
    sys.exit(main())
