"""Self-test for febio_log_extract.py.

Synthetic FEBio-style logs (invented numbers, realistic format):
- completed run: 3 steps converged, normal termination, 9 iterations
- failed run: step 3 hits negative jacobian, error termination
- truncated run: step 3 started, log just ends (killed / still running)
- recovered run: negative jacobian in step 2, cutback retry converges,
  normal termination -> COMPLETED, but --strict exits non-zero
- Time = / CONVERGED format without step numbers; diverged with no
  termination line -> FAILED
- batch table over a sweep + --json fields + exit codes
- boundary: empty file, garbage text, binary file, missing file all
  error (exit 2) instead of a fake empty summary; error termination
  before step 1 is a real FAILED verdict
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "febio_log_extract.py"
sys.path.insert(0, str(HERE))
import febio_log_extract as fle  # noqa: E402

BANNER = """\
===============================================================================
                                  F E B i o
===============================================================================

===== beginning analysis =====
"""

LOG_OK = BANNER + """
=============================== time step 1 ===============================

  Nonlinear iteration status: time= 0.05
     iteration # 0:  residual= 1.2400e+02
     iteration # 1:  residual= 3.1000e+00
     iteration # 2:  residual= 4.2000e-03

 time step 1 converged at time 0.05

=============================== time step 2 ===============================

  Nonlinear iteration status: time= 0.1
     iteration # 0:  residual= 8.6000e+01
     iteration # 1:  residual= 1.9000e-03

 time step 2 converged at time 0.1

=============================== time step 3 ===============================

  Nonlinear iteration status: time= 0.15
     iteration # 0:  residual= 9.3000e+01
     iteration # 1:  residual= 6.4000e+00
     iteration # 2:  residual= 8.1000e-02
     iteration # 3:  residual= 2.7000e-04

 time step 3 converged at time 0.15

===== normal termination =====

  Elapsed time: 0:00:41
"""

LOG_FAIL = BANNER + """
=============================== time step 1 ===============================

  Nonlinear iteration status: time= 0.25
     iteration # 0:  residual= 2.0100e+02
     iteration # 1:  residual= 5.5000e-03

 time step 1 converged at time 0.25

=============================== time step 2 ===============================

  Nonlinear iteration status: time= 0.5
     iteration # 0:  residual= 1.4700e+02
     iteration # 1:  residual= 9.8000e-03

 time step 2 converged at time 0.5

=============================== time step 3 ===============================

  Nonlinear iteration status: time= 0.75
     iteration # 0:  residual= 3.8800e+02
     iteration # 1:  residual= 2.6400e+02
  Negative jacobian was detected at element 4821
  Negative jacobian was detected at element 4822
  Maximum number of reformations reached

===== error termination =====
"""

LOG_TRUNCATED = BANNER + """
=============================== time step 1 ===============================

  Nonlinear iteration status: time= 0.1
     iteration # 0:  residual= 1.1000e+02
     iteration # 1:  residual= 3.3000e-03

 time step 1 converged at time 0.1

=============================== time step 2 ===============================

  Nonlinear iteration status: time= 0.2
     iteration # 0:  residual= 1.2600e+02
     iteration # 1:  residual= 7.7000e-03

 time step 2 converged at time 0.2

=============================== time step 3 ===============================

  Nonlinear iteration status: time= 0.3
     iteration # 0:  residual= 1.5400e+02
     iteration # 1:  residual= 4.9000e+01
"""

LOG_RECOVERED = BANNER + """
=============================== time step 1 ===============================

  Nonlinear iteration status: time= 0.2
     iteration # 0:  residual= 9.9000e+01
     iteration # 1:  residual= 2.2000e-03

 time step 1 converged at time 0.2

=============================== time step 2 ===============================

  Nonlinear iteration status: time= 0.4
     iteration # 0:  residual= 2.7500e+02
  Negative jacobian was detected at element 913

=============================== time step 2 ===============================

  Nonlinear iteration status: time= 0.3
     iteration # 0:  residual= 1.1800e+02
     iteration # 1:  residual= 6.1000e-03

 time step 2 converged at time 0.3

=============================== time step 3 ===============================

  Nonlinear iteration status: time= 0.4
     iteration # 0:  residual= 1.0300e+02
     iteration # 1:  residual= 4.4000e-03

 time step 3 converged at time 0.4

===== normal termination =====
"""

LOG_TIME_EQ = """\
Time = 0.25
Iteration: 1
Iteration: 2
CONVERGED
Time = 0.5
Iteration: 1
CONVERGED
NORMAL TERMINATION
"""

LOG_DIVERGED = """\
Time = 0.25
Iteration: 1
CONVERGED
Time = 0.5
Iteration: 1
Iteration: 2
Solution diverged, failed to converge
"""

LOG_SETUP_FAIL = BANNER + """
  *** ERROR *** material 2: invalid density

===== error termination =====
"""


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def write(td, name, content):
    p = Path(td) / name
    if isinstance(content, bytes):
        p.write_bytes(content)
    else:
        p.write_text(content, encoding="utf-8")
    return str(p)


def test_completed_run():
    with tempfile.TemporaryDirectory() as td:
        log = write(td, "ok.log", LOG_OK)
        r = run(log)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "COMPLETED" in r.stdout, r.stdout
        assert "steps: 3 total, 3 converged, 0 failed" in r.stdout
        assert "max time reached: t = 0.15" in r.stdout, r.stdout
        assert "last converged t = 0.15" in r.stdout, r.stdout
        assert "total nonlinear iterations: 9" in r.stdout, r.stdout
        assert "termination: NORMAL TERMINATION" in r.stdout, r.stdout
        assert "WARNING" not in r.stdout, r.stdout
    print("test_completed_run PASS")


def test_failed_negative_jacobian():
    with tempfile.TemporaryDirectory() as td:
        log = write(td, "fail.log", LOG_FAIL)
        r = run(log)
        assert r.returncode == 1, r.stdout + r.stderr
        assert "FAILED" in r.stdout, r.stdout
        assert "steps: 3 total, 2 converged, 1 failed" in r.stdout
        assert "max time reached: t = 0.75" in r.stdout, r.stdout
        assert "last converged t = 0.5" in r.stdout, r.stdout
        assert "termination: ERROR TERMINATION" in r.stdout, r.stdout
        assert "step 3" in r.stdout, r.stdout
        assert "Negative jacobian was detected at element 4821" \
            in r.stdout, r.stdout
        assert "Maximum number of reformations" in r.stdout, r.stdout
        assert "do not use its results" in r.stdout, r.stdout
    print("test_failed_negative_jacobian PASS")


def test_truncated_incomplete():
    with tempfile.TemporaryDirectory() as td:
        log = write(td, "killed.log", LOG_TRUNCATED)
        r = run(log)
        assert r.returncode == 1, r.stdout + r.stderr
        assert "INCOMPLETE" in r.stdout, r.stdout
        assert "steps: 3 total, 2 converged, 0 failed, 1 unknown" \
            in r.stdout, r.stdout
        assert "max time reached: t = 0.3" in r.stdout, r.stdout
        assert "termination: none found" in r.stdout, r.stdout
        assert "killed" in r.stdout and "do not use" in r.stdout
    print("test_truncated_incomplete PASS")


def test_recovered_cutback_and_strict():
    with tempfile.TemporaryDirectory() as td:
        log = write(td, "recovered.log", LOG_RECOVERED)
        r = run(log)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "COMPLETED" in r.stdout, r.stdout
        assert "steps: 3 total, 3 converged, 0 failed" in r.stdout
        assert "recovered failure events" in r.stdout, r.stdout
        assert "Negative jacobian was detected at element 913" \
            in r.stdout, r.stdout
        r = run("--strict", log)
        assert r.returncode == 1, r.stdout + r.stderr
        assert "COMPLETED" in r.stdout, r.stdout
    print("test_recovered_cutback_and_strict PASS")


def test_time_eq_format_and_diverged():
    with tempfile.TemporaryDirectory() as td:
        ok = write(td, "timeeq.log", LOG_TIME_EQ)
        r = run(ok)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "COMPLETED" in r.stdout, r.stdout
        assert "steps: 2 total, 2 converged, 0 failed" in r.stdout
        assert "max time reached: t = 0.5" in r.stdout, r.stdout
        assert "total nonlinear iterations: 3" in r.stdout, r.stdout

        bad = write(td, "diverged.log", LOG_DIVERGED)
        r = run(bad)
        assert r.returncode == 1, r.stdout + r.stderr
        # Diverged step, no termination line: FAILED (we know why it
        # died), not merely INCOMPLETE.
        assert "FAILED" in r.stdout, r.stdout
        assert "Solution diverged" in r.stdout, r.stdout
        assert "last converged t = 0.25" in r.stdout, r.stdout
    print("test_time_eq_format_and_diverged PASS")


def test_batch_table_and_json():
    with tempfile.TemporaryDirectory() as td:
        ok = write(td, "sweep_a.log", LOG_OK)
        fail = write(td, "sweep_b.log", LOG_FAIL)
        killed = write(td, "sweep_c.log", LOG_TRUNCATED)
        r = run(ok, fail, killed)
        assert r.returncode == 1, r.stdout + r.stderr
        for name in ("sweep_a.log", "sweep_b.log", "sweep_c.log"):
            assert name in r.stdout, r.stdout
        assert "COMPLETED" in r.stdout and "FAILED" in r.stdout \
            and "INCOMPLETE" in r.stdout, r.stdout
        assert "MAX_T" in r.stdout, r.stdout
        # Detail block for the failed run follows the table.
        assert "Negative jacobian" in r.stdout, r.stdout

        r = run("--json", ok, fail, killed)
        assert r.returncode == 1, r.stdout + r.stderr
        data = json.loads(r.stdout)
        assert [d["outcome"] for d in data] == \
            ["COMPLETED", "FAILED", "INCOMPLETE"], data
        assert data[0]["steps_total"] == 3
        assert data[0]["total_iterations"] == 9
        assert data[0]["max_time"] == 0.15
        assert data[1]["termination"] == "error"
        assert data[1]["steps_failed"] == 1
        assert data[1]["failed_steps"][0]["step"] == 3
        assert data[1]["failed_steps"][0]["time"] == 0.75
        markers = [m for e in data[1]["failed_steps"][0]
                   ["failure_events"] for m in e["markers"]]
        assert "negative jacobian" in markers, markers
        assert "error termination" in markers, markers
        assert data[2]["termination"] is None
        assert data[2]["steps_unknown"] == 1
    print("test_batch_table_and_json PASS")


def test_garbage_empty_missing_binary():
    with tempfile.TemporaryDirectory() as td:
        empty = write(td, "empty.log", "")
        r = run(empty)
        assert r.returncode == 2, r.stdout + r.stderr
        assert "empty file" in r.stderr, r.stderr
        assert "COMPLETED" not in r.stdout, r.stdout

        garbage = write(td, "notes.txt",
                        "shopping list\nmilk\neggs\ncall the lab\n")
        r = run(garbage)
        assert r.returncode == 2, r.stdout + r.stderr
        assert "is this a FEBio .log file?" in r.stderr, r.stderr

        binary = write(td, "mesh.log", b"\x00\x01\x02binary\x00data")
        r = run(binary)
        assert r.returncode == 2, r.stdout + r.stderr
        assert "binary file" in r.stderr, r.stderr

        r = run(str(Path(td) / "does_not_exist.log"))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "cannot read file" in r.stderr, r.stderr

        # In a batch the garbage file is an ERROR row (exit 2 wins)
        # but the good files are still summarised.
        ok = write(td, "ok.log", LOG_OK)
        r = run(ok, garbage)
        assert r.returncode == 2, r.stdout + r.stderr
        assert "COMPLETED" in r.stdout and "ERROR" in r.stdout, r.stdout

        r = run("--json", garbage)
        assert r.returncode == 2, r.stdout + r.stderr
        data = json.loads(r.stdout)
        assert "error" in data[0], data
    print("test_garbage_empty_missing_binary PASS")


def test_setup_failure_and_parser_units():
    with tempfile.TemporaryDirectory() as td:
        log = write(td, "setup.log", LOG_SETUP_FAIL)
        r = run(log)
        assert r.returncode == 1, r.stdout + r.stderr
        assert "FAILED" in r.stdout, r.stdout
        assert "steps: 0 total" in r.stdout, r.stdout
        assert "before the first time step" in r.stdout, r.stdout
    # Direct parser checks: header echoes must not invent steps, and
    # a normal termination with no steps is an error, not success.
    parser = fle.LogParser()
    parser.parse("number of time steps: 20\nend time = 1.0\n"
                 "time step size = 0.05\n")
    try:
        parser.summary("echo.log")
        raise AssertionError("echo-only log should raise LogError")
    except fle.LogError:
        pass
    parser = fle.LogParser()
    parser.parse("===== normal termination =====\n")
    try:
        parser.summary("empty_run.log")
        raise AssertionError("no-step normal termination should raise")
    except fle.LogError:
        pass
    print("test_setup_failure_and_parser_units PASS")


def test_help():
    r = run("--help")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "--json" in r.stdout and "--strict" in r.stdout, r.stdout
    assert "Exit codes" in r.stdout, r.stdout
    print("test_help PASS")


if __name__ == "__main__":
    test_completed_run()
    test_failed_negative_jacobian()
    test_truncated_incomplete()
    test_recovered_cutback_and_strict()
    test_time_eq_format_and_diverged()
    test_batch_table_and_json()
    test_garbage_empty_missing_binary()
    test_setup_failure_and_parser_units()
    test_help()
    print("ALL TESTS PASSED")
