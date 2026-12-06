# Day 11 — laser-mark-text

激光打标文本生成（编号规则 + 校验位）/ Laser-mark text generator with check character.

## 解决什么问题 / Problem

矫治器、手术导板、术后支具上能打标的面积都很小，打标文本必须短；但它又是台面上防混批的最后一道防线——病例、上下颌（U/L）、阶段号打错一个字符，这件产品就可能装错袋、发错人。手敲打标文本的典型错误就四种：数字转置（12 敲成 21）、上下颌字母抄错、阶段号沿用了上一盘的、文本太长被激光软件静默截断。本工具从结构化字段生成打标文本，末尾带一位校验字符，成品回读时能当场抓住抄错；超长直接报错不截断；批量模式自动编流水号并拒绝重复的病例/颌位/阶段组合。

The markable area on an aligner, surgical guide or brace is tiny, so the laser text must be short — but it is also the last line of defence against mixing up cases, arches and stages on the bench. Hand-typed mark text fails predictably: a transposed digit, the wrong arch letter, a stage copied from the previous tray, or a string silently truncated by the laser software. This tool builds the mark from structured fields, appends a check character so a mis-copied mark is caught on read-back, refuses over-length marks instead of truncating them, and rejects duplicate case/arch/stage rows in batch mode.

## 打标格式 / Mark format

```
<PREFIX><YYMMDD><SEQ3>-<ARCH><STAGE2>-<CHECK>     例：AL261206001-U12-4
PREFIX  器械代码 2 字母：AL 矫治器 / GD 手术导板 / BR 支具·外固定 /
        IN 矫形鞋垫 / DT 义齿 / IM 种植部件（也可自定义任意 2 字母）
YYMMDD  生产日期        SEQ3  当日流水号 001–999
ARCH    U 上颌 / L 下颌 / B 双颌 / X 不适用
STAGE2  阶段号 01–99（00 = 不适用）
CHECK   校验字符 0–9A–Z：载荷字符加权和 mod 36（权重 1,3,7,9 循环，
        算法写在源码 check_char() 里，可复算）
```

输出只含 A–Z、0–9 和 `-`，适配常见激光打标字体。`--max-len`（默认 18）是打标窗口上限：超长报错，绝不截断。

## 输入 / Input

```bash
# 单件生成
python3 laser_mark_text.py --generate --prefix AL --date 2026-12-06 \
    --seq 1 --arch U --stage 12

# 成品回读校验（把打好的文本敲回来验）
python3 laser_mark_text.py --verify AL261206001-U12-4

# 批量：CSV（case_id,arch,stage）→ 带 mark_text 的 CSV，流水号按行序自动编
python3 laser_mark_text.py --batch cases.csv --out marks.csv \
    --prefix AL --date 2026-12-06 --seq-start 41
python3 laser_mark_text.py --template --out cases.csv
```

## 输出 / Output

单件输出打标文本 + 一行字段释义；批量输出 CSV（`case_id,arch,stage,seq,mark_text`），可直接导入激光打标软件的变量文本/流水号数据源。校验模式输出 VALID 及字段释义，或 INVALID 并指出校验位应为多少——回读不一致时不要凭这个读数放行。

硬规则：流水号 1–999、阶段 0–99、颌位只认 U/L/B/X、前缀恰好 2 字母；批量中重复的病例+颌位+阶段组合整批拒绝且不写输出文件（多半是复制行出错）；超长拒绝。

## 真实使用示例 / Example

```bash
$ python3 laser_mark_text.py --batch cases.csv --out marks.csv \
      --prefix AL --date 2026-12-06 --seq-start 41
4 mark(s) written to marks.csv (AL, 2026-12-06, seq 041-044):
  CASE-2601      U stage 12  AL261206041-U12-G
  CASE-2601      L stage 12  AL261206042-L12-E
  CASE-2602      U stage 03  AL261206043-U03-Y
  CASE-2603      L stage 21  AL261206044-L21-O

$ python3 laser_mark_text.py --verify AL261206001-U21-4
INVALID: AL261206001-U21-4 — check character should be 0, not 4; ...
```

第二例是把阶段 12 读成 21 的转置错误：校验位当场对不上，拦在包装前，而不是等诊所投诉装错阶段。

## Test

```bash
python3 test_laser_mark_text.py   # 生成→回读往返/转置与错颌位被拒/批量流水号唯一/
                                  # 重复行整批拒绝/非法字段与超长拒绝/导板与支具前缀/模板
```

Pure Python 3 standard library. No dependencies.
