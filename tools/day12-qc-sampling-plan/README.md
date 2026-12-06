# Day 12 — qc-sampling-plan

生产抽检量表（AQL 一次抽样方案）/ AQL single-sampling inspection plan calculator.

## 解决什么问题 / Problem

“抽检一些看看”不是质检方案。没有写死的样本量和接收/拒收数，一个检验员抽 5 件放行了坏批，另一个抽 50 件拒收了好批，两个决定在审核时都站不住。标准做法是 AQL 抽样方案（ISO 2859-1 / ANSI/ASQ Z1.4 / GB/T 2828.1）：批量 + 检验水平 → 字码 → 样本量 n，AQL → 接收数 Ac / 拒收数 Re。本工具把查表做完，台面上只剩一句无歧义的指令：随机抽 n 件，不合格品数 ≤ Ac 接收，≥ Re 拒收。适用于膜片/树脂来料批、矫治器/导板/支具成品批。

"Inspect some of them" is not a QC plan. Without a written sample size and accept/reject numbers, one inspector checks 5 pieces and passes a bad lot, the next checks 50 and fails a good one, and neither decision survives an audit. The standard answer is an AQL scheme (ISO 2859-1 / ANSI/ASQ Z1.4 / GB/T 2828.1): lot size + inspection level → code letter → sample size n, AQL → Ac/Re. This tool does the lookup so the bench gets one unambiguous instruction.

## 范围与声明 / Scope — read this

实现子集：正常检验、一次抽样、一般检验水平 I / II（默认）/ III、AQL 0.65 / 1.0 / 1.5 / 2.5 / 4.0 / 6.5，含标准表的箭头规则（↓ 用箭头下方第一个方案）；样本量达到批量时改为 100% 全检。

**本工具是台面计算器，不是 ISO 2859-1 / GB/T 2828.1 受控文本的替代。** 方案写进受控质检记录前，必须与质量部门持有的现行标准核对 n/Ac/Re，并在记录中注明标准、检验水平与 AQL。关键缺陷（与患者安全相关）通常按器械风险文档走 Ac=0 方案或全检，而不是在这里选一个小 AQL——AQL ≤ 0.65 时工具会打印这条提醒。

Implemented subset: normal inspection, single sampling, general levels I/II/III, AQL 0.65–6.5, arrow rules included; 100% inspection when n reaches the lot size. Verify against the controlled standard before regulated use; critical defects belong to an Ac=0 plan or 100% inspection per the risk file.

## 输入 / Input

```bash
python3 qc_sampling_plan.py --lot 850 --aql 2.5              # 单批方案
python3 qc_sampling_plan.py --lot 850 --aql 2.5 --defects 6  # + 接收/拒收判定
python3 qc_sampling_plan.py --lot 850 --aql 2.5 --level I    # 检验水平 I/II/III
python3 qc_sampling_plan.py --batch lots.csv --out plans.csv # 批量 CSV
python3 qc_sampling_plan.py --table --aql 1.5                # 全批量段墙表
python3 qc_sampling_plan.py --template --out lots.csv
```

批量输入 CSV 列：`lot_id,lot_size,aql,defects`（defects 可留空 = 尚未检验）。

## 输出 / Output

单批：字码、随机抽样件数、Ac/Re，及（给了 defects 时）ACCEPT/REJECT 判定。批量：CSV（批号、批量、水平、AQL、字码、有效字码、n、Ac、Re、不合格数、判定），可直接贴进检验记录。硬规则：不支持的 AQL、批量 < 2、不合格数超过样本量一律报错，不猜。

## 真实使用示例 / Example

```bash
$ python3 qc_sampling_plan.py --batch lots.csv --out plans.csv
4 plan(s) written to plans.csv (level II, normal single sampling):
  FILM-2026-1201   lot    850  AQL  2.5  code J  n=80    Ac=5   Re=6, defects 3 -> ACCEPT
  RESIN-2026-1203  lot    120  AQL  1.5  code F  n=20    Ac=0   Re=1, not yet inspected
  ALIGNER-W49      lot   2400  AQL    1  code K  n=125   Ac=3   Re=4, defects 4 -> REJECT
  GUIDE-W49        lot     60  AQL 0.65  code H  n=50    Ac=0   Re=1, defects 0 -> ACCEPT
```

第 49 周矫治器批抽 125 件发现 4 件不合格，超过 Ac=3，整批拒收走不合格品流程——判定来自方案而不是检验员心情。导板批 60 件、AQL 0.65 触发箭头规则，实际方案是字码 H 抽 50 件 Ac=0，工具自动给出，不用翻标准附表。

## Test

```bash
python3 test_qc_sampling_plan.py   # 已知标准方案对照（J/80/Ac5 等）/判定边界/
                                   # 箭头规则/水平 I·III 字码平移/全检与非法输入/批量/墙表
```

Pure Python 3 standard library. No dependencies.
