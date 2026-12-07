# Day 14 — febio-log-extract

FEBio 求解日志 → 每步收敛/失败清单与结局判定 / FEBio solver log → per-step convergence, failure list and run verdict.

## 解决什么问题 / Problem

矫形鞋垫、矫治器有限元跑完，`.log` 文件几千行。扫参之后真正要回答的只有几件事：这个算例跑完了吗、跑到哪个时间步 t、哪一步挂的、为什么挂（negative jacobian / diverged / error termination）。手工翻日志慢，而且最危险的不是慢，是漏掉中间的失败步——拿一个没收敛的算例结果去写报告。本工具解析日志直接给判定：单文件给详细汇总，多文件给一张扫参总表，退出码可供脚本串联（全部正常才继续后处理）。

A FEBio log from an orthotic-insole or clear-aligner run is thousands of lines. After a parameter sweep the only questions that matter are: did this run finish, how far did it get (max t), and if it died, at which step and why? Scrolling by hand is slow, and the real risk is missing the failed step buried mid-log and writing up results from a run that never converged. This tool parses the log and prints the verdict — a detailed summary for one file, a sweep table for many, and an exit code scripts can branch on.

## 解析口径 / How it parses

识别（全部大小写不敏感）：步头 `==== time step 12 ====`、收敛行 `time step 12 converged at time 0.6`（或单独的 `CONVERGED`）、时间行 `Time = 0.5` 与 FEBio 的 `Nonlinear iteration status: time= 0.5`、迭代行 `iteration # 3`（计数；汇总行不算）、结局行 `NORMAL TERMINATION` / `ERROR TERMINATION`（FEBio 实际打印小写加等号分隔，同样识别）。失败标记：`negative jacobian`、`failed to converge`、`did not converge`、`not converged`、`diverged`、`maximum number of reformations`、`maximum number of iterations`、`*** ERROR`。每步失败摘录最多保留 5 条原文行（含行号），超出只报条数——negative jacobian 刷屏几百行也不会淹没汇总。

结局判定三档，口径写死在工具里：

- **COMPLETED**：有 normal termination 且没有未恢复的失败步。某步出现失败标记但后来收敛（求解器切步重试成功）记为 recovered 事件列出，不判失败；加 `--strict` 时这类也退出非零。
- **FAILED**：有 error termination，或有失败后未恢复的步——即使同时有 normal termination 也判 FAILED，失败步之后的结果不可信。步已发散但日志无结局行同样判 FAILED（死因明确），不冒充“被杀”。
- **INCOMPLETE**：无结局行且无失败步——被杀、崩溃或还在跑。明确警告不要把其结果当跑完用。

边界：空文件、二进制文件、无任何时间步的非 FEBio 文本直接报错（退出码 2），不输出空汇总装成功；但第一步之前就 error termination（材料/模型设置阶段挂掉）是真实信息，判 FAILED 并列出 setup 失败行。退出码：0 = 全部 COMPLETED；1 = 有 FAILED/INCOMPLETE（或 `--strict` 下有 recovered 事件）；2 = 有文件读不了/为空/非 FEBio 日志。批量时坏文件报 ERROR 行、其余照常汇总，取最差退出码。

## 输入 / Input

```bash
python3 febio_log_extract.py run.log                  # 单个算例
python3 febio_log_extract.py sweep_*.log              # 扫参批量总表
python3 febio_log_extract.py --json sweep_*.log       # 机器可读 JSON（每文件一个对象）
python3 febio_log_extract.py --strict run.log         # recovered 事件也算不通过
```

输入就是 FEBio 的 `.log` 文本文件本身，不需要预处理；只读，不改原文件。

## 输出 / Output

单文件：结局、总步数/收敛/失败/未知步数、达到的最大 t 与最后收敛 t、总迭代数、结局行、失败步清单（步号/t/行号/原因摘录）、recovered 事件、警告。批量：先一张总表（文件/结局/步数/收敛/失败/最大 t/迭代数），再对每个非干净通过的文件附详细块。`--json` 输出对象列表，含每步明细（步号、t、状态、迭代数、失败事件行号与摘录），坏文件为 `{"file": ..., "error": ...}` 对象。

## 真实使用示例 / Example

摩擦系数扫参四个算例跑完，一条命令看谁挂了（合成日志示例，输出为工具实跑结果）：

```bash
$ python3 febio_log_extract.py sweep_mu010.log sweep_mu020.log sweep_mu030.log sweep_mu040.log
FILE             OUTCOME     STEPS  CONV  FAIL  MAX_T  ITER
sweep_mu010.log  COMPLETED      20    20     0      1    60
sweep_mu020.log  FAILED         14    13     1    0.7    41
sweep_mu030.log  INCOMPLETE      9     8     0   0.45    26
sweep_mu040.log  COMPLETED      20    20     0  0.975    61

sweep_mu020.log: FAILED
  steps: 14 total, 13 converged, 1 failed, 0 unknown
  max time reached: t = 0.7 (last converged t = 0.65)
  total nonlinear iterations: 41
  termination: ERROR TERMINATION
  failed steps:
    step 14 (t = 0.7, line 129): Negative jacobian was detected at element 4821
    step 14 (t = 0.7, line 130): Maximum number of reformations reached
    step 14 (t = 0.7, line 132): ===== error termination =====
  WARNING: run failed — do not use its results as if the analysis had finished

sweep_mu030.log: INCOMPLETE
  steps: 9 total, 8 converged, 0 failed, 1 unknown
  max time reached: t = 0.45 (last converged t = 0.4)
  total nonlinear iterations: 26
  termination: none found
  WARNING: no termination line — run was killed, crashed, or is still running; do not use its results as if the analysis had finished

sweep_mu040.log: COMPLETED
  steps: 20 total, 20 converged, 0 failed, 0 unknown
  max time reached: t = 0.975 (last converged t = 0.975)
  total nonlinear iterations: 61
  termination: NORMAL TERMINATION
  recovered failure events (step later converged):
    step 6 (t = 0.275, line 56): Negative jacobian was detected at element 913
$ echo $?
1
```

一眼看清四件事：mu=0.10 干净跑满 t=1；mu=0.20 第 14 步 negative jacobian 挂掉，最后可信结果只到 t=0.65；mu=0.30 无结局行，是被杀或还在跑，结果不能用；mu=0.40 中间切步恢复过、最终跑完（最大 t=0.975 是切步留下的步长偏移，值得留意）。退出码 1，后处理脚本据此停下而不是把四个算例一锅烩。

## Test

```bash
python3 test_febio_log_extract.py   # 正常收敛多步/negative jacobian 失败+error termination/
                                    # 无结局行截断判 INCOMPLETE/切步恢复与 --strict/
                                    # Time=/CONVERGED 格式与 diverged/批量表与 JSON 字段/
                                    # 空文件·垃圾文本·二进制·缺失文件报错/setup 阶段失败
```

Pure Python 3 standard library. No dependencies.
