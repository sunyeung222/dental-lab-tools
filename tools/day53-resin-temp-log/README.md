# Day 53 — resin-temp-log

树脂储存温度记录汇总与超限标记 / Resin storage temperature-log summary with excursion detection.

## 解决什么问题 / Problem

牙科 3D 打印树脂（模型树脂、手术导板树脂、矫治器直打树脂）说明书都给了储存温度范围，超限会加速老化、黏度漂移、打印失败率上升；但温度记录多是手抄本或温度计导出 CSV，没人逐行看，审核问"这批树脂储存条件受控吗"只能翻本子。本工具按储存单元（恒温柜/冰箱/库房）汇总：读数数、最低/均值/最高、超限次数与占比；连续超限合并成一次"超限事件"（起止、持续小时、峰值偏离、涉及批次），可直接对应偏差处理；两次记录间隔过长单列为记录断档——那段时间等于没人监测。限值默认 18–28 °C（常见说明书口径），以所用树脂 IFU 为准。

Dental 3D-printing resins (model, surgical-guide, direct-aligner) all carry an IFU storage-temperature range; excursions age the resin, drift viscosity and raise print failures — yet the log is usually a notebook or logger CSV nobody reads line by line. This tool summarises per storage unit (cabinet/fridge/store room): readings, min/mean/max, out-of-range count and share; consecutive out-of-range readings merge into one excursion episode (start, end, duration, peak deviation, affected batches) ready for a deviation record; long intervals between readings are flagged as unmonitored gaps. Default limits 18–28 °C — always confirm against the resin IFU.

## 输入 / Input

CSV 列：`timestamp,storage_unit,resin_batch,temp_c`。时间格式 `YYYY-MM-DD HH:MM`（也接受带秒或纯日期）；同一单元可有多个批次。

```bash
python3 resin_temp_log.py --sample > temp.csv
python3 resin_temp_log.py temp.csv
python3 resin_temp_log.py temp.csv --min 20 --max 25   # 按该树脂 IFU 收紧
python3 resin_temp_log.py temp.csv --gap-hours 48 --json
```

## 输出 / Output

- 每单元一行汇总：读数数、涉及批次、min/mean/max、超限次数与占比。
- EXCURSION 事件行：起止时间、持续小时、超限读数数、峰值偏离（°C）、涉及批次——写偏差单直接引用。
- LOGGING GAP 行：间隔超过阈值（默认 36 小时，`--gap-hours` 可调）的未监测时段。
- 坏行（时间/温度解析失败）警告后跳过，同一单元同一时刻重复读数警告，均打到 stderr。
- 退出码：任一单元有超限时为 1；恰好等于限值算在限内，不误报。

## 真实使用示例 / Example

```bash
$ python3 resin_temp_log.py temp.csv
storage limits 18-28 C (confirm against resin IFU); gap threshold 36h
cabinet_a: 10 readings, batches RS-2609-A, min 22.4 / mean 25.34 / max 30.8 C, out of range 3 (30%)
  EXCURSION 2026-12-03 08:00 -> 2026-12-04 08:00 (24h, 3 readings, peak deviation 2.8 C, batches RS-2609-A)
  LOGGING GAP 2026-12-05 08:00 -> 2026-12-08 08:00 (72h unmonitored)
fridge_b: 5 readings, batches RS-2610-B, min 17.2 / mean 19.32 / max 20.5 C, out of range 1 (20%)
  EXCURSION 2026-12-03 08:00 -> 2026-12-03 08:00 (0h, 1 readings, peak deviation 0.8 C, batches RS-2610-B)
```

处置直接照单：恒温柜 A 在 12-03 至 12-04 超限 24 小时、峰值偏离 2.8 °C，批次 RS-2609-A 开偏差评估；12-05 至 12-08 三天没记录，查周末值班记录；冰箱 B 单点低温 0.8 °C 偏离，记录观察。

## 自测 / Self-test

```bash
python3 test_resin_temp_log.py   # 18 checks: episode merging/splitting,
                                 # limit-boundary inclusivity, gap detection,
                                 # custom IFU limits, bad-row handling, CLI
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
