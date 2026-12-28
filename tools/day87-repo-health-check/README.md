# Day 87 — repo-health-check / 全仓自测一键跑

## What problem it solves / 解决什么问题

A toolbox that grows by three tools a day rots silently: an early
tool can break when a shared convention changes (an index row not
added, a renamed column), and nobody notices until a user hits it.
This runner discovers every `tools/day*/test_*.py`, runs each
self-test in its own subprocess with a timeout, and prints a
PASS / FAIL / TIMEOUT / MISSING-TEST table with the failing test's
last output line. Exit code 1 on anything not PASS, so it can gate a
release. On its first full run here it caught exactly that class of
drift: the day-30 index test failing because new tool directories
existed before their index rows did.

每天多三个工具的工具箱会悄悄腐烂：早期工具可能因共享约定变化而
坏掉（索引行没加、列名改了），没人发现，直到用户撞上。本工具
自动发现所有 `tools/day*/test_*.py`，每个自测在独立子进程里带
超时运行，输出 PASS / FAIL / TIMEOUT / MISSING-TEST 表，并附失败
测试的最后一行输出。任一非 PASS 退出码 1，可作发布门禁。它在
本仓首跑就抓到了这类漂移：新工具目录已建、索引行未加，day30
索引测试因此 FAIL。

## Input / output / 输入输出

Input: `--root` repo root containing `tools/` (default: two levels
above this script, so it works in place with no arguments).
`--only <substring>` runs a subset (e.g. `day5`, `stl`);
`--timeout <seconds>` per test (default 60); `--out file.csv` also
writes `tool,status,seconds,note`. Output: one line per check plus a
summary with counts and total time. Exit 0 all PASS, 1 any
FAIL/TIMEOUT/MISSING-TEST, 2 bad input (no `tools/`, no match,
non-positive timeout).

输入：`--root` 含 `tools/` 的仓库根（默认本脚本上两级，原地零
参数可用）。`--only <子串>` 只跑子集（如 `day5`、`stl`）；
`--timeout <秒>` 单测超时（默认 60）；`--out 文件.csv` 另写
`tool,status,seconds,note`。输出：每项一行 + 计数与总时长汇总。
全 PASS 退出 0，有 FAIL/TIMEOUT/MISSING-TEST 退出 1，输入错
（无 `tools/`、无匹配、超时非正）退出 2。

## Usage / 用法

```bash
python3 repo_health_check.py                 # whole repo
python3 repo_health_check.py --only stl      # subset
python3 repo_health_check.py --timeout 30 --out health.csv
```

```
$ python3 repo_health_check.py --only day86
day86-print-queue-planner PASS           1.6s
summary: 1 checks (PASS 1), 1.6s total
```

## Notes / 说明

Tests run with the tool directory as working directory, matching how
each self-test is run by hand. A tool directory without a
`test_*.py` is reported, never silently skipped — in this repo every
tool is required to ship one.

自测以工具目录为工作目录运行，与手动跑法一致。没有 `test_*.py`
的工具目录会被点名报告，绝不静默跳过——本仓每个工具都必须带自测。
