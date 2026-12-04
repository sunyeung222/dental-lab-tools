import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def write_binary_stl(path: Path, tris):
    with open(path, "wb") as f:
        f.write(b"\0" * 80)
        f.write(struct.pack("<I", len(tris)))
        for v1, v2, v3 in tris:
            f.write(struct.pack("<12fH", 0, 0, 1, *v1, *v2, *v3, 0))


def cube_tris(s=10.0):
    # 12 triangles of an axis-aligned cube [0,s]^3, outward normals by winding.
    c = [(0, 0, 0), (s, 0, 0), (s, s, 0), (0, s, 0),
         (0, 0, s), (s, 0, s), (s, s, s), (0, s, s)]
    faces = [(0, 3, 2), (0, 2, 1), (4, 5, 6), (4, 6, 7),
             (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
             (1, 2, 6), (1, 6, 5), (3, 0, 4), (3, 4, 7)]
    return [(c[a], c[b], c[d]) for a, b, d in faces]


def test_cube(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "cube.stl"
        write_binary_stl(p, cube_tris())
        sys.path.insert(0, str(HERE))
        from stl_inspect import inspect
        r = inspect(p)
        assert r["triangles"] == 12, r
        assert abs(r["volume_mm3_signed"] - 1000.0) < 1.0, r
        assert r["size_xyz_mm"] == [10.0, 10.0, 10.0], r
        assert r["watertight_by_edges"] is True, r
        assert r["degenerate_triangles"] == 0, r
    print("test_cube PASS")


if __name__ == "__main__":
    test_cube()
