# Day 71 — plantar-report

足底分区+峰值一页报告（Markdown）/ One-page Markdown plantar-pressure report from a per-zone CSV.

## 解决什么问题 / Problem

压力平台（或 day17 pressure-csv-peak）导出的是裸 CSV。鞋垫设计前、试穿复查时，需要的是一页能贴进订单/设计记录的结论：载荷在哪、哪只脚承担多、哪区过了筛查线。手工在表格里拼这页，正是左右脚写反、缺一个分区没人发现的地方。本工具先校验表（双足四分区齐全、无重复行、数值合理、mean 不大于 peak），再算逐区不对称指数，生成一页 Markdown；缺行明确列为数据缺口，绝不悄悄补零。

Pressure platforms (or day17) export a bare CSV. Before insole design or at fitting re-check, what is needed is one page for the order/design record: where the load is, which foot carries more, which zone crosses the screening line. Assembling that page by hand is exactly where left/right get swapped and a missing zone goes unnoticed. This tool validates the table (both feet, four zones, no duplicates, sane values, mean <= peak), computes per-zone asymmetry, and writes the one-pager; missing rows are named data gaps, never silently zero-filled.

## 输入 / Input

```csv
side,zone,peak_kpa,mean_kpa
L,heel,210,95
R,heel,180,88
L,forefoot,320,140
R,forefoot,190,102
```

side 接受 L/R/left/right/左/右；zone 接受 heel/midfoot/forefoot/toes 及 hindfoot/arch/metatarsal/足跟/足弓/前掌/足趾等别名。`peak_kpa` 必填，mean/pti/area 可选。

## 输出 / Output

Markdown 一页：分区双足峰值/均值表 + 不对称 %、峰值总和左右占比、最高峰位置、筛查标记、数据缺口。筛查线可调 `--peak-flag`（默认 200 kPa）、`--asym-flag`（默认 20%），报告内明说仅为车间筛查、非临床判断。退出码：0 无标记、1 有标记/缺口、2 输入错误。

## 真实使用示例 / Example

```bash
$ python3 plantar_report.py zones.csv --title "Case INS-1042 fitting check" -o report.md
report -> report.md (3 flag(s), 0 gap(s))
# report.md 内: L forefoot peak 320 kPa over screening line;
# forefoot asymmetry 51% (L 320 vs R 190) —— 设计前先核这只脚的前掌减压
```

## 自测 / Self-test

```bash
python3 test_plantar_report.py   # flags (peak/asymmetry/highest), clean exit 0,
                                 # missing-zone gap, duplicate, mean>peak,
                                 # unit slip, missing file, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
