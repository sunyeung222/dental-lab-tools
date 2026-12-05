# Day 08 — film-shrink-calc

膜片拉伸比与局部减薄估算 / Thermoforming film draw ratio & local thinning estimate.

## 解决什么问题 / Problem

平膜片在打印模型上热成型时会被拉伸——拉伸越深，陡壁和牙尖处的膜就越薄。一张 0.75 mm 的膜片，在高磨牙处可能只剩 0.45 mm，而这个薄点正是矫治器在患者口内开裂、或固位力不足的根源。成型前就该知道：这个模型 + 这张膜，薄点会不会跌破安全下限，以便提前换厚膜或降低模型高度。

When a flat aligner film is thermoformed over a printed model, it stretches — the deeper the draw, the thinner the film gets at steep walls and cusp tips. A 0.75 mm film can come out at 0.45 mm over a tall molar, and that thin spot is where the aligner cracks in the patient's mouth or loses its programmed force. The operator needs to know *before* forming whether a model + film combination is likely to thin below the safe minimum.

## 方法 / Method

体积守恒近似（明确标注为筛选估算）：

```
拉伸比 draw ratio = 成型后表面积 / 成型前面面积
估算厚度 t = 初始厚度 t0 × (成型前面面积 / 成型后表面积)
```

该方法忽略摩擦、温度梯度和材料各向异性，结果是筛选值，不是实测值。改生产配方之前，务必用实测厚度复核（见 day02 stl-thickness-sampler）。

Volume-conservation approximation (stated as a screening estimate): `t = t0 × (flat area / formed area)`. It ignores friction, temperature gradients and material anisotropy — always verify the real thickness with a measurement tool before changing a production recipe.

## 输入 / Input

三种模式（三选一），另加起始膜厚与最低厚度：

```bash
# 单区：膜厚 + 成型前后面积
python3 film_shrink_calc.py --thickness 0.75 --flat-area 1200 --formed-area 1850

# 简易圆杯拉伸：膜厚 + 半径 + 拉伸深度
python3 film_shrink_calc.py --thickness 0.75 --radius 8 --depth 12

# 分区表 CSV：zone, flat_area_mm2, formed_area_mm2
python3 film_shrink_calc.py --thickness 0.75 --zones zones.csv --min-thickness 0.5 --out report.csv
python3 film_shrink_calc.py --template --out zones-template.csv
```

默认最低成型厚度 0.50 mm（`--min-thickness` 可改），该值是筛选阈值，不是材料规格——以膜片供应商数据表和自家实测为准。

## 输出 / Output

每区一行：拉伸比、估算厚度、OK / THIN 判定；低于下限的分区汇总警告。`--out` 时另写 CSV 报告（zone, draw_ratio, est_thickness_mm, min_thickness_mm, status）。

One line per zone: draw ratio, estimated thickness, OK / THIN verdict, plus a summary warning listing zones below the minimum. `--out` also writes a CSV report.

## 真实使用示例 / Example

```bash
$ python3 film_shrink_calc.py --thickness 0.75 --zones zones.csv --min-thickness 0.5
film 0.75 mm, minimum 0.50 mm (screening estimate — volume-conservation approximation)
incisor_flat       draw  1.278x   est. thickness 0.587 mm   OK
canine_wall        draw  1.757x   est. thickness 0.427 mm   THIN — below minimum
molar_cusp         draw  2.467x   est. thickness 0.304 mm   THIN — below minimum
WARNING: 2 zone(s) below minimum: canine_wall, molar_cusp — consider a thicker
film or a lower draw height, and verify with real thickness measurements.
```

磨牙尖区只有 0.30 mm：这张膜不能直接上这个模型——换 1.0 mm 膜（同拉伸比下约 0.41 mm，仍偏薄）或降低模型高度后重新评估。

The molar cusp zone is only 0.30 mm: this film cannot go straight onto this model — switch to a 1.0 mm film or reduce the model height, then re-evaluate.

## Test

```bash
python3 test_film_shrink_calc.py   # 单区低于下限/单区合格/圆杯拉伸/分区表+CSV报告/
                                   # 成型面积小于平膜面积拒绝/零面积拒绝/负半径拒绝/
                                   # 缺膜厚拒绝/分区表列名错误拒绝/模板与--help
```

Pure Python 3 standard library. No dependencies.
