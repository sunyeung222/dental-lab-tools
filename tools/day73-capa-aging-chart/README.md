# Day 73 — capa-aging-chart

CAPA 账龄分布统计 / CAPA aging distribution: open-CAPA age buckets with an ASCII chart, owner/source breakdown, and closed-cycle-time yardstick.

## 解决什么问题 / Problem

day19 capa-tracker 回答"今天什么逾期了"。管理评审问的是更慢的问题：未关闭 CAPA 的积压是不是在变老、堆在谁手里/哪个来源、CAPA 实际关闭要多久。一张平铺的逾期清单会掩盖正在 90 天以上烂掉的积压。本工具把每条未关闭 CAPA 按年龄分桶（默认 0–30/31–60/61–90/91–180/>180 天），画一张能直接贴进会议纪要的 ASCII 条形图，按责任人与来源拆分，并给出已关闭 CAPA 的周期中位数作标尺——账龄数字才有参照。

day19 capa-tracker answers "what is overdue today". Management review asks the slower question: is the open CAPA backlog getting older, where does it pile up (which owner, which source), and how long do CAPAs actually take to close? A flat overdue list hides a backlog quietly rotting past 90 days. This tool buckets every open CAPA by age (default 0–30/31–60/61–90/91–180/>180 days), draws an ASCII bar chart that survives pasting into minutes, breaks buckets down by owner and source, and reports closed cycle time as the yardstick.

## 输入 / Input

CAPA 台账 CSV，`python3 capa_aging_chart.py --template` 打印合成示例。必填 `capa_id,source,owner,opened_date,status`；`closed_date` 关闭时填。状态 closed/done/completed/已关闭 视为关闭；有 closed_date 但状态未关闭的按关闭处理并点名。

## 输出 / Output

账龄桶计数 + 条形图、未关闭年龄中位数/最大值、已关闭周期中位数、按责任人/来源拆分；超过 `--stale-days`（默认 90）的未关闭 CAPA 逐条标记，无责任人的也标记。`--buckets` 可改分桶，`--as-of` 固定参照日便于复现，`--out` 写逐条账龄 CSV，`--json` 出机器可读结果。退出码：0 无标记、1 有陈旧/无主/数据问题、2 输入错误。

## 真实使用示例 / Example

```bash
$ python3 capa_aging_chart.py --template > capa.csv
$ python3 capa_aging_chart.py capa.csv --as-of 2026-12-23
CAPA aging as of 2026-12-23 — open 5, closed 2
     0-30d | ######################################## 2 (40%)
    31-60d | ####################                     1 (20%)
    61-90d |                                          0 (0%)
   91-180d | ####################                     1 (20%)
     >180d | ####################                     1 (20%)
open age: median 33d, max 222d
closed cycle time: median 50d, max 75d (n=2)
...
FLAG 2 open CAPA(s) older than 90 days: CAPA-2026-005 (222d, purchasing), CAPA-2026-003 (113d, quality)
# 管理评审一句话：积压中位 33 天看着健康，但 2 条已超 90 天、关闭周期中位才 50 天——是卡住不是慢。
```

## 自测 / Self-test

```bash
python3 test_capa_aging_chart.py   # bucket math on template, stale list, cycle median,
                                   # custom buckets, duplicate/future/closed-without-date,
                                   # unassigned owner, bad args, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
