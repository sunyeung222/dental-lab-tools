# Day 03 — batch-rename-stl

按生产命名规则批量重命名 STL / Batch-rename STL files to the production naming rule.

## 解决什么问题 / Problem

扫描仪/设计端导出的模型常叫 `scan_20261204_001.stl`、`final_v2 (1).stl`，产线要求每个文件按病例、颌位、步数可追溯。50 个文件手工改名又慢又容易改错，错一个名就可能把托盘发错患者。

Models arrive named `scan_20261204_001.stl` or `final_v2 (1).stl`. Production needs every file traceable by case, jaw and step. Renaming 50 files by hand is slow and error-prone — one wrong name can send the wrong tray to the wrong patient.

## 命名规则 / Naming rule

```
ALN-<case_id>-<jaw>-S<step:02d>.stl
jaw: U (上颌) / L (下颌)；step: 1..99
```

## 输入 / Input

映射表 CSV（`source,case_id,jaw,step`）：

```csv
source,case_id,jaw,step
scan_20261204_001.stl,0042,U,3
final_v2 (1).stl,0042,L,3
```

## 输出 / Output

重命名计划（默认干跑，只打印不改动）；`--apply` 后执行改名。安全规则：两源文件撞到同一目标名、目标已存在、源文件缺失、颌位/步数非法时，该行跳过并报错，绝不覆盖。

Dry run by default (prints the plan, changes nothing); `--apply` performs the renames. A row is skipped — never overwritten — on target collision, existing target, missing source, or invalid jaw/step.

## 真实使用示例 / Example

```bash
# 先看计划，确认无误再执行
python3 batch_rename_stl.py --dir ./models --mapping mapping.csv
python3 batch_rename_stl.py --dir ./models --mapping mapping.csv --apply

# 矫形鞋垫等其他产品线换前缀
python3 batch_rename_stl.py --dir ./insoles --mapping mapping.csv --apply --prefix INS-
```

## Test

```bash
python3 test_batch_rename_stl.py   # 干跑→执行→撞名/已存在/缺失/非法行用例
```

Pure Python 3 standard library. No dependencies.
