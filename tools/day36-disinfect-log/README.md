# Day 36 — disinfect-log

清洗消毒记录模板与校验 / Cleaning/disinfection log: blank numbered log sheet generator plus a checker for filled records (method/agent/concentration/contact time/operator/result).

## 解决什么问题 / Problem

矫治器、手术导板、鞋垫出厂前都要清洗消毒，记录是批记录和审核时必查的一页。纸质表常见毛病：化学浸泡没记消毒剂和浓度、接触时间漏填、操作者没签名、同一批记了两遍、不合格没有返工记录——审核时全是观察项。这个工具一头生成带编号的空白记录表（打印贴工位），一头校验填好的 CSV，把缺项和低于你自定最短接触时间的记录挑出来。

The cleaning/disinfection page is the one auditors always pull. Chemical immersion with no agent or concentration recorded, missing contact time, unsigned operator, a batch logged twice, a FAIL with no reprocess record — this tool generates the numbered blank sheet and checks the filled CSV for exactly those gaps.

## 输入 / Input

```bash
python3 disinfect_log.py --template 20 > disinfect-log.csv   # 空白表
python3 disinfect_log.py --sample > sample.csv               # 合成示例
python3 disinfect_log.py disinfect-log.csv --min-contact immersion=10 --min-contact uv=5
```

CSV 列：`date,time,batch_id,device_type,method,agent,concentration_pct,contact_min,operator,result`。方法取值：`uv/steam/ultrasonic/dry_heat`（非化学）与 `chemical/immersion/spray/wipe`（化学，必须记 agent 与浓度）。

## 口径 / Method

- 错误（退出码 1）：缺日期/批号/器械类别/方法/操作者/结果/接触时间；化学法缺消毒剂或浓度；浓度不在 (0,100]；接触时间 ≤0；结果不是 pass/fail。
- 警告：接触时间低于你用 `--min-contact 方法=分钟` 配置的下限（按你的 SOP/消毒剂标签设，本工具不给消毒指导值）、未知方法名、同一批号重复记录、FAIL 批次提示应有返工记录。
- 模板预印批号的空白行校验时自动跳过，可整表回收录入。

## 真实使用示例 / Example

```bash
$ python3 disinfect_log.py sample.csv --min-contact immersion=10 --min-contact uv=5
4 records, 4 batches; methods {'immersion': 1, 'ultrasonic': 1, 'uv': 1, 'wipe': 1}; operators {'op-a': 2, 'op-b': 2}
verdict: PASS (0 errors, 0 warnings)
```

## 自测 / Self-test

```bash
python3 test_disinfect_log.py   # 19 checks: template, clean sample,
                                # missing agent/operator, short contact,
                                # duplicate batch, nonsense numbers, CLI
```

纯标准库；示例为合成记录，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
