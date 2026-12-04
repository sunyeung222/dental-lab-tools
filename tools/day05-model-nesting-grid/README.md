# Day 05 — model-nesting-grid

打印平台排版估算 / Build-platform nesting estimate.

## 解决什么问题 / Problem

一摞牙模、矫治器牙弓、手术导板要上机打印：这一版能排几个？平台利用率多少？哪些要留到下一版？靠目测容易排不满（浪费一版机时），排太满又会让零件互相碰到、打印失败。这个工具按零件占地尺寸（宽×深）做保守的货架式排版，给出可复现的摆放网格。

Before a print run you have a stack of dental models, aligner arches and surgical guides: how many fit on one platform, how full is it, and what is left for the next run? Eyeballing wastes a print slot or packs parts so tight they touch and fail. This tool shelf-packs rectangular footprints onto the platform with a fixed clearance gap and prints a reproducible placement grid.

排版是保守的货架算法（按面积从大到小、逐行摆放），切片软件的自由排版可能多挤进一两个，但货架布局是操作员能在平台上亲手复现的。

## 输入 / Input

CSV 零件表（`name,width_mm,depth_mm,count[,allow_rotate]`），或 `--part` 逐个给：

```bash
python3 model_nesting_grid.py --platform 192x120 --gap 3 models.csv
python3 model_nesting_grid.py --platform 192x120 --gap 3 \
    --part "upper-arch,62,48,10" --part "lower-arch,60,46,10,rotate"
```

`models.csv` 示例：

```csv
name,width_mm,depth_mm,count,allow_rotate
upper-arch,62,48,10,yes
lower-arch,60,46,10,yes
surgical-guide,55,40,4,no
```

## 输出 / Output

摆放数量/总数、平台利用率（%）、每种零件排上/剩余数、每个零件的摆放坐标（x, y）与是否旋转 90°。排不下的零件退出码为 1，可进打印前检查。`--csv layout.csv` 导出摆放网格供切片时照着摆。

Placed/total count, platform utilization (%), per-part placed/leftover counts, and each part's (x, y) placement plus whether it was rotated 90°. Exit code 1 when any part is left over. `--csv layout.csv` exports the placement grid to reproduce at the printer.

## 真实使用示例 / Example

```bash
$ python3 model_nesting_grid.py --platform 192x120 --gap 3 models.csv
platform 192x120 mm, gap 3 mm — 6/6 placed, utilization 74.7%
  upper-arch: 3/3 placed
  lower-arch: 3/3 placed
    upper-arch @ (0.0, 0.0) 62x48 mm
    ...
```

## Test

```bash
python3 test_model_nesting_grid.py   # 20 个牙弓满版/超大件排不下/零间隙/禁旋转/坏 CSV 用例，含重叠检查
```

Pure Python 3 standard library. No dependencies.
