# Day 48 — risk-matrix-gen

风险矩阵（严重度×发生概率）表生成 / 5x5 severity x probability risk matrix from a hazard register, ISO 14971 practice style.

## 解决什么问题 / Problem

写风险管理文件时最容易漏三件事：危害控制前在哪个区、控制后残余风险降到哪个区、有没有危害根本没写控制措施就被"默认可接受"了。本工具把危害清单 CSV 直接落进 5×5 矩阵（控制前/残余各一张），逐条列出仍在 ALARP（尽可能降低）区或不可接受区的危害，并标记"无控制措施""残余风险没动且不可接受"这类硬伤。评审会上不用再手工数格子。

Risk files commonly lose track of three things: where each hazard sits before controls, where the residual risk lands after controls, and which hazards have no control measure recorded at all. This tool drops a hazard CSV into a 5x5 matrix (initial and residual), lists everything still in the ALARP or unacceptable zone, and flags missing controls and unchanged non-acceptable residuals.

**口径声明 / Disclaimer**：内置可接受性网格是示例/练习口径（practice）。真实风险管理文件必须用本企业批准的风险可接受准则，本工具不替代它。The built-in acceptability grid is an example policy; a real risk file must use the manufacturer's approved criteria.

## 输入 / Input

CSV 列：`id,device,hazard,harm,severity,probability,controls,residual_severity,residual_probability`，严重度与概率均为 1–5 整数（S1 negligible … S5 catastrophic；P1 improbable … P5 frequent）。

```bash
python3 risk_matrix_gen.py --sample > hazards.csv
python3 risk_matrix_gen.py hazards.csv
python3 risk_matrix_gen.py --matrix-only   # 只看空白矩阵与分级定义
python3 risk_matrix_gen.py hazards.csv --json
```

## 输出 / Output

- 控制前、残余两张 5×5 矩阵，每格标 A（acceptable）/R（reduce, ALARP）/U（unacceptable）与危害计数；两区汇总计数。
- 逐条清单：残余仍在 R/U 区或被标记的危害，含 S×P 前后对比与 FLAG 原因（无控制措施、残余未降）。
- 数据质量警告：S/P 非 1–5 整数的行跳过并警告、重复编号、残余严重度反而升高、残余值缺失（按未降低处理）。
- 退出码：存在残余不可接受（U）时为 1——这类危害没解决不许放行；读不了文件为 2。

## 真实使用示例 / Example

```bash
$ python3 risk_matrix_gen.py hazards.csv
hazards: 10
initial risk (before controls)  A=acceptable R=reduce/ALARP U=unacceptable
        P1        P2        P3        P4        P5
  S5  R:.       U:1       U:.       U:.       U:.      
  S4  R:.       R:2       U:1       U:.       U:.      
  ...
residual risk (after controls)
  S5  R:1       U:.       U:.       U:.       U:.      
  S4  R:3       R:.       U:.       U:.       U:.      
  ...
initial zones: acceptable=1, reduce (ALARP)=6, unacceptable=3
residual zones: acceptable=3, reduce (ALARP)=7, unacceptable=0
  R-03 [surgical_guide] 套筒孔位偏移 -> 种植体位置偏差: S4xP3(U) -> S4xP1(R)
  R-10 [insole] 材料批次硬度漂移 -> 支撑力不一致: S2xP4(R) -> S2xP4(R)  FLAG: no control measure recorded; residual risk unchanged and not acceptable
```

一眼看清：控制前 3 条不可接受、控制后清零；但 R-10 没写控制措施、残余没动，必须补——这正是手工表格最容易漏掉的一条。

## 自测 / Self-test

```bash
python3 test_risk_matrix_gen.py   # 21 checks: grid monotonicity, zone counts,
                                  # missing-control flags, bad S/P handling, CLI
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
