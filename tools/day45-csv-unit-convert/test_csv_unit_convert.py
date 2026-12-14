#!/usr/bin/env python3
"""Self-test: synthetic QC CSV, full flow + edge cases. Run: python3 test_csv_unit_convert.py"""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import csv_unit_convert as m

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

out, rep, errs = m.convert(m.SAMPLE, ["film_thickness_mil:mil->mm",
                                      "peak_pressure_psi:psi->kPa",
                                      "trim_force_lbf:lbf->N"])
lines = out.strip().split("\n")
check("no errors", errs == [])
check("headers renamed with new units",
      lines[0] == "part_id,film_thickness_mm,peak_pressure_kPa,trim_force_N")
# 30 mil = 0.762 mm exactly; 40 mil = 1.016 mm
check("30 mil -> 0.762 mm", ",0.762," in lines[1])
check("40 mil -> 1.016 mm", ",1.016," in lines[3])
# 43.5 psi = 299.92 kPa
check("43.5 psi -> ~299.92 kPa", abs(rep["peak_pressure_psi"]["max"] - 44.1 * 6.894757293168) < 0.01)
check("report n/range", rep["film_thickness_mil"]["n"] == 4
      and rep["film_thickness_mil"]["min"] == 0.762)
check("untouched column preserved", lines[1].startswith("ALN-001,"))

# Round trip mm -> inch -> mm returns the original (within rounding)
o1, _, _ = m.convert("id,w_mm\nA,25.4\nB,12.7\n", ["w_mm:mm->inch"])
check("25.4 mm -> 1 inch", o1.strip().split("\n")[1] == "A,1")
o2, _, _ = m.convert(o1, ["w_inch:inch->mm"])
check("round trip back to 25.4", o2.strip().split("\n")[1] == "A,25.4")

# Edge: cross-dimension refused, unknown unit refused, missing column, duplicate spec
for name, fn in [("mm->kPa refused", lambda: m.convert(m.SAMPLE, ["film_thickness_mil:mm->kPa"])),
                 ("unknown unit refused", lambda: m.convert(m.SAMPLE, ["film_thickness_mil:furlong->mm"])),
                 ("bad spec refused", lambda: m.convert(m.SAMPLE, ["film_thickness_mil"]))]:
    try:
        fn(); check(name, False)
    except ValueError:
        check(name, True)
_, _, e = m.convert(m.SAMPLE, ["nope_mil:mil->mm"])
check("missing column reported", bool(e) and "not in CSV" in e[0])
_, _, e = m.convert(m.SAMPLE, ["film_thickness_mil:mil->mm", "film_thickness_mil:mil->cm"])
check("duplicate column spec reported", any("twice" in x for x in e))

# Edge: non-numeric / empty cells in converted column -> per-line errors, others still convert
bad = "id,t_mil\nA,30\nB,abc\nC,\nD,40\n"
ob, rb, eb = m.convert(bad, ["t_mil:mil->mm"])
check("bad cells flagged with line numbers", len(eb) == 2 and "line 3" in eb[0] and "line 4" in eb[1])
check("good rows still converted", "A,0.762" in ob and "D,1.016" in ob and rb["t_mil"]["n"] == 2)

# CLI end-to-end
with tempfile.TemporaryDirectory() as d:
    p, q = os.path.join(d, "in.csv"), os.path.join(d, "out.csv")
    open(p, "w").write(m.SAMPLE)
    r = subprocess.run([sys.executable, os.path.join(HERE, "csv_unit_convert.py"), p,
                        "--col", "film_thickness_mil:mil->mm", "--out", q],
                       capture_output=True, text=True)
    check("CLI exit 0 + report on stderr", r.returncode == 0 and "x0.0254" in r.stderr)
    check("CLI output file correct", "film_thickness_mm" in open(q).read())
    r2 = subprocess.run([sys.executable, os.path.join(HERE, "csv_unit_convert.py"), p,
                         "--col", "film_thickness_mil:mm->psi"],
                        capture_output=True, text=True)
    check("CLI cross-dimension exits 2", r2.returncode == 2 and "refused" in r2.stderr)
    r3 = subprocess.run([sys.executable, os.path.join(HERE, "csv_unit_convert.py"), "--help"],
                        capture_output=True, text=True)
    check("CLI --help works", r3.returncode == 0 and "--col" in r3.stdout)

print(f"\n{len(fails)} failure(s)" if fails else "\nall checks passed")
sys.exit(1 if fails else 0)
