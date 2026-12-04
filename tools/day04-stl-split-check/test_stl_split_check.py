"""Self-test for stl_split_check.py.

Synthetic STLs built in-memory:
- a 10 mm cube (1 shell, volume 1000 mm^3) in binary and ASCII form
- cube + a small detached tetrahedron (2 shells; the tetra is flagged tiny)
- an empty file (error path)
"""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "stl_split_check.py"


def cube_tris(s=10.0, ox=0.0, oy=0.0, oz=0.0):
    c = [(ox, oy, oz), (ox + s, oy, oz), (ox + s, oy + s, oz), (ox, oy + s, oz),
         (ox, oy, oz + s), (ox + s, oy, oz + s), (ox + s, oy + s, oz + s),
         (ox, oy + s, oz + s)]
    faces = [(0, 3, 2), (0, 2, 1), (4, 5, 6), (4, 6, 7),
             (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
             (1, 2, 6), (1, 6, 5), (3, 0, 4), (3, 4, 7)]
    return [(c[a], c[b], c[d]) for a, b, d in faces]


def tet_tris(s=1.0, ox=50.0, oy=50.0, oz=50.0):
    c = [(ox, oy, oz), (ox + s, oy, oz), (ox, oy + s, oz), (ox, oy, oz + s)]
    faces = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)]
    return [(c[a], c[b], c[d]) for a, b, d in faces]


def write_binary_stl(path, tris):
    with open(path, "wb") as f:
        f.write(b"\0" * 80)
        f.write(struct.pack("<I", len(tris)))
        for v1, v2, v3 in tris:
            f.write(struct.pack("<12fH", 0, 0, 1, *v1, *v2, *v3, 0))


def write_ascii_stl(path, tris):
    with open(path, "w", encoding="utf-8") as f:
        f.write("solid test\n")
        for v1, v2, v3 in tris:
            f.write(" facet normal 0 0 1\n  outer loop\n")
            for v in (v1, v2, v3):
                f.write(f"   vertex {v[0]} {v[1]} {v[2]}\n")
            f.write("  endloop\n endfacet\n")
        f.write("endsolid test\n")


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def test_single_shell_binary():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "cube.stl"
        write_binary_stl(p, cube_tris())
        r = run(str(p), "--json")
        assert r.returncode == 0, r.stdout + r.stderr
        import json
        data = json.loads(r.stdout)
        assert data["shells"] == 1 and data["verdict"] == "SINGLE-SOLID", data
        assert data["shell_list"][0]["triangles"] == 12, data
        assert abs(data["shell_list"][0]["volume_mm3"] - 1000.0) < 1.0, data
    print("test_single_shell_binary PASS")


def test_single_shell_ascii():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "cube_ascii.stl"
        write_ascii_stl(p, cube_tris())
        r = run(str(p), "--json")
        assert r.returncode == 0, r.stdout + r.stderr
        import json
        data = json.loads(r.stdout)
        assert data["shells"] == 1 and data["triangles"] == 12, data
    print("test_single_shell_ascii PASS")


def test_two_shells_with_dust():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "two.stl"
        write_binary_stl(p, cube_tris() + tet_tris())
        r = run(str(p), "--json", "--fail-on-multi")
        assert r.returncode == 1, r.stdout + r.stderr  # multi-shell exit
        import json
        data = json.loads(r.stdout)
        assert data["shells"] == 2, data
        assert data["shell_list"][0]["triangles"] == 12, data
        assert data["shell_list"][1]["triangles"] == 4, data
        assert data["suspicious_shells"] == 1, data  # the tiny tet
        assert data["shell_list"][1]["flags"], data
    print("test_two_shells_with_dust PASS")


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
    assert r.returncode == 0 and "--fail-on-multi" in r.stdout
    print("test_help PASS")


if __name__ == "__main__":
    test_single_shell_binary()
    test_single_shell_ascii()
    test_two_shells_with_dust()
    test_empty_file_errors()
    test_help()
    print("ALL PASS")
