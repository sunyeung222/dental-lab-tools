#!/usr/bin/env python3
"""Self-test for gcode_print_time.py — synthetic G-code only."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "gcode_print_time.py")
FAILURES = []


def run(args, cwd):
    return subprocess.run([sys.executable, TOOL] + args, cwd=cwd,
                          capture_output=True, text=True)


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(name)


def write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def analyse_json(path, td, extra=()):
    r = run([path, "--json"] + list(extra), td)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def main():
    with tempfile.TemporaryDirectory() as td:
        # 1. Hand-computed: 60 mm extrusion at F600 (10 mm/s) = 6 s;
        #    30 mm travel at F3000 (50 mm/s) = 0.6 s; filament 3 mm.
        p = os.path.join(td, "a.gcode")
        write(p, "G90\nM82\nG92 E0\nG1 Z0.2 F600\nG1 X60 Y0 E3 F600\nG0 X60 Y30 F3000\n")
        d = analyse_json(p, td)
        check("extrude time hand-check", d["extrude_time_s"] == 6.0, str(d))
        check("travel time hand-check", abs(d["travel_time_s"] - 0.62) < 0.05, str(d))  # 0.6 + 0.2mm Z hop @F600
        check("filament", d["filament_mm"] == 3.0, str(d))
        check("one layer", d["layers"] == 1 and d["max_z_mm"] == 0.2, str(d))

        # 2. Relative E (M83) + retraction: retraction not counted as filament.
        p2 = os.path.join(td, "b.gcode")
        write(p2, "G90\nM83\nG1 Z0.2 F600\nG1 X10 E1.0 F600\nG1 E-0.8 F2400\nG1 X20 E1.0 F600\n")
        d = analyse_json(p2, td)
        check("relative E filament", d["filament_mm"] == 2.0, str(d))
        check("retraction counted", d["retractions"] == 1, str(d))

        # 3. G92 E0 reset between layers (PrusaSlicer style) must not
        #    produce negative/huge filament; layers counted by Z.
        p3 = os.path.join(td, "c.gcode")
        write(p3, "G90\nM82\nG92 E0\nG1 Z0.2 F600\nG1 X10 E2 F600\n"
                  "G92 E0\nG1 Z0.4 F600\nG1 X20 E2 F600\n"
                  "G92 E0\nG1 Z0.6 F600\nG1 X30 E2 F600\n")
        d = analyse_json(p3, td)
        check("G92 reset filament", d["filament_mm"] == 6.0, str(d))
        check("three layers", d["layers"] == 3 and d["typical_layer_height_mm"] == 0.2, str(d))

        # 4. Relative XYZ (G91) distances accumulate correctly.
        p4 = os.path.join(td, "d.gcode")
        write(p4, "G91\nM83\nG1 Z0.2 F600\nG1 X30 E1 F600\nG1 X30 E1 F600\n")
        d = analyse_json(p4, td)
        check("relative XYZ time", d["extrude_time_s"] == 6.0, str(d))  # 60mm @10mm/s
        check("relative XYZ bbox", d["bbox_mm"][2] == 60.0, str(d))

        # 5. Dwell G4 and accel-factor calibration.
        p5 = os.path.join(td, "e.gcode")
        write(p5, "G90\nM83\nG1 Z0.2 F600\nG4 S5\nG1 X60 E3 F600\n")
        d = analyse_json(p5, td, ["--accel-factor", "1.5"])
        check("dwell counted", d["dwell_time_s"] == 5.0, str(d))
        check("accel factor applied",
              abs(d["estimated_total_s"] - d["raw_total_s"] * 1.5) < 0.2, str(d))

        # 6. Filament weight: 1000 mm of 1.75 mm PLA = pi*0.0875^2*100*1.24 = 2.98 g.
        p6 = os.path.join(td, "f.gcode")
        write(p6, "G90\nM83\nG1 Z0.2 F600\nG1 X10 E1000 F600\n")
        d = analyse_json(p6, td)
        check("filament grams", abs(d["filament_g"] - 3.0) < 0.05, str(d))

        # 7. Errors: empty, no moves, moves but no extrusion, missing file.
        pe = os.path.join(td, "empty.gcode")
        write(pe, "; just a comment\n")
        check("no moves rejected", run([pe], td).returncode == 2)
        pn = os.path.join(td, "noext.gcode")
        write(pn, "G90\nG1 X10 Y10 F3000\n")
        check("no extrusion rejected", run([pn], td).returncode == 2)
        check("missing file rejected", run([os.path.join(td, "nope.gcode")], td).returncode == 2)
        check("bad density rejected", run([p, "--density", "0"], td).returncode == 2)

        # 8. Template round-trip: 12 layers, 0.2 mm, bbox 60x60.
        tpl = os.path.join(td, "tpl.gcode")
        r = run(["--template", "--out", tpl], td)
        check("template written", r.returncode == 0 and os.path.exists(tpl), r.stdout + r.stderr)
        d = analyse_json(tpl, td)
        check("template layers", d["layers"] == 12 and d["max_z_mm"] == 2.4, str(d))
        check("template layer height", d["typical_layer_height_mm"] == 0.2, str(d))
        check("template bbox", d["bbox_mm"] == [80.0, 80.0, 140.0, 140.0], str(d))
        check("template retractions", d["retractions"] == 12, str(d))

        # 9. --help works.
        check("--help", run(["--help"], td).returncode == 0)

    if FAILURES:
        print(f"\n{len(FAILURES)} FAILURE(S): {FAILURES}")
        return 1
    print("\nALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
