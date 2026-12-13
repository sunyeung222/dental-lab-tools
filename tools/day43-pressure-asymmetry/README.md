# Day 43 — pressure-asymmetry

左右足压力不对称指数（分区） / Per-zone left/right plantar-pressure asymmetry index and load share.

## 解决什么问题 / Problem

压力板报告给两列数字，鞋垫/矫形器制作者真正要问的是：哪几个分区左右受力不均、不均到什么程度、整条下肢是不是在卸载？只看绝对差会误判——跟部差 30 kPa（基数约 300）不算什么，足趾差 30 kPa（基数约 60）就是大事。本工具按分区算不对称指数 AI = (L−R)/mean(L,R)×100%（正号=左侧更重），给出左右总载荷占比与最差分区，并按筛查阈值标记，方便讨论鞋垫分区厚度/硬度要不要左右分开设计。

Two columns of pressure numbers do not answer the maker's question: which zones load unevenly, by how much relative to their own level, and is one limb offloading overall? A 30 kPa gap at the heel is noise; the same gap under the toes is not.

## 输入 / Input

CSV，三列 `zone,left_kpa,right_kpa`（分区峰值或均值压力均可，全表口径一致即可）。`--sample` 生成合成示例（7 区）。

```bash
python3 pressure_asymmetry.py --sample > pressure.csv
python3 pressure_asymmetry.py pressure.csv
python3 pressure_asymmetry.py pressure.csv --warn-pct 8 --flag-pct 15 --json
```

## 输出 / Output 与口径 / Method

- 逐区表：L/R kPa、差值、AI%、较重侧；汇总左右载荷占比、整体 AI、最差分区。
- FLAG（退出码 1）：|AI| ≥ `--flag-pct`（默认 20%）；或一侧恰好 0 kPa（先查传感器/接触，别信这个 AI）。
- WARNING（退出码 0）：|AI| ≥ `--warn-pct`（默认 10%）；或双侧皆 0（传感器脱落或该区未受力）。
- 负压、重复分区、非数字：退出码 2 逐行报错。
- 本工具是设计讨论用的筛查辅助，不是诊断；阈值是可调参数，不是临床界值。单次静态测量也不代表步态全过程。

## 真实使用示例 / Example

```bash
$ python3 pressure_asymmetry.py pressure.csv
zone               L kPa   R kPa    diff    AI %  heavier
heel                 312     298     +14    +4.6  L
metatarsal_1         264     201     +63   +27.1  L
hallux               148     121     +27   +20.1  L
...
load share: L 52.2% / R 47.8%   overall AI +8.8%   worst zone: metatarsal_1 (+27.1%)
FLAG metatarsal_1: AI +27.1% (L 264 vs R 201 kPa, L heavier)
```

## 自测 / Self-test

```bash
python3 test_pressure_asymmetry.py   # 17 checks: AI math/sign, load share,
                                     # symmetric clean, zero-side edges,
                                     # relative-vs-absolute ranking, CLI
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
