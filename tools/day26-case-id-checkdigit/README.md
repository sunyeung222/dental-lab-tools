# Day 26 — case-id-checkdigit

病例编号校验位生成与验证 / Case-ID check character: generate and verify transcription-proof case IDs.

## 解决什么问题 / Problem

矫治器/导板/鞋垫生产里，病例编号要被手抄很多遍：订单单→周转盘标签→模型底座→工单→激光打标→装箱单。抄错一位数字，错的模型就配给了错的病例，而且表面看不出任何异常，往往到试戴核对、甚至交付后才暴露。编号末尾加一位校验字符，抄错的编号在下一道抄写工序就会当场报错，而不是跟着零件一路走下去。另一个经典事故是同一病例号被重复发放，本工具一并查重。

On an aligner / guide / insole production floor the case ID is copied by hand many times: order sheet → tray label → model base → work order → laser mark → packing list. One mistyped digit pairs the wrong model with the wrong case, and nothing looks wrong until fit-check or delivery. A check character makes a mistyped ID fail loudly at the next copy step. Duplicate issuance of the same ID is flagged too.

## 口径 / Method

- 编号格式 `PREFIX[-YYMMDD]-SEQ-CHECK`，如 `CA-261209-00042-7`（CA 矫治器、SG 手术导板、IN 鞋垫、DN 义齿，前缀自定 1–6 个字母）。
- 校验字符为 **Luhn mod-36**，覆盖前缀+日期+流水号全部字符：能检出**所有**单字符抄错，以及绝大多数相邻位互换（手抄最常见的两类错误）。自测对每个位置逐一替换全部 36 个字符验证无一漏检。
- 日期段必须是真实日期（`261332` 直接判错）；小写字母判错（编号统一大写发放）；流水号溢出位宽时拒绝发放，不许回绕成看似重复的号。
- **校验失败 = 停下来回看源文件，绝不许把校验位改成"期望值"了事**——抄错的可能正是流水号本身。期望校验位只用来帮定位差异。
- `--strict` 任一失败退出码 1，可挂进出货/放行检查清单。

## 输入 / Input

```bash
# 发放：今天 40 个矫治器病例号，从 41 起
python3 case_id_checkdigit.py gen --prefix CA --start 41 --count 40
# 不带日期段
python3 case_id_checkdigit.py gen --prefix SG --no-date --count 10
# 验证：从周转盘抄回来的编号
python3 case_id_checkdigit.py verify CA-261209-00042-7 CA-261209-00024-7 --strict
# 验证：订单系统导出的 CSV 整列
python3 case_id_checkdigit.py verify --csv orders.csv --column case_id --strict
```

## 输出 / Output

发放模式一行一个编号（可直接贴进订单表/标签生成）；验证模式逐条 `OK/FAIL + 原因`，末尾汇总计数，`--json` 出机器可读报告。

## 真实使用示例 / Example

上午发放的三个号，下午从周转盘抄回核对时发现一个数字互换、一个重复：

```bash
$ python3 case_id_checkdigit.py gen --prefix CA --date 2026-12-09 --start 41 --count 3
CA-261209-00041-9
CA-261209-00042-7
CA-261209-00043-5
$ python3 case_id_checkdigit.py verify CA-261209-00042-7 CA-261209-00024-7 CA-261209-00042-7
OK   CA-261209-00042-7  ok
FAIL CA-261209-00024-7  check character mismatch (payload implies 5) -- re-read the source, do not auto-fix
FAIL CA-261209-00042-7  duplicate of an earlier ID in this list
3 checked, 1 ok, 2 failed
```

`00024` 是 `00042` 的相邻互换——没有校验位时它看起来完全正常。

## 自测 / Self-test

```bash
python3 test_case_id_checkdigit.py
```

合成 50 个病例号（矫治器/导板/鞋垫三批）全流程：发放唯一性、逐位全字符替换无一漏检、相邻互换、错校验位、假日期、小写、流水号溢出拒绝、CSV 整列验证含一条抄错行、重复号、CLI 错误码。

只用合成示例数据，不含公司与患者数据。纯 Python 标准库。
