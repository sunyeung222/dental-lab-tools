#!/usr/bin/env python3
"""Final index: one navigable INDEX.md for the whole tool collection.

After ninety tools, the root README table alone no longer answers the
two questions a new technician actually asks: "which tool do I need
for this job?" and "is anything in here broken or half-finished?".
This generator scans tools/day*/, cross-checks three sources that
drift apart silently -- the tool directories, the root README index
rows, and the ROADMAP plan lines -- and writes INDEX.md grouped by
work area (STL/mesh, thermoforming/aligner, insole/biomechanics,
dental & surgical devices, QMS/production, repo meta-tools) with a
reconciliation section naming every mismatch. `--check` runs only
the reconciliation and exits 1 on any gap, so it can gate a release.
"""
import argparse
import re
import sys
import tempfile
from pathlib import Path

CATEGORIES = [
    ("STL & mesh / STL 与网格",
     ("stl", "mesh", "nesting", "gcode", "support-volume")),
    ("Thermoforming & aligner / 热成型与矫治器",
     ("thermo", "film", "aligner", "forming", "polish", "postcure")),
    ("Insole & biomechanics / 鞋垫与生物力学",
     ("insole", "febio", "plantar", "pressure", "foot", "gait", "brace")),
    ("Dental & surgical devices / 齿科与外科器械",
     ("denture", "implant", "guide", "suture", "preop")),
    ("Repo meta-tools / 仓库元工具",
     ("index", "release", "health-check", "quick-start", "demo-data")),
    ("QMS & production / 质量体系与生产", ()),
]
INDEX_ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*\[([^\]]+)\]\(tools/([^)/]+)/\)"
                       r"\s*\|\s*(.*?)\s*\|?\s*$")
ROADMAP_ROW = re.compile(r"^-\s*(\d{3})\s+([a-z0-9-]+)\s+—\s+(.*?)\s*$")
DIR_NUM = re.compile(r"^day(\d+)-")


def categorise(dir_name):
    name = dir_name.split("-", 1)[1] if "-" in dir_name else dir_name
    for title, keys in CATEGORIES:
        if any(k in name for k in keys):
            return title
    return CATEGORIES[-1][0]


def scan(root):
    tools_dir = root / "tools"
    if not tools_dir.is_dir():
        raise SystemExit(f"error: no tools/ directory under {root}")
    index = {}
    readme = root / "README.md"
    if readme.exists():
        for line in readme.read_text(encoding="utf-8").splitlines():
            m = INDEX_ROW.match(line)
            if m:
                index[m.group(3)] = m.group(4)
    roadmap = {}
    rm = root / "ROADMAP.md"
    if rm.exists():
        for line in rm.read_text(encoding="utf-8").splitlines():
            m = ROADMAP_ROW.match(line)
            if m:
                roadmap[int(m.group(1))] = {
                    "name": m.group(2),
                    "done": "✅" in m.group(3),
                }
    tools = []
    for d in sorted(p for p in tools_dir.iterdir() if p.is_dir()):
        m = DIR_NUM.match(d.name)
        mains = sorted(p.name for p in d.glob("*.py")
                       if not p.name.startswith("test_"))
        tools.append({
            "dir": d.name,
            "num": int(m.group(1)) if m else None,
            "main": mains[0] if mains else "",
            "has_readme": (d / "README.md").exists(),
            "has_test": bool(list(d.glob("test_*.py"))),
            "purpose": index.get(d.name, ""),
        })
    return tools, roadmap


def gaps(tools, roadmap):
    out = []
    present = {t["num"] for t in tools if t["num"] is not None}
    for t in tools:
        if t["num"] is None:
            out.append(f"{t['dir']}: directory name has no dayNN- prefix")
        if not t["has_readme"]:
            out.append(f"{t['dir']}: missing README.md")
        if not t["main"]:
            out.append(f"{t['dir']}: missing main script")
        if not t["has_test"]:
            out.append(f"{t['dir']}: missing test_*.py")
        if not t["purpose"]:
            out.append(f"{t['dir']}: missing root README index row")
        if t["num"] is not None and roadmap and t["num"] not in roadmap:
            out.append(f"{t['dir']}: not in ROADMAP plan")
    for num, plan in sorted(roadmap.items()):
        if num not in present:
            state = "marked done but" if plan["done"] else "planned,"
            out.append(f"roadmap {num:03d} {plan['name']}: {state} "
                       f"no tools/day{num:02d}-* directory")
        elif not plan["done"]:
            out.append(f"roadmap {num:03d} {plan['name']}: directory "
                       f"exists but plan line not ticked done")
    return out


def render(tools, roadmap):
    found = gaps(tools, roadmap)
    lines = [
        "# Final index / 最终索引",
        "",
        f"{len(tools)} command-line tools for 3D-printed medical-device "
        "production (clear aligners, dental models, surgical guides, "
        "braces, orthotic insoles, implants, sutures) and its quality "
        "system. Pure Python standard library, synthetic example data "
        "only. Start with [QUICKSTART.md](QUICKSTART.md) for run "
        "commands, or pick by work area below.",
        "",
        f"共 {len(tools)} 个命令行工具，服务 3D 打印医疗器械生产"
        "（隐形矫治器、牙科模型、手术导板、支具、矫形鞋垫、植入物、"
        "缝合线）及其质量体系。纯 Python 标准库，仅合成示例数据。"
        "先看 QUICKSTART.md 学跑法，或按下方工作领域选工具。",
        "",
        "## By work area / 按工作领域",
        "",
    ]
    for title, _ in CATEGORIES:
        group = [t for t in tools if categorise(t["dir"]) == title]
        if group:
            lines.append(f"- {title}: {len(group)} tools")
    lines.append("")
    for title, _ in CATEGORIES:
        group = [t for t in tools if categorise(t["dir"]) == title]
        if not group:
            continue
        lines += [f"## {title} ({len(group)})", "",
                  "| # | tool | what it does |",
                  "|---|---|---|"]
        for t in group:
            num = f"{t['num']:02d}" if t["num"] is not None else "??"
            lines.append(f"| {num} | [{t['dir']}](tools/{t['dir']}/) "
                         f"| {t['purpose'] or '(see tool README)'} |")
        lines.append("")
    lines += ["## Reconciliation / 三方对账", ""]
    if found:
        lines.append(f"{len(found)} mismatch(es) between tool "
                     "directories, README index and ROADMAP:")
        lines += [f"- {g}" for g in found]
    else:
        lines.append("Directories, README index rows and ROADMAP plan "
                     "lines all agree; every tool has README, main "
                     "script and self-test.")
        lines.append("")
        lines.append("目录、README 索引行与 ROADMAP 计划行三方一致；"
                     "每个工具均有 README、主程序与自测。")
    lines.append("")
    return "\n".join(lines)


def sample():
    """Synthetic mini-repo: one complete tool, one planted gap."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, complete in (("day01-stl-inspect", True),
                               ("day02-thermo-log", False)):
            d = root / "tools" / name
            d.mkdir(parents=True)
            (d / "main.py").write_text("print('hi')\n", encoding="utf-8")
            if complete:
                (d / "README.md").write_text("# x\n", encoding="utf-8")
                (d / "test_main.py").write_text("# t\n", encoding="utf-8")
        (root / "README.md").write_text(
            "| 01 | [stl-inspect](tools/day01-stl-inspect/) | STL check |\n"
            "| 02 | [thermo-log](tools/day02-thermo-log/) | log |\n",
            encoding="utf-8")
        (root / "ROADMAP.md").write_text(
            "- 001 stl-inspect — check ✅ (2026-01-01)\n"
            "- 002 thermo-log — log ✅ (2026-01-02)\n"
            "- 003 not-built — later\n", encoding="utf-8")
        tools, roadmap = scan(root)
        print(render(tools, roadmap))
        print(f"sample: {len(tools)} tools, "
              f"{len(gaps(tools, roadmap))} planted gaps found")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Generate INDEX.md (final categorised index) and "
                    "reconcile tool dirs vs README index vs ROADMAP; "
                    "--check exits 1 on any gap.")
    ap.add_argument("--root",
                    default=str(Path(__file__).resolve().parents[2]),
                    help="repo root containing tools/ (default: two "
                         "levels above this script)")
    ap.add_argument("--out", help="output path (default <root>/INDEX.md)")
    ap.add_argument("--check", action="store_true",
                    help="reconciliation only; exit 1 listing gaps")
    ap.add_argument("--sample", action="store_true",
                    help="run on a synthetic mini-repo with planted gaps")
    args = ap.parse_args(argv)
    if args.sample:
        return sample()
    root = Path(args.root)
    tools, roadmap = scan(root)
    if not tools:
        print("error: no tool directories found", file=sys.stderr)
        return 2
    found = gaps(tools, roadmap)
    if args.check:
        for g in found:
            print(f"GAP {g}")
        print(f"check: {len(tools)} tools, {len(roadmap)} roadmap "
              f"entries, {len(found)} gaps")
        return 1 if found else 0
    out = Path(args.out) if args.out else root / "INDEX.md"
    out.write_text(render(tools, roadmap), encoding="utf-8")
    print(f"wrote {out} ({len(tools)} tools, {len(found)} gaps)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
