# Day 52 — equipment-maint-due

设备保养到期清单 / Equipment preventive-maintenance due list for a dental 3D-printing line.

## 解决什么问题 / Problem

打印机光源与料槽、热成型机加热板与真空泵、激光打标机振镜、固化箱灯管、清洗机——保养周期从 14 天到 180 天各不相同，靠脑子记必然漏；漏一次轻则批量废件（成型温度漂移、固化不足），重则审核不符合项。本工具读设备台账 CSV，按"上次保养日 + 周期天数"算每台设备的到期日（台账里写了 `next_due` 的以台账为准，如厂家年保日期），输出超期与临期清单并按紧急程度排序，责任人、位置一并列明，班前会直接照单派活。停用/报废设备不进清单但计数说明，不会误报。

Printers, thermoformer, laser marker, curing box, washer — maintenance intervals run from 14 to 180 days, and nobody tracks them all from memory; one miss means a batch of scrap or an audit finding. This tool reads an equipment-ledger CSV, computes each machine's next due date (last service + interval, or an explicit `next_due` override such as a vendor annual-service date), and lists overdue and due-soon machines sorted by urgency with owner and location. Idle/retired units are excluded but counted.

## 输入 / Input

CSV 列：`equipment_id,name,type,location,last_maint_date,interval_days,next_due,responsible,status`。`type` 取 printer/thermoformer/laser_marker/curing_box/washer/scanner/compressor/other；`status` 取 active/idle/retired；`next_due` 可空（空则按上次保养日+周期推算）。

```bash
python3 equipment_maint_due.py --sample > equip.csv
python3 equipment_maint_due.py equip.csv --today 2026-12-16
python3 equipment_maint_due.py equip.csv --due-soon-days 14 --json
```

## 输出 / Output

- 在用设备数、跳过的停用/报废数、超期数、临期数（默认 7 天内，`--due-soon-days` 可调）。
- OVERDUE 与临期两张清单，按剩余天数升序（最紧急在前），每行含到期日、超期/剩余天数、推算依据（`last + 45d` 或台账 `next_due`）、责任人、位置。
- 其余设备正常时给出下一台到期设备与日期，方便提前排保养窗口。
- 台账错误警告打到 stderr：编号重复、未知类型/状态、上次保养日在未来、周期非正整数、缺周期又没写 `next_due` 算不出到期日。
- 退出码：有超期设备时为 1，可进每日巡检脚本；到期日当天算临期不算超期。

## 真实使用示例 / Example

```bash
$ python3 equipment_maint_due.py equip.csv --today 2026-12-16
equipment: 6 active  (skipped idle=1, retired=1)  overdue=3  due within 7d=1  (today 2026-12-16)
OVERDUE maintenance:
  EQ-T01 Thermoforming machine [thermoformer] due 2026-11-29 (17d overdue, last + 45d) owner=tech_b @forming_area
  EQ-L01 Laser marker [laser_marker] due 2026-11-30 (16d overdue, last + 90d) owner=tech_b @marking_bench
  EQ-C01 UV curing box [curing_box] due 2026-12-15 (1d overdue, last + 14d) owner=tech_a @post_process
due within 7 days:
  EQ-P01 Resin printer 1 [printer] due 2026-12-20 (in 4d, last + 30d) owner=tech_a @print_room
all other active equipment ok; next due EQ-W01 Ultrasonic washer on 2026-12-28 (in 12d)
```

班前会直接派活：热成型机与激光打标机已超期两周多先保，固化箱昨天到期今天补，1 号打印机 4 天后到期提前约窗口。

## 自测 / Self-test

```bash
python3 test_equipment_maint_due.py   # 20 checks: due-date math, override,
                                      # due-today/window boundaries,
                                      # idle/retired skip, ledger errors, CLI
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
