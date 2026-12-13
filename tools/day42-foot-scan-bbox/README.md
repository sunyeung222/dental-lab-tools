# Day 42 — foot-scan-bbox

足部扫描包围盒 → 鞋垫毛坯尺寸建议 / Foot-scan bounding box to insole blank size, with unit/orientation traps caught first.

## 解决什么问题 / Problem

矫形鞋垫的单子常毁在最前面一步：扫描仪导出的点云是英寸、脚横躺在 Y 轴上、或者毛坯按脚的净尺寸下料没留修边余量——打印出来才发现短一截。本工具先量点云的稳健包围盒（0.5–99.5 百分位，单个飞点不许决定毛坯尺寸），把单位/朝向这类低级错误当场拦下，再给出带明确余量、向上取整到库存档位的毛坯长×宽。

Insole jobs fail at step zero: the scanner exported inches, the foot lies along Y, or the blank was cut to net foot size with no trim margin. Measure robustly, catch unit/orientation traps, then suggest a blank with explicit margins rounded up to a stock increment.

## 输入 / Input

点云 CSV，列 `x,y,z`。约定 x=跟→趾长度、y=宽度、z=高度，单位 mm（英寸导出用 `--unit inch`）。`--sample` 生成合成足部点云（600 点，约 262×106 mm）。

```bash
python3 foot_scan_bbox.py --sample > scan.csv
python3 foot_scan_bbox.py scan.csv
python3 foot_scan_bbox.py scan.csv --margin-length 10 --margin-width 8 --increment 5 --json
```

## 输出 / Output 与口径 / Method

- 足部稳健包围盒长/宽/高（mm）、足弓区高度（长度中段 z 的 99 百分位，仅筛查口径，不是足弓处方）。
- 毛坯建议：长 = 足长 + 2×`--margin-length`（默认 8 mm/端），宽 = 足宽 + 2×`--margin-width`（默认 6 mm/侧），向上取整到 `--increment`（默认 5 mm）。
- FLAG（退出码 1）：长度像英寸误作 mm（5–16 区间并给出 ×25.4 换算）、宽 > 长（脚多半躺在 Y 轴，需先旋转/换轴）。
- WARNING（退出码 0）：足长超出成人筛查区间 180–340 mm、高 > 60% 足长（扫描带上了小腿或 z 不是向上）、原始范围比稳健范围大 15 mm 以上（有飞点）。
- 点数 <10 或坐标非数字：退出码 2。

## 真实使用示例 / Example

```bash
$ python3 foot_scan_bbox.py scan.csv
points: 600
foot (robust bbox): length 259.3 mm  width 106.1 mm  height 17.2 mm
arch-zone height (screening): 17.2 mm
blank suggestion: 280.0 x 120.0 mm (margins 8.0 mm/end, 6.0 mm/side, rounded up to 5.0 mm)
```

## 自测 / Self-test

```bash
python3 test_foot_scan_bbox.py   # 15 checks: sample sizing, inch trap,
                                 # rotated foot, stray point, bad input, CLI
```

纯标准库；示例为合成点云，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
