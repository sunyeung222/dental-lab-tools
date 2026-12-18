# Day 59 — denture-base-thickness

活动义齿基托厚度测点统计 / Removable denture-base thickness point-measurement statistics.

## 解决什么问题 / Problem

活动义齿基托打磨抛光后，腭侧、牙槽嵴顶、翼缘、舌侧等测点厚度全靠卡尺逐点量、记在本子上。薄了是断裂高风险区——上颌腭中缝、系带切迹附近尤其如此，患者戴回去咬硬东西就从最薄处裂；厚了占舌空间、影响舒适和发音，还增加重量。但一页手写数字没人算均值、没人找最薄点、更没人逐点对规格，质检签字时只能扫一眼"大概 2 mm"。本工具按病例 + 牙弓汇总每个测点：测点数、均值/最小/最大/标准差、最薄测点（点名 + 数值）、低于下限的薄点清单（断裂风险）、高于上限的厚点清单（舒适/发音），逐弓给出 PASS / WARN / FAIL，处置照单走：FAIL 的补强或重做、WARN 的修薄、PASS 的放行。

After finishing and polishing a removable denture base, thickness at the palate, ridge crest, flange and lingual points is checked point by point with a caliper and written in a notebook. Too thin is a fracture risk — especially at the maxillary mid-palatal suture and frenum notches, exactly where bases crack in service; too thick steals tongue space, hurts comfort and speech, and adds weight. Yet nobody averages a page of handwritten numbers, finds the thinnest point, or checks each point against spec. This tool summarises per case + arch: point count, mean/min/max/SD, the thinnest point by name, thin points below the lower limit (fracture risk) and thick points above the upper limit (comfort/speech), with a PASS / WARN / FAIL verdict per arch — reinforce or remake the FAILs, thin down the WARNs, release the PASSes.

默认规格 1.5–3.0 mm 只是**筛查默认值**，不是通用标准：必须按本实验室规格 / 处方（材料、基托类型、有无金属加强网都会改变限值）核对后用 `--min-mm` / `--max-mm` 设定。The default 1.5–3.0 mm limits are **screening defaults only**, not a universal standard: verify against your lab specification / prescription (material, base type and metal reinforcement all change the limits) and set them with `--min-mm` / `--max-mm`.

## 输入 / Input

CSV 列：`case_id,arch,point,thickness_mm`，一行一个测点。`arch` 接受 `upper`/`lower`（也认 `U`/`L`、`maxillary`/`mandibular`、上颌/下颌）；`point` 是测点名（自由文本，如 `palate_midline`、`ridge_left`、`flange_front`，同一病例同一牙弓内不要重名）；`thickness_mm` 为卡尺读数（mm）。

```bash
python3 denture_base_thickness.py --sample > thickness.csv
python3 denture_base_thickness.py thickness.csv
python3 denture_base_thickness.py thickness.csv --min-mm 2.0 --max-mm 2.5  # 按本室规格/处方收紧
python3 denture_base_thickness.py thickness.csv --out summary.csv         # 另存逐弓汇总 CSV
cat thickness.csv | python3 denture_base_thickness.py -                   # stdin 也行
```

## 输出 / Output

- 每病例每牙弓一行：测点数、mean/min/max/SD（样本标准差；只有 1 个测点时 SD 显示 `n/a`，不崩）、最薄测点名与数值、判定 `[PASS]` / `[WARN]` / `[FAIL]`。
- `THIN` 行：低于 `--min-mm` 的测点（断裂风险），该弓判 FAIL；`THICK` 行：高于 `--max-mm` 的测点（舒适/发音），无薄点时判 WARN。恰好等于限值算合格，不误报。
- 末行 overall 汇总：病例/牙弓/测点总数、PASS/WARN/FAIL 病例数、薄点与厚点总数、全场最薄测点。
- `--out` 另存逐弓汇总 CSV（case_id、arch、n、mean/min/max/SD、最薄点、薄/厚点清单、判定），可直接进质检记录。
- 坏行警告后跳过并打到 stderr：牙弓写错、厚度非数字/非正数、>10 mm 的疑似单位笔误、缺 case_id/point；同一测点重复录入时警告并保留第一条读数。
- 退出码：任一病例 FAIL（有测点低于下限）为 1；只有厚点 WARN 或全 PASS 为 0；文件读不了/规格参数非法为 2。可接进出货前质检脚本做拦截。

## 真实使用示例 / Example

示例数据为合成数据（3 个病例、20 个测点，其中一例腭中线打磨过薄、一例舌侧偏厚）：

```bash
$ python3 denture_base_thickness.py --sample > thickness.csv
$ python3 denture_base_thickness.py thickness.csv
spec 1.5-3 mm (screening defaults; verify against lab spec / prescription)
D-2601 lower: 4 points, mean 2.152 / min 1.97 / max 2.31 / SD 0.168 mm, thinnest ridge_right (1.97 mm) [PASS]
D-2601 upper: 6 points, mean 2.260 / min 1.86 / max 2.51 / SD 0.229 mm, thinnest flange_front (1.86 mm) [PASS]
D-2602 upper: 5 points, mean 1.834 / min 1.32 / max 2.12 / SD 0.329 mm, thinnest palate_midline (1.32 mm) [FAIL]
  THIN palate_midline 1.32 mm (< 1.5 mm, fracture risk)
D-2603 lower: 5 points, mean 2.624 / min 2.21 / max 3.42 / SD 0.473 mm, thinnest flange_front (2.21 mm) [WARN]
  THICK lingual_left 3.42 mm (> 3 mm, comfort/speech)
overall: 3 cases, 4 arches, 20 points; PASS 1 / WARN 1 / FAIL 1 cases; thin points 1, thick points 1; thinnest overall D-2602 upper palate_midline 1.32 mm
$ echo $?
1
```

处置直接照单：D-2601 上下颌均合格放行；D-2602 上颌腭中线仅 1.32 mm、均值也只有 1.834 mm，整弓偏薄——补强/加网或重做，不许出货（退出码 1 正是给质检拦截用的）；D-2603 下颌舌侧 3.42 mm 偏厚，修薄到规格内再复测该点。

## 自测 / Self-test

```bash
python3 test_denture_base_thickness.py   # 48 checks: sample full flow,
                                         # limit-boundary inclusivity,
                                         # custom spec, single-point SD n/a,
                                         # duplicate/invalid/bad rows,
                                         # arch aliases, CLI exit codes,
                                         # --out CSV, stdin
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
