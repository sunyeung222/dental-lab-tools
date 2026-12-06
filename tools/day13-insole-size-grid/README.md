# Day 13 — insole-size-grid

鞋码/足长 → 矫形鞋垫长度分级表与毛坯尺寸 / Foot length & shoe size → insole length, grading table and blank dimensions.

## 解决什么问题 / Problem

鞋垫订单的来法五花八门：一家诊所报“EU 42”，另一家给扫描的足长毫米数，第三家报美码。落到下料的人手里，最终只需要一个答案：鞋垫做多长多宽、毛坯留多少修边量。靠经验估的典型事故就两种：鞋垫短了 8 mm、脚趾顶出前缘；或者毛坯按成品尺寸下料，热成型后没有修边余量。本工具在足长、EU 码、Mondopoint 之间换算，加明确的趾端余量得到成品长度，再加修边量得到毛坯尺寸，并能生成整段尺码的分级表，毛坯按码备料而不是一件一件现切。

Insole orders arrive as "EU 42" from one clinic, a scanned foot length in mm from another, "US 9" from a third. Whoever cuts blanks needs one answer: how long and wide to make the insole, and how much trim margin the blank needs. This tool converts between foot length, EU size and Mondopoint, adds an explicit toe allowance for the finished length, adds trim margins for the blank, and generates the grading table for a whole size run.

## 换算口径 / Conversions (documented approximations)

- EU（巴黎点）：1 码 = 6.667 mm；足长 ≈ EU×20/3 − 16 mm（EU 40→250.7、42→264.0、44→277.3），与常见试鞋表差在约 2 mm 内。反向换算取最近的半码。**各品牌鞋楦不同，关键件以实测足长为准。**
- Mondopoint = 足长 mm 取整到 5。
- 成品鞋垫长度 = 足长 + 趾端余量（默认 10 mm，可调；5–15 mm 为合理区间，超出警告）。
- 毛坯长 = 成品长 + 2×端部修边（默认每端 5 mm）；毛坯宽 = 足宽 + 2×侧边修边（默认每侧 6 mm）。
- 足宽：有实测就用实测；没有时按 0.38×足长估算并明确标注“估算”。实测宽/长比落在 0.33–0.45 之外时警告复测——那通常是扫描或录入错误，不是脚。
- 本工具只管尺寸与下料；足弓高度、垫高、材料与病理矫正由处方另行决定，不是临床适配结论。

## 输入 / Input

```bash
python3 insole_size_grid.py --foot-mm 264 --width-mm 101   # 单脚实测
python3 insole_size_grid.py --eu 42                        # 只有鞋码
python3 insole_size_grid.py --grid --from-eu 35 --to-eu 46 --out grid.csv
python3 insole_size_grid.py --batch feet.csv --out sized.csv
python3 insole_size_grid.py --template --out feet.csv
```

批量输入 CSV 列：`case_id,side,foot_mm,width_mm`（side = L/R，width_mm 可留空）。

## 输出 / Output

单脚：EU 码、Mondopoint、成品长度、毛坯长×宽。分级表：每码的足长/Mondopoint/成品长/毛坯尺寸（可导出 CSV 贴下料区）。批量：每脚一行的定码 CSV，并对左右足长差 > 5 mm 的病例打 FLAG——两侧分别定码，不许取平均。足长超出 150–340 mm 直接报错（先查单位与测量）。

## 真实使用示例 / Example

```bash
$ python3 insole_size_grid.py --batch feet.csv --out sized.csv
4 foot/feet sized, written to sized.csv:
  CASE-2601    L  foot 264 mm  EU 42  insole 274 mm  blank 284x113 mm
  CASE-2601    R  foot 262 mm  EU 41.5  insole 272 mm  blank 282x112 mm
  CASE-2602    L  foot 251 mm  EU 40  insole 261 mm  blank 271x107 mm
  CASE-2602    R  foot 243 mm  EU 39  insole 253 mm  blank 263x108 mm
FLAG: CASE-2602: left/right foot length differs by 8 mm (> 5 mm) — size each side separately, do not average
```

CASE-2602 左右差 8 mm（整整一码多）：按平均值下料必然一侧顶趾、一侧晃荡，工具把这件事在下料前标出来，两侧各按实测定码。

## Test

```bash
python3 test_insole_size_grid.py   # 实测定码/仅鞋码估宽标注/EU↔足长往返与分级单调/
                                   # 不合理足长拒绝与宽长比警告/批量左右不对称 FLAG/分级表 CSV
```

Pure Python 3 standard library. No dependencies.
