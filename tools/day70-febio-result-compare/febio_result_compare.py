#!/usr/bin/env python3
"""febio-result-compare — Day 70 of dental-lab-tools.

Compare two FEBio .log files (baseline vs new) and call regressions:
did the new run still finish, reach the same load time, and take a
sane number of iterations?

Real pain point: after changing a mesh, a material card, a contact
definition or the solver version, the question is never "what does
this 5,000-line log say" but "did my change break the run that used
to work?" Eyeballing two logs misses the classic regressions: the
new run died at t=0.7 instead of 1.0, needed 3x the iterations
(nearly diverging), or hit negative-jacobian cutbacks the baseline
never had. This tool parses both logs with the same rules and prints
a side-by-side table plus a verdict a script can branch on.

Parsed per log: verdict (COMPLETED/FAILED/INCOMPLETE, same rules as
day14 febio-log-extract), converged steps, max time reached, total
nonlinear iterations, failure-marker events (negative jacobian,
failed to converge, diverged, ...), error/normal termination.

Regression rules (new vs baseline):
  * baseline COMPLETED but new not COMPLETED          -> REGRESSION
  * max time reached dropped by more than --time-tol  -> REGRESSION
  * iterations up by more than --iter-pct percent     -> REGRESSION
    (only when both completed; a failed run's count is meaningless)
  * new failure events the baseline did not have      -> warning
    (recovered cutbacks; --strict makes them a regression)
Otherwise OK (improvements are reported as such).

Exit codes: 0 = OK; 1 = REGRESSION; 2 = input error (unreadable,
empty, or no time steps in either log).

Usage:
    python3 febio_result_compare.py baseline.log new.log
    python3 febio_result_compare.py --strict --iter-pct 25 old.log new.log
"""
from __future__ import annotations
import argparse, re, sys
from pathlib import Path

FAILURE_MARKERS = ["negative jacobian", "failed to converge", "did not converge",
                   "not converged", "diverged", "maximum number of reformations",
                   "maximum number of iterations"]
STEP_RE = re.compile(r"time step\s+(\d+)", re.I)
CONV_RE = re.compile(r"time step\s+(\d+)\s+converged(?:\s+at time\s+([0-9.eE+-]+))?", re.I)
TIME_RE = re.compile(r"(?:^|\s)time\s*=\s*([0-9.eE+-]+)", re.I)
ITER_RE = re.compile(r"iteration\s*#?\s*:?\s*(\d+)", re.I)

def parse(text):
    converged, failed_steps, max_t, iters, events = set(), set(), None, 0, 0
    normal = error = False
    current = None
    for line in text.splitlines():
        low = line.lower()
        if "normal termination" in low: normal = True
        if "error termination" in low: error = True
        m = CONV_RE.search(line)
        if m:
            converged.add(int(m.group(1))); current = int(m.group(1))
            if m.group(2): max_t = max(max_t or 0.0, float(m.group(2)))
            continue
        m = STEP_RE.search(line)
        if m and ("====" in line or "step" in low):
            current = int(m.group(1))
        tm = TIME_RE.search(line)
        if tm:
            try: max_t = max(max_t or 0.0, float(tm.group(1)))
            except ValueError: pass
        if ITER_RE.search(line) and "status" not in low and "converged" not in low:
            iters += 1
        if any(k in low for k in FAILURE_MARKERS) or "*** error" in low:
            events += 1
            if current is not None and current not in converged:
                failed_steps.add(current)
    # a step that later converged recovered; it is not a failed step
    failed_steps -= converged
    if not converged and not failed_steps and max_t is None and not error:
        return None
    if error or failed_steps:
        verdict = "FAILED"
    elif normal:
        verdict = "COMPLETED"
    else:
        verdict = "INCOMPLETE"
    return {"verdict": verdict, "converged": len(converged),
            "failed_steps": sorted(failed_steps), "max_t": max_t,
            "iterations": iters, "failure_events": events}

def fmt(v):
    return "-" if v is None else (f"{v:g}" if isinstance(v, float) else str(v))

def main(argv=None):
    ap = argparse.ArgumentParser(description="Compare two FEBio logs (baseline vs new) and flag regressions: verdict drop, less load time reached, iteration blow-up, new failure events.")
    ap.add_argument("baseline", help="baseline .log (the run that used to work)")
    ap.add_argument("new", help="new .log to check against the baseline")
    ap.add_argument("--time-tol", type=float, default=1e-6, help="allowed drop in max time reached (default 1e-6)")
    ap.add_argument("--iter-pct", type=float, default=50.0, help="iteration increase %% that counts as regression (default 50)")
    ap.add_argument("--strict", action="store_true", help="new failure events (even recovered) count as regression")
    a = ap.parse_args(argv)
    parsed = {}
    for label, path in (("baseline", a.baseline), ("new", a.new)):
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            print(f"error: cannot read {path}: {e}", file=sys.stderr); return 2
        p = parse(text)
        if p is None:
            print(f"error: {path} has no time steps - not a FEBio log (or empty)", file=sys.stderr); return 2
        parsed[label] = p
    b, n = parsed["baseline"], parsed["new"]
    print(f"{'metric':<18} {'baseline':>12} {'new':>12}")
    for key in ("verdict", "converged", "max_t", "iterations", "failure_events"):
        print(f"{key:<18} {fmt(b[key]):>12} {fmt(n[key]):>12}")
    if n["failed_steps"]:
        print(f"new failed step(s): {n['failed_steps']}")
    problems, notes = [], []
    if b["verdict"] == "COMPLETED" and n["verdict"] != "COMPLETED":
        problems.append(f"verdict {b['verdict']} -> {n['verdict']}")
    if b["max_t"] is not None and n["max_t"] is not None and n["max_t"] < b["max_t"] - a.time_tol:
        problems.append(f"max time reached {fmt(b['max_t'])} -> {fmt(n['max_t'])}")
    if b["verdict"] == n["verdict"] == "COMPLETED" and b["iterations"] > 0:
        pct = (n["iterations"] - b["iterations"]) / b["iterations"] * 100
        if pct > a.iter_pct:
            problems.append(f"iterations {b['iterations']} -> {n['iterations']} (+{pct:.0f}%, over {a.iter_pct:g}%)")
        elif pct < -10:
            notes.append(f"iterations improved {b['iterations']} -> {n['iterations']} ({pct:.0f}%)")
    if n["failure_events"] > b["failure_events"]:
        msg = f"failure events {b['failure_events']} -> {n['failure_events']} (cutbacks/recovered failures)"
        (problems if a.strict else notes).append(msg)
    for note in notes:
        print(f"note: {note}")
    if problems:
        print("REGRESSION: " + "; ".join(problems))
        return 1
    print("OK: no regression vs baseline")
    return 0

if __name__ == "__main__":
    sys.exit(main())
