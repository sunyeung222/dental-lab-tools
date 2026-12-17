# Day 56 — date-shift-calc

生产日期/到期日批量推算（月末钳制+工作日）/ Batch production & expiry date calculation with month-end clamping and business days.

## 解决什么问题 / Problem

标签上要印的生产日期与有效期、膜片/树脂货架期到期日、灭菌有效期、"5 个工作日交货"的承诺日期、量具下次校准日——全是"基准日 + N 天/月"的推算，手工数日历最容易错三处：月末（1 月 31 日 + 1 个月到底是 2 月 28 还是 3 月 3）、闰年 2 月、工作日要跳周末和节假日。算错一天，标签有效期就是错的，过期物料还可能被当在效期内用掉。本工具批量推算并对照今天标 EXPIRED / DUE-SOON，输出可直接贴标签或排计划。货架期/有效期数值本身以产品技术要求与说明书为准，本工具只做日历推算。

Manufacture/expiry dates on labels, film and resin shelf life, sterility expiry, "5 business days" delivery promises, next calibration dates - all are base-date-plus-offset arithmetic, and hand-counting fails at month ends (Jan 31 + 1 month), leap-year February, and weekend-skipping business days. One day wrong on a label is a wrong expiry, and expired material can be used as if in date. This tool computes in batch, flags EXPIRED / DUE-SOON against today, and writes label-ready output. The shelf-life values themselves come from the product specification/IFU; this tool only does the calendar math.

## 输入 / Input

CSV 列：`item_id,base_date,offset,unit[,note]`，unit 取 days / weeks / months / years / business_days，offset 可为负。

```bash
python3 date_shift_calc.py --sample > dates.csv
python3 date_shift_calc.py dates.csv --today 2026-12-17
python3 date_shift_calc.py dates.csv --warn-days 14 --holidays holidays.txt --out result.csv
```

## 输出 / Output

- 每项一行：基准日 + 偏移 → 目标日（星期、距今几天），按目标日排序。
- 状态：EXPIRED（已过）/ DUE-SOON（默认 30 天内，`--warn-days` 可调）/ OK。
- 月份推算月末钳制：1/31 + 1 月 = 2/28（闰年 2/29），不溢到 3 月。
- business_days 跳周六日，`--holidays` 清单（每行一日期）一并跳过。
- 坏行警告后跳过不中断整批；有 EXPIRED 时退出码为 1。

## 真实使用示例 / Example

```bash
$ python3 date_shift_calc.py dates.csv --today 2026-12-17
reference date 2026-12-17; due-soon window 30 days
EXPIRED  STERILE-C  2026-06-15 +180 days -> 2026-12-12 (Sat, -5 days left) sterile barrier expiry
DUE-SOON RESIN-B    2025-12-20 +12 months -> 2026-12-20 (Sun, 3 days left) guide resin shelf life
DUE-SOON LBL-2601   2026-12-17 +5 business_days -> 2026-12-24 (Thu, 7 days left) aligner delivery promise
OK       FILM-A     2026-01-31 +12 months -> 2027-01-31 (Sun, 45 days left) thermoforming film shelf life
OK       CAL-D      2026-11-30 +3 months -> 2027-02-28 (Sun, 73 days left) next micrometer calibration
5 dates calculated, 1 expired, 2 due-soon, 0 bad rows skipped
```

处置照单：STERILE-C 已过期 5 天立即隔离；导板树脂 3 天后到期先用这批；矫治器承诺 12-24 交付排产倒排。

## 自测 / Self-test

```bash
python3 test_date_shift_calc.py   # 19 checks: month-end clamp, leap year,
                                  # business days + holidays, negative
                                  # offsets, bad-row handling, CLI
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
