# Day 32 — stl-z-height-slice

按高度分层统计截面积（打印时间粗估）/ STL Z-height slice profile: per-layer cross-section area, area jumps, empty layers, and a resin print-time estimate.

## 解决什么问题 / Problem

牙科模型、手术导板、固定支具上光固化打印机前，两个数决定这活合不合理：多少层（层数×曝光+升降=打印时间，排产和报价都靠它），以及截面积在哪一层突然变大（剥离力峰值、支撑被扯、平底脱层都出在那里）。切片软件预览能"看"，但给不出可记录、可比对不同摆放方向、可挂队列门禁的数字。还有一种静默事故：模型中间有空层（悬空孤岛/壳体断裂），打到一半才发现上半截没了。

Before a dental model, surgical guide or splint goes on a resin printer: layer count decides print time, and a sudden cross-section jump is where peel force spikes and supports tear. This gives those as loggable numbers, and flags empty layers inside the part (floating islands).

## 口径 / Method

- 解析 STL（二进制/ASCII），按 `--layer` 层高在每层中面与三角面求交，交线段链成闭环后鞋带公式算截面积；开环（壳不水密）单独标注、面积为近似。
- 输出：层数、高度、最大/平均截面积及最大层位置、相邻层最大面积跳变及所在层、体积估算（Σ面积×层高）、内部空层清单。
- 打印时间估算：底层 `--base-layers × --base-exposure` + 普通层 ×（`--exposure` + `--lift`）；不含支撑/底座，标注为估算。
- 内部有空层时退出码 1，可挂打印队列前置检查；`--csv` 出逐层表，`--json` 出结构化结果。

## 输入 / 输出 / Input & Output

```bash
python3 stl_z_height_slice.py model.stl --layer 0.1
python3 stl_z_height_slice.py guide.stl --layer 0.05 --exposure 2.5 --lift 7 --csv layers.csv
python3 stl_z_height_slice.py upper.stl lower.stl --json
```

## 真实使用示例 / Example

```bash
$ python3 stl_z_height_slice.py step.stl --layer 0.1
step.stl: 24 triangles, height 20.0 mm, 200 layers @ 0.1 mm
  area max 1600.0 mm2 (layer 1), mean 1000.0 mm2, volume est 20000.0 mm3
  largest adjacent-layer jump 1200.0 mm2 at layer 101 (peel-force spike check)
  print time est 29.0 min (exposure 2.0s + lift 6.0s, base 5x30.0s; supports/raft excluded)
```

台阶件在第 101 层截面积从 1600 掉到 400 mm²——摆放方向或支撑策略要不要改，上机前就知道，而不是打完看脱层。

## 自测 / Self-test

```bash
python3 test_stl_z_height_slice.py   # 17 checks: box/stepped/split solids,
                                     # area & jump math, empty-layer exit 1,
                                     # ASCII+binary STL, CSV/JSON, flat model
```

纯标准库；示例为合成盒体。Built by sunyeung222 (clear-aligner production technician & independent researcher).
