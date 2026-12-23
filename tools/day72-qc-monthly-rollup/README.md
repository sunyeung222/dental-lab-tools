# Day 72 — qc-monthly-rollup

月度质检汇总（CSV 进出）/ Monthly QC rollup: first-pass yield, defect ppm, month-over-month change and defect Pareto from daily inspection rows.

## 解决什么问题 / Problem

每日质检表记录检了多少、为什么不合格，但月度管理评审问的是另一件事：一次合格率（FPY）在漂移吗、哪个缺陷代码在吃掉合格率、工艺改动到底有没有把数字挪动。手工透视表每月口径都变，还会悄悄吞掉账目对不上的行。本工具按月汇总检验/合格/不合格、FPY、缺陷 ppm、环比变化、缺陷 Pareto，并分器械、分工序拆分；对不上的行逐条点名排除，绝不悄悄修正或补零。

Daily QC sheets record how many units were inspected and why they failed, but the month-end management review asks something else: is first-pass yield drifting, which defect code is eating the yield, and did a process change actually move the number? Hand-built pivots change definition every month and quietly swallow rows that do not reconcile. This tool rolls rows up by month (inspected/passed/failed, FPY, defect ppm, month-over-month delta, defect Pareto, per-device and per-process splits) and names every non-reconciling row instead of silently fixing it.

## 输入 / Input

一行 = 一个检验批（或一天 × 器械 × 工序）。`python3 qc_monthly_rollup.py --template` 打印合成示例。

```csv
date,device_type,process,inspected,passed,failed,defect_code,defect_count,reworked
2026-11-03,aligner,thermoforming,150,143,7,edge-roughness,5,4
2026-11-04,aligner,cutting,150,148,2,cut-line-deviation,2,1
```

`defect_code/defect_count/reworked` 可选；未填 defect_count 时按该行 failed 数计入 Pareto。无缺陷代码的不合格品会被标记为 Pareto 不完整，而不是假装不存在。

## 输出 / Output

终端月度表 + Pareto；`--out` 写月度汇总 CSV，`--md` 写一页 Markdown 月报，`--json` 出机器可读结果（含分器械/分工序）。`--yield-target` 默认 98%，低于目标的月份标记。退出码：0 达标且数据干净、1 有标记/数据问题、2 输入错误。

## 真实使用示例 / Example

```bash
$ python3 qc_monthly_rollup.py --template > qc.csv
$ python3 qc_monthly_rollup.py qc.csv --md monthly-qc.md --out rollup.csv
month      insp   pass  fail     FPY%      ppm   dFPYpp
2026-10     224    220     4    98.21    17857        —
2026-11     340    330    10    97.06    29412    -1.15  <-- below target
2026-12     190    189     1    99.47     5263    +2.41

defect Pareto:
  edge-roughness             8   53.3%  cum 53.3%
  ...
FLAG 2026-11 FPY 97.06% below target 98.00% (10/340 failed)
# 结论可直接进管理评审：11 月跌破目标、edge-roughness 占一半以上，12 月回升。
```

## 自测 / Self-test

```bash
python3 test_qc_monthly_rollup.py   # template FPY/delta/Pareto math, clean exit 0,
                                    # non-reconciling row excluded, uncoded failures,
                                    # defect_count>failed cap, missing file/columns, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
