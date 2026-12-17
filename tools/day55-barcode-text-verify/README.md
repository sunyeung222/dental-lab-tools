# Day 55 — barcode-text-verify

条码文本打印前校验（字符集/长度/校验位/重码）/ Verify barcode label text before printing: charset, length, check digit, duplicates.

## 解决什么问题 / Problem

矫治器、手术导板、义齿的包装标签和周转盘标签，条码文本多由编号规则拼出来：小写字母混进 Code 39、EAN-13 校验位算错、首尾空格、中文混入——打印出来都好看，扫码枪就是读不出，只能整批撕标重打；更糟的是两件货共用同一条码文本，追溯直接断链、审核问不出哪副是哪副。本工具在打印前批量过一遍：按码制查字符集与长度，EAN-13 / UPC-A / ITF-14 复算校验位并给出正确文本，Code 39 可选 Mod-43 校验字符，重复条码文本单独报警。

Label barcode text for aligners, guides and dentures is usually assembled from numbering rules: lowercase slipping into Code 39, a miscalculated EAN-13 check digit, stray spaces or CJK characters all print beautifully and scan never, so the batch is re-labelled; worse, two items sharing one barcode text break traceability. This tool checks a whole label batch before printing: charset and length per symbology, recomputed GS1 check digits with the corrected text, optional Code 39 Mod-43, and duplicate-text alarms.

## 输入 / Input

CSV 列：`label_id,barcode_text,symbology`（symbology 取 code39 / code128 / ean13 / upca / itf14）；或单条 `--text`。

```bash
python3 barcode_text_verify.py --sample > labels.csv
python3 barcode_text_verify.py labels.csv
python3 barcode_text_verify.py --text 5901234123457 --symbology ean13
python3 barcode_text_verify.py labels.csv --code39-check --json
```

## 输出 / Output

- 每标一行 PASS / FAIL，FAIL 写明原因并给出修正文本（`-> use ...`）。
- DUPLICATE 行：同一条码文本出现在多张标签上，列出标签号。
- 退出码：有 FAIL 或重码为 1，全过为 0——可挂在标签打印脚本前做闸门。
- 注意：本工具查的是文本合不合码制规则，不查打印质量（条宽、对比度、静区仍要首件扫码确认）。

## 真实使用示例 / Example

```bash
$ python3 barcode_text_verify.py labels.csv
PASS LBL-01 WO2601-U-03 (code39)
FAIL LBL-02 'wo2602-l-01' (code39): characters not in Code 39: 'l' 'o' 'w' (lowercase is the usual culprit)  -> use WO2602-L-01
PASS LBL-03 5901234123457 (ean13)
FAIL LBL-04 '5901234123458' (ean13): check digit 8 wrong, should be 7  -> use 5901234123457
...
DUPLICATE barcode text 'WO2601-U-03' on labels LBL-01, LBL-06 - two items, one code, traceability breaks
8 labels checked, 3 failed, 1 duplicate texts
```

处置照单：LBL-02 改大写重打，LBL-04 用修正校验位，LBL-01/06 先查清哪张是误打再出标，其余放行打印。

## 自测 / Self-test

```bash
python3 test_barcode_text_verify.py   # 22 checks: GS1 check digits,
                                      # Code 39 charset/Mod-43, Code 128,
                                      # empty/space/short boundaries, CLI
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
