# Day 57 — guide-design-check

手术导板设计参数核对（套筒-钻针间隙/套筒高度/导板厚度/FDI 牙位/固位方式）/ Surgical guide design parameter check from a CSV export.

## 解决什么问题 / Problem

导板打印出来才发现钻针穿不过套筒——套筒内径比钻针直径还小；或者套筒太矮导向不足、间隙太大钻针晃出角度误差；导板本体太薄一掰就裂、太厚就位和钻针长度都成问题；同一导板两个植入位点写了同一个 FDI 牙位；固位方式写错（牙支持写成黏膜支持，核查口径完全不同）。这些都是设计导出表里一眼能查、却常靠人眼逐行看漏掉的错误，等打印完再发现就是整副导板报废重打。本工具在打印前批量核对设计导出 CSV，逐位点给 OK / WARN / FAIL 和具体原因。

**阈值只是可配置的筛查默认值，不是通用标准**：不同导板系统的套筒规格、钻针公差、树脂与打印工艺合格区间都不同，使用前必须按所用导板系统的说明书（IFU）/设计规范核对，并用命令行参数改成本单位口径。

A printed guide whose drill will not pass the sleeve (bore smaller than the drill), a sleeve too short to guide or so loose the drill slops into angular error, a guide body too thin to survive handling or too thick to seat, two implant sites in one guide carrying the same FDI tooth number, a retention type typed wrong (tooth-supported vs mucosa-supported changes every check) - all visible in the design export, all easy to miss row by row, and all costing a full reprint when found after printing. This tool batch-checks the design CSV before printing, per site, with OK / WARN / FAIL and the specific reason.

**Thresholds are configurable screening defaults, not a universal standard**: sleeve/drill tolerances and resin/process limits differ by guide system, so verify them against your guide system's IFU / design specification and pass your own values as flags.

## 输入 / Input

CSV 列：`guide_id,site_fdi,sleeve_id_mm,drill_mm,sleeve_height_mm,guide_thickness_mm,retention[,note]`，一行一个植入位点；site_fdi 用 FDI 牙位（恒牙 11–48、乳牙 51–85，`36` 或 `3.6` 均可）；retention 取 tooth / mucosa / bone / pin / tooth_pin / mucosa_pin / bone_pin。

```bash
python3 guide_design_check.py --sample > guides.csv
python3 guide_design_check.py guides.csv
python3 guide_design_check.py guides.csv --out result.csv \
    --min-clearance 0.03 --min-thickness 2.5
```

## 输出 / Output

- 每位点一行：套筒/钻针、间隙（套筒内径 − 钻针直径）、套筒高度、导板厚度、固位方式，问题逐条列在行下。
- FAIL：间隙为负（钻针穿不过）或低于最小间隙（默认 0.02 mm）、套筒高度低于下限（默认 4 mm）、导板厚度低于下限（默认 2 mm）、FDI 牙位非法、同导板牙位重复、固位方式未知、数值非正。有 FAIL 时退出码为 1。
- WARN：间隙过大（默认 >0.15 mm，钻针晃动）、套筒偏矮（默认 <5 mm）、导板偏厚（默认 >5 mm）、黏膜/骨支持且无固位钉（稳定性提醒，`--no-fixation-warn` 可关）。
- 全部阈值可用参数改（`--min-clearance` / `--max-clearance` / `--min-sleeve-height` / `--warn-sleeve-height` / `--min-thickness` / `--max-thickness`）；坏行（非数字、缺 guide_id）警告后跳过不中断整批；`--out` 写逐位点结果 CSV（含间隙、状态、问题清单）。

## 真实使用示例 / Example

```bash
$ python3 guide_design_check.py --sample > guides.csv
$ python3 guide_design_check.py guides.csv; echo "exit=$?"
screening defaults: clearance 0.02-0.15 mm, sleeve height >= 4 mm, guide thickness 2-5 mm (verify against guide system IFU)
OK   G-2601 FDI 36 sleeve 2.22/drill 2.2 clearance +0.020 mm height 5 thickness 3 tooth  lower left first molar pilot
FAIL G-2601 FDI 46 sleeve 2.02/drill 2.2 clearance -0.180 mm height 5 thickness 3 tooth  sleeve bore smaller than drill
     - clearance -0.180 mm: sleeve bore 2.02 < drill 2.2, drill will not pass
FAIL G-2602 FDI 11 sleeve 2.45/drill 2.2 clearance +0.250 mm height 3.5 thickness 1.6 tooth_pin  sloppy sleeve short and thin
     - sleeve height 3.5 mm below minimum 4 mm (poor drill guidance)
     - guide thickness 1.6 mm below minimum 2 mm (fracture / flex risk)
     - clearance +0.250 mm above 0.15 mm (drill slop / angular error)
WARN G-2603 FDI 26 sleeve 3.02/drill 3 clearance +0.020 mm height 5 thickness 3.2 mucosa  full-arch mucosa supported no pins
     - mucosa-supported guide without fixation pins (check stability / fixation plan)
FAIL G-2603 FDI 26 sleeve 3.02/drill 3 clearance +0.020 mm height 5 thickness 3.2 mucosa  duplicate site in same guide
     - duplicate implant site FDI 26 in guide G-2603
     - mucosa-supported guide without fixation pins (check stability / fixation plan)
5 sites checked, 3 FAIL, 1 WARN, 0 bad rows skipped
exit=1
```

处置照单：G-2601 的 46 位套筒选错规格回设计端换；G-2602 套筒、高度、厚度三处一起改；G-2603 先确认 26 位是不是重复导出、黏膜支持要不要加固位钉，再排打印。

## 自测 / Self-test

```bash
python3 test_guide_design_check.py   # 39 checks: clearance bands and
                                     # boundaries, sleeve/thickness
                                     # bands, FDI validity, duplicate
                                     # sites, retention values, bad-row
                                     # handling, CLI exit codes, --out
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
