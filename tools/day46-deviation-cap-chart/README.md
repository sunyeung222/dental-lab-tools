# Day 46 — deviation-cap-chart

偏差数据过程能力粗算（Cp/Cpk）/ Process capability (Cp/Cpk) from deviation measurements, with a spec-marked histogram and small-sample honesty guards.

## 解决什么问题 / Problem

一批热成型矫治器/打印导板测了检查点厚度：名义 0.75 mm、公差 ±0.10 mm、30 个读数。"全在公差内"不等于"过程有能力"——均值贴着一侧限值时，换一批膜片就开始超差。本工具算 Cp（散布 vs 公差带宽）和 Cpk（散布+对中），给出实测超差率，并画带规格限标记的文本直方图，分布形状一眼可见。

"All within tolerance" is not "the process is capable": a mean hugging one limit starts failing when the film lot changes. This tool computes Cp/Cpk, the observed out-of-spec rate, and a text histogram with LSL/USL marked.

## 输入 / Input

CSV，一列测量值（默认列名 `thickness_mm`，`--col` 可改）；规格二选一：`--nominal 0.75 --tol 0.10` 或 `--lsl 0.65 --usl 0.85`。`--sample` 生成合成示例（30 个厚度读数）。

```bash
python3 deviation_cap_chart.py --sample > thickness.csv
python3 deviation_cap_chart.py thickness.csv --nominal 0.75 --tol 0.10
python3 deviation_cap_chart.py thickness.csv --lsl 0.65 --usl 0.85 --json
```

## 输出 / Output 与口径 / Method

- n、均值、样本标准差（n−1）、极值；Cp/Cpu/Cpl/Cpk 与限制侧；超差数与超差率；判定：Cpk ≥ 1.33 有能力、1.00–1.33 临界、<1.00 无能力（Cpk<1 或有超差时退出码 1，可进脚本门禁）。
- 诚实护栏：n 永远打印；n<30 明确警告"Cpk 只是粗估"；零方差直接拒绝（那是抄数/修约，不是完美过程）；均值偏离中心 > 半公差 25% 时提示"先对中比收散布划算"；正态假设明写在判定行，不藏。
- 直方图 12 箱，LSL/USL 所在箱有标记。

## 真实使用示例 / Example

```bash
$ python3 deviation_cap_chart.py thickness.csv --nominal 0.75 --tol 0.10
n=30  mean=0.7485  sd=0.012  range 0.728..0.772
spec LSL=0.65  USL=0.85
   0.6500 |                                         0 <- LSL
   0.7167 |#############                            4
   0.7333 |######################################## 12
   0.7500 |######################################## 12
   0.8333 |                                         0 <- USL
Cp=2.787  Cpu=2.829  Cpl=2.745  Cpk=2.745 (limiting: lower)
out of spec: 0/30 (0.0%)
verdict: capable (Cpk >= 1.33)  [assumes roughly normal data; n=30]
```

## 自测 / Self-test

```bash
python3 test_deviation_cap_chart.py   # 20 checks: hand-verified Cp, off-centre,
                                      # OOS counting, zero-variance refusal,
                                      # small-n warning, CLI exit codes
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
