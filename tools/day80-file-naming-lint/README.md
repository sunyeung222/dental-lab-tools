# Day 80 — file-naming-lint / 文件夹命名规范全量检查

## What problem it solves / 解决什么问题

Case folders rot quietly: `CASE-102 lower final.STL`,
`病例103上颌.stl`, `upper (1).stl`, `upper.stl.stl`. Spaces and
non-ASCII names get mangled by slicers, laser-marking software and
zip archives; `final`/copy markers make it impossible to say which
file was released; names differing only by case collide on Windows
shares. In a batch-of-one device line that is a traceability defect,
not tidiness. This tool scans a folder recursively and reports every
violation with a stable code. **Read-only — it never renames**;
renaming released device files is a controlled change, not a script's
decision.

病例文件夹是悄悄烂掉的：`CASE-102 lower final.STL`、`病例103上颌.stl`、
`upper (1).stl`、`upper.stl.stl`。空格与中文名会被切片、激光打标
软件和压缩包弄坏；`final`/副本标记让"哪份是放行版"说不清；仅大小写
不同的名字在 Windows 共享上直接撞车。单件定制器械线里这是追溯缺陷，
不是整洁问题。本工具递归扫描并以稳定代码逐项报告。**只读、绝不改名**
——放行文件改名是受控变更，不是脚本能决定的。

## Checks / 检查项

`SPACE` · `NON-ASCII` · `TRAILING-SPACE-OR-DOT` · `UPPERCASE-EXT` ·
`DOUBLE-EXT` · `COPY-MARKER`（`(1)`/副本/copy/备份）·
`VERSION-CHAOS`（final/最终/定稿/latest）· `TOO-LONG`（默认 >80 字符）·
`WINDOWS-RESERVED`（CON/PRN/COM1…）· `RISKY-CHAR`（`#%&{}<>*?$!'":@+`=|`
等）· `CASE-ONLY-DUPLICATE` / `DUPLICATE-BASENAME`，plus optional
`PATTERN-MISMATCH`（`--pattern` 全名正则）and `MISSING-TOKEN`
（`--require-token`，如日期戳 `\d{8}`）。

Default extensions: `stl,3mf,obj,ply,csv,pdf,docx,xlsx`
(`--ext all` checks everything). / 默认查牙科常用扩展名，
`--ext all` 全查。

## Usage / 用法

```bash
python3 file_naming_lint.py /path/to/cases --strict
python3 file_naming_lint.py /path/to/cases \
    --pattern 'CASE-\d{6}_(upper|lower)_v\d+\.stl'
```

```
CASE-000102 lower final.STL
    SPACE, UPPERCASE-EXT, VERSION-CHAOS
病例000103上颌.stl
    NON-ASCII
sub/case-000106_upper.stl
    CASE-ONLY-DUPLICATE

7 file(s) checked, 1 clean, 9 finding(s)
by code: CASE-ONLY-DUPLICATE=2, COPY-MARKER=1, DOUBLE-EXT=1, ...
```

Real use: run it on the case archive before an audit, on incoming
scan folders before design starts, and with `--strict` in a nightly
check so new violations surface the next morning. Pair with
batch-rename-stl (Day 03) for the actual controlled renaming.
真实用法：审核前扫病例归档、设计前扫新进扫描文件夹、夜间
`--strict` 定时查让新违规次日可见。实际改名配合 Day 03
batch-rename-stl 走受控流程。

## Self-test / 自测

```bash
python3 test_file_naming_lint.py   # PASS file-naming-lint
```

Covers a dirty case folder (all main codes), pattern mode, extension
filter, a clean folder under `--strict`, and a missing folder.
覆盖脏文件夹全部主代码、pattern 模式、扩展名过滤、干净文件夹
strict 与不存在目录。

MIT. Synthetic example data only; no company or patient data.
