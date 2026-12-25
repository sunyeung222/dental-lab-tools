# Day 79 — energy-print-est / 打印·成型用电粗估

## What problem it solves / 解决什么问题

Energy is the invisible line in a batch-of-one quote. A resin printer
sips (~65 W) while a thermoformer heater draws over a kilowatt, so
"printing is cheap, forming is free" guesses misprice every aligner
and insole. This tool turns a job list into **kWh and cost per job,
per unit and in total**, with idle draw, a monthly projection, and a
`HIGH-SHARE` flag on the job that dominates the bill. Built-in
machine powers are rough screening defaults, clearly marked `*` in
the output — meter your own machines and override per row before
quoting anyone.

电费是单件定制报价里看不见的那一行：树脂打印机只吃约 65 W，
热成型机加热却上千瓦，"打印便宜、成型不要钱"的猜法会把每个
矫治器/鞋垫都报亏。本工具把任务清单算成**每单/单件/总计的
kWh 与电费**，含待机功耗、月度推算，并给占电费大头的任务标
`HIGH-SHARE`。内置机台功率只是粗筛默认值，输出里以 `*` 标明
——报价前请用功率计测自己的机台并逐行覆盖。

## Input / 输入

```csv
job,machine,avg_power_w,hours,idle_hours,idle_power_w,quantity
aligner-models-batch,resin-printer,65,6.5,2,8,40
thermoform-run,thermoformer,,3,0,,40
```

Required: `job,machine,hours`. `avg_power_w` may be blank if
`machine` has a built-in default (`--list-machines`: resin-printer,
fdm-printer, sls-printer, thermoformer, postcure, wash,
laser-marker, dryer, scanner). Idle hours without `idle_power_w`
assume 10% of working power and are marked assumed. Unknown machine
with no power, negative values: warned with line numbers, excluded.
必填 `job,machine,hours`；`avg_power_w` 可空（机型有内置默认值，
`--list-machines` 查看）。待机时长无待机功率时按工作功率 10%
估并标记。未知机型/负数带行号警告排除。

## Output / 示例

```bash
python3 energy_print_est.py jobs.csv --price-per-kwh 0.8 --jobs-per-month 20
```

```
job                     machine               h      W      kWh     cost  kWh/unit   share
aligner-models-batch    resin-printer      6.50     65    0.439     0.35    0.0110   10.9%
thermoform-run          thermoformer       3.00   1200    3.600     2.88    0.0900   89.1% *  HIGH-SHARE

TOTAL 4.038 kWh, cost 3.23 at 0.8/kWh; 80 unit(s), 0.0505 kWh/unit, 0.04/unit
Monthly projection x20: 80.8 kWh, cost 64.62
```

Real use: price the energy line of an aligner/insole quote, compare
"print models overnight vs thermoform in the morning" schedules, and
sanity-check a factory electricity bill against booked machine
hours. `--csv-out` feeds the costing sheet.
真实用法：给矫治器/鞋垫报价算电费行、比较排产方案、用机台工时
核对工厂电费单。`--csv-out` 进成本表。

Caveat: average power × hours is an estimate, not metering; heater
duty cycles make nameplate watts a poor average. / 平均功率×时长
是估算不是计量；加热占空比使铭牌功率不能当平均值。

## Self-test / 自测

```bash
python3 test_energy_print_est.py   # PASS energy-print-est
```

Covers metered + default powers, idle draw, per-unit and monthly
math, unknown-machine/negative warnings, zero-hour job and empty
input. / 覆盖实测/默认功率、待机、单件与月度计算、异常行警告、
零时长与空输入。

MIT. Synthetic example data only; no company or patient data.
