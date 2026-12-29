# dental-lab-tools v1.0.0 — release notes / 发布说明

91 small command-line tools for 3D-printed medical-device production, built one batch at a time from a clear-aligner production floor: anatomical models, surgical guides, post-op braces, orthotic insoles, implants, dental devices (fixed/removable prosthetics, orthodontics, implantology), sutures, and the production, post-processing and quality-control work around them.

共 91 个小工具，源于隐形矫治器生产一线，覆盖术前解剖模型、手术导板、术后支具、矫形鞋垫、植入物、齿科器械（固定义齿/活动义齿/正畸/种植）、手术缝合线，及其生产、后处理与质检。

## Coverage / 覆盖面

| work area | tools |
|---|---|
| STL & mesh / STL 与网格 | 15 |
| Thermoforming & aligner / 热成型与矫治器 | 9 |
| Insole & biomechanics / 鞋垫与生物力学 | 15 |
| Dental & surgical devices / 齿科与外科器械 | 5 |
| Repo meta-tools / 仓库元工具 | 8 |
| QMS & production / 质量体系与生产 | 39 |

## Ground rules every tool follows / 每件工具的规矩

- Pure Python standard library; `python3 <tool>.py --help` always works, most tools take `--sample` for a synthetic demo.
- Bilingual README (problem / input / output / real example) and a self-test on realistic synthetic data, including at least one edge or failure case.
- Synthetic or public example data only. No company data, no patient data, no credentials — ever.
- Screening estimates say so; nothing here replaces validated process parameters or clinical judgement.

## Verify it yourself / 自己验

```bash
python3 tools/day87-repo-health-check/repo_health_check.py   # every self-test
python3 tools/day90-final-index/final_index.py --check        # dirs vs index vs roadmap
python3 tools/day91-final-release/final_release.py --check    # this release audit
```

Start at [INDEX.md](INDEX.md) (by work area) or [QUICKSTART.md](QUICKSTART.md) (run commands). Licence: MIT (see LICENSE).

## Audit result / 审计结果

All 91 planned tools present and ticked done; every tool has README, main script, self-test and index row. 计划内工具全部建成并勾选；每件均有 README、主程序、自测与索引行。
