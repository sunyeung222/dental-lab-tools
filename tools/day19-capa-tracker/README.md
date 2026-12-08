# Day 19 — capa-tracker

CAPA 台账 CSV → 逾期/临期/有效性验证/账龄行动清单 / CAPA register CSV → overdue, due-soon, effectiveness and aging action list.

## 解决什么问题 / Problem

ISO 13485 体系里 CAPA（纠正和预防措施）台账的价值不在"记了"，而在定期有人回答四个问题：哪些逾期了、哪些快到期、哪些有效性验证迟迟没做、未关闭的积压有多老。台账躺在表格里时，答案取决于当天谁筛选、怎么筛选，管理评审和外审前总要临时赶一份，还经常漏掉有效性验证这一类。本工具读台账 CSV，每次用同一口径生成行动清单，顺带报数据质量问题（编号重复、无责任人、无到期日、日期倒挂）——这些正是审核最先抓的。

Under ISO 13485, a CAPA register only earns its keep if someone regularly answers four questions: what is overdue, what falls due soon, which effectiveness checks are late, and how old is the open backlog? In a spreadsheet the answers depend on who filters that day, management review turns into a scramble, and effectiveness checks are the category most often missed. This tool reads the register CSV and produces the same action list every time, plus data-quality warnings (duplicate IDs, missing owner or due date, impossible dates) — exactly what auditors find first.

## 口径 / Method

- 台账列：`capa_id,source,description,owner,opened_date,due_date,status` 必填，`effectiveness_due_date,closed_date` 可选；日期一律 `YYYY-MM-DD`。
- 状态：`open / in-progress / pending-effectiveness / closed`（大小写不敏感；未知状态会警告但不丢行）。已关闭的不进逾期清单。
- 逾期 = 未关闭且 due_date < 参考日；临期 = due_date 在参考日起 `--window` 天内（默认 14，含到期日当天）；有效性验证逾期单独成列。
- 账龄按未关闭项自 opened_date 起的天数分桶：0–30 / 31–60 / 61–90 / >90。
- `--today` 可钉住参考日，报告可复现（管理评审材料建议钉日期）；不填则用当天。
- 数据质量警告带行号逐条报，坏行不静默吞；缺必填列、空文件直接报错。

## 输入 / Input

```bash
python3 capa_tracker.py capa.csv                            # 以今天为参考日
python3 capa_tracker.py capa.csv --today 2026-12-08         # 钉住参考日（可复现）
python3 capa_tracker.py capa.csv --window 30 --out actions.csv
python3 capa_tracker.py capa.csv --json
python3 capa_tracker.py --template --out capa.csv           # 合成示例台账
```

## 输出 / Output

总数/未关闭数、按状态与来源计数、账龄分布，逾期/临期/有效性验证逾期三张清单（按天数排序，带责任人），数据质量警告；`--out` 把三张清单合并导出为行动清单 CSV，可直接发责任人跟进。

## 真实使用示例 / Example

```bash
$ python3 capa_tracker.py --template --out capa.csv
template written to capa.csv (6 synthetic CAPA rows; analyse with --today 2026-12-08 to see overdue/due-soon/effectiveness flags)
$ python3 capa_tracker.py capa.csv --today 2026-12-08 --out actions.csv
as of 2026-12-08: 6 CAPA (5 open, 1 closed)
by status: closed=1, in-progress=1, open=3, pending-effectiveness=1
by source: complaint=2, internal-audit=2, ncr=1, supplier=1
open aging (days since opened): 0-30: 3, 61-90: 1, >90: 1

OVERDUE (2):
  CAPA-2026-003  due 2026-10-01  68d overdue  owner=quality  Resin lot used past expiry date
  CAPA-2026-001  due 2026-11-04  34d overdue  owner=production-lead  Thermoforming log missing film lot on 3 records

DUE WITHIN 14 DAYS (2):
  CAPA-2026-005  due 2026-12-15  7d left  owner=purchasing  Film thickness CoA missing from delivery
  CAPA-2026-002  due 2026-12-20  12d left  owner=quality  Aligner edge roughness reported by clinic

EFFECTIVENESS CHECK OVERDUE (1):
  CAPA-2026-003  23d overdue  owner=quality  Resin lot used past expiry date

DATA QUALITY WARNINGS (2):
  line 7: CAPA-2026-006 has no owner
  line 7: CAPA-2026-006 open but has no due_date
action list written to actions.csv
```

示例台账里最该先处理的是 CAPA-2026-003：本体逾期 68 天、有效性验证也逾期 23 天、账龄超 90 天——三重红灯，管理评审必问。CAPA-2026-006 没责任人没到期日，属于台账本身的漏洞，先补齐再谈跟进。模板为合成数据，非真实台账。

## Test

```bash
python3 test_capa_tracker.py  # 模板台账手算核对逾期天数/临期排序/有效性逾期/账龄分桶、
                              # 到期日当天不算逾期、已关闭不进逾期、5 类数据质量警告、
                              # 缺列/空文件/坏日期拒绝、行动清单 CSV 行数、--window 0、--help
```

Pure Python 3 standard library. No dependencies.
