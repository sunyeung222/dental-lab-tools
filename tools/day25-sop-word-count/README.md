# Day 25 — sop-word-count

SOP 字数/条款号完整性检查（缺号/重号/孤儿条款/空章节/占位符/必备章节）/ SOP completeness check: word count, clause numbering, required sections.

## 解决什么问题 / Problem

3D 打印工序的受控 SOP（热成型、后固化、清洗消毒、包装）在评审里翻车，多半不是技术问题，而是机械问题：改版删了 4.2、4.3 没跟着重排号；模板里的"记录"章节在、内容从来没填；起草人留的 TODO 活到了批准版；交叉引用指向已经不存在的条款。评审人发现得晚，脚本在文件进审批流程之前就能拦。本工具查 Markdown/纯文本 SOP 的字数规模、条款号完整性、必备章节、空章节与残留占位符。

A controlled SOP for a 3D-printing process (thermoforming, post-cure, cleaning/disinfection, packaging) fails review for boring mechanical reasons far more often than technical ones: clause 4.2 deleted in an edit but 4.3 never renumbered, a "Records" section present in the template but never filled in, a drafter's TODO surviving into the approved version, cross-references pointing at clauses that no longer exist. Reviewers catch these late; a script catches them before the document enters the approval workflow.

## 口径 / Method

- **字数**：中文字符与英文单词分开数再相加（中英混排 SOP 用单一口径会失真），附行数、条款数、标题数——"这份 SOP 是完整文件还是骨架"有个数字。
- **条款号完整性**：缺号（1、2、4）、重号、乱序、孤儿条款（有 2.1 没 2），逐条报行号。条款识别自 Markdown 标题中的编号（`## 4.2 Forming`）与纯文本编号行；句子式编号步骤（以句号结尾）不误报，`--headings-only` 可只认标题。
- **必备章节**：默认中英双语六件套 目的/范围/职责/程序/记录/引用文件（purpose/scope/responsibilities/procedure/records/references），在标题中匹配；`--require` 换自家模板清单，`--no-require` 跳过。
- **空章节**：标题下无正文且无子标题（父标题下直接跟子标题不算空）。
- **占位符**：TODO / TBD / XXX / 待定 / 待补充 / 待填写，报行号。
- `--strict` 有问题时退出码 1，可挂进文件发布检查清单；多文件一次查完。

## 输入 / Input

```bash
python3 sop_word_count.py --template > sop.md     # 干净示例 SOP（热成型）
python3 sop_word_count.py sop.md --strict
python3 sop_word_count.py sop-a.md sop-b.md --json
python3 sop_word_count.py sop.md --require 目的,范围,安全,记录
```

## 输出 / Output

每文件一行规模统计 + 问题清单（类型、条款号、行号）；无问题明说 `no issues found`。

## 真实使用示例 / Example

一份清洗规程草稿（改版删过条款、留了 TODO）：

```bash
$ python3 sop_word_count.py sop-cleaning-draft.md
sop-cleaning-draft.md: 54 words (CJK 12 + Latin 42), 20 lines, 8 clauses, 9 headings
  8 issue(s):
  - duplicate clause 4.3 (lines 12 and 14)
  - orphan clause 7.1 at line 19: parent 7 missing
  - missing clause 3 (gap in sequence)
  - missing clause 4.2 (gap in sequence)
  - empty section '5 Records 记录' at line 17
  - placeholder 'TODO' at line 11
  - missing required section: responsibilities
  - missing required section: references
```

8 个问题全是评审会上会被圈出来的那种——进审批前先跑一遍，改完再送。

## 自测 / Self-test

```bash
python3 test_sop_word_count.py   # 19 项：干净模板零问题、字数手算、缺号/重号/孤儿/乱序、空章节、占位符、纯文本条款与编号步骤区分、strict 退出码
```

纯 Python 标准库。示例 SOP 全为合成，不含公司文件内容。
Pure Python standard library; example SOPs are synthetic.
