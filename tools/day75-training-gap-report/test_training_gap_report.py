#!/usr/bin/env python3
"""Self-test for training_gap_report.py - synthetic aligner-shop data."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "training_gap_report.py")

REQ = """role,skill,min_level,min_coverage
aligner-tech,thermoforming,2,2
aligner-tech,laser-marking,2,2
aligner-tech,final-qc,2,1
printer-tech,resin-printing,2,2
printer-tech,post-cure,2,2
"""

# thermoforming: A,B qualified -> OK. laser-marking: only A (B expired)
# -> SHORT, B is retrain-first. final-qc: only A, coverage 1 -> SINGLE-POINT.
# resin-printing: C qualified, D level 1 -> SHORT + one-level-away.
# post-cure: nobody at all -> UNCOVERED.
STAFF = """person,role,skill,level,expiry_date
Tech A,aligner-tech,thermoforming,3,2027-06-01
Tech B,aligner-tech,thermoforming,2,2027-01-15
Tech A,aligner-tech,laser-marking,2,
Tech B,aligner-tech,laser-marking,2,2026-01-01
Tech A,aligner-tech,final-qc,2,2027-03-01
Tech C,printer-tech,resin-printing,2,2027-05-01
Tech D,printer-tech,resin-printing,1,
Tech D,printer-tech,post-cure,1,
"""


def run(tmp, req=REQ, staff=STAFF, extra=()):
    rp, sp = os.path.join(tmp, "req.csv"), os.path.join(tmp, "staff.csv")
    with open(rp, "w", encoding="utf-8") as fh:
        fh.write(req)
    with open(sp, "w", encoding="utf-8") as fh:
        fh.write(staff)
    return subprocess.run(
        [sys.executable, TOOL, "--requirements", rp, "--staff", sp,
         "--today", "2026-12-24", *extra],
        capture_output=True, text=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        r = run(tmp)
        assert r.returncode == 0, r.stderr
        out = r.stdout
        assert "UNCOVERED 1" in out and "SHORT 2" in out, out
        assert "SINGLE-POINT 1" in out and "OK 1" in out, out
        assert "expired (retrain first): Tech B" in out, out
        assert "one level away: Tech D" in out, out
        # worst first: UNCOVERED row before OK row
        assert out.index("UNCOVERED") < out.index("| OK |"), out

        # gaps CSV + strict exit code
        gaps = os.path.join(tmp, "gaps.csv")
        r = run(tmp, extra=("--gaps-csv", gaps, "--strict"))
        assert r.returncode == 1, (r.returncode, r.stdout, r.stderr)
        with open(gaps, encoding="utf-8") as fh:
            rows = fh.read().strip().splitlines()
        assert len(rows) == 6 and rows[1].startswith("UNCOVERED,printer-tech,post-cure"), rows

        # boundary: expiry exactly today still counts as qualified
        staff2 = STAFF.replace("2026-01-01", "2026-12-24")
        r = run(tmp, staff=staff2)
        assert "SHORT 1" in r.stdout, r.stdout  # laser-marking now covered

        # error paths: missing column, bad level, empty requirements
        r = run(tmp, req="role,skill\nx,y\n")
        assert r.returncode == 2 and "missing column" in r.stderr, r.stderr
        r = run(tmp, staff=STAFF.replace(",3,2027", ",high,2027"))
        assert r.returncode == 2 and "integer" in r.stderr, r.stderr
        r = run(tmp, req="role,skill,min_level,min_coverage\n")
        assert r.returncode == 2 and "no data rows" in r.stderr, r.stderr

        # --help works
        r = subprocess.run([sys.executable, TOOL, "--help"],
                           capture_output=True, text=True)
        assert r.returncode == 0 and "--requirements" in r.stdout
    print("PASS training-gap-report: coverage states, expiry boundary, "
          "strict exit, CSV export, 3 error paths")
    return 0


if __name__ == "__main__":
    sys.exit(main())
