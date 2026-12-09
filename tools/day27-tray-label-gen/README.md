# Day 27 — tray-label-gen

周转盘/工单标签文本生成（CSV 批量）/ Tray & work-order labels from a CSV: validated, rush-first, print-ready.

## 解决什么问题 / Problem

模型、矫治器、导板、鞋垫在车间里靠周转盘流转，盘上标签是实物与病例/步骤/交期之间唯一的纽带。手写标签正是串号高发地：上颌第 12 步装进下颌第 21 步的盘、加急件压在盘堆底下没人看见、没写交期的盘到包装才发现已逾期。本工具把当天工单 CSV 变成定宽标签文本，可直接送标签打印机或 A4 排版裁切；标签自带下游工序勾选行，周转盘本身就是随行检查单。

Models, aligners, guides and insoles travel the floor in trays, and the tray label is the only thing tying a physical part to its case, stage and due date. Hand-written labels are where stages get swapped, rush cases sit unnoticed, and a tray with no due date is discovered overdue at packing. This tool turns the day's work-order CSV into fixed-width labels for a label printer or an A4 sheet, each with a checkbox row for downstream steps.

## 口径 / Method

- **先校验、后打印**：必填字段（case_id/device/process/due）、交期是真实日期、优先级取值合法（rush/normal/low，含中文加急/普通/低）、数量为正整数、步骤为数字；**同一病例+颌位/侧别+步骤+工序重复出现直接拒绝**（两个盘都声称是同一步骤就是串号前兆）。坏行报行号与原因、**不生成标签**——字段靠猜的标签比没标签更危险。
- **排序即排产**：加急优先、其次交期、再编号——打印出来的一叠标签从上往下就是干活顺序。逾期盘标签上直接打 `OVERDUE`，当天到期打 `DUE TODAY`。
- 定宽 44 列（80mm 标签纸默认字号）；`--per-row 2` A4 双列，`--copies 2` 周转盘+工单各一份，`--process` 只打某一道工序的盘，`--steps` 自定义勾选工序，`--strict` 有坏行退出码 1。
- 编号建议用 Day 26 的校验位编号，手抄回读时可验证。

## 输入 / Input

```bash
python3 tray_label_gen.py --template > orders.csv   # 示例工单表
python3 tray_label_gen.py orders.csv                # 全部标签
python3 tray_label_gen.py orders.csv --process thermoforming --copies 2
python3 tray_label_gen.py orders.csv --per-row 2 > labels.txt
```

CSV 列：`case_id,device,arch,stage,process,qty,due,priority,operator`（arch/stage/qty/priority/operator 可空）。

## 输出 / Output

定宽标签块（编号/加急与逾期标记/器械·颌位·步骤/工序·数量/交期·操作者/勾选行）；汇总与坏行报告走 stderr，不污染打印流；`--json` 出机器可读清单。

## 真实使用示例 / Example

```bash
$ python3 tray_label_gen.py orders.csv --today 2026-12-09
+------------------------------------------+
| SG-261209-00007-3                        |
| *** RUSH *** DUE TODAY                   |
| surgical guide / stage 1                 |
| process: post-cure    qty: 1             |
| due: 2026-12-09    op: op-b              |
| [ ]QC [ ]pack                            |
+------------------------------------------+
...
5 label(s) ready, 0 row(s) rejected
```

加急导板排在最上面，昨天到期的义齿盘标着 OVERDUE 紧随其后——不用翻盘堆找活。

## 自测 / Self-test

```bash
python3 test_tray_label_gen.py
```

合成一天工单（8 行含 3 行坏数据：缺交期、重复盘、数量 0+非法优先级）：校验拒绝与行号、加急优先/逾期/低优先级排序、标签定宽不溢出、双列与多份、按工序过滤、模板自洽、缺必填列干净报错。

只用合成示例数据，不含公司与患者数据。纯 Python 标准库。
