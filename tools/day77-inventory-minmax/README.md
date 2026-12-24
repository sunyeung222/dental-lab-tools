# Day 77 — inventory-minmax / 膜片·树脂安全库存 min-max 计算

## What problem it solves / 解决什么问题

Two ways stock hurts a batch-of-one line: running out of TPU film
mid-week (cases wait, promised dates slip) and over-stocking resin that
expires on the shelf. This tool sizes each item from your own numbers —
daily use, its variability, supplier lead time and its variability — into
a **safety stock**, a **reorder point (min)** and a **max level**, then
tells you today's order quantity in whole packs and flags each item
`CRITICAL` / `ORDER-NOW` / `OVERSTOCK` / `OK`.

库存伤产线两种方式：周中 TPU 膜断货（病例等、交期滑），或树脂囤多
过期。本工具用你自己的数——日耗、波动、供方交期、交期波动——算出
**安全库存**、**再订货点（min）**、**最高库存（max）**，给出今天
该订多少（按整包取整），并逐项标 `CRITICAL` / `ORDER-NOW` /
`OVERSTOCK` / `OK`。

## Method / 算法

```
safety stock = z · sqrt(L·sd_daily² + daily²·sd_lead²)
min (reorder point) = daily · L + safety stock
max = min + daily · review_days
order qty = max(0, max − on hand − on order), rounded up to pack size
```

`z` comes from `--service-level` (default 95% → z = 1.645, i.e. ~95%
chance of not stocking out during one lead time, normal approximation).
No sd estimates yet? Leave them blank — the tool falls back to
`--safety-days` (default 3 days of use) and **labels the row as a
fallback**, so nobody mistakes it for a computed value. Estimate sd from
the last 8–12 weeks of issue records and the last ~10 deliveries
(Day 76's delivery log gives lead times).

## Input / 输入

```csv
item,unit,daily_use,daily_use_sd,lead_time_days,lead_time_sd,on_hand,on_order,pack_size,review_days
TPU film 0.75mm,sheets,40,8,5,1,150,0,50,7
model resin,kg,2,,7,,5,0,5,
```

Required: `item,unit,daily_use,lead_time_days,on_hand`. The rest are
optional (`pack_size` default 1, `review_days` default `--review-days` 7).

## Output / 示例

```bash
python3 inventory_minmax.py stock.csv --service-level 0.95 --strict
```

```
| CRITICAL  | model resin    | kg     |  6.0 |  20.0 |  34.0 |   5.0 | 2.5 d cover | order 30 |
| ORDER-NOW | TPU film 0.75mm| sheets | 72.1 | 272.1 | 552.1 | 150.0 | 3.8 d cover | order 450 |
```

Real use: run it at the weekly purchasing check; ORDER-NOW rows become
purchase orders the same day, OVERSTOCK rows get checked against expiry
(Day 85) before anyone reorders. `--csv-out` feeds the purchasing file;
`--strict` exits 1 while anything is CRITICAL/ORDER-NOW.

实际用法：每周采购核对时跑一遍，ORDER-NOW 当天变采购单，OVERSTOCK
先对有效期（Day 85）再决定。与 Day 76 供方月度评分、Day 10 树脂
批次追溯配套：一个管供方、一个管批次、这个管数量。

## Self-test / 自测

```bash
python3 test_inventory_minmax.py
```

Synthetic film/resin/packaging stock: safety-stock math checked against
the closed-form value (72.07 sheets), pack rounding, labelled fallback,
all status flags, 99% service level, and error paths (zero daily use,
bad service level, missing columns). Synthetic data only.

合成数据：安全库存与公式值精确核对、整包取整、回退口径标注、四种
状态、99% 服务水平与三种报错路径。仅合成数据，无公司/患者数据。
