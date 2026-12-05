# Day 10 — resin-batch-trace

树脂批次追溯表 / Resin batch traceability register.

## 解决什么问题 / Problem

每个打印模型、手术导板、矫治器底座都对应它用的那批树脂。某批树脂出问题——固化不良、发脆、供应商召回——第一问永远是“这批树脂打了哪些模型？哪些还在生产、哪些已经发出去了？”同一张表也回答日常问题：每瓶开封树脂还剩多少、哪批快过期了、开封批是否还在使用窗口内。没有它，追溯就是一本没人能查的纸质笔记本。

Every printed model, surgical guide or aligner base is tied to the resin lot it was printed from. When a lot turns out bad — a bad cure, a brittle batch, a supplier recall — the first question is "which models were printed from this lot, and are any of them still in production or already shipped?" The same register answers the daily questions too: how much resin is left in each open bottle, which lot expires soon, and whether an opened lot is still within its use window.

## 输入 / Input

两张 CSV（`--lots` 批次登记表，`--usage` 用量记录）：

```bash
# 登记新批次：批号、树脂、供应商、到货/开封/有效期、初始克数
python3 resin_batch_trace.py --lots lots.csv --usage usage.csv --add-lot \
    --lot RES-2026-1201-A --resin "Model Resin Grey" --supplier "ACME Resins" \
    --received 2026-12-01 --opened 2026-12-02 --expiry 2027-06-01 --initial 1000

# 记一次用量：批号、工单、模型编号、克数
python3 resin_batch_trace.py --lots lots.csv --usage usage.csv --use \
    --lot RES-2026-1201-A --job J-1205-01 --model U2026120501 --grams 85

# 追溯报告（--today 可指定核查日期，便于测试与复盘）
python3 resin_batch_trace.py --lots lots.csv --usage usage.csv --report
python3 resin_batch_trace.py --template --lots lots.csv --usage usage.csv
```

## 输出 / Output

追溯报告每批一行：批号、树脂、有效期、已用克数、剩余克数、状态、该批打出过的模型编号。状态规则（`--low-threshold` 默认 100 g，`--expiring-days` 默认 30 天）：

| 状态 | 含义 |
|---|---|
| OK | 正常 |
| LOW | 剩余低于阈值，该补货了 |
| EXPIRING | 30 天内到期 |
| EXPIRED | 已过期 |

硬规则（QMS 底线，不静默放行）：未知批号拒绝记用量；用量超过剩余量拒绝；**过期批次拒绝记用量**（过期树脂不许打印，应隔离该批）；重复批号、开封早于到货、有效期早于开封的登记一律拒绝。

One line per lot: lot, resin, expiry, used grams, remaining grams, status, models printed from that lot. Hard rules: unknown lot rejected; usage above remaining stock rejected; **expired lot rejected** (expired resin must not be printed — quarantine the lot); duplicate lots and impossible dates rejected.

## 真实使用示例 / Example

```bash
$ python3 resin_batch_trace.py --lots lots.csv --usage usage.csv --report --today 2026-12-05
resin batch traceability report — 2026-12-05 (LOW below 100 g, EXPIRING within 30 days):
lot                resin                  expiry      used g  left g  status   models
RES-2026-1120-B    Surgical Guide Resin   2026-12-20     430      70  LOW + EXPIRING  U2026120405
RES-2026-1201-A    Model Resin Grey       2027-06-01       0    1000  OK       -
ATTENTION: 1 lot(s) need action: RES-2026-1120-B

$ python3 resin_batch_trace.py --lots lots.csv --usage usage.csv --use \
    --lot RES-2026-1120-B --job J-1205-03 --model U2026120507 --grams 85 --today 2026-12-05
error: only 70 g left in lot RES-2026-1120-B, cannot use 85 g
```

导板树脂批只剩 70 g 且 15 天后过期：先补货/换批再排导板工单；该批已打出的 U2026120405 可从报告直接定位，召回核查时不用翻纸质本。

## Test

```bash
python3 test_resin_batch_trace.py   # 登记+报告（OK/LOW+EXPIRING）/用量累计与模型清单/
                                    # 超量拒绝/未知批号拒绝/过期批拒绝与EXPIRED报告/
                                    # 重复批号拒绝/非法日期拒绝/模板与--help
```

Pure Python 3 standard library. No dependencies.
