# Day 83 — suture-spec-table / 手术缝合线规格速查表

## What problem it solves / 解决什么问题

USP suture numbering runs backwards (more zeros = finer), metric gauge
is diameter in tenths of a millimetre, and the same USP number is a
different diameter in collagen/gut than in synthetic material. That trio
is the classic picking and incoming-inspection error: a box labelled
"3-0 / metric 3" is internally inconsistent (synthetic 3-0 is metric 2),
and a measured 0.27 mm strand fits no synthetic USP size at all
(metric 2.5 gap). This tool prints the reference table, looks up by USP,
metric or measured diameter, and checks an inventory CSV for
USP/metric/diameter mismatches and expired stock.

USP 缝合线号数是反着走的（0 越多越细），metric 号是线径的十分之一毫米，
且同一 USP 号在胶原/肠线与合成材料下线径不同。这三件事是拣货与来料
检验的经典错误源：标着"3-0 / metric 3"的盒子自相矛盾（合成 3-0 是
metric 2），实测 0.27 mm 的线根本不对应任何合成 USP 号（metric 2.5
空档）。本工具打印速查表、按 USP/metric/实测线径查询，并核对库存 CSV
的 USP/metric/线径不一致与过期。

## Input / output / 输入输出

No arguments: full table (USP 11-0…7, metric, diameter range, typical
needle length, typical field). `--usp 3-0`, `--metric 2`,
`--diameter 0.32` for single lookups (`1-0` accepted as label variant of
USP 0). `--inventory stock.csv` (`sku,usp,metric,diameter_mm,expiry`)
flags `METRIC-MISMATCH`, `DIAMETER-OUT-OF-RANGE` (naming the size it
actually fits), `EXPIRED`, unknown sizes; exit 1 if any flag.
Diameter limits are pharmacopoeial average-diameter ranges for
synthetic/non-absorbable sutures (older editions cap 2-0 at 0.339 mm,
current 0.349); needle lengths are typical pairings only — confirm
against the manufacturer label. Reference aid, not a clinical guide.

无参数打印全表（USP 11-0…7、metric、线径范围、常用针长、常用领域）。
`--usp/--metric/--diameter` 单查（`1-0` 按 USP 0 的标签变体接受）。
`--inventory` 核对库存并标记不一致/超范围（指出实际对应的号）/过期，
有标记退出码 1。线径为合成/不可吸收线的药典平均线径范围（旧版 2-0
上限 0.339 mm，现行 0.349）；针长仅为常用搭配，以厂家标签为准。
仅作速查辅助，不是临床选型指南。

## Usage / 用法

```bash
python3 suture_spec_table.py
python3 suture_spec_table.py --usp 3-0
python3 suture_spec_table.py --diameter 0.27
python3 suture_spec_table.py --inventory stock.csv
```

```
USP 3-0  metric 2  diameter 0.200-0.249 mm  typical needle 16-26 mm  (skin trunk / GI / fascia)
0.27 mm: metric 2.5 range: no synthetic USP size (between 3-0 and 2-0)
SUT-002 USP 3-0 metric 3 d=0.32mm exp=2027-06-30  [METRIC-MISMATCH(label 3, USP 3-0 = metric 2); DIAMETER-OUT-OF-RANGE(0.32mm not in 0.200-0.249; fits USP 2-0)]
```

Real use: verify a delivery against its label before it reaches the
shelf, and answer "what metric is 4-0?" without a wall chart.
真实用法：到货上架前按标签核对，以及不用墙表回答"4-0 是 metric 几"。

## Self-test / 自测

```bash
python3 test_suture_spec_table.py   # PASS suture-spec-table
```

Covers the full table, USP/metric/diameter lookups, the metric-2.5 gap,
the 1-0 label variant, unknown size, and inventory mismatch/expiry flags.
覆盖全表、三路查询、metric 2.5 空档、1-0 标签变体、未知号与库存标记。

MIT. Synthetic example data only; no company or patient data.
