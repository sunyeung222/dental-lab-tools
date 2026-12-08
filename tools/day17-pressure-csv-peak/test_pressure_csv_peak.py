#!/usr/bin/env python3
"""Self-test for pressure_csv_peak.py — synthetic data only."""
import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "pressure_csv_peak.py")
FAILURES = []


def run(args, cwd):
    return subprocess.run([sys.executable, TOOL] + args, cwd=cwd,
                          capture_output=True, text=True)


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(name)


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def main():
    with tempfile.TemporaryDirectory() as td:
        # 1. Hand-computed series: heel triangle 0,100,200,100,0 over 0..4 s.
        p = os.path.join(td, "a.csv")
        write_csv(p, ["time_s", "heel_kpa", "toes_kpa"],
                  [[0, 0, 50], [1, 100, 50], [2, 200, 50], [3, 100, 50], [4, 0, 50]])
        r = run([p, "--json"], td)
        check("basic runs", r.returncode == 0, r.stderr)
        data = json.loads(r.stdout)
        heel = data["zones"]["heel_kpa"]
        check("peak/mean hand-check", heel["peak_kpa"] == 200.0 and heel["mean_kpa"] == 80.0,
              str(heel))
        # PTI trapezoid: 50+150+150+50 = 400 kPa.s
        check("PTI trapezoid hand-check", heel["pti_kpa_s"] == 400.0, str(heel))
        check("peak time", heel["peak_time_s"] == 2.0, str(heel))
        check("contact pct", heel["contact_pct"] == 60.0, str(heel))
        # peak == threshold (200) must NOT flag; strictly above only
        check("peak == threshold no FLAG", heel["flag"] is False, str(heel))
        check("duration", data["duration_s"] == 4.0, str(data["duration_s"]))

        # 2. Lower threshold -> FLAG appears in table output.
        r = run([p, "--threshold", "150"], td)
        check("FLAG above threshold", "FLAG: heel_kpa peak 200.0" in r.stdout, r.stdout)
        check("above-threshold pct", json.loads(run([p, "--threshold", "150", "--json"], td).stdout)
              ["zones"]["heel_kpa"]["above_threshold_pct"] == 20.0)

        # 3. No time column + --fps gives PTI; without fps PTI is null, still runs.
        p2 = os.path.join(td, "b.csv")
        write_csv(p2, ["heel_kpa"], [[0], [100], [0]])
        d = json.loads(run([p2, "--fps", "1", "--json"], td).stdout)
        check("fps PTI", d["zones"]["heel_kpa"]["pti_kpa_s"] == 100.0, str(d))
        d = json.loads(run([p2, "--json"], td).stdout)
        check("no time no fps -> PTI null", d["zones"]["heel_kpa"]["pti_kpa_s"] is None, str(d))

        # 4. Bad rows skipped and counted (negative, text, NaN, time backwards).
        p3 = os.path.join(td, "c.csv")
        write_csv(p3, ["time_s", "heel_kpa"],
                  [[0, 10], [2, 20], [1, 30], [3, -5], [4, "oops"], [5, "nan"], [6, 40]])
        d = json.loads(run([p3, "--json"], td).stdout)
        check("bad rows counted", d["bad_rows"] == [4, 5, 6, 7], str(d["bad_rows"]))
        check("good rows kept", d["frames"] == 3 and d["zones"]["heel_kpa"]["peak_kpa"] == 40.0, str(d))

        # 5. Errors: empty file, time-only file, missing file, bad threshold.
        p4 = os.path.join(td, "empty.csv")
        open(p4, "w").close()
        check("empty file rejected", run([p4], td).returncode == 2)
        p5 = os.path.join(td, "timeonly.csv")
        write_csv(p5, ["time_s"], [[0], [1]])
        check("no zone column rejected", run([p5], td).returncode == 2)
        check("missing file rejected", run([os.path.join(td, "nope.csv")], td).returncode == 2)
        check("bad threshold rejected", run([p, "--threshold", "0"], td).returncode == 2)

        # 6. Template round-trip: forefoot FLAGs, heel peaks before forefoot.
        tpl = os.path.join(td, "tpl.csv")
        r = run(["--template", "--out", tpl], td)
        check("template written", r.returncode == 0 and os.path.exists(tpl), r.stdout + r.stderr)
        d = json.loads(run([tpl, "--json"], td).stdout)
        check("template forefoot FLAG", d["zones"]["forefoot_kpa"]["flag"] is True, str(d))
        check("heel peaks before forefoot",
              d["zones"]["heel_kpa"]["peak_time_s"] < d["zones"]["forefoot_kpa"]["peak_time_s"], str(d))

        # 7. Summary CSV export has one row per zone.
        out = os.path.join(td, "summary.csv")
        run([tpl, "--out", out], td)
        with open(out, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        check("summary CSV rows", len(rows) == 4 and rows[0]["zone"] == "heel_kpa", str(rows))

        # 8. --help works.
        check("--help", run(["--help"], td).returncode == 0)

    if FAILURES:
        print(f"\n{len(FAILURES)} FAILURE(S): {FAILURES}")
        return 1
    print("\nALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
