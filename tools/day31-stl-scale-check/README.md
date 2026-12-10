# Day 31 — stl-scale-check

STL 尺寸与目标尺寸偏差比对（缩放错误侦测）/ STL size vs. target size check: per-axis deviation and diagnosis of classic scale/unit errors before printing.

## 解决什么问题 / Problem

牙科/医疗 3D 打印最贵的一种静默错误是缩放倍率：英寸导出的 STL 按毫米打开（大 25.4 倍）、厘米当毫米（10 倍）、热成型补偿的 110% 缩放被重复施加、某个轴被坏变换拉长。件打得漂漂亮亮，就是尺寸不对——矫治器模型谁都戴不上、手术导板就不了位、解剖模型误导手术方案。打印前拿订单/扫描报告上的目标尺寸对一遍，十秒钟拦下整批报废。

The most expensive silent error in dental/medical 3D printing is a scale factor: inches opened as millimetres (25.4x), centimetres as millimetres (10x), a 110% thermoforming-compensation scale applied twice, one axis stretched by a bad transform. The part prints beautifully and is simply the wrong size.

## 口径 / Method

- 解析 STL（二进制/ASCII）包围盒，逐轴与 `--target X Y Z`（mm，按文件轴序）比对：实际、目标、偏差 mm、偏差 %、倍率。
- 判定：偏差在容差内（默认 0.5% 或 0.2 mm 取大者）PASS，2% 内 WARN，超出 FAIL；FAIL 退出码 1，可挂打印队列前置检查。
- 诊断：倍率命中经典因子（25.4、2.54、10、100、1000 及倒数）直接点名原因；整百分比（如 110%）报"uniform 110% scale applied"；三轴倍率不一致报非均匀缩放（拉长轴或目标轴序写反）。

## 输入 / Input

```bash
python3 stl_scale_check.py model.stl --target 60 50 20
python3 stl_scale_check.py upper.stl lower.stl --target 62 54 21 --json
python3 stl_scale_check.py guide.stl --target 45 38 12 --tol-pct 0.3 --tol-mm 0.1
```

## 输出 / Output

逐轴比对表 + PASS/WARN/FAIL 判定 + 可能原因；`--json` 出结构化结果。

## 真实使用示例 / Example

```bash
$ python3 stl_scale_check.py model_ok.stl --target 60 50 20
model_ok.stl: 12 triangles, verdict PASS
  X: actual 60.1 mm vs target 60.0 mm  (+0.1 mm, +0.167%, ratio 1.00167) PASS
  ...

$ python3 stl_scale_check.py model_inch.stl --target 60 50 20
model_inch.stl: 12 triangles, verdict FAIL
  X: actual 1524.0 mm vs target 60.0 mm  (+1464.0 mm, +2440.0%, ratio 25.4) FAIL
  Y: actual 1270.0 mm vs target 50.0 mm  (+1220.0 mm, +2440.0%, ratio 25.4) FAIL
  Z: actual 508.0 mm vs target 20.0 mm  (+488.0 mm, +2440.0%, ratio 25.4) FAIL
  likely cause: inches read as millimetres (25.4x too large)
```

1524 mm 的"牙科模型"不用打出来才发现——上机前就被拦下并点明是英寸/毫米混淆。

## 自测 / Self-test

```bash
python3 test_stl_scale_check.py   # 22 checks: verdict bands, 25.4x/10x/110%
                                  # diagnosis, stretched axis, binary+ASCII STL
```

纯标准库；示例 STL 为合成盒体。Built by sunyeung222 (clear-aligner production technician & independent researcher).
