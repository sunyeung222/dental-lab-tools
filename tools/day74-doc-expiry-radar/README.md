# Day 74 — doc-expiry-radar

受控文件/证书到期雷达（90/30/7 天）/ Expiry radar for controlled documents and certificates: expired / 7 / 30 / 90-day bands with owners.

## 解决什么问题 / Problem

单件定制器械车间靠一堆会到期的纸运转：SOP 复审日、材料 CoA、设备/校准证书、供方许可证、培训证书。day20 查受控文件清单本身；本工具是跨所有带日期记录的前向雷达——什么已经过期、什么一周/一月/一季度内到期、每项归谁——让续期在审核员（或停产）发现之前就启动。作废/被替代行排除但计数；缺到期日是发现项，不是默认通过。

A batch-of-one device shop runs on paper that expires: SOP review dates, material CoAs, equipment/calibration certificates, supplier licences, training certificates. day20 checks the controlled-document index itself; this tool is the forward radar over every dated record in one register — what is already expired, what dies within a week / a month / a quarter, and who owns each item — so renewals start before an auditor (or a stopped line) finds them. Superseded/obsolete rows are excluded but counted; a missing expiry date is a finding, not a silent pass.

## 输入 / Input

台账 CSV，`python3 doc_expiry_radar.py --template` 打印合成示例。必填 `doc_id,title,category,owner,expiry_date`；`status` 为 superseded/obsolete/void/作废 的行排除（计数报告）。

```csv
doc_id,title,category,owner,expiry_date,status
SOP-PR-014,Thermoforming work instruction,sop,production-lead,2026-12-28,current
CERT-CAL-221,Thickness gauge calibration,calibration,quality,2027-01-15,current
```

## 输出 / Output

EXPIRED / ≤7d / ≤30d / ≤90d / >90d / NO-DATE 分级计数 + 按到期先后排的行动清单（`--horizon` 默认 90 天，已过期与无日期永远列出）；已过期与 7 天内到期逐条标记并点名责任人。`--out` 写行动清单 CSV，`--json` 含按责任人/类别拆分，`--as-of` 固定参照日。退出码：0 无标记、1 有过期/临期/数据问题、2 输入错误。

## 真实使用示例 / Example

```bash
$ python3 doc_expiry_radar.py --template > register.csv
$ python3 doc_expiry_radar.py register.csv --as-of 2026-12-23 --out action.csv
Expiry radar as of 2026-12-23 (horizon 90d, 1 inactive excluded)
   EXPIRED: 1
      <=7d: 2
     <=30d: 1
     <=90d: 1
      >90d: 1
   NO-DATE: 1

action list (soonest first):
  [EXPIRED] SOP-QC-003     2026-11-30 (-23d)    quality          Aligner final inspection
  [   <=7d] COA-FILM-55    2026-12-25 (+2d)     purchasing       TPU film certificate of analysis
  ...
FLAG 1 record(s) already EXPIRED: SOP-QC-003 (23d ago, quality)
# 周一晨会直接派活：检验 SOP 已过期 23 天先复审，膜片 CoA 两天后到期找供方补。
```

## 自测 / Self-test

```bash
python3 test_doc_expiry_radar.py   # band math incl. 0/7/30/90 boundaries, superseded
                                   # excluded, no-date finding, horizon narrowing,
                                   # unassigned owner, bad args, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
