# Day 65 — aligner-tray-map

矫治器托盘位号映射表 / Aligner tray slot map with stage-completeness check.

## 解决什么问题 / Problem

一个病例做完是几十副长得几乎一样的透明牙套，装进分格托盘时最常见的错：少一副、重一副、上下颌装反、步号悄悄跳号——全都等患者打开盒子才发现。本工具读包装清单（每副一行），先按病例/牙弓核步号完整性（缺号、重号、超申报总步数逐个点名），再按包装顺序给每副分配托盘号与格位（行/列），打印一张可逐格打勾的托盘图。不同病例不共盘，上下颌不共盘，换弓必换盘，一眼分得清。

A finished case is dozens of near-identical clear shells. The classic tray-packing errors — a missing stage, a duplicated stage, upper/lower swapped, a silently skipped number — stay invisible until the patient opens the box. This tool reads the packing list (one row per aligner), checks stage completeness per case/arch (gaps, duplicates and stages beyond the declared total are named), then assigns every aligner a tray and slot (row/column) in packing order and prints a tick-off tray map. Cases never share a tray; arches never share a tray.

## 输入 / Input

```csv
case_id,arch,stage,stage_total
CASE-A,U,1,20
CASE-A,lower,1,18
```

`arch` 接受 U/L/upper/lower；`stage_total` 可选，填了就按申报总数查缺号（不填按清单内最大步号查）。

## 输出 / Output

逐盘网格图（格内标 U01/L13 式步号，空格标 `.`），问题逐条列明，末尾汇总。`--slots/--cols` 按自家托盘规格调（默认 12 格、4 列）；`--csv-out` 另存位号表。退出码：0 完整、1 有完整性问题、2 输入错误——有问题不许封盒。

## 真实使用示例 / Example

```bash
$ python3 aligner_tray_map.py packing.csv --csv-out tray_map.csv
Tray 1: case CASE-A arch U (12/12 slots)
  U01  | U02  | U03  | U04
  U05  | U06  | U07  | U08
  U09  | U10  | U11  | U12
Tray 2: case CASE-A arch U (8/12 slots)
  U13  | U14  | U15  | U16
  U17  | U18  | U19  | U20
  .    | .    | .    | .
Tray 3: case CASE-A arch L (12/12 slots)
  ...
aligners: 48; trays: 5; problems: 0
```

包装员照图逐格放、逐格勾；图上空格就是该空的格，多出一副或少一副当场对不上，不等出货后客诉。

## 自测 / Self-test

```bash
python3 test_aligner_tray_map.py   # 19 checks: completeness (gap/dup/
                                   # over-total, with & without declared
                                   # total), tray rollover, arch/case
                                   # separation, grid mapping, bad input,
                                   # CLI exit codes, csv-out, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
