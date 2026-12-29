# day91 final-release — v1.0.0 收官审计与发布说明 / Final release audit & notes

## 解决什么问题 / Problem
版本号是一个声明："这套东西齐了、能跑"。本工具不许凭感觉发版：先审计全仓——计划内工具是否全建成、每件是否带 README/主程序/自测、是否都在根索引里、ROADMAP 是否全勾——审计干净才生成 `RELEASE-v1.0.0.md`（覆盖面分领域计数、每件工具的规矩、自己验的三条命令、数据政策、MIT 许可）。审计有问题时发布说明里直接印 NOT READY 和问题清单，`--check` 退出码 1 拦下发版。

A version number claims "complete and working". This tool audits first and only then writes the release notes; over an incomplete repo the notes print NOT READY with every problem named.

## 输入 / Input
- 仓库根目录（默认脚本上两级，`--root` 可改）；`--version` 默认 `v1.0.0`。

## 输出 / Output
- `<root>/RELEASE-v1.0.0.md` 发布说明（中英双语，匿名口径）。
- `--check`：只审计，有问题退出码 1。

## 真实使用示例 / Example
```bash
python3 tools/day91-final-release/final_release.py --check
# audit: 91 tools, 91 planned, 0 problems

python3 tools/day91-final-release/final_release.py
# wrote .../RELEASE-v1.0.0.md (91 tools, 0 problems)

python3 tools/day91-final-release/final_release.py --sample
```

## 自测 / Self-test
```bash
python3 tools/day91-final-release/test_final_release.py
```
合成完整仓（审计零问题、说明含版本/覆盖表/验仓命令、CLI 写文件成功）+ 合成残缺仓（缺 README/自测/索引行、计划未建四类问题点名、说明印 NOT READY、退出码 1）。纯标准库，示例全合成。
