# 30 天 × 每天 3 个小工具路线（共 91 个，含 050 点题插入顺延，全部贴 jinwu 背景：矫治器生产 / 牙科3D打印 / 矫形鞋垫 / 热成型 / QMS）
仓库：dental-lab-tools（公开，MIT）· 节奏：每天 3 个，不定时上传；每个写完+自测通过才推送
范围（jinwu 2026-12-04 17:17 定死）：只做 **3D 打印医疗器械** 相关——术前解剖模型、术中手术导板、术后固定支具/外固定、矫形器、植入物、齿科（固定/活动义齿、正畸、种植）、手术缝合线等及其生产质检工具。通用办公/学术类工具一律不做。
原则：纯标准库优先、零或少依赖；每个工具带 README（中英）与自测；只用合成/公开示例数据，不含公司与患者数据。

## 质量红线（jinwu 2026-12-04 17:16 追加，凌驾路线本身）
- 每个工具必须对应一个真实生产/研发痛点，README 写清：解决什么问题、输入什么、输出什么、真实使用示例。
- 必须是能直接跑的命令行工具（`python3 xxx.py --help` 可用），输出能直接拿去干活，不许写演示玩具、不许占位符/TODO、不许凑数条目。
- 自测必须用贴近真实的合成数据跑通完整流程，并含至少一个异常/边界用例；只测 import 成功不算过。
- 仓库内一律不写真名（jinwu 2026-12-06 定）：示例、许可证、署名只用账号名 sunyeung222 或职位描述。
- 路线里某项若做不出真实用途，允许替换为同领域真实需求，并在本文件标注替换原因——宁可换题，不许灌水。

## 第 1 批（Day 1–10，工具 001–030）：STL/模型 → 热成型 → 鞋垫/FEBio → QMS 基础
- 001 stl-inspect — STL 体检：三角面数/包围盒/体积/法向/单位提醒 ✅（2026-12-04）
- 002 stl-thickness-sampler — 按测点表（CSV）统计测厚读数，输出均值/极差/超差标记 ✅（2026-12-04）
- 003 batch-rename-stl — 按生产命名规则批量重命名 STL（干跑模式默认） ✅（2026-12-04）
- 004 stl-split-check — 多实体/孤立壳检查与壳体清单 ✅（2026-12-04）
- 005 model-nesting-grid — 矩形排版估算：可排数量与平台利用率 ✅（2026-12-04）
- 006 stl-repair-report — 只读修复前报告：退化面/重复面/翻面统计 ✅（2026-12-04）
- 007 thermoforming-log — 热成型参数日志模板生成（机型/膜片/温度/时间） ✅（2026-12-04）
- 008 film-shrink-calc — 膜片拉伸比与局部减薄估算（近似口径标注） ✅（2026-12-05）
- 009 postcure-timer — 后固化批次计时与到期表 ✅（2026-12-05）
- 010 resin-batch-trace — 树脂批次追溯表（批号/开封/用量/模型编号） ✅（2026-12-05）
- 011 laser-mark-text — 激光打标文本生成（编号规则+校验位） ✅（2026-12-06）
- 012 qc-sampling-plan — 生产抽检量表（AQL 思路，非官方查表替代声明） ✅（2026-12-06）
- 013 insole-size-grid — 鞋码/足长→鞋垫长度分级表 ✅（2026-12-06）
- 014 febio-log-extract — FEBio .log 收敛步/失败步/墙点 t 值提取 ✅（2026-12-07）
- 015 febio-mesh-stats — .feb 网格单元数/材料分区统计 ✅（2026-12-07）
- 016 plantar-zone-map — 足底分区面积占比（点云 CSV 输入） ✅（2026-12-07）
- 017 pressure-csv-peak — 足底压力 CSV 分区峰值/均值汇总 ✅（2026-12-08）
- 018 gcode-print-time — G-code 打印时间/层数估算 ✅（2026-12-08）
- 019 capa-tracker — CAPA 台账模板+到期提醒 ✅（2026-12-08）
- 020 doc-control-index — 受控文件清单生成（编号/版本/生效日期校验） ✅（2026-12-08）
- 021 training-matrix — 人员培训矩阵到期预警表 ✅（2026-12-08）
- 022 batch-record-pack — 批生产记录目录页生成（按工序顺序） ✅（2026-12-08）
- 023 supplier-score — 医用打印材料供方评分表（交付/质量/价格加权，含资质证照项） ✅（2026-12-09）
- 024 calibration-due — 量具校准到期清单 ✅（2026-12-09）
- 025 sop-word-count — SOP 字数/条款号完整性检查 ✅（2026-12-09）
- 026 case-id-checkdigit — 病例编号校验位生成与验证 ✅（2026-12-09）
- 027 tray-label-gen — 周转盘/工单标签文本生成（CSV 批量） ✅（2026-12-09）
- 028 postprocess-flow-card — 打印件后处理流程卡生成（去支撑/清洗/后固化/灭菌，按材料与器械类别） ✅（2026-12-09）
- 029 material-usage-est — 膜片/树脂单耗估算（按包围盒与层高） ✅（2026-12-10）
- 030 tools-index-gen — 全仓工具索引页自动生成 ✅（2026-12-10）

## 第 2 批（Day 11–20，工具 031–061）：进阶与数据处理
- 031 stl-scale-check — STL 尺寸与目标尺寸偏差比对（缩放错误侦测） ✅（2026-12-10）
- 032 stl-z-height-slice — 按高度分层统计截面积（打印时间粗估） ✅（2026-12-10）
- 033 mesh-edge-audit — 边长分布/极小边统计（网格质量预警） ✅（2026-12-10）
- 034 aligner-stage-plan — 矫治步骤表（附件/附件位点）CSV 校验 ✅（2026-12-10）
- 035 thermo-cycle-count — 热成型机台日产能与膜片消耗日报 ✅（2026-12-11）
- 036 disinfect-log — 清洗消毒记录模板（浓度/时间/操作者） ✅（2026-12-11）
- 037 polish-time-est — 打磨工时估算（按周长/附件数） ✅（2026-12-11）
- 038 package-checklist — 包装前核对清单生成（按订单项） ✅（2026-12-12）
- 039 febio-mat-check — .feb 材料参数区间合理性检查 ✅（2026-12-12）
- 040 febio-bc-summary — .feb 边界/接触定义摘要提取 ✅（2026-12-12）
- 041 insole-thickness-map — 鞋垫分区厚度表→热力数据 CSV ✅（2026-12-13）
- 042 foot-scan-bbox — 足部扫描包围盒→鞋垫毛坯尺寸建议 ✅（2026-12-13）
- 043 pressure-asymmetry — 左右足压力不对称指数计算 ✅（2026-12-13）
- 044 gait-cycle-split — 步态周期 CSV 按峰值切分周期 ✅（2026-12-14）
- 045 csv-unit-convert — 检测数据单位批量换算（mil/mm/inch/psi/kPa） ✅（2026-12-14）
- 046 deviation-cap-chart — 偏差数据过程能力粗算（Cp/Cpk，标注样本量） ✅（2026-12-14）
- 047 complaint-log-class — 客诉记录分类统计模板 ✅（2026-12-15）
- 048 risk-matrix-gen — 风险矩阵（严重度×发生度）表生成（ISO 14971 练习口径） ✅（2026-12-15）
- 049 audit-finding-tracker — 审核不符合项跟踪表 ✅（2026-12-15）
- 050 stl-printability-batch — 批量检测 STL 牙齿模型是否可打印（水密/翻转/尺寸/壁厚估计/悬垂/碎片壳，jinwu 2026-12-16 点题插入，原 050 起条目顺延一位，总数 90→91） ✅（2026-12-16）
- 051 change-control-log — 变更控制记录模板与编号 ✅（2026-12-16）
- 052 equipment-maint-due — 设备保养到期清单（打印/成型/激光） ✅（2026-12-16）
- 053 resin-temp-log — 树脂储存温度记录汇总与超限标记 ✅（2026-12-16）
- 054 workorder-merge — 多工单 CSV 合并去重 ✅（2026-12-17）
- 055 barcode-text-verify — 条码文本长度/字符集校验 ✅（2026-12-17）
- 056 date-shift-calc — 生产日期/到期日批量推算 ✅（2026-12-17）
- 057 guide-design-check — 手术导板设计参数核对（套筒孔位/导板厚度/固位方式 CSV 核对表） ✅（2026-12-18）
- 058 workorder-priority — 工单优先级排序（按交期/工序状态/加急标记，输出今日先做清单） ✅（2026-12-18）
- 059 denture-base-thickness — 活动义齿基托厚度测点统计（测点 CSV→均值/最薄点/超差） ✅（2026-12-18）
- 060 implant-spec-matrix — 种植体/植入物规格矩阵生成（直径×长度×平台，选型速查表） ✅（2026-12-19）
- 061 mid-release-pack — 中期打包 v0.5.0 + 索引刷新 ✅（2026-12-19，清单 RELEASE-v0.5.0.md）

## 第 3 批（Day 21–30，工具 062–091）：综合应用与收官
- 062 stl-batch-report — 文件夹 STL 批量体检报告（调用 001 逻辑） ✅（2026-12-19）
- 063 nesting-report-pdf — 排版利用率报告（Markdown 输出） ✅（2026-12-20）
- 064 thermoform-qc-join — 成型参数与测厚结果按编号关联汇总 ✅（2026-12-20）
- 065 aligner-tray-map — 矫治器托盘位号映射表 ✅（2026-12-20）
- 066 print-failure-log — 打印失败记录分类统计 ✅（2026-12-21）
- 067 support-volume-est — 支撑体积粗估（按悬垂角近似） ✅（2026-12-21）
- 068 insole-order-check — 鞋垫订单参数完整性校验 ✅（2026-12-21）
- 069 febio-run-plan — FEBio 批量运行清单生成（参数组合表） ✅（2026-12-22）
- 070 febio-result-compare — 两次 FEBio 结果日志对比摘要 ✅（2026-12-22）
- 071 plantar-report — 足底分区+峰值一页报告（Markdown） ✅（2026-12-22）
- 072 qc-monthly-rollup — 月度质检数据汇总（CSV 进出） ✅（2026-12-23）
- 073 capa-aging-chart — CAPA 账龄分布统计 ✅（2026-12-23）
- 074 doc-expiry-radar — 受控文件/证书到期雷达（90/30/7 天） ✅（2026-12-23）
- 075 training-gap-report — 培训矩阵缺口报告（岗位×人员） ✅（2026-12-24）
- 076 supplier-monthly — 供方月度评分汇总
- 077 inventory-minmax — 膜片/树脂安全库存 min-max 计算
- 078 shift-output-stats — 班次产量统计（按工序）
- 079 energy-print-est — 打印用电粗估（功率×时长）
- 080 file-naming-lint — 文件夹命名规范全量检查
- 081 brace-size-grid — 术后固定支具尺码分级表（肢体围度→尺码与打印缩放比）
- 082 forming-record-search — 热成型记录检索（按病例编号/日期/机台查 CSV 历史记录）
- 083 suture-spec-table — 手术缝合线规格速查表生成（USP 号数/线径范围/常用针型匹配）
- 084 preop-model-check — 术前解剖模型打印前核对（缩放比例/关键尺寸/标注清单）
- 085 material-expiry-alert — 膜片/树脂批次有效期预警（库存 CSV→30/7 天到期清单）
- 086 print-queue-planner — 多机台打印任务排队与交期估算（任务时长+机台占用→完成时间表）
- 087 repo-health-check — 全仓自测一键跑 + 结果汇总
- 088 demo-data-gen — 合成示例数据生成器（供各工具演示）
- 089 quick-start-pack — 一页快速上手（全部工具命令速查）
- 090 final-index — 最终索引页与分类导航
- 091 final-release — v1.0.0 收官 + 项目总结（LinkedIn 素材）
