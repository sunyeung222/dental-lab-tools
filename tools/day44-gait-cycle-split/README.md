# Day 44 — gait-cycle-split

步态周期切分 / Split a plantar-pressure (or force) time series into gait cycles, peak to peak.

## 解决什么问题 / Problem

鞋垫压力记录仪导出的是整条时间序列（时间 vs 总载荷）。要比较"加了矫形鞋垫后峰值载荷/支撑期有没有变"，先得把整条曲线切成一步一步；在电子表格里靠眼睛切又慢又不一致。本工具按载荷峰值（每步支撑期一个峰）切分周期，逐周期给出时长、步频、峰值载荷、冲量（载荷×时间积分）和支撑期占比，并汇总周期变异系数 CV%，一次试验稳不稳一眼可见。

A pressure-insole logger exports one long time series. Comparing cycles — did the orthosis change peak load or stance time? — first requires cutting the stream into steps, consistently. This tool finds load peaks, cuts peak-to-peak, and reports per-cycle duration, cadence, peak, impulse and stance fraction, plus cycle-to-cycle CV%.

## 输入 / Input

CSV，两列 `time_s,total_kpa`（列名可用 `--time-col/--value-col` 改；载荷也可是 N，只要全表口径一致）。`--sample` 生成合成示例（100 Hz、6 步）。

```bash
python3 gait_cycle_split.py --sample > gait.csv
python3 gait_cycle_split.py gait.csv
python3 gait_cycle_split.py gait.csv --min-cycle-s 0.4 --json   # 跑步时调小
```

## 输出 / Output 与口径 / Method

- 逐周期表：起始时刻、时长、步频（单脚，步/分）、峰值载荷、冲量、支撑期占比；汇总均值与 CV%。
- 寻峰规则（可调）：峰值须 ≥ 全局最大值 × `--peak-frac`（默认 0.5）、为 ±`--min-cycle-s`/2 窗口内最大值、与前一峰间隔 ≥ `--min-cycle-s`（默认 0.6 s）、且峰周载荷实际回落（突出度 ≥ 全局最大 25%，防站立平线被误判成一串峰）。
- 支撑期占比：周期内载荷 ≥ 全局最大 × `--contact-frac`（默认 0.1）的时间占比。
- 周期时长相差 >1.5 倍时 WARNING（可能漏峰/多峰或中途停顿，先看曲线再平均）。
- 找不到 ≥2 个峰：退出码 1 并说明；时间非单调、负载荷、表头不对：退出码 2 逐行报错。
- 这是设计讨论用的筛查辅助，不是临床步态分析；单脚总载荷切不出左右步态事件细节。

## 真实使用示例 / Example

```bash
$ python3 gait_cycle_split.py gait.csv
samples 661  peaks 6  cycles 5
cyc   start  dur_s  cadence    peak  impulse  stance
  1    0.55   1.07     56.1   334.4    134.4   0.645
  2    1.62   1.04     57.7   335.0    132.5   0.663
  ...
mean duration 1.064 s  cadence 56.4 steps/min  CV% duration 1.7 peak 1.8 impulse 1.6
```

## 自测 / Self-test

```bash
python3 test_gait_cycle_split.py   # 17 checks: peak/cycle counts, cadence,
                                   # flat-line, pause, double-bump stance,
                                   # parse errors, CLI exit codes
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
