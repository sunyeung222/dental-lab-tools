# Day 86 — print-queue-planner / 多机台打印排队与交期估算

## What problem it solves / 解决什么问题

Batch-of-one dental printing lives or dies on queue discipline: which
job goes on which printer, in what order, and will it finish before
the courier/clinic deadline? Jobs pinned to a validated
machine/material combination must queue on that machine even while
another sits idle, while flexible jobs should fill the earliest gap.
This tool sorts by priority then due time, greedily assigns `any` jobs
to the earliest-free machine, and flags LATE jobs with the overrun --
early enough to reprioritise, split, or warn the clinic.

单件定制牙科打印的成败在排队纪律：哪个任务上哪台机、什么顺序、
能不能赶在快递/诊所时限前完成。绑定了已验证机台/材料组合的任务
必须在那台机上排队，哪怕别的机闲着；灵活任务则应填最早的空档。
本工具按优先级→交期排序，`any` 任务贪心分配给最早空闲机台，
迟交任务标 LATE 及迟到分钟数——赶在还能改优先级、拆单或提前
通知诊所的时候。

## Input / output / 输入输出

Input CSV (`--csv file`, or `--sample`): `job_id,machine,est_minutes,
due,priority` (`priority` optional, smaller = earlier, missing =
lowest; `machine` is a machine name or `any`; `due` is `HH:MM` on the
start day or `YYYY-MM-DD HH:MM`). Parameters: `--machines "P1,P2"`
(default `P1,P2`), `--start "HH:MM"` shift start (default `08:00`
today; full datetime also accepted). Output: each job's machine,
start-finish, due and OK/LATE-by-N-min, then per-machine job count,
busy minutes and utilization over the shift window (start to latest
finish), and the latest finish; `--out` writes the schedule as CSV.
Exit 1 if any job is LATE, exit 2 on bad input (unknown machine is
named with its job).

输入 CSV（`--csv 文件`，或 `--sample`）：`job_id,machine,
est_minutes,due,priority`（`priority` 可选，数字小优先，缺省最低；
`machine` 为机台名或 `any`；`due` 为开工日 `HH:MM` 或
`YYYY-MM-DD HH:MM`）。参数：`--machines "P1,P2"`（默认 `P1,P2`）、
`--start "HH:MM"` 开工时间（默认今天 `08:00`，也可给完整日期
时间）。输出：每任务的机台、开始-完成、交期与 OK/LATE 迟到分钟，
各机台任务数、忙碌分钟与班次窗口（开工到最晚完成）利用率、最晚
完成时间；`--out` 另写排程 CSV。有 LATE 退出码 1，输入错退出码
2（指定了不存在的机台会点名任务与机台）。

## Usage / 用法

```bash
python3 print_queue_planner.py --sample
python3 print_queue_planner.py --csv jobs.csv --machines "P1,P2,P3" --start 08:00 --out schedule.csv
```

```
J-101 P1 08:00-09:30 due 10:00 OK
J-102 P2 08:00-09:00 due 09:30 OK
J-103 P2 09:00-12:00 due 11:00 LATE by 60 min
J-104 P2 12:00-12:45 due 13:00 OK
P1: 1 jobs, busy 90 min, utilization 31.6% of shift window
P2: 3 jobs, busy 285 min, utilization 100.0% of shift window
summary: 4 jobs, 1 LATE, latest finish 12:45
```

Note J-104 stays queued on P2 (its pinned machine) while P1 idles
after 09:30, and J-103 is visibly doomed before the shift starts --
that is the moment to move it, split it, or renegotiate the due time.
注意 J-104 仍排在指定机台 P2（P1 09:30 后闲置），J-103 开工前
就已注定迟交——这正是挪单、拆单或重谈交期的时机。

Real use: plan the morning queue from the order list; any LATE line is
a same-day decision, not an end-of-day surprise.
真实用法：早上按订单清单排队，任何 LATE 行都是当天要做的决定，
而不是下班时的意外。

## Self-test / 自测

```bash
python3 test_print_queue_planner.py   # PASS print-queue-planner
```

Covers the sample (pinned queue, `any` assignment, destined-late job),
a feasible queue, priority ordering, earliest-free assignment, unknown
machine, zero estimate, cross-midnight due, and `--out` CSV.
覆盖示例（指定机台排队、`any` 分配、注定迟交单）、可行队列、
优先级排序、最早空闲分配、未知机台、零时长、跨午夜交期与
`--out` CSV。

MIT. Synthetic example data only; no company or patient data.
