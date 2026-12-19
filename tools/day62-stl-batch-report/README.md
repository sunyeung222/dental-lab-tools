# Day 62 — stl-batch-report

STL 文件夹批量体检报告 / Batch STL health report for a whole folder of models.

## 解决什么问题 / Problem

Day 01 是单文件 STL 体检；生产现场一天进来的是一个文件夹几十个模型（矫治牙弓、手术导板、咬合板、义齿基托）。逐个开查看器找坏导出又慢又漏——最阴的是英寸单位导出（小 25.4 倍、看着像个小模型）、开口壳（切片后打印漏液/破面）、布尔运算留下的退化面。本工具一次扫完文件夹内全部 `.stl`（二进制+ASCII），逐文件报三角面数、包围盒、带符号体积、开放边/非流形边、退化面，给 PASS/WARN/FAIL 判定和具体原因，只有被标红的文件需要人眼看。只读，不改模型。

Day 01 inspects one STL; a production day brings a folder of dozens (aligner arches, surgical guides, splints, denture bases). Opening each in a viewer is slow and misses the quiet failures: an inch-unit export 25.4× too small, an open shell that slices into a leaking print, degenerate faces from a bad boolean. This tool scans every `.stl` in a folder (binary and ASCII), reports triangles, bounding box, signed volume, open/non-manifold edges and degenerate faces per file, and gives a PASS/WARN/FAIL verdict with reasons — only flagged files need human eyes. Read-only.

## 输入 / Input

一个含 `.stl` 的文件夹（`--recursive` 含子文件夹）。尺寸门限默认最长边 5–300 mm，可按器械调 `--min-mm/--max-mm`。

```bash
python3 stl_batch_report.py ./today-models
python3 stl_batch_report.py ./today-models --recursive --csv-out report.csv
python3 stl_batch_report.py ./guides --min-mm 20 --max-mm 150
```

## 输出 / Output

- 逐文件一行：判定、面数、包围盒、体积、开放/非流形边、退化面；FAIL/WARN 附原因行（英寸嫌疑附 ×25.4 换算值）。
- 判定口径：FAIL=尺寸越界/开放边/非流形边/文件损坏；WARN=负体积（法向翻转嫌疑）/退化面；其余 PASS。
- `--csv-out` 另存逐文件表进质检记录；退出码有 FAIL 为 1、全过为 0、文件夹不存在/无 STL 为 2，可接打印前拦截脚本。

## 真实使用示例 / Example

合成示例文件夹（1 个正常、1 个英寸单位滑移、1 个开口壳）：

```bash
$ python3 stl_batch_report.py ./stldemo
[PASS] arch_upper.stl: 12 tris, bbox 60.0 x 50.0 x 18.0 mm, volume 54000.0 mm3, open 0, non-manifold 0, degenerate 0
[FAIL] inch_slip.stl: 12 tris, bbox 2.4 x 2.0 x 0.7 mm, volume 3.4 mm3, open 0, non-manifold 0, degenerate 0
       longest side 2.40 mm < 5 mm (inch-unit export? x25.4 would be 61.0 mm)
[FAIL] open_shell.stl: 10 tris, bbox 50.0 x 40.0 x 12.0 mm, volume 16000.0 mm3, open 4, non-manifold 0, degenerate 0
       4 open edges (shell not watertight)
overall: 3 file(s); PASS 1 / WARN 0 / FAIL 2
```

处置照单：arch_upper 直接排版打印；inch_slip ×25.4 后 61.0 mm 正是牙弓量级——回设计端按 mm 重新导出，不许在切片软件里盲目缩放；open_shell 回 CAD 补面/修复后再进队列。

## 自测 / Self-test

```bash
python3 test_stl_batch_report.py   # 11 checks: binary+ASCII parse, watertight
                                   # volume, open-shell/inch-slip/flipped
                                   # verdicts, broken file, CLI exit codes, csv-out
```

纯标准库；示例为合成几何，无公司/患者数据。Built by sunyeung222.
