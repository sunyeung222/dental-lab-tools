#!/usr/bin/env python3
"""Self-test: synthetic STLs with known ground truth.

Covers: watertight box -> PRINTABLE (volume/area/open edges checked
against hand values), open shell -> NOT_PRINTABLE with exact open-edge
count, whole-shell flip, degenerate+duplicate faces, inch-scale part,
thin-wall hollow box warning, dust fragment shell, ASCII STL, and a
mixed batch folder with CSV export + exit codes.
"""

import csv
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from stl_printability_batch import analyze, DEFAULTS  # noqa: E402

HERE = Path(__file__).parent
CHECKS = []


def check(name, cond, detail=""):
    CHECKS.append((name, bool(cond), detail))
    print(f"{'PASS' if cond else 'FAIL'}  {name}  {detail}")


def box_tris(x0, y0, z0, x1, y1, z1, flip=False, skip_top=False):
    """12 outward triangles of an axis-aligned box."""
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    quads = [(0, 3, 2, 1),          # bottom (-Z)
             (4, 5, 6, 7),          # top (+Z)
             (0, 1, 5, 4),          # front (-Y)
             (2, 3, 7, 6),          # back (+Y)
             (1, 2, 6, 5),          # right (+X)
             (3, 0, 4, 7)]          # left (-X)
    tris = []
    for qi, (a, b, c, d) in enumerate(quads):
        if skip_top and qi == 1:
            continue
        for tri in ((a, b, c), (a, c, d)):
            pts = [v[i] for i in tri]
            if flip:
                pts = [pts[0], pts[2], pts[1]]
            tris.append(pts[0] + pts[1] + pts[2])
    return tris


def write_binary_stl(path, tris):
    with open(path, "wb") as fh:
        fh.write(b"\0" * 80)
        fh.write(struct.pack("<I", len(tris)))
        for t in tris:
            fh.write(struct.pack("<12fH", 0, 0, 0, *t, 0))


def write_ascii_stl(path, tris):
    lines = ["solid synthetic"]
    for t in tris:
        lines.append(" facet normal 0 0 0")
        lines.append("  outer loop")
        for k in range(3):
            lines.append(f"   vertex {t[3*k]} {t[3*k+1]} {t[3*k+2]}")
        lines.append("  endloop")
        lines.append(" endfacet")
    lines.append("endsolid synthetic")
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def main():
    opts = dict(DEFAULTS)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)

        # 1. watertight dental-size box 60x50x20 -> PRINTABLE, known truth
        good = td / "upper_arch.stl"
        write_binary_stl(good, box_tris(0, 0, 0, 60, 50, 20))
        r = analyze(good, opts)
        check("good box verdict", r["verdict"] == "PRINTABLE", r["verdict"])
        check("good box volume", abs(r["volume"] - 60000) < 1, r["volume"])
        check("good box area", abs(r["area"] - 10400) < 1, r["area"])
        check("good box watertight", r["open_edges"] == 0 and
              r["nonmanifold_edges"] == 0 and r["shells"] == 1)
        check("good box wall", r["wall_p5"] is not None and
              abs(r["wall_p5"] - 20) < 0.01, r["wall_p5"])

        # 2. open shell (top missing): exactly 4 open edges -> NOT
        open_p = td / "open_shell.stl"
        write_binary_stl(open_p, box_tris(0, 0, 0, 60, 50, 20, skip_top=True))
        r = analyze(open_p, opts)
        check("open shell verdict", r["verdict"] == "NOT_PRINTABLE")
        check("open shell open edges == 4", r["open_edges"] == 4,
              r["open_edges"])

        # 3. whole-shell flip -> negative volume -> NOT
        flip_p = td / "flipped.stl"
        write_binary_stl(flip_p, box_tris(0, 0, 0, 60, 50, 20, flip=True))
        r = analyze(flip_p, opts)
        check("flipped verdict", r["verdict"] == "NOT_PRINTABLE" and
              r["volume"] < 0, r["volume"])
        check("flipped reason named",
              any("inverted" in m for m in r["reasons"]))

        # 4. degenerate + duplicate faces counted
        tris = box_tris(0, 0, 0, 60, 50, 20)
        tris.append((0, 0, 0, 10, 0, 0, 20, 0, 0))   # collinear = degenerate
        tris.append(tris[0])                          # duplicate
        deg_p = td / "degenerate.stl"
        write_binary_stl(deg_p, tris)
        r = analyze(deg_p, opts)
        check("degenerate counted", r["degenerate"] == 1, r["degenerate"])
        check("duplicate counted", r["duplicate"] == 1, r["duplicate"])

        # 5. inch-scale part: 60 mm arch exported as 2.362 inch numbers
        inch_p = td / "inch_arch.stl"
        write_binary_stl(inch_p, box_tris(0, 0, 0, 60 / 25.4, 50 / 25.4,
                                           20 / 25.4))
        r = analyze(inch_p, opts)
        check("inch verdict", r["verdict"] == "NOT_PRINTABLE")
        check("inch diagnosis", any("25.4" in m for m in r["reasons"]),
              r["reasons"])

        # 6. thin-wall hollow box, wall 0.2 mm -> warning, p5 ~ 0.2
        tris = (box_tris(0, 0, 0, 60, 50, 20) +
                box_tris(0.2, 0.2, 0.2, 59.8, 49.8, 19.8, flip=True))
        thin_p = td / "thin_wall.stl"
        write_binary_stl(thin_p, tris)
        r = analyze(thin_p, opts)
        check("thin wall verdict",
              r["verdict"] == "PRINTABLE_WITH_WARNINGS", r["verdict"])
        check("thin wall p5 ~0.2", r["wall_p5"] is not None and
              abs(r["wall_p5"] - 0.2) < 0.05, r["wall_p5"])

        # 7. dust fragment: good box + tiny separate tetrahedron
        tetra = [(70, 0, 0), (71, 0, 0), (70.5, 1, 0), (70.5, 0.5, 1)]
        faces = [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)]
        tris = box_tris(0, 0, 0, 60, 50, 20) + [
            tetra[a] + tetra[b] + tetra[c] for a, b, c in faces]
        dust_p = td / "dust.stl"
        write_binary_stl(dust_p, tris)
        r = analyze(dust_p, opts)
        check("dust shells == 2", r["shells"] == 2, r["shells"])
        check("dust flagged", r["dust_shells"] == 1 and
              any("dust" in m for m in r["warnings"]))

        # 8. ASCII STL parses the same
        ascii_p = td / "ascii_arch.stl"
        write_ascii_stl(ascii_p, box_tris(0, 0, 0, 60, 50, 20))
        r = analyze(ascii_p, opts)
        check("ascii verdict", r["verdict"] == "PRINTABLE" and
              abs(r["volume"] - 60000) < 1)

        # 9. batch folder: mixed good/bad, CSV export, exit codes
        batch = td / "batch"
        batch.mkdir()
        write_binary_stl(batch / "a_good.stl", box_tris(0, 0, 0, 60, 50, 20))
        write_binary_stl(batch / "b_open.stl",
                         box_tris(0, 0, 0, 60, 50, 20, skip_top=True))
        sub = batch / "sub"
        sub.mkdir()
        write_binary_stl(sub / "c_inch.stl",
                         box_tris(0, 0, 0, 60 / 25.4, 50 / 25.4, 20 / 25.4))
        out_csv = td / "detail.csv"
        proc = subprocess.run(
            [sys.executable, str(HERE / "stl_printability_batch.py"),
             str(batch), "--out", str(out_csv)],
            capture_output=True, text=True)
        check("batch exit 1 on NOT_PRINTABLE", proc.returncode == 1,
              proc.returncode)
        check("batch summary printed", "NOT_PRINTABLE 2" in proc.stdout and
              "PRINTABLE 1" in proc.stdout, proc.stdout.splitlines()[-2:])
        rows = list(csv.DictReader(open(out_csv, encoding="utf-8")))
        check("csv rows == 3 (recursive)", len(rows) == 3, len(rows))
        verdicts = {Path(row["file"]).name: row["verdict"] for row in rows}
        check("csv verdicts", verdicts.get("a_good.stl") == "PRINTABLE" and
              verdicts.get("b_open.stl") == "NOT_PRINTABLE" and
              verdicts.get("c_inch.stl") == "NOT_PRINTABLE", verdicts)
        proc = subprocess.run(
            [sys.executable, str(HERE / "stl_printability_batch.py"),
             str(batch), "--no-fail"], capture_output=True, text=True)
        check("--no-fail exit 0", proc.returncode == 0, proc.returncode)
        proc = subprocess.run(
            [sys.executable, str(HERE / "stl_printability_batch.py"),
             str(good)], capture_output=True, text=True)
        check("single good exit 0", proc.returncode == 0, proc.returncode)

    failed = [c for c in CHECKS if not c[1]]
    print(f"\n{len(CHECKS) - len(failed)}/{len(CHECKS)} checks passed")
    if failed:
        print("ALL FAIL:", [c[0] for c in failed])
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
