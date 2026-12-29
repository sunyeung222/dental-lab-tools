#!/usr/bin/env python3
"""Final release pack: audit the collection, then write RELEASE notes.

A version number is a claim: "this set is complete and works". This
tool refuses to make that claim on faith. It audits the repository
first -- every planned tool present, every tool carrying README, main
script and self-test, every tool in the root index, roadmap fully
ticked -- and only then generates RELEASE-v1.0.0.md: totals by work
area, what the collection covers, how to verify it yourself (run the
whole-repo health check), data policy and licence. `--check` runs
the audit alone and exits 1 while anything is incomplete, so the
release notes can never be generated over a half-finished repo
without the gaps being printed in them.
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


def audit(root):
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
                roadmap[int(m.group(1))] = ("✅" in m.group(3),
                                            m.group(2))
    tools, problems = [], []
    for d in sorted(p for p in tools_dir.iterdir() if p.is_dir()):
        m = DIR_NUM.match(d.name)
        num = int(m.group(1)) if m else None
        mains = [p.name for p in d.glob("*.py")
                 if not p.name.startswith("test_")]
        entry = {"dir": d.name, "num": num,
                 "purpose": index.get(d.name, "")}
        tools.append(entry)
        if num is None:
            problems.append(f"{d.name}: no dayNN- prefix")
        if not (d / "README.md").exists():
            problems.append(f"{d.name}: missing README.md")
        if not mains:
            problems.append(f"{d.name}: missing main script")
        if not list(d.glob("test_*.py")):
            problems.append(f"{d.name}: missing self-test")
        if not entry["purpose"]:
            problems.append(f"{d.name}: missing root index row")
    present = {t["num"] for t in tools if t["num"] is not None}
    for num, (done, name) in sorted(roadmap.items()):
        if num not in present:
            problems.append(f"roadmap {num:03d} {name}: not built")
        elif not done:
            problems.append(f"roadmap {num:03d} {name}: not ticked done")
    return tools, roadmap, problems


def render(tools, roadmap, problems, version):
    by_cat = [(title, [t for t in tools
                       if categorise(t["dir"]) == title])
              for title, _ in CATEGORIES]
    lines = [
        f"# dental-lab-tools {version} — release notes / 发布说明",
        "",
        f"{len(tools)} small command-line tools for 3D-printed "
        "medical-device production, built one batch at a time from a "
        "clear-aligner production floor: anatomical models, surgical "
        "guides, post-op braces, orthotic insoles, implants, dental "
        "devices (fixed/removable prosthetics, orthodontics, "
        "implantology), sutures, and the production, post-processing "
        "and quality-control work around them.",
        "",
        f"共 {len(tools)} 个小工具，源于隐形矫治器生产一线，覆盖"
        "术前解剖模型、手术导板、术后支具、矫形鞋垫、植入物、"
        "齿科器械（固定义齿/活动义齿/正畸/种植）、手术缝合线，"
        "及其生产、后处理与质检。",
        "",
        "## Coverage / 覆盖面",
        "",
        "| work area | tools |",
        "|---|---|",
    ]
    for title, group in by_cat:
        if group:
            lines.append(f"| {title} | {len(group)} |")
    lines += [
        "",
        "## Ground rules every tool follows / 每件工具的规矩",
        "",
        "- Pure Python standard library; `python3 <tool>.py --help` "
        "always works, most tools take `--sample` for a synthetic demo.",
        "- Bilingual README (problem / input / output / real example) "
        "and a self-test on realistic synthetic data, including at "
        "least one edge or failure case.",
        "- Synthetic or public example data only. No company data, "
        "no patient data, no credentials — ever.",
        "- Screening estimates say so; nothing here replaces validated "
        "process parameters or clinical judgement.",
        "",
        "## Verify it yourself / 自己验",
        "",
        "```bash",
        "python3 tools/day87-repo-health-check/repo_health_check.py"
        "   # every self-test",
        "python3 tools/day90-final-index/final_index.py --check"
        "        # dirs vs index vs roadmap",
        "python3 tools/day91-final-release/final_release.py --check"
        "    # this release audit",
        "```",
        "",
        "Start at [INDEX.md](INDEX.md) (by work area) or "
        "[QUICKSTART.md](QUICKSTART.md) (run commands). "
        "Licence: MIT (see LICENSE).",
        "",
        "## Audit result / 审计结果",
        "",
    ]
    if problems:
        lines.append(f"NOT READY — {len(problems)} problem(s):")
        lines += [f"- {p}" for p in problems]
    else:
        lines.append(f"All {len(roadmap)} planned tools present and "
                     "ticked done; every tool has README, main script, "
                     "self-test and index row. 计划内工具全部建成并"
                     "勾选；每件均有 README、主程序、自测与索引行。")
    lines.append("")
    return "\n".join(lines)


def sample():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        d = root / "tools" / "day01-stl-inspect"
        d.mkdir(parents=True)
        (d / "main.py").write_text("print(1)\n", encoding="utf-8")
        (d / "README.md").write_text("# x\n", encoding="utf-8")
        (d / "test_main.py").write_text("# t\n", encoding="utf-8")
        (root / "README.md").write_text(
            "| 01 | [stl-inspect](tools/day01-stl-inspect/) | check |\n",
            encoding="utf-8")
        (root / "ROADMAP.md").write_text(
            "- 001 stl-inspect — check ✅ (2026-01-01)\n",
            encoding="utf-8")
        tools, roadmap, problems = audit(root)
        print(render(tools, roadmap, problems, "v1.0.0"))
        print(f"sample: {len(tools)} tools, {len(problems)} problems")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Audit the tool collection and generate release "
                    "notes; --check exits 1 while anything is "
                    "incomplete.")
    ap.add_argument("--root",
                    default=str(Path(__file__).resolve().parents[2]),
                    help="repo root containing tools/ (default: two "
                         "levels above this script)")
    ap.add_argument("--version", default="v1.0.0",
                    help="release version label (default v1.0.0)")
    ap.add_argument("--out",
                    help="output path (default "
                         "<root>/RELEASE-<version>.md)")
    ap.add_argument("--check", action="store_true",
                    help="audit only; exit 1 listing problems")
    ap.add_argument("--sample", action="store_true",
                    help="run on a synthetic one-tool repo")
    args = ap.parse_args(argv)
    if args.sample:
        return sample()
    root = Path(args.root)
    tools, roadmap, problems = audit(root)
    if not tools:
        print("error: no tool directories found", file=sys.stderr)
        return 2
    if args.check:
        for p in problems:
            print(f"PROBLEM {p}")
        print(f"audit: {len(tools)} tools, {len(roadmap)} planned, "
              f"{len(problems)} problems")
        return 1 if problems else 0
    out = Path(args.out) if args.out else \
        root / f"RELEASE-{args.version}.md"
    out.write_text(render(tools, roadmap, problems, args.version),
                   encoding="utf-8")
    print(f"wrote {out} ({len(tools)} tools, "
          f"{len(problems)} problems)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
