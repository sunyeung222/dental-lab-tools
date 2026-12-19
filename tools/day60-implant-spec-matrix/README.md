# Day 60 — implant-spec-matrix

种植体/植入物规格矩阵 / Implant fixture diameter × length spec matrix from an inventory CSV.

## 解决什么问题 / Problem

种植备货与导板规划时最容易翻车的不是"选哪个规格"，而是"以为有、其实没有"：库存表是一长串 SKU，某个直径×长度组合到底有没有货、是不是根本不存在这个组合、台账里是不是重复记了两行、哪批已经过期——靠眼睛扫表格很容易漏，手术当天才发现缺一颗。同样的问题也出现在 3D 打印植入物/接骨板等规格件备货上。本工具把扁平库存 CSV 按系统+平台摊成直径×长度矩阵（格子=库存量，`.`=无此组合），并逐项标出：组合空洞（holes）、重复行（DUPLICATE，数量合并显示但要求修台账）、零库存、低库存、过期批次。规划/订货前跑一遍，缺什么补什么。

The classic stockroom failure is not choosing a size, it is assuming a size exists: in a flat SKU list nobody sees which diameter × length combinations are actually stocked, which do not exist at all, which rows are duplicated in the ledger, or which lots have expired — until surgery day. The same applies to stocked 3D-printed implants and plates. This tool spreads an inventory CSV into a diameter × length matrix per system + platform (cell = units, `.` = no such combination) and flags holes, duplicate rows, out-of-stock, low-stock and expired lots, so gaps are ordered before they hurt.

本工具只做库存筛查，**不推荐临床规格**；规格选择由临床医生按厂家目录与说明书决定。Screening only — it never recommends a clinical size.

## 输入 / Input

CSV 列：`system,diameter_mm,length_mm,platform,quantity`（必填），`sku,connection,expiry` 可选（`expiry` 为 YYYY-MM-DD）。

```bash
python3 implant_spec_matrix.py --sample > inventory.csv
python3 implant_spec_matrix.py inventory.csv
python3 implant_spec_matrix.py inventory.csv --low-stock 3 --csv-out matrix.csv
cat inventory.csv | python3 implant_spec_matrix.py -
```

## 输出 / Output

- 每系统+平台一张矩阵 + 空洞/重复/零库存/低库存/过期清单；末行 overall 汇总组合数、总库存、问题数。
- `--csv-out` 另存逐组合 CSV（status: ok/low_stock/out_of_stock/hole），可进订货单。
- 坏行警告跳过：非数字、缺系统/平台、负库存、直径/长度超出合理范围（2–8 × 4–25 mm，多为单位笔误）。
- 退出码：有重复/零库存/过期为 1；干净为 0；文件/列错误为 2。

## 真实使用示例 / Example

合成示例（一个系统 NP/RP 两平台，含一处重复、一处过期、一处零库存）：

```bash
$ python3 implant_spec_matrix.py --sample > inventory.csv
$ python3 implant_spec_matrix.py inventory.csv --today 2026-12-19
== DemoSystem / platform NP: 2 size combinations, 6 units in stock
diam\len |      8 |     10
     3.3 |      4 |      2
  LOW STOCK 3.3x10: 2 left (<= 2)
== DemoSystem / platform RP: 5 size combinations, 17 units in stock
diam\len |      8 |     10 |     12
     4.1 |      6 |      3 |      5
     4.8 |      . |      3 |      0
  holes (no such combination in list): 4.8x8
  DUPLICATE 4.1x10: lines 5 and 9 (sku IMP-4110RP) - quantities merged for display; fix the ledger
  OUT OF STOCK 4.8x12 (IMP-4812RP)
  EXPIRED IMP-4110RP 4.1x10 expired 2026-12-01 qty 1
overall: 2 system/platform group(s), 7 combinations, 23 units; 1 holes, 1 low-stock, 3 problem(s) (duplicate/out-of-stock/expired)
```

处置照单：4.8x8 根本无此组合（规划时别选）、4.8x12 补货、4.1x10 先修重复台账并隔离过期那批、3.3x10 剩 2 颗纳入订货。

## 自测 / Self-test

```bash
python3 test_implant_spec_matrix.py   # 17 checks: matrix/holes/duplicate merge,
                                      # zero/low/expired, implausible-size and
                                      # negative/non-numeric rows, CLI exit codes, csv-out
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
