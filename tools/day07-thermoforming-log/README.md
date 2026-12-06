# Day 07 — thermoforming-log

热成型参数日志 / Thermoforming parameter log.

## 解决什么问题 / Problem

每张矫治器膜片都要在打印模型上热成型，成型效果取决于整套配方：机台、膜片类型与厚度、加热温度、加热/加压/冷却时间。某批出来发雾、成型不足、贴合松，第一问永远是“当时跑的什么参数？”纸质记录容易丢，一条命令记一行，批量记录链就不断，出了问题能追溯、能进 CAPA。

Every aligner sheet is thermoformed over a printed model, and the result depends on the exact recipe — machine, film type and thickness, heating temperature, heating / pressure / cooling time. When a batch comes out cloudy, under-formed or loose, the first question is always "what parameters did we run?". One command logs one batch row, keeping the traceability chain intact for the batch record and CAPA investigations.

## 输入 / Input

机台、膜片、温度、时间、操作者、病例编号（逗号分隔或病例 CSV）：

```bash
python3 thermoforming_log.py --machine PRESS-01 --film PETG --thickness 0.75 \
    --temp 165 --heat-time 30 --pressure-time 15 --cooling-time 20 \
    --operator "sunyeung222" --cases U2026120401,U2026120402 --out log-2026-12-04.csv
```

## 输出 / Output

CSV 批量记录：日期、机台、膜片、厚度、温度、加热/加压/冷却时间、操作者、病例编号、病例数、结果（OK / REWORK / SCRAP）、备注。工具按内置膜片参考表核对配方，超范围只警告、不拦截（记录本身必须留下）；参考范围是常用膜片的起始值，生产前务必以膜片供应商数据表和机台手册为准。`--append` 向已有日志追加；不加 `--append` 时拒绝覆盖已有文件；重复病例编号直接拒绝。

One CSV row per batch: date, machine, film, thickness, temperature, heat/pressure/cooling times, operator, case IDs, case count, result, notes. The recipe is checked against a built-in film reference table; out-of-range values warn but still log (the record must exist). Ranges are starting points — verify against the film supplier's datasheet and the machine manual. `--append` adds to an existing log; without it, overwriting is refused; duplicate case IDs are rejected.

```bash
python3 thermoforming_log.py --template --out template.csv   # 空白日志模板
python3 thermoforming_log.py --list-films                    # 膜片参考表
```

## 真实使用示例 / Example

```bash
$ python3 thermoforming_log.py --machine PRESS-01 --film PETG --thickness 0.75 \
    --temp 165 --heat-time 30 --pressure-time 15 --cooling-time 20 \
    --operator "sunyeung222" --cases U2026120401,U2026120402 --out log-2026-12-04.csv
logged 2 case(s) to log-2026-12-04.csv: PRESS-01 / PETG 0.75 mm @ 165 °C,
heat 30 s, pressure 15 s, cooling 20 s — OK

$ python3 thermoforming_log.py --machine PRESS-01 --film PETG --thickness 0.75 \
    --temp 230 --heat-time 30 --pressure-time 15 --cooling-time 20 \
    --operator "sunyeung222" --cases U2026120403 --out log-2026-12-04.csv --append
logged 1 case(s) to log-2026-12-04.csv: ...
  WARNING: temperature 230 °C outside reference 150–190 °C for PETG
  (reference ranges only — confirm against the film supplier's datasheet)
```

## Test

```bash
python3 test_thermoforming_log.py   # 正常成批/超温警告仍记录/重复病例拒绝/未知膜片拒绝/模板与膜片表/追加与防覆盖/缺参数用例
```

Pure Python 3 standard library. No dependencies.
