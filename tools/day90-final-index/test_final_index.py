#!/usr/bin/env python3
"""Self-test for final_index: synthetic repos, complete and gapped."""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import final_index as fi  # noqa: E402

PASS = []


def check(name, cond):
    PASS.append(cond)
    print(f"{'ok' if cond else 'FAIL'} {name}")


def make_repo(root, tools, roadmap_lines):
    rows = []
    for num, slug, complete in tools:
        d = root / "tools" / f"day{num:02d}-{slug}"
        d.mkdir(parents=True)
        (d / "main.py").write_text("print(1)\n", encoding="utf-8")
        if complete:
            (d / "README.md").write_text("# x\n", encoding="utf-8")
            (d / "test_main.py").write_text("# t\n", encoding="utf-8")
            rows.append(f"| {num:02d} | [{slug}](tools/day{num:02d}-"
                        f"{slug}/) | purpose {slug} |")
    (root / "README.md").write_text("\n".join(rows) + "\n",
                                    encoding="utf-8")
    (root / "ROADMAP.md").write_text("\n".join(roadmap_lines) + "\n",
                                     encoding="utf-8")


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    make_repo(root,
              [(1, "stl-inspect", True), (2, "thermo-log", True),
               (3, "capa-tracker", True)],
              ["- 001 stl-inspect — check ✅ (2026-01-01)",
               "- 002 thermo-log — log ✅ (2026-01-02)",
               "- 003 capa-tracker — capa ✅ (2026-01-03)"])
    tools, roadmap = fi.scan(root)
    check("complete repo: 3 tools scanned", len(tools) == 3)
    check("complete repo: zero gaps", fi.gaps(tools, roadmap) == [])
    text = fi.render(tools, roadmap)
    check("render groups by work area",
          "STL & mesh" in text and "QMS & production" in text)
    check("render carries purposes", "purpose thermo-log" in text)
    check("render reconciliation clean", "all agree" in text)
    r = subprocess.run([sys.executable, str(HERE / "final_index.py"),
                        "--root", str(root), "--check"],
                       capture_output=True, text=True)
    check("CLI --check exits 0 on complete repo", r.returncode == 0)

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    # day02 incomplete (no README/test/index row), roadmap 003 missing
    # directory, roadmap 002 not ticked: four distinct gap kinds.
    make_repo(root,
              [(1, "stl-inspect", True), (2, "thermo-log", False)],
              ["- 001 stl-inspect — check ✅ (2026-01-01)",
               "- 002 thermo-log — log",
               "- 003 guide-check — guide ✅ (2026-01-03)"])
    tools, roadmap = fi.scan(root)
    found = fi.gaps(tools, roadmap)
    joined = "\n".join(found)
    check("gapped repo: missing README named",
          "day02-thermo-log: missing README.md" in joined)
    check("gapped repo: missing test named", "missing test" in joined)
    check("gapped repo: missing index row named",
          "missing root README index row" in joined)
    check("gapped repo: unticked plan named", "not ticked" in joined)
    check("gapped repo: done-but-absent named",
          "marked done but" in joined)
    r = subprocess.run([sys.executable, str(HERE / "final_index.py"),
                        "--root", str(root), "--check"],
                       capture_output=True, text=True)
    check("CLI --check exits 1 on gapped repo", r.returncode == 1)
    r = subprocess.run([sys.executable, str(HERE / "final_index.py"),
                        "--root", str(root / "nope"), "--check"],
                       capture_output=True, text=True)
    check("CLI errors on root without tools/", r.returncode != 0)

r = subprocess.run([sys.executable, str(HERE / "final_index.py"),
                    "--sample"], capture_output=True, text=True)
check("--sample runs and finds planted gaps",
      r.returncode == 0 and "planted gaps" in r.stdout)
r = subprocess.run([sys.executable, str(HERE / "final_index.py"),
                    "--help"], capture_output=True, text=True)
check("--help works", r.returncode == 0 and "--check" in r.stdout)
check("categorise: meta before QMS",
      fi.categorise("day90-final-index").startswith("Repo"))
check("categorise: unknown falls to QMS",
      fi.categorise("day99-zzz").startswith("QMS"))

print(f"{sum(PASS)}/{len(PASS)} passed")
sys.exit(0 if all(PASS) else 1)
