# Day 20 — doc-control-index

受控文件清单 CSV → 校验后的现行索引 + 审核式警告 / Controlled-document register CSV → validated current index + audit warnings.

## 解决什么问题 / Problem

ISO 13485 体系里，审核员进门先要受控文件清单：哪些 SOP/作业指导书/表单现行、什么版本、何时生效、谁负责。清单靠人工维护表格必然漂移——编号重复、同一 SOP 两个"现行"版本、生效日期写到未来、评审日期悄悄过期、无责任人。3D 打印医疗器械产线文件多（打印、后固化、热成型、清洗消毒、包装各一份），漂移更快。本工具读清单 CSV，用一套固定规则校验，生成干净的现行索引（Markdown/CSV），并逐条报带行号的警告。

In an ISO 13485 system the controlled-document list is the first thing an auditor asks for: which SOPs, work instructions and forms are current, at what version, effective since when, owned by whom. Maintained by hand it drifts — duplicate numbers, two "current" versions of one SOP, effective dates in the future, review dates silently passed, missing owners. A 3D-printed medical-device line has many such documents (printing, post-cure, thermoforming, cleaning/disinfection, packaging), so it drifts faster. This tool reads the register CSV, validates it with one fixed rule set, emits a clean current index (Markdown/CSV) and reports warnings with line numbers.

## 口径 / Method

- 列：`doc_id,title,version,effective_date,owner,category,status` 必填，`review_due_date,supersedes` 可选；日期 `YYYY-MM-DD`。
- 现行状态：`current/effective/active`；`draft/obsolete/superseded/withdrawn` 不进索引；未知状态警告但不丢行。
- 警告规则：编号+版本重复、同一编号多个现行版本、现行但生效日在未来、评审逾期/临期（`--review-window`，默认 90 天）、无评审日期、版本非数字（如 `A`）、无责任人/无标题、日期格式错误。
- `--today` 钉住参考日，报告可复现；缺必填列、空文件直接报错，不静默吞行。

## 输入 / Input

```bash
python3 doc_control_index.py docs.csv --today 2026-12-08
python3 doc_control_index.py docs.csv --out index.md --out-csv index.csv
python3 doc_control_index.py docs.csv --json
python3 doc_control_index.py --template --out docs.csv   # 合成示例清单
```

## 输出 / Output

总数/现行数、按类别计数、现行索引（按类别+编号排序）、警告清单；`--out` 导出可贴进体系文件的 Markdown 索引表，`--out-csv` 导出 CSV。

## 真实使用示例 / Example

```bash
$ python3 doc_control_index.py --template --out docs.csv
template written to docs.csv (7 synthetic rows; analyse with --today 2026-12-08 to see the planted warnings)
$ python3 doc_control_index.py docs.csv --today 2026-12-08
as of 2026-12-08: 7 documents, 6 current
current by category: form=1, sop=4, work-instruction=1

CURRENT INDEX:
  FRM-PR-010   v4.0   eff 2026-11-01  owner=quality          Thermoforming batch record form
  SOP-PR-001   v3.0   eff 2026-09-01  owner=production-lead  Clear aligner thermoforming work instruction
  ...

WARNINGS (6):
  ! line 3: SOP-PR-002 review due 2026-12-20 (12d left)
  ! line 7: SOP-PR-003 is marked current but effective_date 2027-01-15 is in the future
  ! line 8: WI-IN-001 review overdue since 2026-11-01 (37d)
  ...
```

## 自测 / Self-test

```bash
python3 test_doc_control_index.py   # 合成清单全流程 + 双现行版本/重复行/缺列/空文件边界
```

纯 Python 标准库，无依赖。示例数据全为合成，不含公司或患者数据。
Pure Python standard library. All example data is synthetic.
