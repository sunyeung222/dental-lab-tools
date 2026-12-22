# Day 70 — febio-result-compare

两次 FEBio 结果日志对比摘要 / Compare two FEBio logs, baseline vs new, and flag regressions.

## 解决什么问题 / Problem

改了网格、材料卡、接触定义或求解器版本之后，真正的问题不是"这份 5000 行 log 说了什么"，而是"原来能跑通的算例被我改坏没有"。两份 log 肉眼对比最容易漏掉三类退化：新算例只跑到 t=0.7 就死了（基线到 1.0）、迭代次数翻三倍（濒临发散）、多了基线没有的负雅可比回退。本工具用同一套解析规则（同 day14）把两份 log 并排成表并给出可脚本分支的判定。

After changing a mesh, material card, contact definition or solver version, the question is not "what does this 5,000-line log say" but "did my change break the run that used to work?" Eyeballing two logs misses the classic regressions: died at t=0.7 instead of 1.0, 3x the iterations (nearly diverging), negative-jacobian cutbacks the baseline never had. This tool parses both logs with the same rules (as day14) and prints a side-by-side table plus a branchable verdict.

## 输入 / Input

两份 FEBio `.log`：基线（原来能跑的）与新算例。阈值可调：`--iter-pct`（迭代增幅 %，默认 50）、`--time-tol`、`--strict`（新增失败事件也算退化）。

## 输出 / Output

并排表（verdict / 收敛步数 / 到达最大 t / 总迭代 / 失败事件）+ `OK` 或 `REGRESSION: 原因`。退出码：0 无退化、1 退化、2 输入错误（空/无时间步）。

## 真实使用示例 / Example

```bash
$ python3 febio_result_compare.py baseline.log new.log
metric                 baseline          new
verdict               COMPLETED       FAILED
converged                    10            6
max_t                         1          0.6
iterations                   30           21
failure_events                0            1
new failed step(s): [7]
REGRESSION: verdict COMPLETED -> FAILED; max time reached 1 -> 0.6
```

改完材料卡先拿基线算例对一遍，REGRESSION 就别批量开跑扫参——先查改动。

## 自测 / Self-test

```bash
python3 test_febio_result_compare.py   # identical OK, verdict/time regression,
                                       # iteration blow-up + threshold, recovered
                                       # cutback note vs --strict, empty/missing, --help
```

纯标准库；示例为合成数据，无公司/患者数据。Built by sunyeung222.
