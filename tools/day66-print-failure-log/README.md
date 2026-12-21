# Day 66 — print-failure-log

打印失败记录分类统计 / Print-failure log classification with Pareto analysis.

## 解决什么问题 / Problem

打印失败大家都记，但记法是自由文本："支撑断了""掉板""support snapped"——月底想回答"到底哪类失败最多、哪台机最费树脂"，只能逐行人肉数。本工具把失败登记表（中英自由文本原因）自动归入固定类别（支撑/粘板/曝光与离型/树脂/文件几何/机器/断电/操作/未分类），输出帕累托表（占比与累计占比）、按机台与器械类型的分解、浪费树脂与损失机时；同一工单反复失败、原因写得无法归类的行会被单独点名，不许悄悄埋掉。

Failures get logged as free text ("支撑断了", "support snapped", "dropped off plate"), so month-end questions — which cause dominates, which printer wastes the most resin — mean counting rows by hand. This tool classifies a failure register (Chinese or English cause text) into fixed categories (support / adhesion / exposure & peel / resin / file-geometry / machine / power / operator / unknown) and prints a Pareto table, per-machine and per-device breakdowns, wasted resin and lost machine time. Repeat failures of the same job and unclassifiable causes are flagged by name.

## 输入 / Input

```csv
date,machine,device_type,job_id,cause,wasted_resin_ml,lost_min
2026-12-01,PRN-1,aligner model,J-101,支撑不足掉件,45,180
2026-12-03,PRN-2,surgical guide,J-102,曝光不足欠固化,30,120
```

必填 `date,machine,cause`；其余可选。`--total-builds N` 给同期总打印数则算失败率（给的总数小于失败数时拒绝算假率）。

## 输出 / Output

失败总数/失败率、浪费树脂与损失机时、类别帕累托（n/占比/累计）、按机台与器械类型（各自头号原因）、按月计数、警告（未分类原因、同一工单失败 ≥2 次）。退出码：0 无警告、1 有警告待处理、2 输入错误。

## 真实使用示例 / Example

```bash
$ python3 print_failure_log.py failures.csv --total-builds 50
failed builds: 5
failure rate: 5/50 = 10.0%
wasted resin: 150 ml; lost machine time: 620 min (10.3 h)

Pareto by cause category:
  category        n   share    cum.
  support         2   40.0%   40.0%
  ...
WARNING: job J-101 failed 2 times - stop reprinting blindly, ...
```

月度质量会上先看帕累托前两类定整改，再看机台分解判断是机器问题还是文件/支撑问题；重复失败工单先停印查因，不许第三次盲打。

## 自测 / Self-test

```bash
python3 test_print_failure_log.py   # bilingual classification incl.
                                   # specific-before-generic ordering,
                                   # Pareto/rate/sums, repeat-job and
                                   # unknown flags, impossible-rate
                                   # refusal, bad input, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
