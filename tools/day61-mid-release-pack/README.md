# Day 61 — mid-release-pack

中期打包审计 / Mid-release pack audit for a `dayNN-<name>` tool collection.

## 解决什么问题 / Problem

工具攒到六十个、要打 v0.5.0 中期版（或 v1.0.0 收官）时，靠人眼逐个文件夹核"主程序在不在、自测在不在、README 在不在、编号有没有缺号重号、根目录索引漏没漏、还有没有没写完的 TODO 标记和写死的个人路径"，必然漏。本工具一次扫描整个 `tools/` 树，生成发布清单（Markdown 表：编号/工具/主程序/自测/README）并给出 PASS/FAIL 判定：缺文件、缺号、重号、索引缺行/重行、未完成标记、硬编码个人路径逐项报出。发布从证据出发，不靠记忆。同样适用于任何按天/按编号攒的脚本集、SOP 模板集打包前审计。

At sixty tools, tagging a v0.5.0 mid-release (or the v1.0.0 finale) by eyeballing every folder — main program? self-test? README? gaps or duplicate day numbers? root index complete? leftover unfinished markers or hard-coded personal paths? — guarantees misses. This tool scans the whole `tools/` tree once, emits a release manifest table, and returns a PASS/FAIL verdict with every defect named. Releases get cut from evidence, not memory. It works for any numbered script/template collection, not just this repo.

注意判定口径：只认注释式未完成标记（`# TODO`、`// FIXME`、行首 `TODO:` 等），讨论或检测 TODO 的工具（如 SOP 占位符检查器）不会误报自己；自测文件里的坏例夹具也不算未完成。

## 输入 / Input

仓库根目录（内含 `tools/dayNN-<name>/` 与根 `README.md` 索引）。

```bash
python3 mid_release_pack.py --root . --version v0.5.0 --expect 61
python3 mid_release_pack.py --root . --version v0.5.0 --out RELEASE-v0.5.0.md
```

## 输出 / Output

- 发布清单 Markdown（打印到 stdout，`--out` 另存文件）：逐工具一行 + 审计问题清单 + PASS/FAIL 判定。
- 退出码：有问题为 1；干净为 0；根目录无 `tools/` 为 2。可接进打包脚本做拦截。

## 真实使用示例 / Example

对本仓真实运行（61 个工具，v0.5.0 中期打包）：

```bash
$ python3 tools/day61-mid-release-pack/mid_release_pack.py --root . --version v0.5.0 --expect 61 --out RELEASE-v0.5.0.md
# Release pack v0.5.0

61 tools (day 1–61)

| Day | Tool | Main | Self-test | README |
|---|---|---|---|---|
| 01 | stl-inspect | stl_inspect.py | test_stl_inspect.py | yes |
...
| 61 | mid-release-pack | mid_release_pack.py | test_mid_release_pack.py | yes |

## Audit

- All tools complete: main program, self-test and README present; day sequence contiguous; root index matches; no placeholders or hard-coded personal paths.

Verdict: PASS — pack is ready to tag v0.5.0.
```

（清单全文见仓库根 `RELEASE-v0.5.0.md`。）

## 自测 / Self-test

```bash
python3 test_mid_release_pack.py   # 10 checks: clean tree PASS, gap/duplicate/
                                   # missing-test/unfinished-marker/index-miss
                                   # detection, --expect mismatch, CLI exit codes
```

纯标准库；自测用临时合成目录树，无公司/患者数据。Built by sunyeung222.
