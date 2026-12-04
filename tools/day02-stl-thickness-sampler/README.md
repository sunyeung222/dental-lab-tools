# Day 02 — stl-thickness-sampler

测厚读数统计 / Thickness statistics for thermoformed aligners & printed parts.

## 解决什么问题 / Problem

热成型后，技术员用千分尺在托盘上量十几个点的膜厚（牙尖、切缘、龈缘……），要立刻知道：这副托盘均值多少、最薄点在哪、有没有超差——而不是盯着电子表格心算。

After thermoforming, a technician measures film thickness at a dozen points with a micrometre. This tool answers at once: mean, thinnest point, and which points are out of tolerance — no spreadsheet eyeballing.

## 输入 / Input

测点 CSV（表头大小写不敏感，`thickness_mm` 列必填；其余列可用常见别名）：

```csv
case_id,part,point_id,location,thickness_mm
ALN-0042,U03,P01,molar_cusp,0.74
ALN-0042,U03,P02,molar_cusp,0.76
ALN-0042,U03,P03,incisal_edge,0.73
```

## 输出 / Output

按病例（或按件）分组的统计：数量 n、均值、最小/最大、极差、样本标准差、公差内/超差点数、超差点清单（含偏差值）、PASS/FAIL 判定。超差时退出码为 1（可进 CI/质检流水线），输入错误时为 2。

Per-group count, mean, min, max, range, sample stdev, within/out-of-tolerance counts, the out-of-tolerance points with deviations, and a PASS/FAIL verdict. Exit code 1 on any FAIL, 2 on input errors.

## 真实使用示例 / Example

```bash
# 0.75 mm 膜片，公差 ±0.08 mm：ALN-0042 合格，ALN-0043 两点过薄
python3 stl_thickness_sampler.py measurements.csv --nominal 0.75 --tol 0.08
python3 stl_thickness_sampler.py measurements.csv --nominal 0.75 --tol 0.08 --json
python3 stl_thickness_sampler.py measurements.csv --nominal 0.75 --tol 0.08 --out report.csv
python3 stl_thickness_sampler.py measurements.csv --nominal 0.75 --tol 0.08 --group-by part
```

非数值行、空值行会警告并跳过（不中断整批）；空文件或缺 `thickness_mm` 列时报错退出。

## Test

```bash
python3 test_stl_thickness_sampler.py   # 合成质检表：1 组 PASS、1 组 2 点超差 FAIL，含坏行与空文件用例
```

Pure Python 3 standard library. No dependencies.
