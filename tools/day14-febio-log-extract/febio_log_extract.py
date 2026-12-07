#!/usr/bin/env python3
"""febio-log-extract — Day 14 of dental-lab-tools.

Summarise FEBio solver .log files: how far the run got, which time
steps converged, which step failed and why, and whether the run
actually finished.

Real pain point: a FEBio log for an orthotic-insole or clear-aligner
finite-element run is thousands of lines. After a parameter sweep you
need one answer per run — did it finish, how far did it get (max t),
and if it died, at which step and why (negative jacobian, diverged,
error termination)? Scrolling logs by hand is slow and it is easy to
miss the failed step buried in the middle, then write up results from
a run that never converged. This tool parses the log and prints that
verdict, for one file or a whole sweep at once, with an exit code a
script can branch on.

What it recognises (all case-insensitive):
  * step headers          "==== time step 12 ===="
  * converged steps       "time step 12 converged at time 0.6",
                          or a bare "CONVERGED" line
  * step time values      "Time = 0.5" lines and FEBio's
                          "Nonlinear iteration status: time= 0.5"
  * failure markers       negative jacobian, failed to converge,
                          did not converge, not converged, diverged,
                          maximum number of reformations,
                          maximum number of iterations, *** ERROR
  * iteration lines       "iteration # 3 ..." / "Iteration: 3"
                          (counted; summary lines are not)
  * endings               NORMAL TERMINATION / ERROR TERMINATION
                          (FEBio prints them lower-case between ===)

Verdict per file:
  COMPLETED   normal termination and no step left failed. A step that
              hit a failure marker but later converged (solver cut
              back and recovered) is listed as a recovered event and
              does not fail the run; --strict makes even those exit
              non-zero.
  FAILED      error termination, or a step that failed and never
              recovered — even if a normal-termination line is also
              present, results after a failed step cannot be trusted.
  INCOMPLETE  no termination line and no failed step: the run was
              killed, crashed, or is still running. Do not use its
              results as if the analysis had finished.

A file with no time steps at all is an error, not an empty success —
except failure lines / error termination before step 1, which are
reported as FAILED (the model died during setup, which is real
information, listed as setup failure events).

Exit codes: 0 = every file COMPLETED; 1 = some file FAILED or
INCOMPLETE (or recovered events under --strict); 2 = some file
unreadable / empty / not a FEBio log. In a batch, bad files are
reported and the rest still summarised; the worst code wins.

Usage:
    python3 febio_log_extract.py run.log
    python3 febio_log_extract.py sweep_*.log
    python3 febio_log_extract.py --json sweep_*.log
    python3 febio_log_extract.py --strict run.log
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Failure markers, matched as case-insensitive substrings. "error
# termination" is handled separately because it is also an ending.
FAILURE_MARKERS = [
    "negative jacobian",
    "failed to converge",
    "did not converge",
    "not converged",
    "diverged",
    "maximum number of reformations",
    "maximum number of iterations",
    "*** error",
]

_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
STEP_RE = re.compile(r"time\s*step\s*[:#]?\s*(\d+)", re.IGNORECASE)
# A line that is (mostly) a time assignment defines the current step's
# time. Anchored so control-parameter echoes like "end time = 1.0" in
# a header do not invent a phantom step.
TIME_LINE_RE = re.compile(
    r"^\s*(?:current\s+)?time\s*=\s*(" + _NUM + r")", re.IGNORECASE)
# FEBio prints this once per step before the iteration list.
ITER_STATUS_TIME_RE = re.compile(
    r"iteration\s+status:?\s*time\s*=\s*(" + _NUM + r")", re.IGNORECASE)
# Unanchored variants, only trusted on lines that already identify a
# step (header / converged / failure), e.g. "converged at time 0.6".
TIME_EQ_RE = re.compile(r"\btime\s*=\s*(" + _NUM + r")", re.IGNORECASE)
AT_TIME_RE = re.compile(r"\bat\s+time\s+(" + _NUM + r")", re.IGNORECASE)
ITER_RE = re.compile(r"^\s*iteration\s*(?:#|:)?\s*(\d+)\b", re.IGNORECASE)

MAX_EXCERPTS_PER_STEP = 5   # negative-jacobian spam can run to pages
EXCERPT_CHARS = 120


class LogError(Exception):
    """File cannot be summarised (empty, binary, not a FEBio log...)."""


@dataclass
class StepEvent:
    line_no: int
    excerpt: str
    markers: list[str]


@dataclass
class Step:
    number: int
    implicit: bool = False       # number inferred, not printed in log
    time: float | None = None
    status: str = "pending"      # pending/converged/failed/unknown
    events: list[StepEvent] = field(default_factory=list)
    event_count: int = 0         # including excerpts not kept
    iterations: int = 0


def _excerpt(line: str) -> str:
    text = " ".join(line.split())
    if len(text) > EXCERPT_CHARS:
        text = text[:EXCERPT_CHARS - 3] + "..."
    return text


def _line_time(line: str) -> float | None:
    """Time value on a step-identifying line, if any."""
    m = TIME_EQ_RE.search(line) or AT_TIME_RE.search(line)
    return float(m.group(1)) if m else None


class LogParser:
    def __init__(self) -> None:
        self.steps: list[Step] = []
        self.current: Step | None = None
        self.total_iterations = 0
        self.normal_termination = False
        self.error_termination = False
        # Failure lines before any time step exists (model setup,
        # material definition): real failures, but not a step.
        self.setup_events: list[StepEvent] = []
        self.setup_event_count = 0

    # -- step bookkeeping -------------------------------------------------
    def _create_step(self, number: int, implicit: bool) -> Step:
        # A new step starting while the previous one never confirmed
        # convergence: that step's fate is unknown, say so.
        if self.current is not None and self.current.status == "pending":
            self.current.status = "unknown"
        step = Step(number=number, implicit=implicit)
        self.steps.append(step)
        self.current = step
        return step

    def _next_implicit_number(self) -> int:
        return max((s.number for s in self.steps), default=0) + 1

    def step_for_number(self, number: int, purpose: str) -> Step:
        """Find the live record for a printed step number, or create it.

        A failed step retried after cutback reuses its number and its
        record, so a later converged line marks it recovered. If the
        number already converged, a fresh header/failure means the
        numbering restarted (multi-step analysis), so start a new
        record; a duplicate converged line is harmless and reuses it.
        """
        for step in reversed(self.steps):
            if step.number == number:
                if step.status != "converged" or purpose == "converged":
                    self.current = step
                    return step
                break
        return self._create_step(number, implicit=False)

    def step_for_event(self, number: int | None,
                       purpose: str) -> Step | None:
        """Resolve which step a converged/failure line belongs to.

        Returns None for a failure line before any step exists: that
        is a setup failure, recorded separately rather than inventing
        a step 1 that never ran.
        """
        if number is not None:
            return self.step_for_number(number, purpose)
        if self.current is not None and self.current.status != "converged":
            return self.current
        if self.current is None and purpose == "failure":
            return None
        # Event after a converged step with no step number printed:
        # it belongs to a step we have not seen a header for.
        return self._create_step(self._next_implicit_number(),
                                 implicit=True)

    def handle_time_value(self, t: float) -> None:
        """A 'Time = t' / iteration-status line."""
        cur = self.current
        if cur is None:
            step = self._create_step(self._next_implicit_number(),
                                     implicit=True)
            step.time = t
        elif cur.time is None and cur.status == "pending":
            cur.time = t
        elif cur.time == t:
            pass  # repeated status line for the same step
        elif cur.status == "failed":
            # Solver cut back and is retrying the same step at a
            # smaller time; it does not advance past a failed step.
            # Stay failed until a converged line proves recovery.
            cur.time = t
        elif cur.status == "converged":
            step = self._create_step(self._next_implicit_number(),
                                     implicit=True)
            step.time = t
        else:
            # Pending step, time moved on with no converged line:
            # previous step becomes unknown (in _create_step).
            step = self._create_step(self._next_implicit_number(),
                                     implicit=True)
            step.time = t

    def add_failure(self, step: Step | None, line_no: int, line: str,
                    markers: list[str], t: float | None) -> None:
        if step is None:  # failure before the first time step
            self.setup_event_count += 1
            if len(self.setup_events) < MAX_EXCERPTS_PER_STEP:
                self.setup_events.append(
                    StepEvent(line_no, _excerpt(line), markers))
            return
        step.status = "failed"
        if step.time is None and t is not None:
            step.time = t
        step.event_count += 1
        if len(step.events) < MAX_EXCERPTS_PER_STEP:
            step.events.append(StepEvent(line_no, _excerpt(line), markers))

    # -- main scan ---------------------------------------------------------
    def parse(self, text: str) -> None:
        for line_no, line in enumerate(text.splitlines(), start=1):
            lower = line.lower()
            if "normal termination" in lower:
                self.normal_termination = True
                continue
            step_match = STEP_RE.search(line)
            step_num = int(step_match.group(1)) if step_match else None
            if "error termination" in lower:
                self.error_termination = True
                # Attach to the step that was running, if any. After
                # a converged step (or before step 1) the termination
                # line itself is the record; do not invent a step.
                if step_num is not None or (
                        self.current is not None
                        and self.current.status != "converged"):
                    step = self.step_for_event(step_num, "failure")
                    self.add_failure(step, line_no, line,
                                     ["error termination"],
                                     _line_time(line))
                continue
            markers = [m for m in FAILURE_MARKERS if m in lower]
            if markers:
                step = self.step_for_event(step_num, "failure")
                self.add_failure(step, line_no, line, markers,
                                 _line_time(line))
                continue
            if "converged" in lower:
                t = _line_time(line)
                if step_num is None and self.current is not None \
                        and self.current.status == "converged" \
                        and (t is None or t == self.current.time):
                    continue  # duplicate converged echo for same step
                step = self.step_for_event(step_num, "converged")
                step.status = "converged"
                if t is not None:
                    step.time = t  # converged time is authoritative
                continue
            if ITER_RE.match(line):
                self.total_iterations += 1
                if self.current is not None:
                    self.current.iterations += 1
                continue
            if step_num is not None:
                step = self.step_for_number(step_num, "header")
                t = _line_time(line)
                if step.time is None and t is not None:
                    step.time = t
                continue
            m = TIME_LINE_RE.match(line) or ITER_STATUS_TIME_RE.search(line)
            if m:
                self.handle_time_value(float(m.group(1)))
                continue
            # Anything else (banner, residuals, contact chatter) is
            # not needed for the verdict.

    # -- summary -----------------------------------------------------------
    def summary(self, source: str) -> dict:
        for step in self.steps:
            if step.status == "pending":
                step.status = "unknown"
        if not self.steps:
            if self.error_termination or self.setup_event_count:
                pass  # died during setup: a real FAILED verdict
            elif self.normal_termination:
                raise LogError(
                    "NORMAL TERMINATION but no time steps could be "
                    "parsed — cannot verify any step ran; check the "
                    "log format")
            else:
                raise LogError(
                    "no FEBio time steps or termination line found — "
                    "is this a FEBio .log file?")
        failed = [s for s in self.steps if s.status == "failed"]
        converged = [s for s in self.steps if s.status == "converged"]
        unknown = [s for s in self.steps if s.status == "unknown"]
        if self.error_termination or failed or (
                self.setup_event_count and not self.steps):
            outcome = "FAILED"
        elif self.normal_termination:
            outcome = "COMPLETED"
        else:
            outcome = "INCOMPLETE"
        times = [s.time for s in self.steps if s.time is not None]
        conv_times = [s.time for s in converged if s.time is not None]
        warnings = []
        if self.normal_termination and self.error_termination:
            warnings.append(
                "both NORMAL and ERROR termination lines found — "
                "concatenated logs? verdict follows the error")
        if unknown and outcome == "COMPLETED":
            warnings.append(
                f"{len(unknown)} step(s) never confirmed converged "
                "in the log (no converged line parsed for them)")
        if not self.steps and self.error_termination:
            warnings.append(
                "error termination before the first time step — "
                "check model setup, materials and boundary conditions")
        if self.error_termination and self.steps and not failed:
            warnings.append(
                "error termination with no failed step — failure "
                "outside a time step (setup or output writing?)")
        if self.setup_event_count and self.steps:
            warnings.append(
                f"{self.setup_event_count} failure line(s) before "
                "the first time step (see setup failure events)")

        def step_dict(s: Step) -> dict:
            return {
                "step": s.number,
                "implicit_number": s.implicit,
                "time": s.time,
                "status": s.status,
                "iterations": s.iterations,
                "failure_event_count": s.event_count,
                "failure_events": [
                    {"line": e.line_no, "excerpt": e.excerpt,
                     "markers": e.markers} for e in s.events],
            }

        return {
            "file": source,
            "outcome": outcome,
            "termination": ("error" if self.error_termination else
                            "normal" if self.normal_termination else None),
            "steps_total": len(self.steps),
            "steps_converged": len(converged),
            "steps_failed": len(failed),
            "steps_unknown": len(unknown),
            "max_time": max(times) if times else None,
            "last_converged_time": conv_times[-1] if conv_times else None,
            "total_iterations": self.total_iterations,
            "failed_steps": [step_dict(s) for s in failed],
            "recovered_steps": [step_dict(s) for s in converged
                                if s.event_count],
            "setup_failure_event_count": self.setup_event_count,
            "setup_failure_events": [
                {"line": e.line_no, "excerpt": e.excerpt,
                 "markers": e.markers} for e in self.setup_events],
            "steps": [step_dict(s) for s in self.steps],
            "warnings": warnings,
        }


def summarise_file(path: str) -> dict:
    """Parse one log file; raise LogError if it cannot be summarised."""
    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        raise LogError(f"cannot read file: {exc.strerror or exc}") from exc
    if not data.strip():
        raise LogError("empty file — no solver output at all")
    if b"\x00" in data[:8192]:
        raise LogError("binary file, not a text solver log")
    text = data.decode("utf-8", errors="replace")
    parser = LogParser()
    parser.parse(text)
    return parser.summary(path)


def fmt_time(t: float | None) -> str:
    return "unknown" if t is None else f"{t:.10g}"


def render_detail(s: dict) -> list[str]:
    lines = [f"{s['file']}: {s['outcome']}"]
    lines.append(
        f"  steps: {s['steps_total']} total, {s['steps_converged']} "
        f"converged, {s['steps_failed']} failed, "
        f"{s['steps_unknown']} unknown")
    lines.append(
        f"  max time reached: t = {fmt_time(s['max_time'])} "
        f"(last converged t = {fmt_time(s['last_converged_time'])})")
    lines.append(
        f"  total nonlinear iterations: {s['total_iterations']}")
    term = {"normal": "NORMAL TERMINATION",
            "error": "ERROR TERMINATION",
            None: "none found"}[s["termination"]]
    lines.append(f"  termination: {term}")
    if s["failed_steps"]:
        lines.append("  failed steps:")
        for st in s["failed_steps"]:
            for e in st["failure_events"]:
                lines.append(
                    f"    step {st['step']} (t = {fmt_time(st['time'])}, "
                    f"line {e['line']}): {e['excerpt']}")
            extra = st["failure_event_count"] - len(st["failure_events"])
            if extra > 0:
                lines.append(f"    step {st['step']}: ... and {extra} "
                             "more failure line(s) not shown")
    if s["setup_failure_events"]:
        lines.append("  setup failure events (before first time step):")
        for e in s["setup_failure_events"]:
            lines.append(f"    line {e['line']}: {e['excerpt']}")
    if s["recovered_steps"]:
        lines.append("  recovered failure events (step later converged):")
        for st in s["recovered_steps"]:
            for e in st["failure_events"]:
                lines.append(
                    f"    step {st['step']} (t = {fmt_time(st['time'])}, "
                    f"line {e['line']}): {e['excerpt']}")
    for w in s["warnings"]:
        lines.append(f"  WARNING: {w}")
    if s["outcome"] == "FAILED":
        lines.append(
            "  WARNING: run failed — do not use its results as if "
            "the analysis had finished")
    elif s["outcome"] == "INCOMPLETE":
        lines.append(
            "  WARNING: no termination line — run was killed, "
            "crashed, or is still running; do not use its results "
            "as if the analysis had finished")
    return lines


def render_table(results: list[dict]) -> list[str]:
    header = ["FILE", "OUTCOME", "STEPS", "CONV", "FAIL", "MAX_T", "ITER"]
    rows = []
    for s in results:
        if "error" in s:
            rows.append([s["file"], "ERROR", "-", "-", "-", "-", "-"])
        else:
            rows.append([s["file"], s["outcome"], str(s["steps_total"]),
                         str(s["steps_converged"]),
                         str(s["steps_failed"]),
                         fmt_time(s["max_time"]),
                         str(s["total_iterations"])])
    widths = [max(len(r[i]) for r in [header] + rows)
              for i in range(len(header))]

    def fmt_row(r: list[str]) -> str:
        cells = [r[0].ljust(widths[0]), r[1].ljust(widths[1])]
        cells += [c.rjust(widths[i]) for i, c in enumerate(r[2:], start=2)]
        return "  ".join(cells).rstrip()

    lines = [fmt_row(header)]
    lines += [fmt_row(r) for r in rows]
    return lines


def file_exit_code(s: dict, strict: bool) -> int:
    if "error" in s:
        return 2
    if s["outcome"] != "COMPLETED":
        return 1
    if strict and (s["recovered_steps"]
                   or s["setup_failure_event_count"]):
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Summarise FEBio .log files: steps converged/failed, "
                    "max time reached, and whether the run finished.",
        epilog="Exit codes: 0 = all COMPLETED, 1 = some FAILED or "
               "INCOMPLETE (or recovered failure events with --strict), "
               "2 = some file unreadable / empty / not a FEBio log. "
               "Examples: febio_log_extract.py run.log | "
               "febio_log_extract.py sweep_*.log | "
               "febio_log_extract.py --json sweep_*.log")
    parser.add_argument("logs", nargs="+", metavar="LOG",
                        help="FEBio .log file(s) to summarise")
    parser.add_argument("--json", action="store_true",
                        help="machine-readable JSON list, one object "
                             "per file (error objects included)")
    parser.add_argument("--strict", action="store_true",
                        help="exit non-zero even if a failure marker "
                             "was recovered by a later converged step")
    args = parser.parse_args(argv)

    results: list[dict] = []
    for path in args.logs:
        try:
            results.append(summarise_file(path))
        except LogError as exc:
            results.append({"file": path, "error": str(exc)})

    if args.json:
        print(json.dumps(results, indent=2))
    elif len(results) == 1:
        s = results[0]
        if "error" in s:
            print(f"{s['file']}: ERROR: {s['error']}", file=sys.stderr)
        else:
            print("\n".join(render_detail(s)))
    else:
        print("\n".join(render_table(results)))
        for s in results:
            needs_detail = ("error" in s or s["outcome"] != "COMPLETED"
                            or s["recovered_steps"]
                            or s["setup_failure_event_count"]
                            or s["warnings"])
            if needs_detail:
                print()
                if "error" in s:
                    print(f"{s['file']}: ERROR: {s['error']}")
                else:
                    print("\n".join(render_detail(s)))
    return max(file_exit_code(s, args.strict) for s in results)


if __name__ == "__main__":
    sys.exit(main())
