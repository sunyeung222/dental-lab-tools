# Day 29 — material-usage-est

膜片/树脂单耗估算（按包围盒与层高）/ Resin & thermoforming-film consumption per part, estimated from bounding box, layer height and explicit ratios.

## 解决什么问题 / Problem

报价、备料、单件成本核算都要在开工前知道"一个件吃多少料"。树脂的切片体积要切完才有；膜片常按"一副矫治器一张膜"拍脑袋，实际一张膜能压两个模型、或者边角料把节省全吃掉，都没人算过。结果是报价时材料成本靠猜、库存按感觉订。

Quoting, stock ordering and per-case costing need a per-unit consumption figure before the job runs. The slicer's resin volume exists only after slicing; film is usually guessed as "one sheet per aligner" even when two models fit on a sheet — or when trim waste eats the saving.

## 口径 / Method

- **树脂**：零件体积 = 包围盒体积 × 填充率（`--fill-ratio`，默认 0.25，抽壳模型低、实心模型高，按产品校准）；单耗 =（零件+支撑）×（1+损耗率）；层数 = ceil(高度/层高) 作健全性核对。已有切片体积时用 `--volume-ml` 直接跳过包围盒近似。
- **膜片**：模型占地（含修边余量）在整张膜上做网格排版，正放/旋转两种朝向都试、取多者；张数向上取整；边角料率 = 1 − 占地总面积/整张面积。成型机框架决定张数时用 `--models-per-sheet` 直接给。
- 所有比率都是显式输入并打印在结果里——拿真实消耗（称料槽、数膜片）校准一次，之后估算可复现、可审计。估算用于报价与备料，不替代切片体积与批记录实际用量。

## 输入 / Input

```bash
# 树脂：牙科模型包围盒 60x50x20 mm，一批 20 个，树脂 800/L
python3 material_usage_est.py resin --bbox 60 50 20 --qty 20 --price-per-litre 800
# 已有切片体积
python3 material_usage_est.py resin --volume-ml 10 --support-ratio 0.2
# 膜片：125x125 膜，模型占地 55x55，10 副
python3 material_usage_est.py film --sheet 125 125 --footprint 55 55 --qty 10 --price-per-sheet 3.5
```

## 输出 / Output

单件毫升/克数、整批总量（ml/L）、层数、每张膜模型数与边角料率、给了单价时的单件与整批材料成本；`--json` 出结构化结果。

## 真实使用示例 / Example

```bash
$ python3 material_usage_est.py resin --bbox 60 50 20 --qty 20 --price-per-litre 800
Resin estimate (bounding box x fill ratio)
  part volume      : 15.0 ml
  supports         : 4.5 ml
  waste allowance  : 5%
  resin per part   : 20.475 ml (22.52 g)
  layers           : 400 at 0.05 mm
  qty 20 -> total 409.5 ml (0.4095 L)
  cost per part    : 16.38
  cost total       : 327.6

$ python3 material_usage_est.py film --sheet 125 125 --footprint 55 55 --qty 10 --price-per-sheet 3.5
Film estimate (grid nesting of footprint)
  sheet            : 125.0x125.0 mm, 0.75 mm thick
  models per sheet : 4 (upright 2x2)
  trim waste       : 22.6% of sheet area
  qty 10 -> sheets needed 3 (0.3 sheet/part)
  cost per part    : 1.05
  cost total       : 10.5
```

一张 125 膜排 4 个小模型，单件膜成本从"一张一副"的 3.5 降到 1.05——排版与否差三倍，这正是要算清楚的地方。

## 自测 / Self-test

```bash
python3 test_material_usage_est.py   # 31 checks: hand-calculated resin/film
                                     # figures, rotation nesting, error cases, CLI
```

纯标准库；示例数字为合成数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
