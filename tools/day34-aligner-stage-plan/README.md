# Day 34 — aligner-stage-plan

矫治步骤表（附件/附件位点）CSV 校验 / Clear-aligner stage-plan CSV validator: stage sequence, FDI attachment teeth, IPR amounts, wear days — checked before production prints every stage.

## 解决什么问题 / Problem

隐形矫治步骤表是生产源头：步号、上下颌、附件牙位与类型、邻面去釉（IPR）位点与量、每步佩戴天数。表里错一格，实物错一整套：步号跳号/重号、附件写到对颌牙上、FDI 牙号不存在（19、40）、IPR 0.2 打成 2.0、附件消失两步又回来。这些在 CSV 里查是十秒钟的事，热成型完再发现就是整批报废加返工排期。

Table errors become physical errors: skipped/duplicated stages, attachments on the wrong arch, nonexistent FDI teeth, IPR 2.0 typed for 0.2. Catch them in the CSV, not after thermoforming the set.

## 输入 / Input

CSV 列：`stage,arch,attachment_teeth,attachment_type,ipr_teeth,ipr_mm,wear_days`
（附件牙位 FDI 用 `;` 分隔，如 `13;23`；IPR 接触点写 `12-13`）。`--sample` 生成合成示例表。

```bash
python3 aligner_stage_plan.py --sample > plan.csv
python3 aligner_stage_plan.py plan.csv
python3 aligner_stage_plan.py plan.csv --ipr-max 0.5 --json
```

## 口径 / Method

- **错误（退出码 1，必须改）**：每颌步号须 1..N 连续、无重号；FDI 牙号须存在（象限 1–4、牙位 1–8）且与行内上下颌一致；附件牙位与类型必须成对出现；IPR 位点与量成对、量 >0 且不超过单接触点筛查上限（默认 0.5 mm，超了提示疑似小数点笔误）。
- **警告（复核）**：附件消失后重现、同一接触点 IPR 累计超上限、佩戴天数超出筛查区间（默认 5–21 天）、上下颌步数不一致（确认被动步是否有意）。
- **汇总**：每颌步数、附件牙位全集、总佩戴天数/周数、IPR 分接触点累计。阈值是筛查默认值不是临床指导，按你的方案用 `--ipr-max/--wear-min/--wear-max` 调。

## 真实使用示例 / Example

```bash
$ python3 aligner_stage_plan.py plan.csv
lower: 3 stages (1..3), attachments ever on [33, 43], total wear 24 days (~3.4 weeks)
upper: 3 stages (1..3), attachments ever on [13, 23], total wear 24 days (~3.4 weeks)
IPR totals mm: 12-13=0.2, 32-33=0.2
verdict: PASS (0 errors, 0 warnings)
```

## 自测 / Self-test

```bash
python3 test_aligner_stage_plan.py   # 31 checks: clean plan, missing/duplicate
                                     # stages, wrong-arch & nonexistent FDI,
                                     # IPR typo/cumulative, reappear warnings
```

纯标准库；示例为合成步骤表，无患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
