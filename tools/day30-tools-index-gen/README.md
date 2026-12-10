# Day 30 — tools-index-gen

全仓工具索引页自动生成与核对 / Tool index generator & checker: scan a tools/ tree, build the Markdown index from each README, flag missing or stale rows.

## 解决什么问题 / Problem

小工具越攒越多（STL 体检、热成型日志、质检台账……），找不到等于没有。手工维护的索引表必然漂移：新工具上线没加行、目录改名留下死链、README 标题改了索引还是旧说法。本仓 30 个工具时靠人记还行，90 个时必须自动生成+自动核对。

A growing pile of small production tools is only useful if people can find the right one. Hand-maintained index tables drift: a tool lands without a row, a renamed directory leaves a dead link, wording goes stale.

## 口径 / Method

- 扫描 `tools/` 下每个子目录（跳过隐藏目录与 `__pycache__`），目录名 `day29-material-usage-est` 解析为编号 29 + 工具名；描述取该工具 README 的第一行正文（中英双语行取英文半句），超长截断，表格竖线转义。
- 生成模式打印 Markdown 索引表（或 `--out` 写文件）；`--check README.md` 把磁盘上的工具与索引里的链接对账：漏行、死链、缺 README、缺自测逐条报出，有问题退出码 1，可挂在推送前检查里。
- 通用工具：任何"一个子目录一个工具、带 README"的仓库都能用，不绑定本仓结构。

## 输入 / Input

```bash
python3 tools_index_gen.py                          # 生成索引表到 stdout
python3 tools_index_gen.py --out INDEX.md           # 写到文件
python3 tools_index_gen.py --check README.md        # 核对根 README 索引
python3 tools_index_gen.py --tools-dir path/to/tools --json
```

## 输出 / Output

Markdown 索引表（编号/工具链接/一句话说明）；核对模式输出问题清单与退出码；`--json` 出工具清单+问题清单。

## 真实使用示例 / Example

```bash
$ python3 tools/day30-tools-index-gen/tools_index_gen.py --check README.md
Index OK: 30 tools, all indexed, every tool has README + self-test.

$ python3 tools/day30-tools-index-gen/tools_index_gen.py | tail -3
| 28 | [postprocess-flow-card](tools/day28-postprocess-flow-card/) | Post-processing flow card generator: device × material → travelling, signable card. |
| 29 | [material-usage-est](tools/day29-material-usage-est/) | Resin & thermoforming-film consumption per part, estimated from bounding box, layer height and explicit ratios. |
| 30 | [tools-index-gen](tools/day30-tools-index-gen/) | Tool index generator & checker: scan a tools/ tree, build the Markdown index from each README, flag missing or stale rows. |
```

漏加一行时核对会直接点名：`day02-beta: on disk but missing from index`，退出码 1。

## 自测 / Self-test

```bash
python3 test_tools_index_gen.py   # synthetic tree + this repo's real index
```

纯标准库；示例为本仓真实目录。Built by sunyeung222 (clear-aligner production technician & independent researcher).
