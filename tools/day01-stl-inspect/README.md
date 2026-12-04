# Day 01 — stl-inspect

只读 STL 体检工具 / Read-only STL health check for dental & orthotic printing.

生产里最常见的坑：模型文件单位不对、破面、法向翻了、重复面 — 打印前 10 秒查完。
Checks in 10 seconds before you print: wrong units, holes, flipped normals, duplicates.

## Usage
```bash
python3 stl_inspect.py model.stl
python3 stl_inspect.py a.stl b.stl --json
```

## Output
- triangles 三角面数 · bounding box & size (mm) 包围盒
- signed volume & surface area 体积/表面积（带符号体积可判法向朝向）
- degenerate / duplicate triangles 退化面/重复面
- non-manifold edges & watertight flag 非流形边/是否水密
- unit warning: bounding box > 1000 units 时提醒可能不是毫米

## Test
```bash
python3 test_stl_inspect.py   # builds a 10 mm cube STL, expects volume 1000 mm^3
```
Pure Python 3 standard library. No dependencies.
