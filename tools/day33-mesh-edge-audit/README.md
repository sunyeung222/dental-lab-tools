# Day 33 — mesh-edge-audit

边长分布/极小边统计（网格质量预警）/ Mesh edge audit: edge-length distribution, micro/long edges, sliver triangles and manifoldness before printing.

## 解决什么问题 / Problem

扫描或 CAD 导出的 STL 看着光滑、打出来出事，常见三类网格病：成千上万条小于打印机 XY 像素（牙科光固化约 0.035–0.05 mm）的微边——文件臃肿、切片卡顿、细节本来也打不出来；细长针状三角面（sliver）——表面伪影、针孔；个别超长边——游离顶点把包围盒拖歪，或大平面欠剖分。无脑全量重网格会毁解剖形态；真正要回答的是"坏到什么程度"，再决定修、抽稀还是照打。

A smooth-looking scan can still print badly: sub-pixel micro-edges, sliver triangles, stray-vertex long edges. This quantifies how bad before you repair, decimate, or print as-is.

## 口径 / Method

- 解析 STL（二进制/ASCII），顶点按 1e-6 mm 量化去重后统计唯一边：边长 min/p5/中位/p95/max 与分桶直方图。
- 微边（默认 <0.05 mm）占比 >20% 判 FAIL、少量 WARN；长边（默认 >5 mm）WARN 并报最大值。
- 三角面长宽比（最长边/最短边）>10 计 sliver，占比 >5% 判 FAIL；退化面、边界边（开壳）、非流形边（>2 面共边）分别计数，非流形直接 FAIL。
- 阈值是筛查默认值不是标准，按你的打印机像素与件尺寸用 `--micro/--long/--sliver` 调。FAIL 退出码 1，可挂收件/上机前置检查；`--json` 结构化输出。

## 输入 / 输出 / Input & Output

```bash
python3 mesh_edge_audit.py model.stl
python3 mesh_edge_audit.py guide.stl --micro 0.035 --long 3 --json
python3 mesh_edge_audit.py upper.stl lower.stl
```

## 真实使用示例 / Example

```bash
$ python3 mesh_edge_audit.py cube.stl --long 10
cube.stl: 12 triangles, 18 unique edges, verdict PASS
  edge mm min 4.0 p5 4.0 median 4.0 p95 5.657 max 5.657
  micro(<0.05mm) 0  long(>10mm) 0  slivers 0 (max aspect 1.41)  degenerate 0  boundary 0  non-manifold 0
```

反之，0.02 mm 步距的扫描噪声面片会报 `FAIL: 100% edges below 0.05 mm micro threshold -- re-mesh/decimate before slicing`——先抽稀再切片，而不是让切片软件替你硬扛。

## 自测 / Self-test

```bash
python3 test_mesh_edge_audit.py   # 19 checks: clean cube edge census,
                                  # micro-grid FAIL, sliver strip, open/
                                  # degenerate shells, ASCII+binary, CLI
```

纯标准库；示例为合成网格。Built by sunyeung222 (clear-aligner production technician & independent researcher).
