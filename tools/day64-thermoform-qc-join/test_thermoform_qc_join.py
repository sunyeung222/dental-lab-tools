#!/usr/bin/env python3
"""Self-test for thermoform_qc_join.py with realistic synthetic line data."""
import csv
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "thermoform_qc_join.py")
sys.path.insert(0, HERE)
import thermoform_qc_join as tj  # noqa: E402

CHECKS = 0


def check(cond, label):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(label)
    print(f"ok {CHECKS}: {label}")


def write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


POINTS = ["incisal", "buccal_L", "buccal_R", "occlusal_L", "occlusal_R",
          "lingual", "gingival_L", "gingival_R"]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        forming = os.path.join(tmp, "forming.csv")
        thick = os.path.join(tmp, "thickness.csv")
        write(forming,
              ["model_id", "machine", "film_type", "film_thickness_mm",
               "temp_c", "heat_time_s"],
              [["M-101", "TF-1", "TPU", 0.75, 210, 45],
               ["M-102", "TF-1", "TPU", 0.75, 225, 50],   # ran hot -> thin
               ["M-103", "TF-2", "PETG", 1.0, 190, 40],   # never measured
               ["M-104", "TF-2", "TPU", 0.5, 205, 42],
               ["M-104", "TF-2", "TPU", 0.5, 205, 42]])   # duplicate row
        rows = []
        for p, v in zip(POINTS, [0.62, 0.58, 0.60, 0.55, 0.57, 0.66, 0.64, 0.63]):
            rows.append(["M-101", p, v])
        for p, v in zip(POINTS, [0.48, 0.41, 0.43, 0.31, 0.34, 0.52, 0.50, 0.49]):
            rows.append(["M-102", p, v])   # min 0.31 < 0.35 floor
        for p, v in zip(POINTS, [0.55, 0.58, 0.57, 0.56, 0.59, 0.60, 0.58, 0.57]):
            rows.append(["M-104", p, v])   # mean 0.575 > 0.5 nominal film
        for p, v in zip(POINTS, [0.60] * 8):
            rows.append(["M-999", p, v])   # measured, no forming record
        write(thick, ["model_id", "point", "thickness_mm"], rows)

        forming_d, dups = tj.load_forming(forming)
        thickness_d = tj.load_thickness(thick)
        check(dups == ["M-104"], "duplicate forming record reported, first kept")
        joined = {r["model_id"]: r
                  for r in tj.join(forming_d, thickness_d, 0.35)}
        check(set(joined) == {"M-101", "M-102", "M-103", "M-104", "M-999"},
              "union of both sheets, nothing dropped")
        m101 = joined["M-101"]
        check(abs(m101["mean"] - 0.60625) < 1e-9 and m101["min"] == 0.55
              and m101["min_point"] == "occlusal_L", "per-model stats correct")
        check(abs(m101["thinning_pct"] - 19.17) < 0.1 and not m101["flags"],
              "thinning vs nominal computed, clean model unflagged")
        check(any("below floor" in f for f in joined["M-102"]["flags"]),
              "hot-run thin model flagged at its thinnest point")
        check(any("never measured" in f for f in joined["M-103"]["flags"]),
              "formed-but-unmeasured orphan flagged")
        check(any("traceability break" in f for f in joined["M-999"]["flags"]),
              "measured-but-unrecorded orphan flagged")
        check(any("exceeds nominal film" in f for f in joined["M-104"]["flags"]),
              "mean above nominal film flagged (wrong film logged)")

        # Edge: implausible thickness (inches typed as mm) rejected.
        bad = os.path.join(tmp, "bad.csv")
        write(bad, ["model_id", "point", "thickness_mm"],
              [["M-1", "incisal", 25.4]])
        try:
            tj.load_thickness(bad)
            check(False, "implausible thickness rejected")
        except ValueError:
            check(True, "implausible thickness rejected")
        # Edge: missing column rejected.
        miss = os.path.join(tmp, "miss.csv")
        write(miss, ["model_id", "temp_c"], [["M-1", 210]])
        try:
            tj.load_forming(miss)
            check(False, "missing forming columns rejected")
        except ValueError:
            check(True, "missing forming columns rejected")

        # CLI: flagged run exits 1, csv-out written; clean subset exits 0.
        out_csv = os.path.join(tmp, "joined.csv")
        r = subprocess.run([sys.executable, TOOL, forming, thick,
                            "--csv-out", out_csv],
                           capture_output=True, text=True)
        check(r.returncode == 1 and "FLAG" in r.stdout
              and os.path.exists(out_csv), "CLI flagged run exits 1 + csv-out")
        body = open(out_csv, encoding="utf-8").read()
        check("M-102" in body and "below floor" in body,
              "joined CSV carries flags for the QC record")
        clean_f = os.path.join(tmp, "cf.csv")
        clean_t = os.path.join(tmp, "ct.csv")
        write(clean_f, ["model_id", "machine", "film_type",
                        "film_thickness_mm", "temp_c"],
              [["M-201", "TF-1", "TPU", 0.75, 210]])
        write(clean_t, ["model_id", "point", "thickness_mm"],
              [["M-201", p, 0.60] for p in POINTS])
        r = subprocess.run([sys.executable, TOOL, clean_f, clean_t],
                           capture_output=True, text=True)
        check(r.returncode == 0 and "flagged: 0" in r.stdout,
              "CLI clean run exits 0")
        r = subprocess.run([sys.executable, TOOL, "--help"],
                           capture_output=True, text=True)
        check(r.returncode == 0 and "model_id" in r.stdout, "--help works")
    print(f"ALL {CHECKS} CHECKS PASSED")


if __name__ == "__main__":
    main()
