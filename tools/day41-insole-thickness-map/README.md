# Day 41 — insole-thickness-map

鞋垫分区厚度表 → 热力数据 CSV，并做设计合理性检查 / Insole zone-thickness table to a heatmap-ready CSV, with thin/thick/step/asymmetry checks.

## 解决什么问题 / Problem

3D 打印矫形鞋垫的设计意图常散落在一张表里：跟部 6 mm、内侧足弓 4.5 mm、跖骨垫 2.8 mm……进 CAD/FEBio 之前没人系统看过这张表，结果是某个分区薄到打印必穿孔、相邻分区陡降 2.5 mm 形成足底硬棱（也是打印壳体的应力集中处）、左右不对称到底是矫正设计还是打错数字也说不清。本工具把分区厚度表整理成可直接在电子表格里上色的热力 CSV（解剖顺序、左右对照、0–1 归一化），并逐项标记过薄/过厚、相邻陡阶、左右差超限与缺失分区。

Design intent for a printed insole lives as a scattered thickness table. Before CAD/FEBio, nobody checks it as a whole: a zone too thin to print, a 2.5 mm step between neighbours (a ridge underfoot and a stress riser in the shell), or a left-right difference that may be a correction — or a typo.

## 输入 / Input

CSV，三列 `side,zone,thickness_mm`。`side` 为 L/R；`zone` 为 heel、arch_medial、arch_lateral、midfoot、metatarsal_1、metatarsal_2_3、metatarsal_4_5、toe_1、toes_2_5。`--sample` 生成合成示例（左右各 9 区）。

```bash
python3 insole_thickness_map.py --sample > thickness.csv
python3 insole_thickness_map.py thickness.csv --out heatmap.csv
python3 insole_thickness_map.py thickness.csv --json
```

## 输出 / Output 与口径 / Method

- 汇总：分区数、厚度 min/max/mean/sd，逐区 L/R 对照表。
- `--out` 热力 CSV：分区（跟→趾解剖序）× L_mm/R_mm/L_norm_0_1/R_norm_0_1/L_minus_R_mm，归一化按全表 min–max，电子表格条件格式直接上色。
- FLAG（退出码 1）：分区厚度 < `--min-mm`（默认 1.2，可打印下限）或 > `--max-mm`（默认 8.0，鞋内空间/刚度需复核）。
- WARNING（退出码 0）：相邻分区阶差 > `--step-max-mm`（默认 2.0）、同区 |L−R| > `--asym-max-mm`（默认 0.5）、某侧缺分区。
- 输入错误（未知分区、重复行、非正厚度、表头不对）退出码 2 并逐行报行号。阈值都是可调参数，不是临床处方。

## 真实使用示例 / Example

```bash
$ python3 insole_thickness_map.py thickness.csv --out heatmap.csv
zones: 18  thickness mm: min 1.80  max 6.00  mean 3.34  sd 1.27
  heel             L   6.00  R   6.00
  arch_medial      L   4.50  R   5.20
  ...
WARNING: STEP L heel->arch_lateral 2.50 mm > 2.0 mm (ridge / stress riser)
WARNING: ASYM arch_medial L-R -0.70 mm > 0.5 mm (intended correction, or a typo?)
heatmap CSV -> heatmap.csv
TOTAL: 0 flag(s), 5 warning(s)
```

## 自测 / Self-test

```bash
python3 test_insole_thickness_map.py   # 18 checks: sample stats/heatmap,
                                       # thin/step/asymmetry, bad-row
                                       # rejection, CLI end-to-end
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
