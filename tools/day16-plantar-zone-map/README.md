# Day 16 — plantar-zone-map

足底点云/压力垫导出 → 后跟/中足/前掌/足趾分区占比 / Plantar point cloud or pressure-mat export → heel/midfoot/forefoot/toes zone shares.

## 解决什么问题 / Problem

足扫或压力垫导出的是几千个 (x, y) 点，设计要回答的却是分区问题：载荷多少压在后跟、足弓、前掌、足趾——这决定鞋垫哪里要刚度、哪里要厚度、哪里要减压。手工在表格里切分既慢，口径还每次漂移（这次 30% 切、下次凭手感切），两份报告根本没法比。本工具对每个文件用同一套固定、可复现的分区口径统计各区点数占比；带压力列时再算各区压力和占比与区内峰值。左右脚分别统计、分别归一化，某区左右占比差超过 10 个百分点就打 FLAG——这种不对称正是左右鞋垫不能取平均的地方。

A foot scan or pressure mat exports thousands of (x, y) points, but the design question is zonal: how much load sits under the heel, arch, forefoot and toes — that decides where an insole needs stiffness, thickness or relief. Slicing by hand in a spreadsheet is slow and the cut lines drift from case to case, so reports are never comparable. This tool applies one fixed, documented zoning rule to every file and reports each zone's point share, plus pressure share and peak pressure when a pressure column is present. Left and right feet are analysed separately, and any zone whose left/right share differs by more than 10 percentage points is flagged.

## 分区口径 / Zoning convention

- 沿足长方向 y（heel→toe）：每只脚按自身 y 范围归一化到 0–100%（原点在哪不重要，不要求 y 从 0 开始），默认切分：**后跟 0–30%、中足/足弓 30–55%、前掌 55–85%、足趾 85–100%**（半开区间，100% 的趾尖归足趾区）。
- `--zones 25,50,80` 可换口径（3 个切分点，须在 0–100 内严格递增）；每次输出都明示所用口径，汇总 CSV 也带 `y_from_pct/y_to_pct` 列，报告自带口径说明。
- 前提：点云须覆盖后跟到足趾。裁剪过的点云会被归一化拉伸、分区全错——单区占比 ≥95% 时工具会 NOTE 提示查覆盖。
- 点数占比受采样密度影响（某区扫得密、点就多），压力占比是各点压力求和之比；两者都不是接触面积，解读时结合设备采样方式。
- 合理性警告（不中断分析）：足长（y 跨度）落在 150–340 mm 之外，多半 cm/inch 单位混入；宽/长比落在 0.25–0.55 之外，多半轴向搞反或导出有误。
- 坏行（缺值/非数字/NaN/负压/side 非 L/R）跳过并计数报告行号，绝不静默吞；空文件、缺 `x_mm/y_mm` 列直接报错。
- 本工具只做载荷分布汇总，不是诊断结论；矫正处方由临床另行决定。

## 输入 / Input

```bash
python3 plantar_zone_map.py points.csv                     # 基本分析
python3 plantar_zone_map.py points.csv --zones 25,50,80    # 自定义分区口径
python3 plantar_zone_map.py left_foot.csv --side L --out zones.csv
python3 plantar_zone_map.py points.csv --json              # 机器可读输出
python3 plantar_zone_map.py --template --out points.csv    # 合成示例输入
```

输入 CSV 列：`x_mm,y_mm[,pressure_kpa][,side]`（side = L/R，left/right 亦可；无 side 列时用 `--side` 标注单脚，有 side 列时 `--side` 表示只分析该侧）。

## 输出 / Output

每只脚一张分区表：区名、y% 范围、点数、点数占比%（有压力列时加压力和占比%、区内峰值 kPa），附足长/足宽/宽长比、警告与坏行计数；左右某区点数占比或压力占比差 >10 个百分点打 FLAG。`--out` 导出每侧每区一行的汇总 CSV（可直接贴进设计记录），`--json` 输出同等内容的 JSON。

## 真实使用示例 / Example

```bash
$ python3 plantar_zone_map.py --template --out points.csv
template written to points.csv (619 synthetic points, columns: x_mm,y_mm,pressure_kpa,side; right foot is forefoot-heavy so the asymmetry FLAG shows)
$ python3 plantar_zone_map.py points.csv --out zones.csv
zone convention (y normalised heel 0% -> toe 100% per side): heel 0-30%, midfoot 30-55%, forefoot 55-85%, toes 85-100%
side L: 260 points, foot length 264.0 mm (y 0.0..264.0), width 101.0 mm (width/length 0.38)
  zone                         y %   count  count %  press %  peak kPa
  heel 后跟                     0-30      70    26.9%    30.2%     260.0
  midfoot 中足/足弓              30-55      45    17.3%    5.5%      70.0
  forefoot 前掌                55-85     110    42.3%    55.1%     300.0
  toes 足趾                   85-100      35    13.5%     9.2%     150.0
side R: 359 points, foot length 264.0 mm (y 0.0..264.0), width 101.0 mm (width/length 0.38)
  zone                         y %   count  count %  press %  peak kPa
  heel 后跟                     0-30      70    19.5%    17.0%     260.0
  midfoot 中足/足弓              30-55      45    12.5%    3.1%      70.0
  forefoot 前掌                55-85     209    58.2%    74.7%     380.0
  toes 足趾                   85-100      35    9.7%     5.2%     150.0
FLAG: heel pressure share differs left/right by 13.2 percentage points (L 30.2% vs R 17.0%, > 10) — design each side separately, do not average
FLAG: forefoot point share differs left/right by 15.9 percentage points (L 42.3% vs R 58.2%, > 10) — design each side separately, do not average
FLAG: forefoot pressure share differs left/right by 19.6 percentage points (L 55.1% vs R 74.7%, > 10) — design each side separately, do not average
summary written to zones.csv
```

示例中右脚前掌压力占比 74.7%、峰值 380 kPa，远高于左脚的 55.1%/300 kPa：右侧前掌需要单独考虑减压/刚度分区，按左右平均做一副对称鞋垫必然右侧过载。模板数据为合成示例（足长 264 mm、宽 101 mm，右脚前掌采样更密且载荷更高），非患者数据。

## Test

```bash
python3 test_plantar_zone_map.py   # 双脚合成点云（左 30/20/40/10%、右前掌 60% 触发 FLAG，
                                   # 恰差 10 个百分点不触发）/占比和≈100 与独立重算核对/
                                   # cm 单位与宽长比警告/缺列·空文件拒绝/5 类坏行跳过计数/
                                   # 自定义分区与非法切分/单区≥95% NOTE/模板往返/--help
```

Pure Python 3 standard library. No dependencies.
