# Day 40 — febio-bc-summary

.feb 边界/接触定义摘要提取 / Summarise FEBio boundary, load and contact definitions; catch dangling references.

## 解决什么问题 / Problem

鞋垫/矫治器模型在前处理里重新划网格之后，节点集 `fixed_bottom` 会悄悄变成 `fixed_bottom1`，接触的副表面被改名，载荷曲线编号被重排。.feb 用文本编辑器看一切正常，FEBio 要等任务真正启动才报错——在远程队列上，这意味着从错误日志里发现拼写问题，而不是拿到结果。本工具一屏列出全部边界条件/载荷/接触（目标集、自由度、数值、载荷曲线），逐条与 `<Mesh>` 里实际定义的集合、`<LoadData>` 里的载荷控制器对账，并标记经典设置错误。

After re-meshing, `fixed_bottom` quietly becomes `fixed_bottom1`, a contact surface is renamed, a load-curve id is renumbered. The .feb looks fine; FEBio complains only once the queued job starts.

## 输入 / Input

一个 `.feb` 文件（FEBio 4 格式，兼容 FEBio 3 的 `<fix>`/`<prescribe>` 与 `<surface type="primary">` 旧写法）。`--sample` 生成合成鞋垫压缩模型示例。

```bash
python3 febio_bc_summary.py --sample > model.feb
python3 febio_bc_summary.py model.feb
python3 febio_bc_summary.py model.feb --json
```

## 输出 / Output 与口径 / Method

- 先列集合清单（节点集/表面/载荷曲线），再逐行 BC / LOAD / CONTACT / CONSTR 摘要，最后汇总计数。
- ERROR（退出码 1）：边界/载荷引用未定义的节点集或表面、接触缺主/副表面或表面未定义、`lc="N"` 引用未定义的载荷控制器、penalty ≤0 或非数字。
- WARNING（退出码 0，`--strict` 时 1）：完全没有边界条件（刚体运动/奇异系统风险）、BC/接触重名、摩擦系数不在 [0, 2]、给定边界/载荷缺数值、载荷曲线定义了却没人引用。

## 真实使用示例 / Example

```bash
$ python3 febio_bc_summary.py model.feb
sets: 3 node set(s) ['Object1', 'fixed_bottom', 'top_nodes'], 2 surface(s) ['ground_top', 'insole_bottom'], load curve(s) ['1']
BC      FixBottom (zero displacement) on 'fixed_bottom' dofs=x,y,z
BC      Compress (prescribed displacement) on 'top_nodes' dofs=z value=-2.0 lc=1
LOAD    Pressure (surface_load/pressure) on 'insole_bottom' value=0.05 lc=1
CONTACT GroundContact (sliding-elastic): insole_bottom <-> ground_top penalty=100 friction=0.3
TOTAL: 2 BC(s), 1 load(s), 1 contact(s), 0 constraint(s), 0 error(s), 0 warning(s)
```

## 自测 / Self-test

```bash
python3 test_febio_bc_summary.py   # 28 checks: sample inventory, dangling
                                   # sets/curves, contact sides, legacy tags,
                                   # no-BC/duplicate warnings, CLI
```

纯标准库；示例为合成模型，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
