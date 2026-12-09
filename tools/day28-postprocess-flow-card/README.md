# Day 28 — postprocess-flow-card

打印件后处理流程卡生成（去支撑/清洗/后固化/消毒灭菌，按材料与器械类别）/ Post-processing flow card generator: device × material → travelling, signable card.

## 解决什么问题 / Problem

打印完不等于器械完成。打印机与患者之间隔着去支撑、清洗、干燥、后固化、抛光、清洗消毒或灭菌、终检、包装一长串工序，而正确顺序与"什么绝对不能做"取决于器械×材料组合：热成型矫治器绝不能进高压灭菌锅；手术导板的灭菌周期只能是其树脂 IFU 验证过的那一个，不能替换；PA12 鞋垫必须先去粉；术前解剖模型则根本不需要患者接触类步骤、但比例错了会误导手术方案。新人靠跟班学，随盘流程卡把顺序变成可签核、可审计的纸面流程。

A printed part is not a finished device. Between printer and patient sit support removal, washing, drying, post-cure, polishing, cleaning/disinfection or sterilisation, QC and packing — and the right sequence, and what is forbidden, depends on the device × material combination. A flow card travelling with the tray makes that sequence explicit, signable and auditable.

## 口径 / Method

- 组合表驱动：8 类器械（矫治器/手术导板/义齿/咬合板/鞋垫/外固定支具/术前解剖模型/牙科工作模型）× 10 种材料，13 个合格组合；**不合格组合直接拒绝出卡并说明原因**（如模型树脂做矫治器、未认证 PETG 线材做接触皮肤的支具），不许"先出卡再说"。
- 每步带**记录项**（溶剂与分钟数、固化设备与批次、套筒批号……）与签名/时间栏；**停留点 ■**（后固化、套筒就位、灭菌、终检、模型比例核对等）签完盘子才能往下走。
- **禁用清单**随组合生成：膜片禁高压/溶剂浸泡、树脂禁 IFU 外灭菌周期与缩短后固化、粉末禁未去粉先水洗等；显式请求 `--sterilise autoclave` 时按材料校验，不安全直接 `REFUSED`。
- 数量换算：后固化批次数（按固化仓容量向上取整）、清洗溶剂规划量，打印在卡头。
- 诚实口径写在卡上：卡上参数是本地 SOP 的起点、不是验证周期；材料 IFU 与已验证工艺永远优先，不一致停线上报。非患者接触模型明确写"不作消毒/灭菌宣称"。

## 输入 / Input

```bash
python3 postprocess_flow_card.py --list
python3 postprocess_flow_card.py --device surgical-guide --material guide-resin \
    --qty 8 --case-id SG-261209-00007-3 > card.md
python3 postprocess_flow_card.py --device aligner --material tpu-film --qty 20
python3 postprocess_flow_card.py --device insole --material pa12-powder --json
```

## 输出 / Output

Markdown 流程卡（卡头信息表、批次数/溶剂量、编号工序+记录项+签名栏、禁用清单、IFU 优先声明），可打印随盘或上平板；`--json` 出结构化卡数据。

## 真实使用示例 / Example

```bash
$ python3 postprocess_flow_card.py --device surgical-guide --material guide-resin \
    --qty 8 --case-id SG-261209-00007-3
# Post-processing flow card 后处理流程卡
| case ID | SG-261209-00007-3 |
| device | surgical guide 手术导板 |
...
- Post-cure batches 后固化批次: **2** (at chamber capacity)
1. □ Drain & wash / 沥干清洗 ...
3. ■ Post-cure / 后固化: full IFU cycle ...
5. ■ Sleeve seating check / 套筒就位检查 ...
6. ■ Clean + sterilise ONLY by the cycle the material IFU validated ...
```

反例——有人想把矫治器高压灭菌：

```bash
$ python3 postprocess_flow_card.py --device aligner --material tpu-film --sterilise autoclave
REFUSED: autoclave requested but tpu-film (film family) must not be autoclaved -- clean/disinfect per SOP instead
```

## 自测 / Self-test

```bash
python3 test_postprocess_flow_card.py
```

13 个合格组合逐一出卡（停留点≥2、每步有记录项、患者接触必有消毒/灭菌停留点、模型不作灭菌宣称、家族专属步骤不串位）、固化批次边界（正好满仓=1、超一件=2）、不合格组合与危险灭菌请求全部拒绝、CLI/JSON/列表。

只用合成示例数据，不含公司与患者数据。纯 Python 标准库。
