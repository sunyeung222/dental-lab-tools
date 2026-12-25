# Day 78 — shift-output-stats / 班次产量统计（按工序）

## What problem it solves / 解决什么问题

A batch-of-one aligner/insole line lives or dies on shift handovers:
which process actually missed plan, where scrap concentrates, and
whether the log itself adds up. Eyeballing a spreadsheet hides all
three. This tool aggregates the shift log by **process × shift** —
planned / good / scrap / rework, first-pass yield, scrap rate, good
units per hour — and flags rows that do not reconcile
(`OVERCOUNT`: good+scrap exceeds plan; `SHORT`: planned units
unaccounted for), fall below the yield target, or produced nothing.
An operator view separates "this process is the problem" from "this
person needs coaching".

单件定制产线（矫治器/鞋垫）靠班次交接活着：哪个工序没完成计划、
报废集中在哪、记录本身对不对得上账，肉眼看表格都看不出来。
本工具按**工序×班次**汇总计划/良品/报废/返工、一次合格率、报废率
与单位小时良品数，并标记对不上账（`OVERCOUNT` 良品+报废超计划；
`SHORT` 计划数有缺口）、低于合格率目标、零产出的行；另附操作者
视图，区分"工序有问题"和"人需要带教"。

Note: rework units are reported but not counted as "made"
(good+scrap), so a shift that sent units to rework shows `SHORT`
until they come back as good — that is deliberate, it keeps the
missing units visible. / 返工数单独报、不计入"已产出"（良品+报废），
送去返工的班次会显示 `SHORT` 直到返工回来变良品——故意如此，
让缺口一直可见。

## Input / 输入

```csv
date,shift,process,operator,planned_qty,good_qty,scrap_qty,rework_qty,minutes
2026-12-22,day,print,op-a,120,118,2,1,420
2026-12-22,day,thermoform,op-a,120,112,5,3,300
```

Required: `date,shift,process,planned_qty,good_qty,scrap_qty`.
Optional: `operator,rework_qty,minutes` (minutes enables good/hour).
Bad dates, negative or non-numeric quantities are warned with line
numbers and excluded, never silently dropped.
必填：`date,shift,process,planned_qty,good_qty,scrap_qty`；
可选 `operator,rework_qty,minutes`。坏行带行号警告并排除，不静默吞。

## Output / 示例

```bash
python3 shift_output_stats.py log.csv --target-yield 0.98 --csv-out summary.csv
```

```
process         shift    runs  planned    good  scrap  rework   yield  scrap%  good/h  flags
print           day         1      120     118      2       1   98.3%    1.7%    16.9
thermoform      day         1      120     112      5       3   95.7%    4.3%    22.4  SHORT,BELOW-TARGET

TOTAL planned=240 good=230 scrap=7 yield=97.0%  (2 runs, 1 day(s))
```

Real use: run it at every shift handover and weekly for the trend;
`BELOW-TARGET` processes feed the QC monthly rollup (Day 72) and
CAPA tracker (Day 19), `OVERCOUNT` rows get corrected in the log
before anyone quotes the numbers. `--strict` exits 1 when any flag
is raised, for scheduled checks.
真实用法：每班交接跑一次、每周看趋势；`BELOW-TARGET` 工序进月度
质检汇总（Day 72）与 CAPA（Day 19），`OVERCOUNT` 先改记录再报数。
`--strict` 有标记时退出码 1，可挂定时检查。

## Self-test / 自测

```bash
python3 test_shift_output_stats.py   # PASS shift-output-stats
```

Covers a realistic two-shift log (below-target, overcount, short,
no-output), bad-date/negative-row warnings, CSV output values,
strict exit codes and a clean log. / 覆盖双班真实日志四类标记、
坏行警告、CSV 数值、strict 退出码与干净日志。

MIT. Synthetic example data only; no company or patient data.
