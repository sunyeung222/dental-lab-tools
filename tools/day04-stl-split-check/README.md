# Day 04 — stl-split-check

多实体/孤立壳检查 / Multi-solid & isolated-shell check for STL files.

## 解决什么问题 / Problem

牙模或手术导板导出时混进一个漂浮碎片、重复壳体，或把底板一起并进来——打印时会多出一个意外零件，或者切片软件悄悄丢掉碎片，导板缺一个套筒。打印前先列出文件里的每一个独立壳体，就能发现问题。

A model exported with a stray floating fragment, a duplicated shell, or the build plate merged in prints as a surprise extra part — or the slicer silently drops the fragment and the guide comes out missing a sleeve. This tool lists every disconnected shell before you print.

## 输入 / Input

一个 STL 文件（二进制或 ASCII）：

```bash
python3 stl_split_check.py guide.stl
```

## 输出 / Output

三角面总数、壳体数、每个壳体的三角面数/包围盒尺寸/体积；小于阈值的壳体标记为可疑碎片（默认：< 10 个面或 < 1 mm³）。`--fail-on-multi` 时多壳体退出码为 1，可进打印前检查流水线。

Total triangles, shell count, and per-shell triangle count / bounding-box size / volume; shells below the thresholds are flagged as suspicious fragments (default: < 10 triangles or < 1 mm³). With `--fail-on-multi`, exit code 1 on multi-solid files.

## 真实使用示例 / Example

```bash
python3 stl_split_check.py guide.stl
# == guide.stl: 18412 triangles, 2 shell(s)  [MULTI-SOLID (2 shells)]
#   shell 1: 18408 tris, size [62.4, 48.1, 21.5] mm, vol 18432.1 mm^3
#   shell 2: 4 tris, size [1.0, 1.0, 1.0] mm, vol 0.167 mm^3  !! few triangles (4 < 10); tiny volume
#   1 suspicious shell(s) — check for stray fragments / duplicated solids

python3 stl_split_check.py model.stl --json
python3 stl_split_check.py model.stl --fail-on-multi   # 打印前门禁
```

## Test

```bash
python3 test_stl_split_check.py   # 合成立方体（单壳）/立方体+四面体碎片（双壳）/ASCII STL/空文件用例
```

Pure Python 3 standard library. No dependencies.
