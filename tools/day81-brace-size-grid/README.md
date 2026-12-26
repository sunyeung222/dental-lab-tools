# Day 81 — brace-size-grid / 术后固定支具尺码分级表

## What problem it solves / 解决什么问题

A printed/thermoformed post-op brace is sized from one number — limb
circumference — and that number is where errors hide: mm typed into a
cm column (179 instead of 17.9), a measurement sitting on a size
boundary, left/right limbs differing enough that one size will not fit
both, or a calf measurement fed into a wrist grid. This tool assigns
XS–XXL from circumference, computes the print scale factor against your
base model, and flags every one of those cases before printing.

打印/热成型术后支具的尺码只靠一个数——肢体围度——而错误正藏在这个数里：
mm 填进 cm 列（179 而非 17.9）、测量值正落在尺码边界、左右肢差到一个
尺码套不了两边、把小腿围度喂进腕部尺码表。本工具按围度定 XS–XXL、
算出相对基础模型的打印缩放比，并在打印前把这些情况逐项标出来。

## Input / output / 输入输出

Input CSV: `case_id,site,side,circumference_cm[,length_cm]`, or a single
`--circumference`. Output: one line per measurement (size + print scale
+ flags), a size-count summary, optional `--out` CSV. Flags:
`BETWEEN-SIZES` (within 0.5 cm of a boundary), `OUT-OF-RANGE`,
`UNIT-SUSPECT(mm?)` (>60 cm), `ASYMMETRY(x.xcm)` (L/R differ >1.5 cm),
`BAD-VALUE`. Default bands XS 12–15 … XXL 27–30 cm are a starting grid —
pass your validated grid with `--bands 'S:14-17,M:17-20,L:20-23'`
(non-contiguous bands are refused). Scale defaults to measured ÷ band
midpoint; `--base-cm` uses your actual base-model circumference.
Exit 1 if anything is flagged. Screening aid only; final fit is clinical.

输入 CSV 如上，或单个 `--circumference`。输出逐行尺码+缩放比+标记、
尺码计数汇总，可选 `--out` CSV。默认分级只是起始网格，请用
`--bands` 换成自家验证过的分级（不连续分级会被拒绝）。缩放比默认
=测量值÷档位中点，`--base-cm` 可指定基础模型真实围度。有标记退出码 1。
仅作筛查辅助，最终贴合是临床决定。

## Usage / 用法

```bash
python3 brace_size_grid.py measurements.csv --base-cm 19.5 --out sized.csv
python3 brace_size_grid.py --circumference 16.4
python3 brace_size_grid.py --sample
```

```
BR-001 wrist L circ=16.4cm -> S scale=0.994
BR-004 calf L circ=31.5cm -> ?? scale=-  [OUT-OF-RANGE]
BR-005 wrist L circ=179cm -> ?? scale=-  [UNIT-SUSPECT(mm?)]
BR-006 forearm L circ=17.9cm -> S scale=1.085  [BETWEEN-SIZES, ASYMMETRY(1.7cm)]
```

Real use: size the day's brace orders in one pass, print at the listed
scale, and re-measure only the flagged cases instead of discovering a
wrong size at fitting. 真实用法：当天支具订单一次定码、按缩放比打印，
只复测被标记的病例，而不是试戴时才发现尺码错了。

## Self-test / 自测

```bash
python3 test_brace_size_grid.py   # PASS brace-size-grid
```

Covers the sample (all flag kinds), exact-boundary sizing, custom-band
validation, bad values, `--out` CSV and a missing file.
覆盖样本全部标记、边界值定码、自定义分级校验、坏值、CSV 输出与缺文件。

MIT. Synthetic example data only; no company or patient data.
