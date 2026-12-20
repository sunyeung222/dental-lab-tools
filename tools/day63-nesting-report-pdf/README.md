# Day 63 — nesting-report-pdf

排版利用率报告 / Nesting utilisation report for dental model print jobs.

## 解决什么问题 / Problem

排版软件里看着"排满了"不等于排对了：零件足迹面积之和超过平台面积说明有重叠或单位混入（cm 当 mm）；某个零件两个方向都塞不进平台说明排版导出的不是这台机器的平台；利用率长期只有 25% 说明在拿树脂和机时填空气。这些问题在打印前用一张放置清单就能查清，打印后发现就是一盘废件。本工具读排版导出的放置 CSV，按打印任务汇总平台面积、零件足迹、利用率、件数与最高件，并标红塞不进/重复编号/同任务平台尺寸不一致/足迹超平台的任务，输出 Markdown 报告（可再转 PDF 存档）。

A nest that *looks* full in the slicer is not necessarily right: summed part footprints exceeding the platform area mean overlap or mixed units; a part that fits in neither orientation means the nest was exported for a different machine; chronic 25% utilisation burns resin and machine hours on air. This tool reads the placement CSV from nesting, summarises platform area, footprint, utilisation, part count and max height per job, flags oversize parts, duplicate part ids, mixed platform sizes and overfull jobs, and writes a Markdown report (convertible to PDF for the record).

## 输入 / Input

放置 CSV，一行一个已排零件，表头必需：

```csv
job_id,platform_w_mm,platform_d_mm,part_id,part_w_mm,part_d_mm,part_type,height_mm
JOB-C,192,120,ARCH-0,60,50,aligner_arch,18
```

`part_type`、`height_mm` 可选。足迹用包围盒长×宽（排版占地口径，非零件真实截面积）。

## 输出 / Output

Markdown 报告：每任务一行（平台/件数/足迹/利用率/最高件/判定），问题与警告逐条列明，末尾汇总。退出码：0 全过、1 有任务被标红、2 输入错误，可接打印前拦截。

## 真实使用示例 / Example

```bash
$ python3 nesting_report.py placements.csv --out report.md
[OK] JOB-C: 6 parts, utilisation 78.1%
[WARN] JOB-B: 4 parts, utilisation 27.3%
[FAIL] JOB-D: 3 parts, utilisation 123.7%
report written to report.md
```

处置照单：JOB-C 直接打印；JOB-B 四个导板单独开一盘太浪费，并入下一盘或换小平台；JOB-D 先查——足迹超平台多半是重叠排版或单位错，另有零件塞不进平台，重新排版后再进队列，不许带病打印。

## 自测 / Self-test

```bash
python3 test_nesting_report.py   # 16 checks: utilisation math, overfull /
                                 # low-util / oversize / duplicate / mixed
                                 # platform / rotated-fit, bad input, CLI
                                 # exit codes, --out, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
