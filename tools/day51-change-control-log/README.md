# Day 51 — change-control-log

变更控制台账 / Change-control ledger for a 3D-printed medical-device line.

## 解决什么问题 / Problem

换膜片供应商、改热成型温度、升级切片软件、换树脂牌号——这些变更在 ISO 13485 下都要走变更控制：影响评估、批准、必要时验证、实施后有效性确认。台账散在表格里时，管理评审问"还有几条没关、哪条实施了没做有效性确认、高风险变更验证了没有"，没人答得全。本工具把变更台账 CSV 一次汇总，并揪出审核员第一个查的假关闭：没批准就实施、已关闭却没有效性确认日期、有效性确认 FAIL 还关单。还能按现有台账推下一个变更编号，不用人工数。

Film-supplier swaps, thermoforming-parameter tweaks, slicer upgrades, resin changes — under ISO 13485 all of these need change control: impact assessment, approval, validation where required, and a post-implementation effectiveness check. This tool summarises one change-ledger CSV (open by status/category/risk, overdue implementation, overdue effectiveness checks, high-risk changes without validation) and flags the fake closures an auditor checks first: implemented without approval, closed without an effectiveness date, closed despite a FAIL. It also suggests the next change number from the existing ledger.

## 输入 / Input

CSV 列：`id,request_date,category,title,reason,risk,validation_required,approver,approval_date,status,planned_date,implemented_date,effectiveness_due,effectiveness_date,effectiveness_result`。`category` 取 process/material/equipment/software/document/supplier；`risk` 取 high/medium/low；`status` 取 draft/under_review/approved/implemented/pending_effectiveness/closed/rejected。编号形如 `CC-2026-001`。

```bash
python3 change_control_log.py --sample > changes.csv
python3 change_control_log.py changes.csv --today 2026-12-16
python3 change_control_log.py changes.csv --next-id   # 下一个编号
python3 change_control_log.py changes.csv --json
```

## 输出 / Output

- 总数/未关/已关/已拒绝；未关按状态、类别、风险计数。
- OVERDUE 清单两张：计划实施日已过还没实施的、已实施但有效性确认到期未做的，均按超期天数列明。
- 已实施却没设定有效性确认到期日的单列（最容易被遗忘的一类）；已批准/已实施的高风险变更若 `validation_required` 不是 yes，单列警告。
- 数据质量警告打到 stderr：重复编号、未知类别/风险/状态、坏日期、实施早于批准、已关闭无有效性确认日期、FAIL 还关闭。
- 退出码：有超期有效性确认或高风险未验证时为 1，可进脚本门禁；到期日当天不算超期。

## 真实使用示例 / Example

```bash
$ python3 change_control_log.py changes.csv --today 2026-12-16
changes: 7  open=5  closed=2  rejected=0  (today 2026-12-16)
open by status: pending_effectiveness=1, implemented=1, approved=1, under_review=1, draft=1
open by category: process=1, software=1, equipment=1, document=1, supplier=1
open by risk: medium=2, high=2, low=1
OVERDUE implementation (planned date passed, not implemented):
  CC-2026-004 [approved] planned 2026-12-10 (6d overdue)  New UV curing box qualification
OVERDUE effectiveness check (implemented, check date passed):
  CC-2026-002 implemented 2026-11-01, check due 2026-12-01 (15d overdue)  Thermoforming dwell 45s to 50s
warning: CC-2026-007: closed but no effectiveness-check date
```

管理评审直接用：先补 CC-2026-002 的有效性确认（超期 15 天）、催 CC-2026-004 新固化箱确认实施、CC-2026-007 补有效性确认日期或重开。

## 自测 / Self-test

```bash
python3 test_change_control_log.py   # 23 checks: counts, overdue boundaries
                                     # (due today != overdue), fake-closure
                                     # warnings, next-id, CLI exit code
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
