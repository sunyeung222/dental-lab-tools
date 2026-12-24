# Day 76 — supplier-monthly / 供方月度评分汇总

## What problem it solves / 解决什么问题

Day 23 `supplier-score` is the annual qualification scorecard. By the time
it runs, a film or resin supplier may have been slipping for months. This
tool is the **monthly** review: it rolls the goods-receipt log up per
supplier-month — fill rate （到货率）, on-time rate （准时率）, incoming-reject
rate （来料不良率） — into one weighted score with the month-over-month
trend, and flags months below your threshold or dropping ≥5 points. That
flag is the trigger to open a supplier CAPA (Day 19/73) or qualify a
second source before the line runs out of film.

Day 23 是年度供方资格评审；等它跑完，膜片/树脂供方可能已下滑几个月。
本工具做**月度**汇总：收货记录按供方×月汇总到货率、准时率、来料
不良率，加权成一个分数并给出环比趋势，低于阈值或单月跌 ≥5 分即标
记——这就是开供方 CAPA（Day 19/73）或导入第二货源的触发点，赶在
断膜停线之前。

## Input / 输入

One row per delivery （一行一次到货）:

```csv
supplier,material,order_date,promised_date,delivered_date,ordered_qty,delivered_qty,rejected_qty,complaints
FilmCo,TPU film 0.75mm,2026-12-10,2026-12-17,2026-12-21,100,80,9,1
```

`order_date` and `complaints` are optional. Month is taken from
`delivered_date`; on-time means delivered on or before `promised_date`.
Score = 100 × (0.3·fill + 0.3·on-time + 0.4·(1 − reject rate)) by
default — quality weighted heaviest; change with `--weights`. Over-
delivery shows as fill >100% but its score contribution caps at 100.

## Output / 输出

Markdown table per supplier-month (deliveries, fill %, on-time %,
reject %, score, Δ vs previous month, complaints, flags) plus the
materials list and total late days. `--csv-out` writes the same rollup
as CSV for the purchasing file; `--strict` exits 1 if any month is below
`--threshold` (default 85).

## Example / 示例

```bash
python3 supplier_monthly.py deliveries.csv --threshold 85 --strict
```

```
| FilmCo | 2026-11 | 2 | 100.0 | 100.0 | 0.00 | 100.0 | -     | 0 | |
| FilmCo | 2026-12 | 2 |  90.0 |  50.0 | 5.00 |  80.0 | -20.0 | 1 | BELOW-THRESHOLD DROPPING |
```

Real use: export last month's receipt log, run this in the monthly QA
meeting, and minute the flagged supplier-months with an owner and a due
date. Complaints are counted but not scored — they belong in the CAPA
log, not double-counted here.

实际用法：月度质量会上导出上月收货记录跑一遍，被标记的供方月份
记入会议纪要、定责任人与期限。客诉只计数不计分——它归 CAPA 台账，
不在这里重复扣分。

## Self-test / 自测

```bash
python3 test_supplier_monthly.py
```

Synthetic film/resin deliveries: exact rollup math (80.0 score, −20.0
trend), threshold/drop flags, over-delivery cap, custom weights, and
error paths (rejected > delivered, bad weights, missing columns).

合成膜片/树脂到货数据：汇总数学精确核对、阈值/下滑标记、超量到货
封顶、自定义权重与三种报错路径。仅合成数据，无公司/患者数据。
