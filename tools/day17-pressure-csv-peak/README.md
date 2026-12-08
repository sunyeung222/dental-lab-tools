# Day 17 — pressure-csv-peak

足底压力时序 CSV → 分区峰值/均值/压力-时间积分汇总 / Plantar pressure time-series CSV → per-zone peak, mean and pressure-time integral.

## 解决什么问题 / Problem

鞋内压力传感器或压力垫导出的是逐帧数据：一行一帧、一列一个分区（后跟/中足/前掌/足趾），一个步态周期几百行。鞋垫设计要回答的却是分区问题：哪里峰值最高、高压持续多久、累积载荷（压力-时间积分 PTI）多大——这决定减压区开在哪、材料硬度怎么分区。手工在表格里拉 MAX/AVERAGE 既慢，口径还漂移（均值算不算未接触帧？PTI 用什么积分？），两次测量没法比。本工具用一套固定、写明的口径一次算清，并对峰值超过筛查阈值（默认 200 kPa，可调）的分区打 FLAG。

In-shoe sensors and pressure mats export frame-by-frame data: one row per frame, one column per zone (heel/midfoot/forefoot/toes), hundreds of rows per gait cycle. The insole design question is zonal: where does pressure peak, how long does it stay high, and what is the cumulative load (pressure-time integral, PTI)? That decides where relief goes and how stiffness is zoned. Hand-built MAX/AVERAGE formulas drift in convention (does the mean include unloaded frames? how is PTI integrated?), so measurements are never comparable. This tool applies one fixed, documented method and flags zones whose peak exceeds a configurable screening threshold (default 200 kPa).

## 口径 / Method

- 每区输出：峰值 kPa 及峰值时刻、全帧均值、受载帧均值（>10 kPa 的帧）、PTI（梯形积分，kPa·s）、接触占比（>10 kPa 帧占比）、超阈帧占比。
- 200 kPa 是文献中常用的足底溃疡风险筛查参考值，**只是筛查提示、不是临床限值**；`--threshold` 可换。峰值恰等于阈值不打 FLAG，严格大于才打。
- 无 `time_s` 列时可用 `--fps` 给帧率算 PTI/时长；两者都没有时 PTI 显示 `-`，其余照常。
- 坏行（缺值/非数字/NaN/负压/时间倒退）跳过并报告行号，绝不静默吞；空文件、无压力列直接报错。
- 本工具只做载荷汇总，不是诊断结论；矫正处方由临床另行决定。

## 输入 / Input

```bash
python3 pressure_csv_peak.py pressure.csv                  # 基本分析
python3 pressure_csv_peak.py pressure.csv --threshold 250  # 换筛查阈值
python3 pressure_csv_peak.py frames.csv --fps 50           # 无时间列时给帧率
python3 pressure_csv_peak.py pressure.csv --out summary.csv --json
python3 pressure_csv_peak.py --template --out pressure.csv # 合成示例输入
```

输入 CSV：可选 `time_s` 列 + 每区一列 kPa（如 `heel_kpa,midfoot_kpa,forefoot_kpa,toes_kpa`，列名任意、除时间列外都按分区处理）。

## 输出 / Output

每区一行汇总表（峰值/峰值时刻/均值/受载均值/PTI/接触%/超阈%），超阈分区打 FLAG 并给出超阈帧占比；`--out` 导出每区一行的汇总 CSV 贴进设计记录，`--json` 输出同等内容。

## 真实使用示例 / Example

```bash
$ python3 pressure_csv_peak.py --template --out pressure.csv
template written to pressure.csv (101 synthetic frames at 50 Hz, columns: time_s,heel_kpa,midfoot_kpa,forefoot_kpa,toes_kpa; forefoot peak > 200 kPa so the FLAG shows)
$ python3 pressure_csv_peak.py pressure.csv --out summary.csv
frames: 101, duration: 2.0 s
screening threshold: 200 kPa peak (configurable, screening only — not a clinical limit)
zone                peak   peak@t    mean  mean>10      PTI  contact%   >thr%
heel_kpa           285.0    0.36s    68.5    156.3    137.7      43.6    16.8  FLAG
midfoot_kpa         65.0    0.90s    28.8     40.2     58.2      68.3     0.0
forefoot_kpa       342.0    1.56s   105.7    186.6    212.8      56.4    26.7  FLAG
toes_kpa           168.0    1.80s    30.2    104.0     60.2      28.7     0.0
FLAG: heel_kpa peak 285.0 kPa exceeds 200 kPa screening threshold (16.8% of frames above) — prioritise offloading/relief for this zone
FLAG: forefoot_kpa peak 342.0 kPa exceeds 200 kPa screening threshold (26.7% of frames above) — prioritise offloading/relief for this zone
summary written to summary.csv
```

示例里前掌峰值 342 kPa、PTI 212.8 kPa·s 都是全足最高且 26.7% 的帧超阈，后跟峰值也超阈但 PTI 明显更低：减压优先级是前掌第一、后跟第二，中足和足趾不用动。峰值时刻（后跟 0.36 s → 前掌 1.56 s → 足趾 1.80 s）也验证了载荷从跟到趾的正常转移顺序。模板为合成数据（50 Hz、2 s 支撑相），非患者数据。

## Test

```bash
python3 test_pressure_csv_peak.py  # 手算核对峰值/均值/梯形 PTI/接触占比、峰值=阈值不 FLAG、
                                   # --fps 与无时间两种口径、4 类坏行跳过计数、
                                   # 空文件/无压力列/坏阈值拒绝、模板往返与峰值时序、汇总 CSV、--help
```

Pure Python 3 standard library. No dependencies.
