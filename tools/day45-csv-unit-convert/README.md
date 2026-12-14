# Day 45 — csv-unit-convert

检测数据单位批量换算 / Batch unit conversion for 3D-printed-device QC measurement CSVs (mil/mm/inch, psi/kPa, lbf/N).

## 解决什么问题 / Problem

同一个矫治器/矫形器测量值，从不同来源来单位就不一样：膜片厚度供应商规格书给 mil、图纸给 mm、美制千分尺给 inch；足底压力一台设备出 psi、另一台出 kPa。在电子表格里手换算正是经典 25.4 倍错误的出生地。本工具按列批量换算同量纲单位，表头同步改成新单位，其他列原样保留，跨量纲换算（mm→kPa）直接拒绝，不产出无意义数字。

The same aligner/orthosis measurement arrives in mil from a datasheet, mm on the drawing, inches on a US micrometer; pressure in psi from one plate and kPa from another. Hand conversion is where the 25.4x error is born. This tool converts named columns, renames headers to the new unit, leaves other columns untouched, and refuses cross-dimension conversions.

## 输入 / Input

任意 CSV + 一条或多条 `--col 列名:原单位->新单位`（注意 shell 里 `->` 要加引号）。支持单位：长度 mil/mm/cm/inch/um，压力 psi/kPa/MPa/bar，力 N/lbf/kgf。换算系数用精确定义（1 inch = 25.4 mm，1 psi = 6.894757293168 kPa）。

```bash
python3 csv_unit_convert.py --sample > qc.csv
python3 csv_unit_convert.py qc.csv \
  --col 'film_thickness_mil:mil->mm' \
  --col 'peak_pressure_psi:psi->kPa' \
  --col 'trim_force_lbf:lbf->N' --out qc_si.csv
```

## 输出 / Output 与口径 / Method

- 转换后 CSV（stdout 或 `--out`）：表头尾缀 `_原单位` 换成 `_新单位`（无尾缀则追加），未指定列原样保留。
- 换算报告打到 stderr（不污染 CSV 管道）：每列系数、样本数、转换后范围；`--json` 出 JSON 报告。
- 跨量纲、未知单位、列名不存在、同一列指定两次：退出码 2 拒绝执行。
- 转换列里有空值/非数字：逐行报错（带行号）、退出码 1，其余行照常转换——不悄悄吞掉坏数据。
- 小数位默认 4（`--decimals` 可调），尾零自动去掉。

## 真实使用示例 / Example

```bash
$ python3 csv_unit_convert.py qc.csv --col 'film_thickness_mil:mil->mm' --col 'peak_pressure_psi:psi->kPa'
part_id,film_thickness_mm,peak_pressure_kPa,trim_force_lbf
ALN-001,0.762,299.9219,2.1
ALN-003,1.016,268.2061,2.4
# film_thickness_mil (mil) -> film_thickness_mm (mm): x0.0254, n=4, range 0.762..1.016 mm
```

（30 mil 膜 = 0.762 mm、40 mil = 1.016 mm，正是矫治器膜片常用规格。）

## 自测 / Self-test

```bash
python3 test_csv_unit_convert.py   # 19 checks: exact factors, header rename,
                                   # round-trip, cross-dimension refusal,
                                   # bad cells, CLI exit codes
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
