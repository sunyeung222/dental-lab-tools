"""Self-test for stl_repair_report.py.

Synthetic STLs built in-memory:
- a clean 10 mm cube: 12 triangles, zero defects (binary + ASCII)
- cube + one degenerate triangle (two coincident vertices)
- cube + one duplicated triangle
- cube + one triangle with a flipped stored normal
- cube with one triangle removed: open rim (boundary edges, no
  non-manifold edges) — the classic "missing face" export error
- an empty file (error path)
"""
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "stl_repair_report.py"


def cube_tris(s=10.0, ox=0.0, oy=0.0, oz=0.0, flip_one=False):
    c = [(ox, oy, oz), (ox + s, oy, oz), (ox + s, oy + s, oz), (ox, oy + s, oz),
         (ox, oy, oz + s), (ox + s, oy, oz + s), (ox + s, oy + s, oz + s),
         (ox, oy + s, oz + s)]
    faces = [(0, 3, 2), (0, 2, 1), (4, 5, 6), (4, 6, 7),
             (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
             (1, 2, 6), (1, 6, 5), (3, 0, 4), (3, 4, 7)]
    tris = []
    for k, (a, b, d) in enumerate(faces):
        v1, v2, v3 = c[a], c[b], c[d]
        u = (v2[0] - v1[0], v2[1] - v1[1], v2[2] - v1[2])
        w = (v3[0] - v1[0], v3[1] - v1[1], v3[2] - v1[2])
        n = (u[1] * w[2] - u[2] * w[1],
             u[2] * w[0] - u[0] * w[2],
             u[0] * w[1] - u[1] * w[0])
        L = (n[0] ** 2 + n[1] ** 2 + n[2] ** 2) ** 0.5
        n = (n[0] / L, n[1] / L, n[2] / L)
        if flip_one and k == 0:
            n = (-n[0], -n[1], -n[2])
        tris.append((n, v1, v2, v3))
    return tris


def write_binary_stl(path, tris):
    with open(path, "wb") as f:
        f.write(b"\0" * 80)
        f.write(struct.pack("<I", len(tris)))
        for n, v1, v2, v3 in tris:
            f.write(struct.pack("<12fH", *n, *v1, *v2, *v3, 0))


def write_ascii_stl(path, tris):
    with open(path, "w", encoding="utf-8") as f:
        f.write("solid test\n")
        for n, v1, v2, v3 in tris:
            f.write(f" facet normal {n[0]} {n[1]} {n[2]}\n  outer loop\n")
            for v in (v1, v2, v3):
                f.write(f"   vertex {v[0]} {v[1]} {v[2]}\n")
            f.write("  endloop\n endfacet\n")
        f.write("endsolid test\n")


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def parse(r):
    assert r.returncode in (0, 1), r.stdout + r.stderr
    return json.loads(r.stdout)


def test_clean_cube_binary():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "cube.stl"
        write_binary_stl(p, cube_tris())
        r = run(str(p), "--json")
        assert r.returncode == 0, r.stdout + r.stderr
        data = json.loads(r.stdout)
        assert data["verdict"] == "CLEAN" and data["total_defects"] == 0, data
        assert data["triangles"] == 12, data
    print("test_clean_cube_binary PASS")


def test_clean_cube_ascii():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "cube_ascii.stl"
        write_ascii_stl(p, cube_tris())
        data = parse(run(str(p), "--json"))
        assert data["verdict"] == "CLEAN" and data["total_defects"] == 0, data
    print("test_clean_cube_ascii PASS")


def test_degenerate_triangle():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "degen.stl"
        tris = cube_tris()
        # Degenerate: two coincident vertices (zero area).
        tris.append(((0, 0, 1), (20, 20, 20), (20, 20, 20), (21, 20, 20)))
        write_binary_stl(p, tris)
        r = run(str(p), "--json", "--fail-on-error")
        assert r.returncode == 1, r.stdout + r.stderr
        data = json.loads(r.stdout)
        assert data["degenerate_triangles"] == 1, data
        assert data["degenerate_sample"] == [12], data
    print("test_degenerate_triangle PASS")


def test_duplicate_triangle():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "dup.stl"
        tris = cube_tris()
        tris.append(tris[0])  # exact duplicate of the first face
        write_binary_stl(p, tris)
        data = parse(run(str(p), "--json"))
        assert data["duplicate_triangles"] == 1, data
        assert data["verdict"] == "NEEDS-REPAIR", data
    print("test_duplicate_triangle PASS")


def test_flipped_normal():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "flip.stl"
        write_binary_stl(p, cube_tris(flip_one=True))
        data = parse(run(str(p), "--json"))
        assert data["flipped_normals"] == 1, data
        assert data["flipped_sample"] == [0], data
    print("test_flipped_normal PASS")


def test_missing_face_open_rim():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "hole.stl"
        write_binary_stl(p, cube_tris()[:-1])  # drop the last face
        data = parse(run(str(p), "--json"))
        # The dropped face leaves 3 boundary edges; nothing non-manifold.
        assert data["boundary_edges"] == 3, data
        assert data["nonmanifold_edges"] == 0, data
        assert data["verdict"] == "NEEDS-REPAIR", data
    print("test_missing_face_open_rim PASS")


def test_empty_file_errors():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "empty.stl"
        p.write_bytes(b"")
        r = run(str(p))
        assert r.returncode == 2 and "no triangles" in r.stderr, r.stderr
    print("test_empty_file_errors PASS")


def test_help():
    r = subprocess.run([sys.executable, str(TOOL), "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "--fail-on-error" in r.stdout
    print("test_help PASS")


if __name__ == "__main__":
    test_clean_cube_binary()
    test_clean_cube_ascii()
    test_degenerate_triangle()
    test_duplicate_triangle()
    test_flipped_normal()
    test_missing_face_open_rim()
    test_empty_file_errors()
    test_help()
    print("ALL PASS")
