#!/usr/bin/env python3
"""Quick-start pack: one-page command cheat sheet for the whole repo.

Ninety tools are useless if a new technician cannot find the right
one in a minute. This generator scans tools/day*/, takes each tool's
one-line purpose from the root README index, groups tools by work
area (STL/mesh, thermoforming/aligner, insole/biomechanics, dental
devices, QMS/production), and writes QUICKSTART.md with the exact
command to run each one. `--check` instead verifies the pack's
preconditions: every tool directory has a README, a main script and
a self-test, and every tool appears in the root index -- the three
things that silently rot as the repo grows.
"""
import argparse
import re
import sys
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
    ("QMS & production / 质量体系与生产",
     ()),
]
INDEX_ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*\[([^\]]+)\]\(tools/([^)/]+)/\)"
                       r"\s*\|\s*(.*?)\s*\|?\s*$")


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
    tools = []
    for d in sorted(p for p in tools_dir.iterdir() if p.is_dir()):
        mains = sorted(p.name for p in d.glob("*.py")
                       if not p.name.startswith("test_"))
        tools.append({
            "dir": d.name,
            "main": mains[0] if mains else "",
            "has_readme": (d / "README.md").exists(),
            "has_test": bool(list(d.glob("test_*.py"))),
            "purpose": index.get(d.name, ""),
        })
    return tools


def categorise(dir_name):
    name = dir_name.split("-", 1)[1] if "-" in dir_name else dir_name
    for title, keys in CATEGORIES:
        if any(k in name for k in keys):
            return title
    return CATEGORIES[-1][0]


def render(tools):
    lines = [
        "# Quick start / 快速上手",
        "",
        f"{len(tools)} command-line tools for 3D-printed medical-device "
        "production (aligners, dental models, guides, braces, insoles) "
        "and its quality system. Pure Python standard library; every "
        "tool runs the same way:",
        "",
        "```bash",
        "python3 tools/<tool-dir>/<script>.py --help    # options",
        "python3 tools/<tool-dir>/<script>.py --sample  # synthetic demo "
        "(most tools)",
        "```",
        "",
        f"共 {len(tools)} 个命令行工具，服务 3D 打印医疗器械生产"
        "（矫治器、牙科模型、导板、支具、鞋垫）及其质量体系。"
        "纯 Python 标准库；每个工具跑法一致：先 `--help` 看参数，"
        "多数工具 `--sample` 可看合成示例。全部示例数据为合成，"
        "不含公司/患者数据。",
        "",
    ]
    for title, _ in CATEGORIES:
        group = [t for t in tools if categorise(t["dir"]) == title]
        if not group:
            continue
        lines += [f"## {title} ({len(group)})", "",
                  "| tool | what it does | run |",
                  "|---|---|---|"]
        for t in group:
            purpose = t["purpose"] or "(see tool README)"
            lines.append(f"| [{t['dir']}](tools/{t['dir']}/) | {purpose} "
                         f"| `python3 tools/{t['dir']}/{t['main']} --help` |")
        lines.append("")
    lines += [
        "## Whole-repo checks / 全仓检查",
        "",
        "```bash",
        "python3 tools/day87-repo-health-check/repo_health_check.py"
        "   # run every self-test",
        "python3 tools/day88-demo-data-gen/demo_data_gen.py"
        "           # synthetic demo dataset",
        "python3 tools/day89-quick-start-pack/quick_start_pack.py --check",
        "```",
        "",
    ]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Generate QUICKSTART.md (grouped command cheat "
                    "sheet) from tools/day*/ + root README index, or "
                    "--check pack preconditions.")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]),
                    help="repo root containing tools/ (default: two "
                         "levels above this script)")
    ap.add_argument("--out", help="output path (default <root>/QUICKSTART.md)")
    ap.add_argument("--check", action="store_true",
                    help="verify every tool has README/main/test and an "
                         "index row; exit 1 listing gaps")
    args = ap.parse_args(argv)
    root = Path(args.root)
    tools = scan(root)
    if not tools:
        print("error: no tool directories found", file=sys.stderr)
        return 2

    if args.check:
        gaps = []
        for t in tools:
            if not t["has_readme"]:
                gaps.append(f"{t['dir']}: missing README.md")
            if not t["main"]:
                gaps.append(f"{t['dir']}: missing main script")
            if not t["has_test"]:
                gaps.append(f"{t['dir']}: missing test_*.py")
            if not t["purpose"]:
                gaps.append(f"{t['dir']}: missing root README index row")
        for g in gaps:
            print(f"GAP {g}")
        print(f"check: {len(tools)} tools, {len(gaps)} gaps")
        return 1 if gaps else 0

    out = Path(args.out) if args.out else root / "QUICKSTART.md"
    out.write_text(render(tools), encoding="utf-8")
    print(f"wrote {out} ({len(tools)} tools, "
          f"{sum(1 for t in tools if t['purpose'])} with index purpose)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
