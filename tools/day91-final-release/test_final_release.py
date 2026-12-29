#!/usr/bin/env python3
"""Self-test for final_release: complete vs incomplete synthetic repos."""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import final_release as fr  # noqa: E402

PASS = []


def check(name, cond):
    PASS.append(cond)
    print(f"{'ok' if cond else 'FAIL'} {name}")


def make_repo(root, complete=True):
    d = root / "tools" / "day01-stl-inspect"
    d.mkdir(parents=True)
    (d / "main.py").write_text("print(1)\n", encoding="utf-8")
    if complete:
        (d / "README.md").write_text("# x\n", encoding="utf-8")
        (d / "test_main.py").write_text("# t\n", encoding="utf-8")
    (root / "README.md").write_text(
        "| 01 | [stl-inspect](tools/day01-stl-inspect/) | check |\n"
        if complete else "# no index rows\n", encoding="utf-8")
    (root / "ROADMAP.md").write_text(
        "- 001 stl-inspect — check ✅ (2026-01-01)\n"
        + ("" if complete else "- 002 thermo-log — log\n"),
        encoding="utf-8")


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    make_repo(root, complete=True)
    tools, roadmap, problems = fr.audit(root)
    check("complete repo: no problems", problems == [])
    notes = fr.render(tools, roadmap, problems, "v1.0.0")
    check("notes carry version + coverage table",
          "v1.0.0" in notes and "STL & mesh" in notes)
    check("notes carry verify commands", "repo_health_check" in notes)
    check("notes audit clean", "All 1 planned tools" in notes)
    r = subprocess.run([sys.executable, str(HERE / "final_release.py"),
                        "--root", str(root), "--check"],
                       capture_output=True, text=True)
    check("CLI --check exits 0 when complete", r.returncode == 0)
    r = subprocess.run([sys.executable, str(HERE / "final_release.py"),
                        "--root", str(root)],
                       capture_output=True, text=True)
    check("CLI writes RELEASE-v1.0.0.md",
          r.returncode == 0 and (root / "RELEASE-v1.0.0.md").exists())

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    make_repo(root, complete=False)
    tools, roadmap, problems = fr.audit(root)
    joined = "\n".join(problems)
    check("incomplete: missing README named", "missing README" in joined)
    check("incomplete: missing self-test named",
          "missing self-test" in joined)
    check("incomplete: missing index row named",
          "missing root index row" in joined)
    check("incomplete: unbuilt plan named", "not built" in joined)
    notes = fr.render(tools, roadmap, problems, "v1.0.0")
    check("notes refuse readiness", "NOT READY" in notes)
    r = subprocess.run([sys.executable, str(HERE / "final_release.py"),
                        "--root", str(root), "--check"],
                       capture_output=True, text=True)
    check("CLI --check exits 1 when incomplete", r.returncode == 1)
    r = subprocess.run([sys.executable, str(HERE / "final_release.py"),
                        "--root", str(root)],
                       capture_output=True, text=True)
    check("CLI generation over gaps exits 1", r.returncode == 1)

r = subprocess.run([sys.executable, str(HERE / "final_release.py"),
                    "--sample"], capture_output=True, text=True)
check("--sample runs clean",
      r.returncode == 0 and "0 problems" in r.stdout)
r = subprocess.run([sys.executable, str(HERE / "final_release.py"),
                    "--help"], capture_output=True, text=True)
check("--help works", r.returncode == 0 and "--check" in r.stdout)

print(f"{sum(PASS)}/{len(PASS)} passed")
sys.exit(0 if all(PASS) else 1)
