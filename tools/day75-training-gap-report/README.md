# Day 75 — training-gap-report / 培训矩阵缺口报告

## What problem it solves / 解决什么问题

A batch-of-one aligner shop often has exactly two people who can run the
whole chain. The training matrix says whose certificates expire; it does
not say **where the line stops if one person is sick**. This tool joins
the QMS role/skill requirements against who is actually qualified today
(level + not expired) and flags every requirement as `UNCOVERED` (nobody),
`SHORT` (below minimum coverage), `SINGLE-POINT` (exactly one person —
the classic hidden risk), or `OK`. Expired-but-trained people are listed
as "retrain first" (cheapest fix), and people one level below the bar as
cross-training candidates.

单件生产的小车间常只有两个人能跑完整条线。培训矩阵只说谁的证书到期，
不说**谁请假产线就停**。本工具把 QMS 岗位/技能要求与今天实际合格的人
（等级达标且未过期）对账，逐项标 `UNCOVERED`（无人）/ `SHORT`（覆盖
不足）/ `SINGLE-POINT`（只有一人，隐形单点故障）/ `OK`；过期但受过训
的人列为"优先复训"（最便宜的补法），差一级的人列为交叉培训候选。

## Input / 输入

`requirements.csv` — one row per role/skill the QMS demands:

```csv
role,skill,min_level,min_coverage
aligner-tech,thermoforming,2,2
aligner-tech,laser-marking,2,2
printer-tech,resin-printing,2,2
```

`staff.csv` — one row per person/role/skill (level scale is yours, e.g.
0 none / 1 supervised / 2 independent / 3 trainer; `expiry_date` optional):

```csv
person,role,skill,level,expiry_date
Tech A,aligner-tech,thermoforming,3,2027-06-01
Tech B,aligner-tech,laser-marking,2,2026-01-01
```

## Output / 输出

Markdown report (worst first): coverage table with qualified / expired /
one-level-away names, plus a per-person gap list you can paste straight
into the annual training plan. `--gaps-csv` also writes the table as CSV;
`--strict` exits 1 when anything is UNCOVERED or SHORT (for a monthly
QMS check script).

## Example / 示例

```bash
python3 training_gap_report.py --requirements requirements.csv \
    --staff staff.csv --today 2026-12-24 --gaps-csv gaps.csv --strict
```

```
Requirements: 5 | UNCOVERED 1 | SHORT 2 | SINGLE-POINT 1 | OK 1
| UNCOVERED | printer-tech | post-cure | L2 x2 | 0 | 2 | - | one level away: Tech D |
| SHORT | aligner-tech | laser-marking | L2 x2 | 1 | 1 | Tech A | expired (retrain first): Tech B |
```

Real use: before the annual training-plan review, run this and schedule
retraining for the expired names and cross-training for the one-level-away
names until no SINGLE-POINT rows remain on critical steps (thermoforming,
final QC). Pair with Day 21 `training-matrix` (expiry dates) — this tool
is about coverage depth, that one about dates.

实际用法：年度培训计划评审前跑一遍，按"优先复训 + 差一级"名单排课，
直到关键工序（热成型、终检）没有 SINGLE-POINT 行为止。与 Day 21
`training-matrix`（管到期日）互补——本工具管覆盖深度。

## Self-test / 自测

```bash
python3 test_training_gap_report.py
```

Synthetic two-tech shop covering all four states, the expiry-equals-today
boundary, `--strict` exit code, CSV export, and three error paths
(missing column / non-integer level / empty requirements).

合成双人车间数据覆盖四种状态、到期日=今天的边界、`--strict` 退出码、
CSV 导出与三种报错路径。仅合成数据，无公司/患者数据。
