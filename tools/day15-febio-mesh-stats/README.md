# Day 15 — febio-mesh-stats

FEBio .feb 模型开跑前核对：节点/单元计数、材料分区与绑定错误 / Pre-flight check of a FEBio .feb file: node/element counts, material bindings and structural errors, before the solver run.

## 解决什么问题 / Problem

矫形鞋垫、矫治器的 FEBio 模型动辄几十 MB。改完网格或换一组参数后，开跑前要核对的问题其实很简单：节点多少、各部件 hex8/tet4/tri3 单元多少、哪个材料绑在哪个部件上、有没有上一组参数留下的孤儿材料、更糟的是部件绑了一个已经被删掉的材料。最后一类错误 FEBio 要跑起来才报错——远程机上排队等半天，等回来的是一份错误日志。本工具流式解析 .feb（大文件不整棵读进内存），1 秒把计数、材料分区和这类结构性错误全部列出来，确认干净再开跑。

An orthotic-insole or clear-aligner FEBio model is easily tens of MB. After re-meshing or swapping a parameter set, the pre-run questions are simple: how many nodes, how many hex8/tet4/tri3 elements per part, which material is bound to which part, is there an orphan material left over from the last parameter set — or worse, a part bound to a material that was deleted? FEBio only complains about that last one once the run starts, which on a remote machine means queueing and waiting for an error log instead of results. This tool stream-parses the .feb file and lists counts, material partitioning and these structural errors in about a second, before the run is launched.

## 检查口径 / Checks

- 解析 FEBio 3/4 常见结构：`<Mesh>` 下的 `<Nodes name=...>` / `<Elements name=... type=...>`、`<Material><material id= name= type=>`、`<MeshDomains>` 下的 SolidDomain/ShellDomain/BeamDomain 等绑定；`mat=` 先按材料名匹配、再按材料 id 匹配（旧文件），`<Elements>` 上的旧式 `mat` 属性也认。
- **ERROR（退出码 1）**：单元集绑定的材料不存在；MeshDomain 指向不存在的单元集；重复 node id / element id / material id。
- **WARNING（退出码 0，`--strict` 时为 1）**：孤儿材料（定义了、没有任何单元集引用，通常是上一组参数的残留）；单元集没绑任何材料；空单元集/空节点集。
- **读不了（退出码 2）**：非 XML、空文件、缺 `<Mesh>` 段、文件不存在——明确报错，不猜。
- 本工具只核对结构与绑定，不校验材料参数取值、接触定义与求解设置；计数对了不等于模型对了。

## 输入 / Input

```bash
python3 febio_mesh_stats.py model.feb            # 文本报告
python3 febio_mesh_stats.py model.feb --json     # JSON 报告（供脚本/流水线）
python3 febio_mesh_stats.py model.feb --strict   # 警告也算失败（退出码 1）
```

## 输出 / Output

节点总数与各节点集计数；每个单元集的名称/类型/单元数/绑定材料；材料清单（id/name/type）及每个材料被哪些单元集引用、单元数与占比；WARNING/ERROR 逐条列出；末尾一行结论。退出码：0 = 无结构性错误，1 = 有 ERROR（或 `--strict` 下有 WARNING），2 = 文件读不了。

## 真实使用示例 / Example

鞋垫模型换了 TPU 参数组后开跑前核对（hex8 鞋垫体 + tet4 足部 + tri3 接触面）：

```bash
$ python3 febio_mesh_stats.py insole.feb
insole.feb  (febio_spec version 4.0)

Nodes: 350 total
  InsoleNodes                         200
  FootNodes                           150

Elements: 500 total
  InsoleBody                   hex8            120   material: InsoleTPU
  Foot                         tet4            300   material: FootTissue
  ContactSurface               tri3             80   material: ContactShell

Materials:
  [1] InsoleTPU  type=neo-Hookean  -> InsoleBody (120)  = 120 elements (24.0%)
  [2] FootTissue  type=Mooney-Rivlin  -> Foot (300)  = 300 elements (60.0%)
  [3] ContactShell  type=elastic  -> ContactSurface (80)  = 80 elements (16.0%)
  [4] OldTPU_v1  type=neo-Hookean  -> not referenced by any element set

WARNING: material 'OldTPU_v1' (id 4, type neo-Hookean) is defined but referenced by no element set — leftover from an earlier parameter set?

Result: no errors, 1 warning(s).
```

计数与分区都对得上，唯一问题是上一组参数的 `OldTPU_v1` 还留在文件里——删掉或确认无害再开跑。若某个部件绑的是已删材料，这里会直接 ERROR 并以退出码 1 结束，流水线里可以据此拦住提交。

## Test

```bash
python3 test_febio_mesh_stats.py   # 鞋垫合成模型计数/占比/孤儿警告与 --strict/
                                   # --json 字段/引用不存在材料 ERROR/重复 id/
                                   # 旧式 mat=id 属性与空单元集/垃圾文本·空文件·
                                   # 缺 Mesh 段异常/--help
```

Pure Python 3 standard library. No dependencies.
