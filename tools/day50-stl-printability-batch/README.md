# Day 50 — stl-printability-batch

批量检测 STL 牙齿模型是否可打印 / Batch printability check for dental STL models: watertightness, orientation, size, wall-thickness estimate, overhang and shells, one verdict per part.

## 解决什么问题 / Problem

一盘牙科模型上机前，真正要回答的不是"网格漂不漂亮"，而是"这件能不能打"。开口壳进切片软件会被猜内部、打出来缺面；法向整体翻转的模型体积为负、切片当空心；英寸导出的牙弓只有 2.4 mm 长；薄壁导板固化时穿孔；碎片小壳打出来是掉渣。这些问题逐个开软件看太慢，批量收件/排产前需要一遍扫完、逐件给结论和原因。

Before a tray of dental models goes on the printer, the question is not "is the mesh pretty" but "can this part print". Open shells get guessed interiors, inverted normals slice as hollow, an inch-exported arch is 2.4 mm long, thin guide walls cure through, dust fragments print as crumbs. This scans a whole folder and gives a verdict with reasons per part.

## 检测项 / Checks

每件（STL 二进制/ASCII 均可，目录递归扫描）检测：

1. **水密性/流形**：开放边（只被 1 个面引用）、非流形边（>2 个面）的数量与占比（顶点按 1e-5 mm 量化配对）。
2. **退化面与重复面**数量（面积≈0 / 顶点三元组重复）。
3. **朝向**：有向体积符号判整体翻转；共享边被两面同向走过的比例判局部翻面。
4. **尺寸合理性**：包围盒三轴；最长轴默认期望 10–150 mm（牙科件），异常时若 ×25.4 或 ÷25.4 落回区间，直接点名英寸/毫米混淆。
5. **最小壁厚估计**：从抽样面质心沿负法向射线求交（BVH 加速，默认抽 600 面），报 min/p5/中位。**是估计**：只采样部分面、沿法向测（正是光固化/成型关心的方向），尖角/斜壁处读数偏大；p5 比 min 更稳健，判读以 p5 为主。
6. **悬垂比例**：法向与 −Z 夹角小于阈值（默认 45°）的面面积占比，提示支撑需求。
7. **壳体**：连通分量数、最大壳占比、碎片小壳（<100 面且物理尺寸 <3 mm 的独立壳；空心件内壳不算碎片）。
8. **基本信息**：三角面数、体积、表面积、文件大小（明细 CSV 里全有）。

## 判定规则 / Verdict rules

结论三档：`PRINTABLE` / `PRINTABLE_WITH_WARNINGS` / `NOT_PRINTABLE`，每条原因写明指标、数值、阈值。

**直接判 NOT_PRINTABLE（默认阈值，均可调）：**

| 情况 | 阈值 |
|---|---|
| 开放边占比 | > 1% 的唯一边（`--open-fail-pct`） |
| 非流形边占比 | > 0.5% |
| 整体翻转 | 有向体积 < 0 且基本水密 |
| 局部翻面 | 同向共享边 > 10% |
| 退化+重复面 | > 5% 的面 |
| 尺寸离谱 | 最长轴出 10–150 mm 且 ×/÷25.4 落回区间（单位混淆），或 >300 mm / <2 mm |
| 空壳 | 体积或面积为零、解析不出三角面 |

**只警告（PRINTABLE_WITH_WARNINGS）：** 少量开放边/非流形边、翻面 1–10%、少量退化/重复面、尺寸出区间但不像单位错误、壁厚估计 p5 < 0.4 mm（`--min-wall`）、悬垂面积 > 40%、有碎片小壳、最大壳占比 < 50%（多件合一文件需确认）、壁厚测不出（壳开口/翻转时）。

阈值是筛查默认值不是标准：单颗代型、附件等小件用 `--min-size` 放宽；大支具用 `--max-size`；壁厚线按你的树脂/膜片与工艺调 `--min-wall`。

## 输入 / 输出 / Input & Output

```bash
python3 stl_printability_batch.py cases/                  # 整个文件夹递归扫
python3 stl_printability_batch.py upper.stl lower.stl --out detail.csv
python3 stl_printability_batch.py guide.stl --min-wall 0.6 --samples 1500
```

输出控制台汇总表（每件一行：结论、面数、开放边%、非流形%、包围盒、壁厚 p5、悬垂%、壳数）+ 逐条 FAIL/warn 原因；`--out` 写明细 CSV（全部指标）。有 `NOT_PRINTABLE` 时退出码 1，可挂排产前置检查；`--no-fail` 关闭。

## 真实使用示例 / Example

合成示例（一件完好、一件开口、一件薄壁空心导板）：

```bash
$ python3 stl_printability_batch.py arch_batch/ --out detail.csv
file                               verdict                      tris   open%  nonmf%                bbox mm  wall p5   ovh% shells
------------------------------------------------------------------------------------------------------------------------------------
guide.stl                          PRINTABLE_WITH_WARNINGS        24    0.00    0.00         45.0x38.0x12.0     0.20     32      2
    warn: thin walls (estimate): p5 0.20 mm, min 0.20 mm below 0.4 mm -- risk of holes / failed cure in thin regions
lower_arch.stl                     NOT_PRINTABLE                  10    23.53    0.00         58.0x50.0x19.0     50.00     41      1
    FAIL: not watertight: 4 open edges (23.53% of edges, limit 1.0%) -- slicer will guess the interior; repair/close the shell first
    warn: overhang 41% of area faces down steeper than 45 deg -- heavy support demand; consider re-orienting
upper_arch.stl                     PRINTABLE                      12    0.00    0.00         62.0x54.0x21.0     21.00     29      1
------------------------------------------------------------------------------------------------------------------------------------
summary: NOT_PRINTABLE 1, PRINTABLE 1, PRINTABLE_WITH_WARNINGS 1  (total 3)
detail CSV: detail.csv
$ echo $?
1
```

## 性能 / Performance

实测（合成 204,160 面球体、10 MB 二进制 STL，含默认 600 条壁厚射线）：单件约 **6.2 秒**。边统计走字典、壁厚射线走 BVH 并限量采样；几十件牙科 STL 批量扫是分钟级，适合收件/排产前跑一遍，不适合塞进逐件交互流程。`--samples 0` 可关壁厚估计提速。

## 方法局限 / Limitations

- 壁厚是采样估计：漏检采样面之外的局部薄点；沿法向测，斜壁/尖角读数偏大；开口或翻转壳上射线可能无命中（会明说测不出，不编数字）。
- 水密判定依赖顶点量化配对（1e-5 mm）：导出时顶点被扰动超过该量级的网格会被报开放边，先在 CAD/扫描软件里焊接顶点。
- 尺寸区间按牙科件默认；非牙科件先调 `--min-size/--max-size` 再看结论。
- 只判"能不能打"，不修网格：开口、翻面、碎片请回源软件修，或用本仓 day06 修复前报告定位。

## 自测 / Self-test

```bash
python3 test_stl_printability_batch.py   # 24 checks: watertight box with
                                          # hand-checked volume/area/wall,
                                          # open shell (exactly 4 open edges),
                                          # flipped shell, degenerate+duplicate,
                                          # inch-scale diagnosis, 0.2 mm thin
                                          # wall, dust fragment, ASCII STL,
                                          # mixed batch + CSV + exit codes
```

纯标准库；示例为合成网格。Built by sunyeung222 (clear-aligner production technician & independent researcher).
