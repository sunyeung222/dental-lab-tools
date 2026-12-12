# Day 38 — package-checklist

包装前核对清单生成 / Pre-shipment packaging checklist with aligner stage-completeness verification.

## 解决什么问题 / Problem

封箱前是全流程最容易出低级错误的一步：第 7 副装了两副、第 8 副没装，上下颌装反，袋子标签上的步数和里面那副对不上，20 步的订单只装了 19 副。箱子一封这些全看不见，但装箱清单上全看得见——前提是有人真的去核对序号。这个工具一秒核完，并生成一张打包员逐件打勾的清单（带打包/复核签字行）。

The last step before a box leaves is where the most embarrassing errors happen: stage 7 packed twice and stage 8 missing, upper/lower swapped, a pouch label whose stage number does not match the piece inside, 19 aligners in a 20-stage order. Invisible in the sealed box, all visible in the packing list — if someone actually checks the sequence.

## 输入 / Input

CSV 列：`order_id,device_type,arch,stage,quantity,label_text`
（`device_type`：aligner/retainer/guide/insole/denture/splint/model；`arch`：upper/lower/left/right/na，U/L 亦可；`label_text` 为袋/盒标签实际印的文字，可选但给了就核对）。`--sample` 生成合成示例。

```bash
python3 package_checklist.py --sample > packing.csv
python3 package_checklist.py packing.csv --expected-stages 20
python3 package_checklist.py packing.csv --checklist checklist.md
python3 package_checklist.py packing.csv --json
```

## 输出 / Output 与口径 / Method

- 每单结论 `READY` / `HOLD`，件数与行数；`--checklist` 写出 Markdown 打勾清单（逐件 `- [ ]` + 打包/复核签字行），可直接打印。
- ERROR（该单 HOLD，退出码 1）：同颌同 stage 重复、stage 序列缺号（按 `--expected-stages` 或已装最大步数判 1..N）、超出预期步数、标签不含订单号、标签步数对不上（按独立数字匹配，stage 12 不会冒充 stage 2）、未知器械/颌位、数量或步数非正整数、矫治器行缺步数。
- WARNING（退出码 0，`--strict` 时 1）：矫治器订单只有单颌、单步数量 >1（备件还是数错？）、完全没给标签文字（标签无法核对）。

## 真实使用示例 / Example

```bash
$ python3 package_checklist.py packing.csv --expected-stages 3
ORD-2026-001: READY (6 piece(s), 6 line(s))
ORD-2026-002: READY (2 piece(s), 2 line(s))
ORD-2026-003: READY (2 piece(s), 2 line(s))
TOTAL: 3 order(s), 0 error(s), 0 warning(s)
```

装错时：`ORD-1: HOLD` 并逐条指出 `upper stage 3 appears 2 times`、`upper arch missing stage(s) [4]`——开箱前拦下，而不是等诊所打电话。

## 自测 / Self-test

```bash
python3 test_package_checklist.py   # 27 checks: complete 20-stage order,
                                    # duplicate/missing/extra stages, label
                                    # mismatches, warnings, bad rows, CLI
```

纯标准库；示例为合成订单，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
