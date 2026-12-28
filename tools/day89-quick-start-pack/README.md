# Day 89 — quick-start-pack / 一页快速上手

## What problem it solves / 解决什么问题

Ninety tools are useless if a new technician cannot find the right
one in a minute, and a hand-maintained cheat sheet drifts out of
date within a week. This generator scans `tools/day*/`, takes each
tool's one-line purpose from the root README index, groups tools by
work area (STL/mesh, thermoforming/aligner, insole/biomechanics,
dental & surgical devices, QMS/production), and writes
`QUICKSTART.md` with the exact command to run each one. Regenerate
it whenever tools are added; `--check` verifies the preconditions
that silently rot — every tool has a README, a main script, a
self-test, and a root index row.

九十个工具若新技术员一分钟找不到对的那个，就等于没有；手维护的
速查表一周就过期。本生成器扫描 `tools/day*/`，从根 README 索引
取每个工具的一行用途，按工作域分组（STL/网格、热成型/矫治器、
鞋垫/生物力学、齿科与外科器械、质量体系/生产），写出带确切
运行命令的 `QUICKSTART.md`。新增工具后重跑即可；`--check` 核
那些会悄悄腐烂的前提——每个工具都有 README、主程序、自测与
根索引行。

## Input / output / 输入输出

Input: `--root` repo root (default two levels above this script).
Output: `<root>/QUICKSTART.md` (or `--out path`) — grouped tables of
tool / purpose / run command, plus the whole-repo check commands.
With `--check`: prints one `GAP` line per missing README/main/test/
index row and a summary; exit 1 if any gap, else 0. A tool missing
from the index still appears in the pack with "(see tool README)"
rather than being dropped.

输入：`--root` 仓库根（默认本脚本上两级）。输出：
`<root>/QUICKSTART.md`（或 `--out 路径`）——按组排列的工具/用途/
运行命令表，附全仓检查命令。`--check` 时逐条打印缺失的
README/主程序/自测/索引行（`GAP` 行）与汇总，有缺口退出 1。
未进索引的工具仍会出现在速查表里并标注 "(see tool README)"，
不会被丢掉。

## Usage / 用法

```bash
python3 quick_start_pack.py            # regenerate QUICKSTART.md
python3 quick_start_pack.py --check    # verify pack preconditions
```

```
$ python3 quick_start_pack.py --check
check: 89 tools, 0 gaps
$ python3 quick_start_pack.py
wrote .../QUICKSTART.md (89 tools, 89 with index purpose)
```

## Notes / 说明

Grouping is by directory-name keywords with QMS/production as the
catch-all, so a new tool lands somewhere sensible with no config.
The purpose text is never invented here — it comes from the root
index, keeping one source of truth.

分组按目录名关键词，质量体系/生产兜底，新工具无需配置即落入
合理组别。用途文字不在此编造——取自根索引，保持单一事实源。
