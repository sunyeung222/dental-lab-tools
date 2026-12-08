# Day 22 — batch-record-pack

批生产记录目录页生成（按器械类型模板或自定义工序 CSV）/ Batch-record cover/index page generator for 3D-printed medical devices.

## 解决什么问题 / Problem

每批 3D 打印医疗器械（隐形矫治器、手术导板、矫形鞋垫、义齿、术后支具、术前解剖模型）都要一份批记录：一串按顺序的工序，每步记材料批号、设备编号、参数、操作者签字与日期，最后质检放行。目录页靠人工拼，经典审核发现就来了：漏一道工序、顺序错、没留树脂/膜片批号栏、没有放行签字栏。本工具按器械类型模板（或自定义工序 CSV）生成封面+工序索引（Markdown，可打印或贴进 QMS），每步带该记的追溯字段，并校验自定义工序表（序号重复、缺 QC/放行步）。

Every batch of a 3D-printed medical device (clear aligners, surgical guides, orthotic insoles, dentures, post-op splints/braces, pre-operative anatomical models) needs a batch record: ordered process steps, each with material lots, equipment IDs, parameters, operator sign-off and date, ending in QC release. Assembling the index page by hand invites the classic audit findings: a missing step, steps out of order, no field for the resin/film lot, no release signature line. This tool generates the cover + step index (Markdown, printable or paste-able into the QMS) from a device-type template or a custom steps CSV, with the traceability fields each step needs, and validates custom step lists (duplicate sequence numbers, missing QC/release step).

## 口径 / Method

- 内置 6 类模板：`aligner`（热成型矫治器 10 步）、`guide`（手术导板 11 步）、`insole`（矫形鞋垫 8 步）、`denture`（义齿 9 步）、`splint`（术后支具 9 步）、`model`（术前解剖模型 7 步）；每步字段是该步必须留痕的追溯项（批号/设备/参数），操作者与日期栏统一在表里。
- 自定义工序 CSV：`seq,step,fields`（fields 用 `;` 分隔），按 seq 排序；序号重复、缺 QC/检验步、缺放行步、放行不在最后——逐条警告（stderr），不静默。
- 输出含偏差/返工记录表与放行栏（QC 结论三选一、放行人、日期、留存说明）。
- 模板是通用工序骨架，不替代企业自己的受控批记录表单；正式使用前按本单位 QMS 评审增删字段。

## 输入 / Input

```bash
python3 batch_record_pack.py --list-devices
python3 batch_record_pack.py --device aligner --batch-id AL-2026-1208-01 --quantity 24 --date 2026-12-08 --out batch.md
python3 batch_record_pack.py --steps-csv steps.csv --product "Custom line" --batch-id X-1
python3 batch_record_pack.py --template --out steps.csv   # 自定义工序示例
python3 batch_record_pack.py --device guide --json
```

## 输出 / Output

Markdown 批记录目录页：封面（批号/日期/数量/操作者/附件页数）+ 工序索引表（步序、工序、追溯字段、签字、日期、完成勾选）+ 偏差表 + 放行栏。

## 真实使用示例 / Example

```bash
$ python3 batch_record_pack.py --device aligner --batch-id AL-2026-1208-01 --quantity 24 --date 2026-12-08
# Batch record — Clear aligner (thermoformed)

- Batch ID: AL-2026-1208-01
- Production date: 2026-12-08
- Quantity: 24
...
| 4 | Thermoforming | forming_machine_id, film_lot, film_thickness_mm, heating_temp_c, heating_time_s |  |  | ☐ |
| 8 | Final QC (fit / thickness / marking) | qc_result, thickness_sample_mm |  |  | ☐ |
| 10 | Batch release | release_decision |  |  | ☐ |
```

## 自测 / Self-test

```bash
python3 test_batch_record_pack.py   # 6 模板全渲染 + 自定义排序/缺 QC 警告/坏序号边界
```

纯 Python 标准库。批号等示例全为合成，不含公司或患者数据。
Pure Python standard library; all example IDs are synthetic.
