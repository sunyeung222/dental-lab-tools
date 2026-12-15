# Day 49 — audit-finding-tracker

审核不符合项跟踪表 / Audit finding (nonconformity) tracker for a medical-device QMS.

## 解决什么问题 / Problem

内审、认证审核、客户审核的不符合项散在三张表里，管理评审问"还有几条没关、哪条超期了、哪个过程反复出问题、关掉的有没有证据"，没人答得全。本工具把不符合项台账 CSV 一次汇总：未关按等级/过程/条款/责任人计数、账龄分布、超期与临期清单、仍未关闭的 major 单列，并揪出"已关闭但没关闭日期/没证据"这类假关闭——审核员下次来第一个查的就是这个。

Findings from internal, certification and customer audits live in separate sheets, so management review cannot get a straight answer on what is open, overdue, recurring, or closed without evidence. This tool summarises one findings CSV: open counts by grade/process/clause/owner, aging buckets, overdue and due-soon lists, open majors called out, and "closed but no closure date/evidence" rows flagged — exactly what the next auditor checks first.

## 输入 / Input

CSV 列：`id,audit_date,source,process,clause,grade,description,owner,due_date,status,closure_date,evidence`。`grade` 取 major/minor/observation；`status` 取 open/in_progress/pending_verification/closed。

```bash
python3 audit_finding_tracker.py --sample > findings.csv
python3 audit_finding_tracker.py findings.csv --today 2026-12-15
python3 audit_finding_tracker.py findings.csv --due-soon-days 30 --json
```

## 输出 / Output

- 总数/未关/已关/关闭率；未关按等级、过程、条款、责任人计数（看哪个过程/条款反复出）；账龄分布（0-30/31-90/91-180/>180 天）。
- OVERDUE 清单按超期天数降序；临期清单（默认 14 天内到期，`--due-soon-days` 可调）；仍未关闭的 major 单列。
- 数据质量警告：重复编号、未知等级/状态、到期日早于审核日、已关闭无日期/无证据、有关闭日期却未关——打到 stderr。
- 退出码：有超期未关项时为 1，可进脚本门禁；到期日当天不算超期，迟关已关的不算超期。

## 真实使用示例 / Example

```bash
$ python3 audit_finding_tracker.py findings.csv --today 2026-12-15
findings: 12  open=9  closed=3  closure rate 25.0%  (today 2026-12-15)
open by grade: minor=5, major=1, observation=3
open by process: qc=2, design=2, documents=1, training=1, packaging=1, thermoforming=1, printing=1
open by clause: 8.2.4=2, 7.3.6=2, 7.5.1=2, 4.2.4=1, 6.2=1, 7.5.5=1
open aging: 91-180d=1, 31-90d=3, 0-30d=5
OVERDUE open findings:
  NC-03 [minor] qc/8.2.4 owner=qc_lead due 2026-10-25 (51d overdue) 测厚千分尺校准标签过期未换
  NC-05 [minor] documents/4.2.4 owner=doc_ctrl due 2026-12-05 (10d overdue) 受控文件清单与现场版本不一致
due within 14 days:
  NC-07 [minor] packaging owner=pack_lead due 2026-12-15
  NC-04 [major] design owner=rd_lead due 2026-12-20
MAJOR findings still open: NC-04
warning: NC-10: closed but no closure evidence recorded
```

管理评审直接用：先催 NC-03（超期 51 天）、盯 NC-04 这条 major 的 12-20 期限、NC-10 补关闭证据。

## 自测 / Self-test

```bash
python3 test_audit_finding_tracker.py   # 24 checks: counts, overdue/due-soon
                                        # boundaries, fake-closure warnings, CLI
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
