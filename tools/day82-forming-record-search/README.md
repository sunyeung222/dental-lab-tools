# Day 82 — forming-record-search / 热成型记录检索

## What problem it solves / 解决什么问题

A complaint or remake lands and the first question is "what did we
actually run for that case?" The answer sits in months of daily
thermoforming logs, with the same case id typed three ways
(`CASE-000102` / `case000102` / `CASE_000102`) and headers in English on
one machine, Chinese on another. This tool searches any number of log
CSVs at once — by case, date range, machine, film, operator or result —
normalises ids for matching, and summarises the hits (result breakdown,
temperature/heating-time mean and range, per-machine counts) so process
drift shows up, not just rows. Read-only.

客诉或重做一来，第一个问题是"这个病例当时到底怎么跑的？"答案埋在几个月
的热成型日志里，同一个编号三种写法（`CASE-000102`/`case000102`/
`CASE_000102`），一台机英文表头、另一台中文表头。本工具一次搜任意多个
日志 CSV——按病例、日期段、机台、膜片、操作者、结果——编号归一化匹配，
并汇总命中（结果分布、温度/加热时间均值与范围、各机台计数），让工艺
漂移显形，而不只是列行。只读。

## Input / output / 输入输出

Input: forming-log CSV(s) with English or Chinese headers
(`case_id/病例编号, date/日期, machine/机台, film/膜片, operator/操作者,
temp_c/温度, heat_s/加热时间, result/结果`). Filters combine (AND);
`--case` ignores separators and case; `--film` is a substring match.
Rows with unparseable dates are counted and excluded from date-filtered
searches, never silently dropped. Output: matched rows sorted by date,
summary block, optional `--out` CSV. Exit 1 when nothing matches.

输入：中/英文表头的成型日志 CSV（可多个）。过滤条件为 AND；`--case`
忽略分隔符与大小写；`--film` 子串匹配。日期无法解析的行会计数并在
日期过滤时排除，绝不静默丢弃。输出按日期排序的命中行+汇总块，可选
`--out` CSV。无命中退出码 1。

## Usage / 用法

```bash
python3 forming_record_search.py logs/*.csv --case CASE-000102
python3 forming_record_search.py dec.csv --machine TF-1 --from 2026-12-01 --to 2026-12-31
python3 forming_record_search.py --sample --film PETG
```

```
2026-12-20 CASE-000102 TF-1 TPU-0.75 168C 42s op-a PASS
2026-12-21 case000102 TF-1 TPU-0.75 171C 44s op-a REMAKE

2 hit(s) of 6 row(s) scanned; 1 row(s) with unparseable date
results: PASS=1, REMAKE=1
temp_c: n=2 mean=169.5C range=168-171C
```

Real use: pull a case's full forming history in seconds for a complaint
file, or check whether last week's remakes cluster on one machine/film.
真实用法：客诉档案里几秒拉出某病例全部成型历史，或看上周重做是否
集中在某台机/某款膜片。

## Self-test / 自测

```bash
python3 test_forming_record_search.py   # PASS forming-record-search
```

Covers id normalisation, machine+date filtering with a bad-date row,
film substring + summary, no-hit exit code, bad filter date, Chinese
headers with `--out`, and a missing file.
覆盖编号归一化、机台+日期过滤（含坏日期行）、膜片子串与汇总、
无命中退出码、坏过滤日期、中文表头与 CSV 输出、缺文件。

MIT. Synthetic example data only; no company or patient data.
