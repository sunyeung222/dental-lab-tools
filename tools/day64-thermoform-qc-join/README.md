# Day 64 — thermoform-qc-join

热成型参数与测厚结果按编号关联汇总 / Join thermoforming parameters with thickness QC by model id.

## 解决什么问题 / Problem

矫治器产线上，成型参数（机台/膜片/温度）记在一张表，测厚结果记在另一张表。某个病例回来投诉太薄、开裂，第一个问题——"这个模型当时什么参数成型的、实际薄到多少"——靠人眼跨表对编号，最容易漏行、串行。本工具按 `model_id` 把两张表关联，逐模型算测厚均值/最薄点/标准差和相对膜片标称厚度的减薄率，标红低于厚度下限的模型，并列出两种孤儿行：成型了没测（质检缺记录）、测了没成型记录（追溯断链）——两种都是批记录缺陷。

On a clear-aligner line, forming parameters (machine/film/temperature) and thickness measurements live in two sheets. When a case returns thin or cracked, "what were the parameters for this model, and how thin did it get?" means hand-matching ids across sheets — exactly where rows get lost. This tool joins both CSVs on `model_id`, computes per-model mean/min/SD thickness and thinning ratio vs nominal film, flags models below a thickness floor, and lists both orphan kinds: formed-but-never-measured and measured-with-no-forming-record. Both are batch-record defects.

## 输入 / Input

```csv
# forming.csv
model_id,machine,film_type,film_thickness_mm,temp_c
M-101,TF-1,TPU,0.75,210
# thickness.csv
model_id,point,thickness_mm
M-101,incisal,0.62
```

厚度值做合理性拦截（>5 mm 视为单位错误直接报错，不让英寸读数混进质检记录）。

## 输出 / Output

逐模型一行：机台/膜片/温度 | 测点数、均值、最薄点、减薄率；标记逐条跟行。`--csv-out` 另存关联表进批记录。退出码：0 干净、1 有标记/孤儿、2 输入错误。`--min-thickness` 调厚度下限（默认 0.35 mm）。

## 真实使用示例 / Example

```bash
$ python3 thermoform_qc_join.py forming.csv thickness.csv --csv-out joined.csv
M-101: TF-1/TPU 0.75 mm @ 210 C | 8 pts, mean 0.61, min 0.55 @ occlusal_L, sd 0.04, thinning 19% vs nominal
M-102: TF-1/TPU 0.75 mm @ 225 C | 8 pts, mean 0.44, min 0.31 @ occlusal_L, sd 0.07, thinning 42% vs nominal
    FLAG: min 0.31 mm at occlusal_L below floor 0.35 mm
M-103: TF-2/PETG 1 mm @ 190 C | no thickness data
    FLAG: formed but never measured (no QC record)
...
```

一眼可判：M-102 比 M-101 高 15 °C，减薄从 19% 跳到 42%、最薄点跌破下限——温度是首要嫌疑；M-103 成型未测，补测或补记录说明，不许就这么出货。

## 自测 / Self-test

```bash
python3 test_thermoform_qc_join.py   # 14 checks: join union, stats,
                                     # thinning, floor/orphan/nominal
                                     # flags, duplicates, unit trap,
                                     # CLI exit codes, csv-out, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
