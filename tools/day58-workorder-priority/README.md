# Day 58 — workorder-priority

齿科/3D 打印实验室工单优先级队列（逾期优先+加急+工序阶段+班次工时）/ Work-order priority queue for a dental / 3D-print lab: overdue first, rush and due-date urgency, stage weighting, and cumulative hours against shift capacity.

## 解决什么问题 / Problem

早上开工面对一摞工单——隐形矫治器、手术导板、矫形鞋垫、义齿试戴——先做哪个全靠嗓门和记忆，最容易出三种事：已经逾期的单子被新单子盖住、加急单排在普通单后面、快打包出货的单子差临门一脚却没人推、而刚排版的单子占了整天工时最后还是发不了货。本工具把在制工单按一条写明的规则排成"今天先做"清单，并对照班次可用工时标出哪些今天做得完、哪些溢出要加班/拆分/顺延，排产争议时每一分都有理由可查。

At shift start a bench full of work orders — clear aligners, surgical guides, orthotic insoles, denture try-ins — gets sequenced by whoever shouts loudest. Three failures repeat: an already-overdue order buried under new ones, a rush case queued behind standard work, and a job one step from packing left unfinished while a just-designed job eats the day and still cannot ship. This tool ranks open orders by one stated rule into a do-first list and marks, against the shift's available hours, what fits today and what overflows into overtime, a split, or tomorrow. Every point of score carries a printed reason, so sequencing arguments have something to point at.

## 输入 / Input

CSV 列：`order_id,device,due_date,stage,rush,est_hours[,status,note]`。

- `due_date`：`YYYY-MM-DD`（也接受 `YYYY/MM/DD`）；`est_hours`：预计剩余工时（≥0）。
- `stage`：当前工序，流水线顺序 `design → print → postprocess → thermoform → polish → qc → pack → ship`（越靠后越接近出货、权重越高）；别名自动归一（washing/curing→postprocess、trimming→polish、inspection→qc、packaging→pack 等）；未知工序警告后保留、不给阶段权重。不是每种器械都走全部工序，填当前所在工序即可。
- `rush`：yes/no（也接受 true/false、1/0、urgent、normal）；写错的值警告后按非加急处理。
- `status`：completed/done/shipped/cancelled 的单子（或 stage 直接填这些词）不进队列，但在汇总里计数。

```bash
python3 workorder_priority.py --sample > orders.csv
python3 workorder_priority.py orders.csv --today 2026-12-18 --capacity-hours 5
python3 workorder_priority.py orders.csv --capacity-hours 7.5 --top 10 --out ranked.csv
```

## 输出 / Output

- 按优先级排序的清单：名次、TODAY/OVERFLOW、单号、交期、距交期天数、工序、加急标记、预计工时、累计已排工时、优先级分、器械与排序理由。
- 评分规则（透明相加）：逾期 100 分 + 每逾期一天 5 分（封顶 +150，逾期永远在最前）；加急 +40；交期临近：今天到期 +30、每往后一天 −5、6 天外为 0；工序阶段每往后一步 +2（到 ship 为 +14，快出货的先推完）。同分依次按交期、加急、工序靠后、工时少、单号排序，结果可复现。
- 工时分配按名次贪心装入 `--capacity-hours`（默认 8 小时）：装得下标 TODAY 并累加工时；装不下标 OVERFLOW 且不占工时，后面工时小的单子仍可被拉进今天——溢出的大单需要加班、拆分或顺延，清单上看得见。
- 汇总行：在制单数、今天装下几单/几小时、溢出几单/几小时、逾期几单、已完成/已发货/已取消排除数、坏行跳过数。坏行（缺单号、日期错、工时为负等）警告后跳过，不中断整批；重复单号警告后保留。
- `--out` 另写完整排序 CSV；有在制单逾期时退出码为 1（可做晨会报警），无逾期 0，文件读不了 2。

## 真实使用示例 / Example

合成示例 8 单：1 单逾期 2 天、1 单加急今天到期、1 单已发货、1 单已取消；今天只有 5 小时可用工时：

```bash
$ python3 workorder_priority.py orders.csv --today 2026-12-18 --capacity-hours 5
work-order priority for 2026-12-18 (shift capacity 5 h)
  #  plan     order      due         days  stage        rush est_h cum_h  score  device / why
  1  TODAY    WO-2601    2026-12-16    -2  polish       -      1.5   1.5    118  clear aligner set (12) -- OVERDUE 2d; polish (3 stage(s) to ship) (2 days overdue)
  2  TODAY    WO-2602    2026-12-18     0  qc           RUSH   0.8   2.3     80  surgical guide -- DUE-TODAY; RUSH; qc (2 stage(s) to ship) (surgery booked tomorrow)
  3  TODAY    WO-2606    2026-12-20     2  thermoform   RUSH   1.2   3.5     66  denture base try-in -- due-in-2d; RUSH; thermoform (4 stage(s) to ship) (clinic asked to expedite)
  4  TODAY    WO-2604    2026-12-19     1  pack         -      0.4   3.9     37  study model pair -- due-in-1d; pack (1 stage(s) to ship) (almost out the door)
  5  OVERFLOW WO-2603    2026-12-18     0  print        -        2   3.9     32  orthotic insole pair -- DUE-TODAY; print (6 stage(s) to ship)
  6  OVERFLOW WO-2605    2026-12-21     3  design       -        3   3.9     15  clear aligner set (20) -- due-in-3d; design (7 stage(s) to ship)
6 open orders: 4 fit today (3.9 h of 5 h), 2 overflow (5 h), 1 overdue; 2 completed/shipped/cancelled excluded, 0 bad rows skipped
```

照单干活：先清逾期矫治器，再推加急导板过 QC、加急义齿热成型，顺手把打包阶段的模型发出；鞋垫今天到期却溢出——要么加 2 小时班、要么现在就跟诊所改期，而不是下班才发现。退出码为 1，因为有逾期单。

Work the list top-down: clear the overdue aligners, push the rush guide through QC and the rush denture base through thermoforming, and ship the model already at pack. The insole pair is due today but overflows — that is a decision to make now (2 h overtime or renegotiate), not a surprise at clock-out. Exit code is 1 because an open order is overdue.

## 自测 / Self-test

```bash
python3 test_workorder_priority.py   # 39 checks: full morning-board flow,
                                     # scoring rules, stage aliases,
                                     # bad rows, tie-breaks, capacity
                                     # edges (zero/exact/oversized), CLI
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
