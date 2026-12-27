# Day 84 — preop-model-check / 术前解剖模型打印前核对

## What problem it solves / 解决什么问题

A preoperative anatomical model that is the wrong scale, mirrored, or
too thin-walled is worse than no model: it misleads plate bending,
screw-length choice and left/right orientation in theatre. The classic
causes are unit mix-ups (inch read as mm = 25.4x, cm read as mm = 0.1x),
a deliberate 1:2 teaching scale that nobody labelled, a missing
left/right mark (mirror-image risk), and hollow models whose walls are
too thin to survive support removal and powder cleaning. This tool
checks one row per model before printing/release: measured key
dimension vs the imaging/design reference at the target scale,
left/right labelling, and hollow wall thickness.

尺寸错、左右镜像、壁太薄的术前解剖模型比没有模型更危险：它会误导
接骨板预弯、螺钉长度选择和术中左右定向。经典成因是单位混淆
（英寸当毫米 = 25.4 倍、厘米当毫米 = 0.1 倍）、做了 1:2 教学缩放
却没标注、缺左右侧标记（镜像风险），以及空心模型壁太薄、去支撑
清粉就碎。本工具在打印/放行前逐个模型核对：关键尺寸实测值对影像/
设计参考值与目标缩放、左右标注、空心壁厚。

## Input / output / 输入输出

Input CSV (`--csv file`, or `--sample` for the built-in synthetic
example): `case_id,anatomy,scale,measured_mm,reference_mm,
label_left_right,hollow,wall_mm`. `scale` is the target scale (1.0 =
life-size, 0.5 = half-size); `measured_mm` is a key dimension measured
on the model, `reference_mm` the same dimension from imaging/design.
Checks: measured/reference ratio deviating from `scale` by more than
`--tol` percent (default ±2%) is FAIL, with inch/mm (x25.4) and cm/mm
(x0.1) mix-ups named when the factor matches; missing left/right label
is FAIL; hollow with wall < 1.2 mm is WARN; non-1:1 scale adds a
reminder note to engrave the scale on the model. Output is one
PASS/WARN/FAIL line per case plus a summary; `--out` writes the same
as CSV. Exit 1 if any FAIL, exit 2 on unreadable/malformed input.

输入 CSV（`--csv 文件`，或 `--sample` 用内置合成示例）：
`case_id,anatomy,scale,measured_mm,reference_mm,label_left_right,
hollow,wall_mm`。`scale` 为目标缩放（1.0 等大、0.5 半大）；
`measured_mm` 是模型上量得的关键尺寸，`reference_mm` 是影像/设计
同一尺寸。核对：实测/参考比值偏离目标 scale 超过 `--tol` 百分比
（默认 ±2%）为 FAIL，比值接近 25.4/0.1 时点名英寸/厘米单位混淆；
左右标注缺失为 FAIL；空心且壁厚 < 1.2 mm 为 WARN；非 1:1 附提醒
在模型上刻比例标注。输出逐行 PASS/WARN/FAIL + 汇总，`--out` 另写
结果 CSV。有 FAIL 退出码 1，输入不可读/格式错退出码 2。

## Usage / 用法

```bash
python3 preop_model_check.py --sample
python3 preop_model_check.py --csv models.csv --tol 2 --out result.csv
```

```
CASE-001 mandible scale=1 ratio=1.002 dev=+0.2% PASS
CASE-002 skull scale=0.5 ratio=0.500 dev=+0.0% PASS [scale 0.5: engrave scale label on the model]
CASE-003 pelvis scale=1 ratio=25.400 dev=+2440.0% FAIL [scale deviation +2440.0% exceeds +/-2% (ratio 25.400 vs target scale 1); inch/mm unit mix-up suspected (x25.4)]
CASE-004 femur scale=1 ratio=0.100 dev=-90.0% FAIL [scale deviation -90.0% exceeds +/-2% (ratio 0.100 vs target scale 1); cm/mm unit mix-up suspected (x0.1)]
CASE-005 rib cage scale=1 ratio=0.995 dev=-0.5% FAIL [left/right label missing: mirror-image risk; hollow wall 0.8 mm < 1.2 mm: fragile / powder-cleaning risk]
CASE-006 vertebra L3 scale=1 ratio=1.002 dev=+0.2% WARN [hollow wall 0.9 mm < 1.2 mm: fragile / powder-cleaning risk]
summary: 6 cases, 2 PASS, 1 WARN, 3 FAIL
```

Real use: run the day's model list before slicing; a FAIL stops that
case before resin/powder is spent, and the named unit hint tells the
operator exactly what to fix in the export settings.
真实用法：切片前跑一遍当日模型清单，FAIL 的病例在耗材投入前就拦下，
点名的单位提示直接告诉操作者去改哪项导出设置。

## Self-test / 自测

```bash
python3 test_preop_model_check.py   # PASS preop-model-check
```

Covers the sample (unit mix-ups, mirror risk, thin wall, scale-label
note), an all-pass file, tolerance widening, zero reference dimension,
missing column, and `--out` CSV.
覆盖示例（单位混淆、镜像风险、薄壁、比例标注提醒）、全 PASS 文件、
容差放宽、参考尺寸为零、缺列与 `--out` CSV。

MIT. Synthetic example data only; no company or patient data.
