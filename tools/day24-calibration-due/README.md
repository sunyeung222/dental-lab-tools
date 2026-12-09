# Day 24 — calibration-due

量具校准到期清单（逾期停用/临期预约/证书缺失警告）/ Calibration due list for measuring equipment on a 3D-printing line.

## 解决什么问题 / Problem

测厚千分尺、卡尺、天平、温度记录仪、扭矩扳手——批记录和质检报告里的每个测量值，可信度等于测量当天那台量具的校准状态。审核最常见的发现不是量具坏了，而是校准过期三周的量具还在天天用，过期后测的数据进了已放行批记录，接下来就是影响评估。台账通常躺在一张没人排序的表格里，等审核通知来了才翻。本工具读台账 CSV，任何一天跑都直接回答：哪些已逾期必须停用、哪些临期该预约校准机构（校准有交期，不是说校就来）、哪些证书没归档。

Thickness micrometers, calipers, scales, temperature loggers, torque drivers: every measurement in a batch record or QC report is only as good as the instrument's calibration status on that day. The classic audit finding is not a broken instrument — it is one whose calibration expired three weeks ago, still in daily use, with measurements in released batch records that now need impact assessment. The register usually sits in a spreadsheet nobody sorts until the audit is announced. This tool reads the register CSV and answers any day you run it: what is overdue and must stop, what is due soon and needs the calibration lab booked (lead time is real), and whose certificate is not on file.

## 口径 / Method

- 到期日 = 上次校准日 + 校准周期（月），月末钳位（1 月 31 日 +1 月 → 2 月 28/29 日，绝不滚到 3 月）。
- **OVERDUE**：到期日已过且在用 → 停用 + 评估到期后测量数据的影响；无上次校准日期按逾期处理（状态未知≠合格）。
- **DUE-SOON**：`--window` 天内到期（默认 30 天）→ 现在就预约。
- **OK**：其余在用，显示剩余天数。
- **OUT-OF-SERVICE**：停用单独列、不计逾期；但已过期的打标记，防止悄悄拿回产线用。
- 数据质量警告不静默：编号重复、上次校准日在未来、周期非正数、状态值不认识、**证书编号缺失**（校准了但证书没归档，本身就是审核发现）。
- 到期日当天算 DUE-SOON（0 天），不算逾期。

## 输入 / Input

CSV 列：`asset_id,name,type,location,last_cal_date,interval_months,cert_no,status`（status 为 `in_service` / `out_of_service`）

```bash
python3 calibration_due.py --template > register.csv   # 示例台账（合成）
python3 calibration_due.py register.csv --today 2026-12-09
python3 calibration_due.py register.csv --window 45 --out action.csv
python3 calibration_due.py register.csv --json
```

## 输出 / Output

按 逾期→临期→正常→停用 排序的清单（到期日、剩余/逾期天数、位置、标记）+ 汇总计数 + 逾期处置提示；`--out` 导出逾期+临期行动清单 CSV。

## 真实使用示例 / Example

```bash
$ python3 calibration_due.py --template > register.csv
$ python3 calibration_due.py register.csv --today 2026-12-09
Calibration due list  (today 2026-12-09, due-soon window 30d)
OVERDUE 1  DUE-SOON 1  OK 3  OUT-OF-SERVICE 1
state          asset    due           days  name / location / flags
OVERDUE        MIC-02   2026-11-20     -19  Outside micrometer 0-25mm @ Forming line
DUE-SOON       CAL-01   2027-01-05      27  Digital caliper 150mm @ Printing room
OK             SCL-01   2027-03-01      82  Bench scale 5kg @ Resin store  [no-cert-on-file]
OK             TMP-01   2027-03-10      91  Temperature logger @ Resin store
OK             MIC-01   2027-06-15     188  Outside micrometer 0-25mm @ QC bench
OUT-OF-SERVICE TRQ-01   2026-08-01    -130  Torque driver 0.5Nm @ Assembly  [past due 130d - recalibrate before return to line]
Action: stop-use overdue instruments, assess impact on measurements taken since the due date, book calibration.
```

成型线那把千分尺逾期 19 天还在用——这正是要拦的：停用，并回溯这 19 天的测厚数据进了哪些批记录。

## 自测 / Self-test

```bash
python3 test_calibration_due.py   # 18 项：月末钳位（含闰年）、逾期/临期手算天数、停用不计逾期、重复编号/未来日期/无证书警告、CLI 全流程
```

纯 Python 标准库。台账示例全为合成，不含公司数据。
Pure Python standard library; the example register is synthetic.
