# Day 35 — thermo-cycle-count

热成型机台日产能与膜片消耗日报 / Thermoforming daily report: cycles, first-pass yield, film sheets consumed and scrap-reason Pareto from a cycle log CSV.

## 解决什么问题 / Problem

热成型工位每天压多少副、报废多少、膜片耗了多少张，往往靠月底盘点才知道，良率掉下来也说不清是哪台机、哪种膜、什么原因。这个工具把逐次成型记录（一行一次压制）汇成日报：按日期×机台算压制次数、合格/报废/返工、一次良率、膜片消耗（按材料与厚度），报废原因做 Pareto 排序，并标记记录本身的毛病——报废没写原因、同一病例同颌重复记合格、结果值填错。

End-of-month stock counts tell you film ran out; they don't tell you which machine, film or failure mode ate it. One row per forming cycle becomes a per-machine daily yield + film-consumption + scrap-Pareto report, with log-quality problems flagged instead of silently counted.

## 输入 / Input

CSV 列：`date,machine,operator,film_type,film_thickness_mm,case_id,arch,result,scrap_reason`，`result` 取 `ok/scrap/rework`。`--sample` 生成合成示例。

```bash
python3 thermo_cycle_count.py --sample > log.csv
python3 thermo_cycle_count.py log.csv --capacity 60
python3 thermo_cycle_count.py log.csv --date 2026-12-10 --json
```

## 口径 / Method

- 一次压制耗一张膜片（报废/返工同样耗膜），膜片按 `film_type + 厚度` 分组计数；一次良率 = ok / 总压制次数。
- `--capacity` 给单机日额定压制次数后输出机台利用率；良率低于 `--yield-warn`（默认 90%）的机台日打警告。
- 错误（退出码 1）：缺日期/机台、result 不在 ok/scrap/rework 内——该行不计数。警告：报废/返工没写原因（Pareto 会低估）、合格行带报废原因、同日同病例同颌重复记 ok（疑似重复计数）。

## 真实使用示例 / Example

```bash
$ python3 thermo_cycle_count.py log.csv --capacity 60
2026-12-10 TF-1: 5 cycles (ok 3, scrap 1, rework 1), yield 60.0%, film 5 sheets, utilisation 8.3%
TOTAL: 8 cycles, yield 62.5%, film 8 sheets
film by type: PETG 1.00mm x2, TPU 0.75mm x6
scrap Pareto: webbing x1 (50.0%), thin spot x1 (50.0%)
```

## 自测 / Self-test

```bash
python3 test_thermo_cycle_count.py   # 19 checks: yield/film/Pareto math,
                                     # bad rows, duplicate-ok, CLI + JSON
```

纯标准库；示例为合成记录，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
