# Day 23 — supplier-score

医用打印材料供方评分表（交付/质量/价格加权，资质证照先行一票否决）/ Supplier scorecard for medical 3D-printing materials with a qualification gate.

## 解决什么问题 / Problem

ISO 13485 采购控制要求按既定准则评价供方、定期再评价。实际中评分表常是审核前凭记忆重拼的表格：交付口径这季度一个样、下季度一个样；价格拿不同物料横向比；最危险的是——营业执照/生产资质已过期的供方，因为评分根本没看证照，还挂着"优选"。本工具吃一份"供方×物料"采购事实 CSV，按一套写死、可复述的规则出排名：资质先行一票否决，交付/质量/价格加权，小样本明确标记不装精确。

ISO 13485 purchasing control requires supplier evaluation against defined criteria, with periodic re-evaluation. In practice the scorecard is a spreadsheet rebuilt from memory before the audit: delivery counted one way this quarter and another next, prices compared across different materials, and — the dangerous one — a supplier whose licence/qualification has expired still ranked "preferred" because the score never looked at the certificate. This tool takes one CSV of purchasing facts per supplier+material and applies one fixed, documented rule set: qualification gate first, then weighted delivery/quality/price, with small samples flagged instead of hidden.

## 口径 / Method

- **资质门（先于评分）**：`license_expiry` 缺失或已过期 → DISQUALIFIED，不管总分多高、价格多低，续证前不得下单；90 天内到期（`--expiry-warn-days` 可调）→ 警告标记。
- **交付分** = 按时订单 / 总订单 × 100。
- **质量分** = 0.7 × 批次合格率 + 0.3 × CoA 覆盖率。批次没带检验报告（CoA）是追溯缺口，即使材料本身合格也扣分。
- **价格分**：同物料组内最低单价 = 100，其余按 最低价/自家价 × 100。绝不跨物料比价（导板树脂和矫治器膜片没有可比性）。
- **总分** = 0.35×交付 + 0.45×质量 + 0.20×价格（`--weights` 可调，必须和为 1）；等级 A≥90 优选 / B≥80 批准常规监控 / C≥70 批准但须改进计划 / D<70 暂停再评价。
- **小样本标记**：订单或批次 <5 打 `small-sample`——分数是暂定的，排名靠前也别当结论。
- 坏行（按时数>订单数、拒收>总批次、非数字等）跳过并逐行警告计数，不静默吞掉。
- 权重与阈值是通用骨架，正式使用前按本单位采购控制程序评审确认；评分结论仍需采购/质量共同签批。

## 输入 / Input

CSV 列：`supplier,material,orders,on_time,total_lots,reject_lots,coa_pct,unit_price,license_expiry`

```bash
python3 supplier_score.py --template > suppliers.csv   # 示例（合成供方）
python3 supplier_score.py suppliers.csv --today 2026-12-09
python3 supplier_score.py suppliers.csv --weights 0.3,0.5,0.2 --out ranking.csv
python3 supplier_score.py suppliers.csv --json
```

## 输出 / Output

排名表：交付/质量/价格分项、总分、等级、结论与标记（资质过期/临期、CoA 不足、小样本）；`--out` 另存排名 CSV 供评审记录归档。

## 真实使用示例 / Example

```bash
$ python3 supplier_score.py --template > suppliers.csv
$ python3 supplier_score.py suppliers.csv --today 2026-12-09
Supplier scorecard  (today 2026-12-09, weights delivery 0.35 / quality 0.45 / price 0.2)
 #  supplier      material       deliv  qual price  total  grade  verdict / flags
 1  Supplier-E    guide-resin    100.0 100.0 100.0  100.0  A      preferred supplier  [small-sample]
 2  Supplier-C    aligner-film    96.7 100.0  86.7   96.2  A      preferred supplier
 3  Supplier-A    model-resin     95.8 100.0  87.6   96.1  A      preferred supplier
 4  Supplier-B    model-resin     83.3  95.0 100.0   91.9  A      preferred supplier  [licence expires in 11d; CoA 95%]
 5  Supplier-D    aligner-film   100.0  84.0 100.0   92.8  -      DISQUALIFIED - do not order until qualification renewed  [LICENCE-EXPIRED 2026-11-30; CoA 80%]
```

注意第 5 名：交付满分、价格最低、总分 92.8，但资质 2026-11-30 已过期——一票否决，续证前不能下单。这正是手工评分表最容易漏掉的那种。

## 自测 / Self-test

```bash
python3 test_supplier_score.py   # 19 项：手算分项/总分、资质否决与临期、跨物料不比价、坏行跳过、CLI 全流程
```

纯 Python 标准库。供方名与数字全为合成，不含真实供方或公司数据。
Pure Python standard library; all suppliers and figures are synthetic.
