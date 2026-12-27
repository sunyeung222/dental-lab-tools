# Day 85 — material-expiry-alert / 膜片树脂批次有效期预警

## What problem it solves / 解决什么问题

Two expiry clocks run on production materials: the printed shelf-life
date, and the shorter in-use life once a resin bottle is opened. The
effective expiry is whichever comes first -- a bottle opened 60 days
ago with a 60-day in-use life is done even if the label says next
year, and using it risks under-cured guides/models and a scrapped
batch. Film has the opposite trap: several lots on the shelf, and the
newest gets picked first while the oldest quietly expires. This tool
bands every lot, quarantines expired stock, and prints the FEFO
(first-expiry, first-out) pick order per material.

生产物料有两只到期时钟：标签上的货架有效期，和树脂开封后更短的
开封可用期。有效到期取两者较早者——开封 60 天、开封寿命 60 天的
树脂瓶，哪怕标签写着明年也已经到期，误用会导致导板/模型固化不足、
整批报废。膜片是反过来的坑：货架上多个批次，顺手先拿新批，旧批
悄悄过期。本工具给每批分带、隔离过期批，并按材料打印 FEFO
（先到期先用）拣货顺序。

## Input / output / 输入输出

Input CSV (`--csv file`, or `--sample`): `material,lot,qty,unit,
expiry,opened_date,opened_life_days` (`opened_*` may be empty).
Effective expiry = min(label expiry, opened_date + opened_life_days).
Bands vs `--today` (default today): EXPIRED (<0 d), CRITICAL (<=7 d),
WARNING (<=30 d), OK. Output lists lots worst-first with the binding
basis (label vs opened-life), a quarantine line for expired lots, the
FEFO pick order over usable lots, and a summary; `--out` writes the
banded list as CSV. Exit 1 if anything is EXPIRED or CRITICAL (so it
can gate a morning material check), exit 2 on malformed input.

输入 CSV（`--csv 文件`，或 `--sample`）：`material,lot,qty,unit,
expiry,opened_date,opened_life_days`（`opened_*` 可空）。有效到期
= min（标称有效期，开封日 + 开封可用天数）。按 `--today`（默认
今天）分带：EXPIRED（已过期）、CRITICAL（≤7 天）、WARNING
（≤30 天）、OK。输出按最差在前列批并注明哪只时钟生效（label /
opened-life）、过期批隔离清单、可用批的 FEFO 拣货顺序与汇总；
`--out` 另写清单 CSV。有已过期或 ≤7 天退出码 1（可作晨间物料
检查的门禁），输入格式错退出码 2。

## Usage / 用法

```bash
python3 material_expiry_alert.py --sample --today 2026-12-27
python3 material_expiry_alert.py --csv stock.csv --out alert.csv
```

```
EXPIRED  AlignFilm-0.75 LOT-F231 qty=120sheet effective=2026-12-20 (label, expired 7d ago)
CRITICAL ModelResin-Grey LOT-R118 qty=4bottle effective=2026-12-31 (opened-life, 4d left) [opened 2026-11-01 + 60d in-use life binds before label 2027-08-31]
CRITICAL AlignFilm-0.75 LOT-F245 qty=300sheet effective=2027-01-02 (label, 6d left)
WARNING  SurgicalGuideResin LOT-G077 qty=2bottle effective=2027-01-20 (label, 24d left)
OK       AlignFilm-0.75 LOT-F260 qty=500sheet effective=2027-06-30 (label, 185d left)
OK       ModelResin-Grey LOT-R125 qty=6bottle effective=2027-09-30 (label, 277d left)
quarantine (do not use): AlignFilm-0.75 LOT-F231
FEFO pick order (usable lots, first-expiry first-out):
  AlignFilm-0.75: LOT-F245 (2027-01-02) -> LOT-F260 (2027-06-30)
  ModelResin-Grey: LOT-R118 (2026-12-31) -> LOT-R125 (2027-09-30)
  SurgicalGuideResin: LOT-G077 (2027-01-20)
summary: 6 lots, 1 EXPIRED, 2 CRITICAL (<=7d), 1 WARNING (<=30d), 2 OK (as of 2026-12-27)
```

Real use: export the stock list each morning; quarantine what it
names, pick film/resin in the printed FEFO order, and plan reorders
off the WARNING band instead of discovering an empty shelf.
真实用法：每天早上导出库存清单，按输出隔离过期批、按 FEFO 顺序
拣膜片/树脂，用 WARNING 带提前下单，而不是用到空架才发现。

## Self-test / 自测

```bash
python3 test_material_expiry_alert.py   # PASS material-expiry-alert
```

Covers the sample (expired, opened-life binding, FEFO order), all-OK
stock, the exactly-7-day and exactly-30-day band boundaries, an
opened-life expiry in the past, bad date, and `--out` CSV.
覆盖示例（已过期、开封寿命生效、FEFO 顺序）、全 OK 库存、
恰好 7 天/30 天分带边界、开封寿命已过、坏日期与 `--out` CSV。

MIT. Synthetic example data only; no company or patient data.
