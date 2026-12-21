# Day 68 — insole-order-check

矫形鞋垫订单参数完整性校验 / Orthotic-insole order completeness & consistency check.

## 解决什么问题 / Problem

鞋垫订单的问题大多不在设计环节，而在进设计之前就埋下了：足长填成厘米（26.2 而不是 262）、鞋码与足长对不上（拿错脚/抄错行）、跟部与前掌厚度填反、材料硬度不在该材料的合理带、一双的订单只来一只脚、左右足长差出两厘米（多半混进了别人的扫描）。这些等设计师打开文件才发现，一来一回就是一天。本工具在订单进设计/打印前逐单校验：必填与合理区间、足长↔鞋码一致性、厚度渐变、材料硬度带、双足完整性与重复行、交期是否已过；每单给 READY 或 HOLD 并逐条点名原因。区间是车间合理性筛查带，不是临床处方，输出里明说。

Most insole-order defects are planted before design starts: foot length in cm instead of mm (26.2 vs 262), shoe size inconsistent with foot length (wrong foot / wrong row copied), heel and forefoot thickness swapped, hardness outside the material's sane band, a pair order with only one foot, left/right lengths 2 cm apart (someone else's scan mixed in). Found at the design desk, each costs a day of back-and-forth. This tool checks every order before design/print — required fields and sane ranges, foot-length ↔ shoe-size consistency, thickness taper, material hardness band, pair completeness, duplicate rows, past due dates — and returns READY or HOLD per order with named reasons. Ranges are workshop sanity bands, not clinical prescriptions.

## 输入 / Input

```csv
order_id,side,foot_length_mm,shoe_size_eu,material,hardness_shore_a,thickness_heel_mm,thickness_forefoot_mm,arch_height_mm,heel_cup_mm,due_date,pair
INS-1,L,262,42,TPU,85,8,3.5,28,18,2026-12-28,y
INS-1,R,260,42,TPU,85,8,3.5,27,18,2026-12-28,y
```

必填：`order_id,side,foot_length_mm,material,thickness_heel_mm,thickness_forefoot_mm`（side 接受 L/R/left/right/左/右）；其余可选，填了就查。`pair=y` 表示双足订单，缺一只即 HOLD。

## 输出 / Output

逐单 READY/HOLD + 原因清单，末尾汇总。退出码：0 全部 READY、1 有 HOLD、2 输入错误。HOLD 的单不进设计队列，先回订单方核对。

## 真实使用示例 / Example

```bash
$ python3 insole_order_check.py orders.csv
INS-1: READY (2 foot row(s))
INS-2: HOLD (1 foot row(s))
  - pair order but only side(s) ['L'] present
  - L: foot_length_mm=26.2 outside sane band 150-330 (looks like cm or inches, not mm)
  - L: forefoot thickness 9 > heel 3 mm (no taper - check swapped fields)
orders: 2; READY 1; HOLD 1
```

早上接单先跑一遍，READY 的进设计队列，HOLD 的当场回问——比设计到一半退单省一整天。

## 自测 / Self-test

```bash
python3 test_insole_order_check.py   # good pair READY; cm/mm slip,
                                    # swapped thickness, hardness band,
                                    # past due, missing foot, duplicate
                                    # side, EU mismatch, L/R gap,
                                    # missing field, band edges, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
