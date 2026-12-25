#!/usr/bin/env python3
"""Self-test: dirty case folder, pattern mode, clean folder, missing dir."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "file_naming_lint.py")


def run(*args):
    return subprocess.run([sys.executable, TOOL, *args],
                          capture_output=True, text=True)


def touch(root, name):
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(b"solid x\nendsolid x\n")


def main():
    with tempfile.TemporaryDirectory() as td:
        touch(td, "CASE-000101_upper_v1.stl")          # clean
        touch(td, "CASE-000102 lower final.STL")       # space+chaos+upper ext
        touch(td, "病例000103上颌.stl")                 # non-ascii
        touch(td, "CASE-000104_upper.stl.stl")         # double ext
        touch(td, "CASE-000105_upper (1).stl")         # copy marker
        touch(td, "sub/CASE-000106_upper.stl")
        touch(td, "sub/case-000106_upper.stl")         # case-only duplicate
        touch(td, "notes.txt")                          # outside ext filter

        r = run(td)
        assert r.returncode == 0, r.stderr
        for code in ("SPACE", "VERSION-CHAOS", "UPPERCASE-EXT", "NON-ASCII",
                     "DOUBLE-EXT", "COPY-MARKER", "CASE-ONLY-DUPLICATE"):
            assert code in r.stdout, (code, r.stdout)
        assert "7 file(s) checked, 1 clean" in r.stdout, r.stdout

        r = run(td, "--strict")
        assert r.returncode == 1

        r = run(td, "--pattern", r"CASE-\d{6}_(upper|lower)_v\d+\.stl")
        assert "PATTERN-MISMATCH" in r.stdout, r.stdout

        r = run(td, "--ext", "all")
        assert "8 file(s) checked" in r.stdout, r.stdout

        clean_dir = os.path.join(td, "clean")
        touch(clean_dir, "CASE-000201_upper_v1.stl")
        touch(clean_dir, "CASE-000201_lower_v1.stl")
        r = run(clean_dir, "--strict")
        assert r.returncode == 0 and "2 clean" in r.stdout, r.stdout

        r = run(os.path.join(td, "does-not-exist"))
        assert r.returncode == 2

        r = run("--help")
        assert r.returncode == 0 and "require-token" in r.stdout
    print("PASS file-naming-lint")


if __name__ == "__main__":
    main()
