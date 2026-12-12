# Day 39 — febio-mat-check

.feb 材料参数区间合理性检查 / Sanity-check FEBio material parameters before launching a run.

## 解决什么问题 / Problem

FEBio 不会拦你：mm/MPa 模型里把 E 填成 2.5e9（那是 Pa 的数）、泊松比填正好 0.5（奇异）、Mooney-Rivlin 的 c1 符号粘反——它都照跑，要么排一小时队后发散，要么更糟，收敛出一组看起来很像回事的错结果。鞋垫/矫治器材料都是软聚合物与类组织固体，合理区间是已知的；超出几个数量级的值值得在烧算力之前多看一眼。本工具列出每个材料、参数与推导的剪切/体积模量 μ、K（单位滑误一眼可见），并标记可疑项；只读，不改文件。

FEBio will run with E = 2.5e9 in an mm/MPa model (Pa typed into an MPa field), v = 0.5 exactly (singular), or a sign-flipped Mooney-Rivlin c1 — then diverge after an hour in a queue, or worse, converge to plausible-looking nonsense.

## 输入 / Input

一个 `.feb` 文件。默认按 mm–MPa–tonne 单位制判读（E、c1/c2 为 MPa，密度水 = 1e-9）；SI 模型加 `--units si`。`--sample` 生成合成示例（TPU 膜 / EVA 鞋垫 / PDL 三种材料）。

```bash
python3 febio_mat_check.py --sample > model.feb
python3 febio_mat_check.py model.feb
python3 febio_mat_check.py model.feb --units si --json
```

## 输出 / Output 与口径 / Method

- 逐材料一行：参数原值 + 推导值（neo-Hookean/elastic 的 μ=E/2(1+v)、K=E/3(1−2v)；Mooney-Rivlin 的 μ=2(c1+c2)；k/μ 比）。嵌套材料（solid mixture 组分等）递归检查、缩进显示。
- ERROR（退出码 1）：E≤0、v∉(−1, 0.5)、密度≤0、c1+c2≤0、k≤0、Ogden c_i/m_i=0、已知类型缺必需参数、参数非数字。
- WARNING（退出码 0，`--strict` 时 1）：E 硬过钢（并明说"像 Pa 填进了 MPa 模型"）、E 软到不像固体、v∈[0.49, 0.5) 体积锁定风险、v<0 拉胀、c1/c2 单个为负、Ogden c_i·m_i≤0（Drucker 稳定性）、k/μ>1000、密度远离水样值、未知材料类型（只列参数不判区间）。

## 真实使用示例 / Example

```bash
$ python3 febio_mat_check.py model.feb
[1] TPU_film (neo-Hookean): density=1.21e-09, E=1800, v=0.42  -> mu_MPa=633.8, K_MPa=3750
[2] EVA_insole (Mooney-Rivlin): density=9.5e-10, c1=0.35, c2=0.12, k=50  -> mu_MPa=0.94, k_over_mu=53.19
[3] PDL (Ogden): density=1.05e-09, c1=0.2, m1=2.5, c2=0.05, m2=6, k=20
TOTAL: 3 material(s), 0 error(s), 0 warning(s) [units: mpa]
```

## 自测 / Self-test

```bash
python3 test_febio_mat_check.py   # 29 checks: derived moduli, Pa/MPa slip,
                                  # v bounds, MR/Ogden signs, k/mu, density,
                                  # nested materials, bad inputs, CLI
```

纯标准库；示例为合成模型，无公司/患者数据。Built by sunyeung222 (clear-aligner production technician & independent researcher).
