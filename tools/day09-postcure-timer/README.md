# Day 09 — postcure-timer

后固化批次计时与到期表 / Post-cure batch timer & due list.

## 解决什么问题 / Problem

打印完成后，树脂件要在 UV 下后固化一段固定时间（按树脂和件大小通常 10–60 分钟）。固化不足，件发软、强度不够；忘在固化台里太久，过度固化又变脆。几台打印机共用一台固化机时，批次排队进出，操作员很容易记混“哪批几点进的、哪批该出了”。一条命令登记一批，一条命令看实时到期表。

After printing, resin parts must post-cure under UV for a set time (typically 10–60 minutes). Under-cure and the part stays weak; leave it in the cure station too long and it over-cures and turns brittle. With several printers feeding one cure station, batches queue up and the operator loses track of which batch went in when and which one is overdue to come out. One command adds a batch, one command shows the live due list.

## 输入 / Input

固化队列表 CSV（`--queue`，默认 `cure-queue.csv`），每行：batch_id, model, resin, cure_start, duration_min, operator, notes。时间用本地 ISO 时间，如 `2026-12-05T19:30`。

```bash
# 登记一批（固化开始 19:30，时长 30 分钟）
python3 postcure_timer.py --queue queue.csv --add --batch B-1205-03 \
    --model U2026120507 --resin "Model Resin Grey" --start 2026-12-05T19:30 \
    --duration 30 --operator "Yang Sen"

# 看到期表（默认按当前时间；--now 可指定核查时刻，便于测试与复盘）
python3 postcure_timer.py --queue queue.csv --status
python3 postcure_timer.py --queue queue.csv --status --now 2026-12-05T20:05

# 取出某批（从队列表移除）
python3 postcure_timer.py --queue queue.csv --collect B-1205-03

# 空白队列表模板
python3 postcure_timer.py --template --out queue-template.csv
```

## 输出 / Output

到期表按固化结束时间排序，每行：批次、模型、固化结束时间、状态、分钟数、树脂。状态规则（`--grace` 默认 30 分钟）：

| 状态 | 含义 |
|---|---|
| CURING | 还在固化，分钟数 = 剩余分钟 |
| READY | 固化刚结束（在宽限期内），可以取出了 |
| OVERDUE | 超过宽限期仍未取出——过度固化会变脆，汇总警告 |

重复批次编号直接拒绝；非法时间、非正时长直接拒绝。

The due list is sorted by cure end time. `CURING` = still curing (minutes left); `READY` = just finished, inside the grace period (default 30 min); `OVERDUE` = past the grace period, still in the station — over-curing makes resin brittle. Duplicate batch IDs, bad times and non-positive durations are rejected.

## 真实使用示例 / Example

```bash
$ python3 postcure_timer.py --queue queue.csv --status --now 2026-12-05T19:05
post-cure queue at 2026-12-05T19:05 (grace 30 min after cure end):
batch        model          cure end          status      min  resin
B-1205-01    U2026120501    2026-12-05T18:30 OVERDUE      35  Model Resin Grey
B-1205-02    U2026120503    2026-12-05T19:25 CURING       20  Surgical Guide Resin
WARNING: 1 batch(es) OVERDUE: B-1205-01 — take them out, over-curing makes resin brittle.

$ python3 postcure_timer.py --queue queue.csv --collect B-1205-01
collected B-1205-01 (removed from queue)
```

B-1205-01 已超期 35 分钟：先取出来，检查有无发脆，再决定该批模型能否继续流转（固化记录本身留在批生产记录里备查）。

## Test

```bash
python3 test_postcure_timer.py   # 登记+三时刻状态（CURING/READY/OVERDUE）/重复批次拒绝/
                                 # 非法时间拒绝/非正时长拒绝/取出与取错批次/空队列表/模板与--help
```

Pure Python 3 standard library. No dependencies.
