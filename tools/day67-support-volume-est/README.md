# Day 67 — support-volume-est

支撑体积粗估（悬垂角近似）/ Support-volume estimate from STL overhangs.

## 解决什么问题 / Problem

报价和排版时总要先答一句："这件支撑大概吃多少树脂？"开切片软件逐件摆支撑太慢，凭感觉报又常把支撑料漏算——导板、支具这类悬垂多的件，支撑能占到总料的相当比例。本工具直接读 STL（mm，二进制/ASCII 均可），找出朝下悬垂面（与切片软件同口径：悬垂角自水平面量，0°=平顶朝下、90°=竖直壁，低于阈值角才需支撑；贴平台的底面不算），按"投影面积 × 平均支撑高度 × 支撑填充率"估支撑体积，并给出接触点数、树脂克数与成本。**这是报价/排版筛查估算，不是切片软件替代**：真实支撑取决于切片的支柱布局、底座与触点设置，输出里明说。

Quoting and nesting always start with "roughly how much resin do the supports eat?" Opening the slicer for every part is slow, and guessing under-counts support material — on overhang-heavy parts (surgical guides, splints) supports are a real share of total resin. This tool reads the STL (mm, binary or ASCII), finds downward overhang facets (slicer convention: angle from horizontal, 0° = flat ceiling, 90° = vertical wall; support needed below the threshold; faces resting on the plate excluded), and estimates support volume as projected area × mean support height × lattice fill factor, with contact-point count, resin grams and cost. **Screening estimate only, not a slicer replacement** — stated in the output.

## 输入 / Input

一个 STL 文件（单位 mm）。可选：`--angle` 悬垂阈值角（默认 45）、`--fill` 支撑填充率（默认 0.12）、`--spacing` 支柱间距 mm（默认 4，算接触点）、`--lift` 件抬离平台高度 mm（支撑高度随之增加）、`--density` 树脂密度 g/ml（默认 1.1）、`--price-per-kg` 算支撑料成本。

## 输出 / Output

三角面数/件高、悬垂面数与面积占比、投影面积、平均支撑高度、接触点估数、支撑体积（mm³/ml/g）、可选成本；无悬垂时提醒孤岛/首层仍可能需支撑。退出码：0 成功、2 输入错误。

## 真实使用示例 / Example

```bash
$ python3 support_volume_est.py guide.stl --lift 5 --price-per-kg 800
triangles: 48210 (degenerate 0); part height 18.2 mm
overhang facets (angle < 45 deg from horizontal): 3120, area 1840 mm2, projected 1210 mm2 (22.4% of surface)
mean support height: 6.8 mm; estimated contact points @ 4 mm spacing: 76
support volume estimate: 988 mm3 = 0.99 ml = 1.1 g resin (fill 0.12)
support resin cost: 0.87 (at 800/kg)
note: screening estimate only; slicer pillar layout, raft and touchpoints change the real number
```

换摆放方向前先跑一遍比两个方向的支撑料与接触点数，再决定进切片软件细摆哪一个。

## 自测 / Self-test

```bash
python3 test_support_volume_est.py   # plate-resting vs lifted box exact
                                    # geometry, 45-degree slope threshold
                                    # behaviour, degenerate facets,
                                    # parameter validation, binary+ASCII
                                    # STL, bad-file exit, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
