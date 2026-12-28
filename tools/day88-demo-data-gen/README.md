# Day 88 — demo-data-gen / 合成示例数据生成器

## What problem it solves / 解决什么问题

Each tool ships a `--sample`, but evaluating a tool for your own
line needs data shaped like a real shift: several models, one
temperature that ran hot, a material lot past expiry, a print job
that will miss its courier. Hand-writing that CSV set per tool is
slow and error-prone. This generator writes one small, deterministic,
fully synthetic dataset (no company or patient data) whose files
plug straight into sibling tools, with three planted anomalies so
the QC tools have something real to catch. Same seed and base date
give byte-identical files, so a demo or training exercise repeats
exactly.

每个工具都有 `--sample`，但评估工具是否适合自家产线，需要长得
像真实班次的数据：多个模型、一个温度跑高、一个物料批次过期、
一个赶不上快递的打印任务。逐工具手写 CSV 又慢又易错。本生成器
写出一套小而确定、全合成的数据集（无公司/患者数据），文件可
直接喂给兄弟工具，并埋了三处异常让质检工具真有东西可抓。同
种子同基准日字节一致，演示与培训可精确复现。

## Input / output / 输入输出

Parameters: `--outdir` (default `demo-data`), `--seed` (default 42),
`--models` (default 6, minimum 2), `--base-date YYYY-MM-DD`
(default 2026-01-05, fixed so output is reproducible). Output files:
`forming.csv` + `thickness.csv` (day64 thermoform-qc-join),
`material_lots.csv` (day85 material-expiry-alert), `print_jobs.csv`
(day86 print-queue-planner), `arch_model.stl` (day01 stl-inspect /
day50 stl-printability-batch), and `MANIFEST.md` listing rows,
target tools and the planted anomalies. Exit 2 on bad parameters.

参数：`--outdir`（默认 `demo-data`）、`--seed`（默认 42）、
`--models`（默认 6，最少 2）、`--base-date YYYY-MM-DD`（默认
2026-01-05，固定以保证可复现）。输出：`forming.csv` +
`thickness.csv`（day64 热成型质检关联）、`material_lots.csv`
（day85 物料有效期预警）、`print_jobs.csv`（day86 打印排队）、
`arch_model.stl`（day01 STL 体检 / day50 可打印性批量检测）、
`MANIFEST.md`（行数、对口工具、埋设异常清单）。参数错退出 2。

## Usage / 用法

```bash
python3 demo_data_gen.py --outdir demo-data --seed 42
python3 ../day64-thermoform-qc-join/thermoform_qc_join.py \
    demo-data/forming.csv demo-data/thickness.csv
python3 ../day85-material-expiry-alert/material_expiry_alert.py \
    --csv demo-data/material_lots.csv --today 2026-01-05
```

```
$ python3 demo_data_gen.py --outdir demo-data
wrote 6 forming, 48 thickness, 8 lots, 7 jobs, arch STL (228 triangles) + MANIFEST.md to demo-data/
M-102: TF-1/TPU 0.75 mm @ 228 C | 8 pts, mean 0.36, min 0.34 @ gingival_L, sd 0.01, thinning 52% vs nominal
    FLAG: min 0.34 mm at gingival_L below floor 0.35 mm
```

## Notes / 说明

Planted anomalies: M-102 formed at 228 °C (heavy thinning, below the
0.35 mm floor), LOT-00-SYN expired 12 days before the base date,
job J-999 cannot meet its 09:30 due time. The arch STL is a
parametric U-shaped band (64 × 32 × 14 mm), not a scan of anyone.

埋设异常：M-102 以 228 °C 成型（减薄严重、跌破 0.35 mm 下限）、
LOT-00-SYN 在基准日前 12 天过期、J-999 赶不上 09:30 交期。
牙弓 STL 是参数化 U 形带（64 × 32 × 14 mm），不是任何人的扫描。
