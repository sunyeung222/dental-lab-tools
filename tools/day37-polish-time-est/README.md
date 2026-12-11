# Day 37 — polish-time-est

打磨工时估算 / Polishing & edge-finishing time estimate from edge perimeter, attachment count and finish grade, checked against shift capacity.

## 解决什么问题 / Problem

热成型之后真正的瓶颈是手工切割打磨：每副矫治器的边缘、每个附件位、每处支撑痕都要手上过。一天的队列到底排不排得完，靠感觉估经常翻车——附件多的病例和义齿高光抛光都是吃工时的大户。这个工具按边缘周长、附件数、抛光等级估每件工时，汇总整批并和班次可用分钟比对，提前看出溢出多少、要不要加人或顺延。

Thermoforming is fast; hand finishing is not. Every aligner edge and attachment window is polished by hand, so the day's queue is really a polishing-minutes queue. Estimate it before the shift starts, not at the end of it.

## 输入 / Input

CSV 列：`part_id,device_type,perimeter_mm,attachments,finish_grade,quantity`，`finish_grade` 取 `rough`（粗修）/`standard`/`high`（高光抛光）。`--sample` 生成合成示例。

```bash
python3 polish_time_est.py --sample > parts.csv
python3 polish_time_est.py parts.csv --shift-min 420 --operators 2
python3 polish_time_est.py parts.csv --per-100mm-min 1.2 --json
```

## 口径 / Method

- 单件分钟 =（基础装夹 1.0 + 每 100 mm 边缘 0.8 + 每附件位 0.4）× 等级系数（rough 0.6 / standard 1.0 / high 1.8）。这些是起始值，**请按你自己计时过的零件校准**——三个费率都有对应 flag（`--base-min/--per-100mm-min/--per-attachment-min`）。
- 输出每件/整批分钟与小时、按器械类别汇总；给了 `--shift-min`（每人每班可用打磨分钟）和 `--operators` 后输出负荷率与溢出分钟。
- 错误（退出码 1）：周长 ≤0、附件数 <0、数量 <1、未知抛光等级、数值非数字——该行不计入。

## 真实使用示例 / Example

```bash
$ python3 polish_time_est.py parts.csv --shift-min 420
C1001-upper (aligner, 210mm, 2 attachments, standard) x1: 3.48 min each, 3.48 min
D-112 (denture, 380mm, 0 attachments, high) x1: 7.27 min each, 7.27 min
TOTAL: 27.38 min (0.46 h); by type {'aligner': 11.24, 'denture': 7.27, ...}
shift capacity 420.0 min (1 operator(s)): load 6.5%, fits
```

## 自测 / Self-test

```bash
python3 test_polish_time_est.py   # 17 checks: estimate math, grades,
                                  # quantity, shift overflow, bad rows, CLI
```

纯标准库；示例为合成零件表，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
