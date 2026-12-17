# Day 54 — workorder-merge

多工单 CSV 合并去重（冲突不静默覆盖）/ Merge work-order CSVs by id, holding conflicts out instead of overwriting.

## 解决什么问题 / Problem

单件定制生产（矫治器、手术导板、义齿、矫形鞋垫）的工单常同时从接单系统、Excel 排产表、返工单三处导出，手工拼表最怕两件事：同一工单重复排产（多打一副、浪费机台与膜片），以及同号工单内容不一致被后一份静默覆盖（临床改了阶段数/交期，车间还按旧版做）。本工具按工单号合并多个 CSV：完全相同的重复行去重并计数；同号但字段不同的整组扣下、列入冲突清单等人裁决，绝不替人选版本；缺工单号的行警告后跳过。列取各文件并集（某表多一列备注不丢），输出按交期→工单号排序，可直接当今日排产底表。

Work orders for batch-of-one devices (aligners, surgical guides, dentures, insoles) arrive from the order system, a planning sheet and rework lists at once. Hand-merging risks duplicate production of the same order, and worse, a same-id row silently overwriting a corrected stage count or due date. This tool merges by work-order id: exact duplicates are dropped and counted; same-id rows that disagree are held out as a named conflict for a human decision, never auto-resolved; id-less rows are warned about and skipped. Columns are the union of inputs; output sorts by due date then id.

## 输入 / Input

两个以上 CSV，须含工单号列（默认 `work_order_id`，`--key` 可改），其余列任意。

```bash
python3 workorder_merge.py --sample-a > orders_a.csv
python3 workorder_merge.py --sample-b > orders_b.csv
python3 workorder_merge.py orders_a.csv orders_b.csv --out merged.csv --conflicts-out conflicts.csv
python3 workorder_merge.py orders_a.csv rework.csv --json
```

## 输出 / Output

- 汇总行：输入行数、合并工单数、去掉的完全重复数、扣下的冲突号数。
- 合并清单按交期排序；`--out` 写合并 CSV，`--conflicts-out` 写冲突各版本（含来源文件:行号）。
- CONFLICT 行点名不同的字段与各版本来源；坏行/缺号/无号列文件警告打到 stderr。
- 退出码：有冲突为 1，无冲突为 0，文件打不开为 2——可挂进排产脚本做闸门。

## 真实使用示例 / Example

```bash
$ python3 workorder_merge.py orders_a.csv orders_b.csv
warning: orders_b.csv:5: missing work_order_id, skipped
2 files, 8 rows in -> 4 merged work orders, 1 exact duplicates dropped, 1 conflicting ids held out
  WO-2602  due 2026-12-19  surgical_guide  design
  WO-2601  due 2026-12-20  aligner  printing
  WO-2605  due 2026-12-20  insole  printing
  WO-2603  due 2026-12-22  denture  polishing
CONFLICT WO-2604: differing stages, note (2 versions, sources orders_a.csv:5, orders_b.csv:3) - decide manually, not merged
```

处置照单：WO-2603 两表一致只排一次；WO-2604 阶段数 20 与 18 不一致，先问临床确认再排产，不许车间自己猜；缺号那行回接单处补号。

## 自测 / Self-test

```bash
python3 test_workorder_merge.py   # 18 checks: dedupe, conflict hold-out,
                                  # column union, sort, keyless/empty files,
                                  # CLI outputs and exit codes
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
