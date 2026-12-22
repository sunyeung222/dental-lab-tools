# Day 69 — febio-run-plan

FEBio 批量运行清单生成（参数组合表）/ FEBio parameter-sweep run plan generator.

## 解决什么问题 / Problem

鞋垫/矫治器有限元扫参（足弓高 × 跟部厚 × 材料模量……）通常靠临时循环脚本启动：组合数悄悄爆炸（4×4×4×4=256 个算例，几小时后才发现）、两个算例写同一个 log 互相覆盖、算完说不清哪个 log 对应哪组参数。本工具在开跑前把网格显式展开：每个组合一个 run_id、独立的 .feb/.log 文件名和确切命令；超上限直接拒绝不写文件；给了 .feb 模板还会核对每个参数在模板里真有 `{占位符}`——没有占位符的参数等于白扫，静默不变化是最坑的扫参事故。

Insole/aligner FEA sweeps (arch height x heel thickness x modulus ...) are usually launched from ad-hoc loops: the grid explodes silently, two runs overwrite one log, and afterwards nobody can map logs back to parameter sets. This tool expands the grid up front — run id, per-run .feb/.log names, exact command — refuses grids over a cap, and checks every parameter really appears as a `{placeholder}` in the .feb template (a parameter with no placeholder silently never varies).

## 输入 / Input

```csv
param,values
arch_mm,20;24;28
heel_mm,6;8
E_MPa,10;25
```

## 输出 / Output

`run-plan.csv`：`run_id` + 每参数一列 + `feb_file,log_file,command`。带 `--template model.feb --out-dir runs/` 时另逐个写出替换好的 .feb。退出码：0 已生成、1 超上限/占位符缺失（不写任何文件）、2 输入错误。

## 真实使用示例 / Example

```bash
$ python3 febio_run_plan.py params.csv --prefix insole --est-min 12
plan: 12 run(s) (arch_mm=3 x heel_mm=2 x E_MPa=2) -> run-plan.csv
estimated wall time: 144 min (2.4 h) serial at 12 min/run
```

开跑前先看组合数和总时长，计划表随批记录归档；跑完用 day14 febio-log-extract 批量收 verdict，run_id 一一对应。

## 自测 / Self-test

```bash
python3 test_febio_run_plan.py   # 3x2x2 grid, unique ids/logs, cap refusal
                                 # writes nothing, template substitution,
                                 # missing placeholder, dup/empty values, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
