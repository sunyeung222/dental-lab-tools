# day90 final-index — 最终索引与三方对账 / Final index & reconciliation

## 解决什么问题 / Problem
工具攒到九十个，根 README 一张长表回答不了两个真问题：**这活该用哪个工具**、**仓里有没有半成品/对不上的地方**。目录、README 索引行、ROADMAP 计划行三处会悄悄漂移（077 索引行就漏更新过一天）。本工具扫 `tools/day*/`，按工作领域（STL/网格、热成型/矫治器、鞋垫/生物力学、齿科与外科器械、仓库元工具、QMS/生产）生成根目录 `INDEX.md` 分类导航，并做三方对账：缺 README/主程序/自测、缺索引行、计划有目录无、目录有计划未勾，逐条点名。

With ninety tools, one long README table cannot answer "which tool for this job?" or "is anything half-finished?". This generator builds a categorised `INDEX.md` and reconciles tool directories vs README index rows vs ROADMAP plan lines, naming every mismatch.

## 输入 / Input
- 仓库根目录（默认脚本上两级，`--root` 可改）：`tools/day*/`、`README.md` 索引表、`ROADMAP.md` 计划行。

## 输出 / Output
- `<root>/INDEX.md`：按领域分组的工具表（编号/链接/一句话用途）+ 对账结论段。
- `--check`：只对账不写文件，有缺口退出码 1，可作发布门禁。

## 真实使用示例 / Example
```bash
# 发版前对账（有缺口直接拦下）
python3 tools/day90-final-index/final_index.py --check
# check: 90 tools, 91 roadmap entries, 1 gaps
# GAP roadmap 091 final-release: planned, no tools/day91-* directory

# 重新生成最终索引
python3 tools/day90-final-index/final_index.py
# wrote .../INDEX.md (90 tools, 1 gaps)

# 合成小仓演示（含预埋缺口）
python3 tools/day90-final-index/final_index.py --sample
```

## 自测 / Self-test
```bash
python3 tools/day90-final-index/test_final_index.py
```
合成完整仓（零缺口、分组渲染、CLI 退出码 0）+ 合成缺口仓（缺 README/自测/索引行、计划未勾、勾了没目录五类缺口逐条点名、退出码 1）+ 无 tools/ 目录报错。纯标准库，示例全合成。
