# Day 21 — training-matrix

人员培训矩阵 CSV → 到期预警 + 岗位要求缺口 / Training matrix CSV → expiry warnings + role-requirement gaps.

## 解决什么问题 / Problem

3D 打印医疗器械产线上，谁能干哪道工序是培训问题：热成型、激光打标、清洗消毒、终检，每道都要有培训记录，多数还要周期复训（GMP、SOP 改版、安全）。矩阵躺在表格里，直到审核员问"上周干这道工序的人，培训当时都有效吗"才临时翻。本工具读矩阵 CSV（一行 = 一人 × 一课题），按培训日期+有效月数（或显式到期日）算到期，列出逾期/临期；再给一份岗位要求表（role,topic），还能查缺口——岗位要求但本人从没训过、或已失效的课题。

On a 3D-printed medical-device line, who may run which step is a training question: thermoforming, laser marking, cleaning/disinfection, final QC — each needs documented training, much of it refreshed on a cycle (GMP, SOP revisions, safety). The matrix sits in a spreadsheet until an auditor asks whether everyone who ran a step last week held current training for it. This tool reads the matrix CSV (one row per person × topic), computes expiry from trained date + validity months (or an explicit due date), lists overdue / due-soon training, and — given a requirements CSV (role,topic) — finds gaps: topics a role requires that a person never trained on, or let lapse.

## 口径 / Method

- 矩阵列：`person,role,topic,trained_date` 必填，`validity_months`（默认 12）、`due_date`（给了就以它为准）、`trainer,result` 可选。
- 同一人同一课题以**最近一次**记录为准（复训覆盖旧记录）；最近一次 `result=fail` 且未复训单独标 `failed-not-retrained`，不算有效。
- 到期 = 培训日 + 有效月数（月末钳位：1 月 31 日 +1 月 = 2 月 28 日）；逾期 = 到期 < 参考日；临期 = `--window` 天内（默认 30）。
- 要求表缺口分两类：`never-trained`（从没训过）与 `lapsed-or-failed`（训过但已失效/不合格）。
- `--today` 钉住参考日可复现；坏日期逐行警告，缺列/空文件报错。

## 输入 / Input

```bash
python3 training_matrix.py matrix.csv --today 2026-12-08
python3 training_matrix.py matrix.csv --requirements req.csv --out actions.csv
python3 training_matrix.py matrix.csv --json
python3 training_matrix.py --template --out matrix.csv --requirements req.csv
```

## 输出 / Output

人数/人-课题对数，逾期（含不合格未复训）、临期、岗位缺口三张清单；`--out` 导出行动清单 CSV，可直接排复训计划。

## 真实使用示例 / Example

```bash
$ python3 training_matrix.py --template --out matrix.csv --requirements req.csv
$ python3 training_matrix.py matrix.csv --requirements req.csv --today 2026-12-08
as of 2026-12-08: 4 people, 8 person-topic pairs

OVERDUE / FAILED (2):
  inspector-c    thermoforming SOP-PR-001   trained 2026-03-01 due 2027-03-01  failed-not-retrained 282d
  operator-a     thermoforming SOP-PR-001   trained 2025-11-20 due 2026-11-20  overdue 18d

DUE WITHIN 30 DAYS (1):
  operator-b     laser marking WI-PR-004    due 2026-12-20  12d left

ROLE-REQUIREMENT GAPS (3):
  operator-b     role=production   missing current: cleaning & disinfection SOP-PR-005  [never-trained]
  ...
```

## 自测 / Self-test

```bash
python3 test_training_matrix.py   # 全流程 + 复训覆盖/月末钳位/坏日期/缺列边界
```

纯 Python 标准库。示例人名均为代号、数据全合成，不含公司或患者数据。
Pure Python standard library; example people are role codes, all data synthetic.
