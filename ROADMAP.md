# 30 天小工具路线（全部贴 jinwu 背景：矫治器生产 / 牙科3D打印 / 矫形鞋垫 / 热成型 / QMS）
仓库：dental-lab-tools（公开，MIT）· 节奏：每天 1 个，当天写完+自测+推送
原则：纯标准库优先、零或少依赖；每个工具带 README（中英）、示例、单元测试；只用合成/公开示例数据，不含公司与患者数据。

## 第 1 周：STL 与模型（生产天天用）
- Day 01 stl-inspect — STL 体检：三角面数/包围盒/体积/法向一致性/单位提醒 ✅
- Day 02 stl-thickness-sampler — 按牙位测点表（CSV）统计测厚读数（英寸→mm），输出均值/极差/超差标记
- Day 03 batch-rename-stl — 按生产命名规则批量重命名 STL（干跑模式默认）
- Day 04 stl-split-check — 检查 STL 是否多实体/孤立壳，给出壳体清单
- Day 05 model-nesting-grid — 矩形排版估算器：给模型包围盒+平台尺寸算可排数量与利用率
- Day 06 stl-repair-report — 只读修复前报告：退化面/重复面/翻面统计（不改文件）
- Day 07 week1-release — 第 1 周打包 v0.1.0 + 总 README 索引

## 第 2 周：热成型与工艺参数
- Day 08 thermoforming-log — 热成型参数日志模板生成器（机型/膜片/温度/时间→CSV+汇总）
- Day 09 film-shrink-calc — 膜片拉伸比与局部减薄估算（球冠/圆柱近似，标注近似口径）
- Day 10 postcure-timer — 后固化批次计时与到期提醒表生成
- Day 11 resin-batch-trace — 树脂批次追溯表（批号/开封/用量/对应模型编号）
- Day 12 laser-mark-text — 激光打标文本生成器（编号规则+校验位）
- Day 13 qc-sampling-plan — 按 AQL 思路生成生产抽检量表（标注非官方查表替代声明）
- Day 14 week2-release — v0.2.0

## 第 3 周：鞋垫与 FEBio
- Day 15 insole-size-grid — 鞋码/足长→鞋垫长度分级表生成
- Day 16 febio-log-extract — 从 FEBio .log 提取收敛步/失败步/墙点时间（t 值）
- Day 17 febio-mesh-stats — .feb 网格单元数/材料分区统计
- Day 18 plantar-zone-map — 足底分区（跟/中足/前掌/趾）面积占比计算（点云 CSV 输入）
- Day 19 pressure-csv-peak — 足底压力 CSV 分区峰值与均值汇总
- Day 20 gcode-print-time — 简易打印时间/层数估算（读 G-code 头与行数）
- Day 21 week3-release — v0.3.0

## 第 4 周：QMS 与办公自动化
- Day 22 capa-tracker — CAPA 台账模板+到期提醒（CSV 进出）
- Day 23 doc-control-index — 受控文件清单生成（编号/版本/生效日期校验）
- Day 24 training-matrix — 人员培训矩阵到期预警表
- Day 25 batch-record-pack — 批生产记录目录页生成（按工序顺序）
- Day 26 supplier-score — 供方评分表（交付/质量/价格加权，权重可调）
- Day 27 calibration-due — 量具校准到期清单（测厚仪等）
- Day 28 sop-word-count — SOP 文档字数/条款号完整性检查
- Day 29 tools-index-gen — 自动生成全仓工具索引页
- Day 30 final-release — v1.0.0 + 项目总结帖（LinkedIn 素材）
