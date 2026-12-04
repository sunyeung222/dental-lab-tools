# Day 06 — stl-repair-report

STL 修复前只读报告 / Read-only pre-repair report for STL files.

## 解决什么问题 / Problem

牙模或手术导板 STL 在切片里报错——破洞、翻面、零面积碎面——多半是导出问题，不是设计问题。直接跑自动修复可能悄悄改掉几何尺寸。先出这份只读报告，搞清楚到底坏在哪：退化面、重复面、法向翻面、开口边、非流形边各有多少、位置在哪，再决定怎么修。

A model that fails in the slicer — holes, flipped faces, zero-area slivers — usually comes from a bad export, not the design. Running an automatic repair first can silently change the geometry. This report tells you exactly what is broken before you touch anything.

## 输入 / Input

一个 STL 文件（二进制或 ASCII），本工具只读不改写：

```bash
python3 stl_repair_report.py model.stl
```

## 输出 / Output

- 退化三角面（面积≈0）：两个顶点重合或三点共线
- 重复三角面：完全相同的面出现多次
- 法向翻面：存储的法向与顶点绕向算出的法向相反
- 开口边：只被一个面使用的边（破洞/开口边缘）
- 非流形边：被 3 个及以上面共用的边
- 每类缺陷给出若干示例（面序号 / 边端点坐标）；`--fail-on-error` 时有缺陷退出码为 1

Degenerate triangles (area ≈ 0), duplicate triangles, flipped normals (stored normal opposite to the winding-implied normal), boundary edges (used by exactly one triangle — a hole or open rim), non-manifold edges (shared by 3+ triangles). Each class lists a few examples (triangle index / edge endpoints); `--fail-on-error` exits 1 when any defect is found.

## 真实使用示例 / Example

```bash
$ python3 stl_repair_report.py guide.stl
== guide.stl: 18412 triangles  [NEEDS-REPAIR]
  degenerate triangles : 0
  duplicate triangles  : 3
  flipped normals      : 0
  boundary (open) edges: 6
  non-manifold edges   : 0
  total defects        : 9
  -> run a mesh repair (e.g. slicer repair / MeshLab) and re-check before printing

$ python3 stl_repair_report.py model.stl --fail-on-error   # 打印前门禁
```

## Test

```bash
python3 test_stl_repair_report.py   # 干净立方体（双格式）/退化面/重复面/翻面法向/缺一面开口/空文件用例
```

Pure Python 3 standard library. No dependencies.
