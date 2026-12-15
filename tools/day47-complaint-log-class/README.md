# Day 47 — complaint-log-class

客诉记录分类统计 / Complaint-log classification and summary for custom 3D-printed medical devices (aligners, surgical guides, insoles, dentures, splints).

## 解决什么问题 / Problem

客诉台账最常见的状态是：描述写了一堆，类别栏空着，月度汇总时没人说得清"这个月到底是开裂多还是不贴合多"，严重的那几条有没有超期、要不要走不良事件筛查也靠记忆。本工具把台账 CSV 一次过完：类别为空的按中英关键词自动归类（伤害/刺激类优先于外观类，避免"毛刺划伤出血"被记成外观问题），按类别/器械/严重度/月份汇总，列出超响应时限仍未关闭的客诉，并把 critical 与伤害类单列为"不良事件筛查清单"——只筛查提示，是否上报由人判定，工具不代替判定。

Complaint registers usually have free-text descriptions and an empty category column, so nobody can say whether cracks or fit problems dominate this month, or which serious cases are overdue. This tool auto-classifies blank categories by bilingual keywords (injury/irritation outranks cosmetic), summarises by category/device/severity/month, lists open complaints past their severity response target, and flags critical/injury rows for human vigilance screening — it never decides reportability itself.

## 输入 / Input

CSV 列：`id,date,device,category,description,severity,status`。`category` 可留空（自动归类）；`severity` 取 critical/major/minor，响应时限示例口径 1/7/30 天；`status` 取 open/investigating/pending/closed/resolved/rejected。`--sample` 生成合成示例。

```bash
python3 complaint_log_class.py --sample > complaints.csv
python3 complaint_log_class.py complaints.csv --today 2026-12-15
python3 complaint_log_class.py complaints.csv --json
```

## 输出 / Output

- 总数与自动归类数；按类别（injury_irritation/crack_break/fit/labeling/delivery/surface/other）、器械、严重度、状态、月份的计数。
- OVERDUE 清单：未关闭且超过严重度响应时限的客诉（编号/严重度/器械/类别/报告日/到期日）。
- VIGILANCE SCREEN 清单：critical 或伤害/刺激类，需人工做不良事件筛查。
- 数据质量警告（重复编号、坏日期、未来日期、未知严重度/状态/类别）打到 stderr，不静默吞掉。
- 退出码：有超期未关闭或 critical 未关闭时为 1，可进脚本门禁；读不了文件为 2。

## 真实使用示例 / Example

```bash
$ python3 complaint_log_class.py complaints.csv --today 2026-12-15
complaints: 12  (today 2026-12-15, 11 auto-classified)
by category: surface=3, crack_break=2, fit=2, injury_irritation=2, labeling=2, delivery=1
by device: aligner=5, surgical_guide=2, insole=2, denture=2, splint=1
by severity: major=6, minor=5, critical=1
by status: open=6, closed=4, investigating=2
by month: 2026-11=8, 2026-12=4
OVERDUE open (past severity response target):
  CMP-002 [major] aligner/crack_break reported 2026-11-05, due 2026-11-12
  ...
  CMP-008 [critical] aligner/injury_irritation reported 2026-11-25, due 2026-11-26
VIGILANCE SCREEN (human review decides reportability): CMP-004, CMP-008
```

月会上这张表直接回答三件事：开裂和不贴合各占多少、哪几条 major 已经超期、哪两条要先过不良事件筛查。

## 自测 / Self-test

```bash
python3 test_complaint_log_class.py   # 28 checks: keyword priority, counts,
                                      # overdue logic, bad-data warnings, CLI gate
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
