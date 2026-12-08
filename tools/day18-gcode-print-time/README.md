# Day 18 — gcode-print-time

FDM G-code → 打印时间/层数/耗材估算 / FDM G-code → print time, layer count and filament estimate.

## 解决什么问题 / Problem

切片软件给的时间估算偏乐观，而且文件一离开切片软件（换电脑、归档、别人发来的 .gcode）就只剩一个文件名。术前模型、手术导板、支具这类 FDM 件上机前要排机台、核对耗材够不够、确认层高和占地没切错——这些都该从 G-code 本体重新算，而不是凭记忆。本工具解析 G-code 的实际运动：挤出/空走时间分开算、按挤出 Z 高度数层数、统计耗材长度与克重、给出挤出包围盒。

Slicer time estimates are optimistic, and they vanish once the file leaves the slicer (another computer, an archive, a .gcode someone sent you). Before committing a machine to an anatomical model, surgical guide or orthosis, you need to schedule the machine, check filament stock, and confirm layer height and footprint were sliced as intended — all re-derived from the G-code itself, not from memory. This tool parses the actual moves: extrusion vs travel time, layer count from extrusion Z heights, filament length/weight, and the extrusion bounding box.

## 口径 / Method

- **恒速近似**：时间 = 路径长 ÷ 进给速度，不计加减速，所以是**下限**。拿一个真实打印对一次表，把比值填进 `--accel-factor`（如实测慢 15% 就填 1.15），之后同机台估算就贴合了。
- 正确处理切片软件的常见写法：绝对/相对坐标（G90/G91）、绝对/相对挤出（M82/M83）、每层 `G92 E0` 重置、回抽不计入耗材、G4 停留计入总时。
- 层数按挤出发生的 Z 高度递增计数（不依赖 `;LAYER` 注释，各切片软件注释格式不一）；典型层高取相邻层 Z 差的中位数。
- 耗材克重 = 长度 × 线径截面 × 密度；`--diameter` 默认 1.75 mm，`--density` 默认 1.24 g/cm³（PLA；PETG 约 1.27、TPU 约 1.21）。
- 空文件、无运动、无挤出（E 从不增加）直接报错——这种文件上机只会空跑。
- 只适用于 FDM/FFF 的 G-code；光固化（SLA/DLP）是逐层曝光，没有 G-code 运动概念，不在此列。

## 输入 / Input

```bash
python3 gcode_print_time.py guide.gcode                      # 基本估算
python3 gcode_print_time.py brace.gcode --accel-factor 1.15  # 按本机实测校准
python3 gcode_print_time.py model.gcode --density 1.27       # PETG
python3 gcode_print_time.py model.gcode --json
python3 gcode_print_time.py --template --out ring.gcode      # 合成示例输入
```

## 输出 / Output

层数/最大 Z/典型层高、挤出与空走各自的时间和路径长（回抽次数）、原始总时与校准后估算、耗材米数与克重、挤出包围盒与占地尺寸。

## 真实使用示例 / Example

```bash
$ python3 gcode_print_time.py --template --out ring.gcode
template written to ring.gcode (synthetic 12-layer ring, 0.2 mm layers)
$ python3 gcode_print_time.py ring.gcode
layers: 12 (max Z 2.4 mm, typical layer height 0.2 mm)
extrusion: 3m 11s over 5716.8 mm path
travel:    0m 03s over 229.8 mm path (12 retractions)
raw total (constant feedrate, acceleration ignored): 3m 13s
filament: 0.24 m, ~0.7 g (1.75 mm, density 1.24 g/cm3)
extrusion bbox: X 80.0..140.0 mm, Y 80.0..140.0 mm (60.0 x 60.0 mm footprint)
NOTE: constant-feedrate estimate is a lower bound; calibrate --accel-factor against one real print on your machine
```

示例是合成的 12 层方环（支具轮廓的简化版）：占地 60×60 mm、层高 0.2 mm 与切片设定一致，耗材 0.7 g——上机前这三项对上，说明文件没拿错、没切错参数。真实件把 `--accel-factor` 按本机校准一次即可。模板为合成数据，非真实零件。

## Test

```bash
python3 test_gcode_print_time.py  # 手算核对挤出/空走时间、相对挤出 M83 与回抽不计耗材、
                                  # G92 E0 分层重置、相对坐标 G91、G4 停留与校准系数、
                                  # 耗材克重手算、空文件/无挤出拒绝、模板往返（12 层/包围盒）、--help
```

Pure Python 3 standard library. No dependencies.
