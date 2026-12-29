# Final index / 最终索引

91 command-line tools for 3D-printed medical-device production (clear aligners, dental models, surgical guides, braces, orthotic insoles, implants, sutures) and its quality system. Pure Python standard library, synthetic example data only. Start with [QUICKSTART.md](QUICKSTART.md) for run commands, or pick by work area below.

共 91 个命令行工具，服务 3D 打印医疗器械生产（隐形矫治器、牙科模型、手术导板、支具、矫形鞋垫、植入物、缝合线）及其质量体系。纯 Python 标准库，仅合成示例数据。先看 QUICKSTART.md 学跑法，或按下方工作领域选工具。

## By work area / 按工作领域

- STL & mesh / STL 与网格: 15 tools
- Thermoforming & aligner / 热成型与矫治器: 9 tools
- Insole & biomechanics / 鞋垫与生物力学: 15 tools
- Dental & surgical devices / 齿科与外科器械: 5 tools
- Repo meta-tools / 仓库元工具: 8 tools
- QMS & production / 质量体系与生产: 39 tools

## STL & mesh / STL 与网格 (15)

| # | tool | what it does |
|---|---|---|
| 01 | [day01-stl-inspect](tools/day01-stl-inspect/) | Read-only STL health check: triangles, bounding box, volume, watertightness |
| 02 | [day02-stl-thickness-sampler](tools/day02-stl-thickness-sampler/) | Thickness statistics from a point-measurement CSV: mean, range, out-of-tolerance points |
| 03 | [day03-batch-rename-stl](tools/day03-batch-rename-stl/) | Batch-rename STL files to the production naming rule (dry run by default) |
| 04 | [day04-stl-split-check](tools/day04-stl-split-check/) | Multi-solid / isolated-shell check: per-shell triangles, size, volume, dust flags |
| 05 | [day05-model-nesting-grid](tools/day05-model-nesting-grid/) | Build-platform nesting estimate: how many footprints fit, utilization, placement grid |
| 06 | [day06-stl-repair-report](tools/day06-stl-repair-report/) | Read-only pre-repair report: degenerate/duplicate/flipped faces, open & non-manifold edges |
| 15 | [day15-febio-mesh-stats](tools/day15-febio-mesh-stats/) | FEBio .feb pre-flight: nodes/elements per set, material bindings, orphan & dangling references |
| 18 | [day18-gcode-print-time](tools/day18-gcode-print-time/) | FDM G-code -> extrusion/travel time, layers, filament length/weight, footprint (lower-bound estimate) |
| 31 | [day31-stl-scale-check](tools/day31-stl-scale-check/) | STL bounding box vs target size: per-axis deviation, PASS/WARN/FAIL, 25.4x/10x/110% scale-error diagnosis |
| 32 | [day32-stl-z-height-slice](tools/day32-stl-z-height-slice/) | STL Z-slice profile: per-layer area, area jumps, empty layers, resin print-time estimate |
| 33 | [day33-mesh-edge-audit](tools/day33-mesh-edge-audit/) | Mesh quality audit: edge-length distribution, micro/long edges, slivers, manifoldness |
| 50 | [day50-stl-printability-batch](tools/day50-stl-printability-batch/) | Batch dental-STL printability verdict: watertightness, flipped normals, inch/mm size trap, wall-thickness estimate, overhang, dust shells |
| 62 | [day62-stl-batch-report](tools/day62-stl-batch-report/) | Folder-wide STL health report: bbox/volume/open & non-manifold edges/degenerate faces, PASS/WARN/FAIL with reasons, inch-slip hint |
| 63 | [day63-nesting-report-pdf](tools/day63-nesting-report-pdf/) | Nesting utilisation report (Markdown): per-job footprint vs platform, overfull/oversize/duplicate/low-utilisation flags |
| 67 | [day67-support-volume-est](tools/day67-support-volume-est/) | STL overhang -> support resin estimate: projected area x mean height x fill, contact points, grams & cost (screening, not a slicer) |

## Thermoforming & aligner / 热成型与矫治器 (9)

| # | tool | what it does |
|---|---|---|
| 07 | [day07-thermoforming-log](tools/day07-thermoforming-log/) | Thermoforming batch log: machine/film/temperature/times/cases, with recipe range check |
| 08 | [day08-film-shrink-calc](tools/day08-film-shrink-calc/) | Thermoforming film draw ratio & local thinning estimate (screening approximation) |
| 09 | [day09-postcure-timer](tools/day09-postcure-timer/) | Post-cure batch timer & due list: CURING / READY / OVERDUE |
| 34 | [day34-aligner-stage-plan](tools/day34-aligner-stage-plan/) | Aligner stage-plan CSV validator: stage sequence, FDI attachments, IPR, wear days |
| 35 | [day35-thermo-cycle-count](tools/day35-thermo-cycle-count/) | Thermoforming daily report: cycles, yield, film sheets by type, scrap Pareto, utilisation |
| 37 | [day37-polish-time-est](tools/day37-polish-time-est/) | Polishing time estimate: edge perimeter x attachments x finish grade vs shift capacity / overflow |
| 64 | [day64-thermoform-qc-join](tools/day64-thermoform-qc-join/) | Thermoforming log x thickness QC join by model_id: mean/min/thinning vs nominal film, floor flags, both orphan kinds |
| 65 | [day65-aligner-tray-map](tools/day65-aligner-tray-map/) | Aligner tray slot map: stage-completeness check (gaps/duplicates/over-total), tray+slot assignment, tick-off grid |
| 82 | [day82-forming-record-search](tools/day82-forming-record-search/) | Thermoforming history search across log CSVs: id-normalised case lookup, date/machine/film filters, hit summary with temp/heat ranges |

## Insole & biomechanics / 鞋垫与生物力学 (15)

| # | tool | what it does |
|---|---|---|
| 13 | [day13-insole-size-grid](tools/day13-insole-size-grid/) | Foot length / EU / Mondopoint -> insole length, blank dimensions, grading table, asymmetry flag |
| 14 | [day14-febio-log-extract](tools/day14-febio-log-extract/) | FEBio .log verdict: converged/failed steps, max t, COMPLETED/FAILED/INCOMPLETE, batch sweep table |
| 16 | [day16-plantar-zone-map](tools/day16-plantar-zone-map/) | Plantar point cloud -> heel/midfoot/forefoot/toe shares, pressure shares, left-right asymmetry FLAG |
| 17 | [day17-pressure-csv-peak](tools/day17-pressure-csv-peak/) | Plantar pressure time series -> per-zone peak/mean/PTI, frames above screening threshold, FLAG |
| 39 | [day39-febio-mat-check](tools/day39-febio-mat-check/) | FEBio material sanity check: E/v/density ranges, Mooney-Rivlin & Ogden sign stability, derived mu/K, Pa-vs-MPa slip detection |
| 40 | [day40-febio-bc-summary](tools/day40-febio-bc-summary/) | FEBio BC/load/contact summary with dangling node-set, surface and load-curve reference checks |
| 41 | [day41-insole-thickness-map](tools/day41-insole-thickness-map/) | Insole zone-thickness table -> heatmap CSV (L/R, 0-1 normalised) + thin/thick/step/asymmetry checks |
| 42 | [day42-foot-scan-bbox](tools/day42-foot-scan-bbox/) | Foot-scan point cloud -> robust bounding box, inch/rotated-axis traps, insole blank size with trim margins |
| 43 | [day43-pressure-asymmetry](tools/day43-pressure-asymmetry/) | Left/right plantar pressure -> per-zone asymmetry index, load share, screening flags (relative, not absolute, gaps) |
| 44 | [day44-gait-cycle-split](tools/day44-gait-cycle-split/) | Plantar-pressure time series -> gait cycles peak-to-peak: duration, cadence, peak, impulse, stance fraction, CV% |
| 68 | [day68-insole-order-check](tools/day68-insole-order-check/) | Insole order check before design: cm/mm slip, size-vs-length, thickness taper, material hardness band, pair completeness, READY/HOLD |
| 69 | [day69-febio-run-plan](tools/day69-febio-run-plan/) | FEBio sweep run plan: grid expansion with cap refusal, per-run .feb/.log names + commands, template placeholder check, wall-time estimate |
| 70 | [day70-febio-result-compare](tools/day70-febio-result-compare/) | Two FEBio logs baseline vs new: verdict/time-reached/iteration regression flags with branchable exit code |
| 71 | [day71-plantar-report](tools/day71-plantar-report/) | One-page Markdown plantar-pressure report: both feet per zone, asymmetry, peak screening flags, data gaps named not zero-filled |
| 81 | [day81-brace-size-grid](tools/day81-brace-size-grid/) | Post-op brace sizing from limb circumference: XS-XXL bands, print scale vs base model, between-sizes/unit-slip/asymmetry flags |

## Dental & surgical devices / 齿科与外科器械 (5)

| # | tool | what it does |
|---|---|---|
| 57 | [day57-guide-design-check](tools/day57-guide-design-check/) | Surgical-guide design check: sleeve-drill clearance, sleeve height, guide thickness, FDI sites, retention |
| 59 | [day59-denture-base-thickness](tools/day59-denture-base-thickness/) | Denture-base thickness points per case/arch: mean/min/max/SD, thinnest point, thin/thick flags |
| 60 | [day60-implant-spec-matrix](tools/day60-implant-spec-matrix/) | Implant fixture diameter x length matrix per system/platform: holes, duplicate ledger rows, out/low stock, expired lots |
| 83 | [day83-suture-spec-table](tools/day83-suture-spec-table/) | Suture USP/metric/diameter lookup (incl. metric-2.5 gap) + inventory label-mismatch and expiry check |
| 84 | [day84-preop-model-check](tools/day84-preop-model-check/) | Pre-op anatomical model pre-print check: scale deviation vs tolerance, inch/cm unit-slip named, left/right label and hollow-wall flags |

## Repo meta-tools / 仓库元工具 (8)

| # | tool | what it does |
|---|---|---|
| 20 | [day20-doc-control-index](tools/day20-doc-control-index/) | Controlled-document register -> validated current index, duplicate/future-effective/review-due warnings |
| 30 | [day30-tools-index-gen](tools/day30-tools-index-gen/) | Tool index generator & checker: scan tools/ tree, build Markdown index from READMEs, flag missing/stale rows |
| 61 | [day61-mid-release-pack](tools/day61-mid-release-pack/) | Release-pack audit: completeness, day gaps/duplicates, root-index match, unfinished-marker & hard-coded-path scan, manifest |
| 87 | [day87-repo-health-check](tools/day87-repo-health-check/) | Whole-repo self-test runner: discovers tools/day*/test_*.py, PASS/FAIL/TIMEOUT/MISSING-TEST table, exit 1 gates a release |
| 88 | [day88-demo-data-gen](tools/day88-demo-data-gen/) | Deterministic synthetic demo dataset (forming/thickness/lots/jobs CSV + arch STL + manifest) with planted anomalies, feeds day64/day85/day86 |
| 89 | [day89-quick-start-pack](tools/day89-quick-start-pack/) | One-page QUICKSTART.md generator: tools grouped by work area with run commands; --check verifies README/main/test/index completeness |
| 90 | [day90-final-index](tools/day90-final-index/) | Final categorised INDEX.md generator + three-way reconciliation (dirs vs README rows vs ROADMAP), --check gates a release |
| 91 | [day91-final-release](tools/day91-final-release/) | v1.0.0 release audit + notes generator: refuses readiness over an incomplete repo, coverage by work area, verify-it-yourself commands |

## QMS & production / 质量体系与生产 (39)

| # | tool | what it does |
|---|---|---|
| 10 | [day10-resin-batch-trace](tools/day10-resin-batch-trace/) | Resin batch traceability: lots, usage per job/model, expiry & low-stock flags |
| 11 | [day11-laser-mark-text](tools/day11-laser-mark-text/) | Laser-mark text with check character: device/date/seq/arch/stage, batch marks, read-back verification |
| 12 | [day12-qc-sampling-plan](tools/day12-qc-sampling-plan/) | AQL single-sampling plans (normal inspection): code letter, n, Ac/Re, verdicts, batch CSV |
| 19 | [day19-capa-tracker](tools/day19-capa-tracker/) | CAPA register CSV -> overdue/due-soon/effectiveness action list, aging buckets, data-quality warnings |
| 21 | [day21-training-matrix](tools/day21-training-matrix/) | Training matrix -> overdue/due-soon/failed training and role-requirement gaps |
| 22 | [day22-batch-record-pack](tools/day22-batch-record-pack/) | Batch-record cover/index page from device templates (aligner/guide/insole/denture/splint/model) or custom steps CSV |
| 23 | [day23-supplier-score](tools/day23-supplier-score/) | Medical printing-material supplier scorecard: licence gate (expired = disqualified), delivery/quality/price weighting |
| 24 | [day24-calibration-due](tools/day24-calibration-due/) | Measuring-equipment register -> overdue (stop-use) / due-soon / OK list, missing-certificate warnings |
| 25 | [day25-sop-word-count](tools/day25-sop-word-count/) | SOP check: CJK+Latin word count, clause gaps/duplicates/orphans, required sections, placeholders |
| 26 | [day26-case-id-checkdigit](tools/day26-case-id-checkdigit/) | Case IDs with Luhn mod-36 check character: issue batches, verify hand-copied IDs / CSV column, duplicate flag |
| 27 | [day27-tray-label-gen](tools/day27-tray-label-gen/) | Work-order CSV -> validated tray labels: rush-first sort, OVERDUE marks, duplicate-tray rejection, checkbox steps |
| 28 | [day28-postprocess-flow-card](tools/day28-postprocess-flow-card/) | Device x material post-processing flow card: hold points, forbidden ops, unsafe-combination refusal, cure-batch math |
| 29 | [day29-material-usage-est](tools/day29-material-usage-est/) | Resin / thermoforming-film usage per part: bounding box x fill + supports + waste, film grid nesting & trim waste |
| 36 | [day36-disinfect-log](tools/day36-disinfect-log/) | Cleaning/disinfection log: numbered blank sheet + checker (agent/concentration/contact/operator, SOP minimums) |
| 38 | [day38-package-checklist](tools/day38-package-checklist/) | Packaging checklist + stage-completeness check: duplicate/missing stages, label mismatch, HOLD/READY per order |
| 45 | [day45-csv-unit-convert](tools/day45-csv-unit-convert/) | QC CSV unit conversion by column (mil/mm/inch, psi/kPa, lbf/N): header rename, exact factors, cross-dimension refusal |
| 46 | [day46-deviation-cap-chart](tools/day46-deviation-cap-chart/) | Deviation measurements -> Cp/Cpk + spec-marked histogram, OOS rate, small-n and zero-variance honesty guards |
| 47 | [day47-complaint-log-class](tools/day47-complaint-log-class/) | Complaint log: bilingual keyword auto-classification, category/device/month counts, overdue-by-severity, vigilance-screen flags |
| 48 | [day48-risk-matrix-gen](tools/day48-risk-matrix-gen/) | 5x5 severity x probability risk matrix (ISO 14971 practice): initial vs residual zones, ALARP/unacceptable list, missing-control flags |
| 49 | [day49-audit-finding-tracker](tools/day49-audit-finding-tracker/) | Audit findings: open by grade/process/clause/owner, aging, overdue & due-soon, open majors, closed-without-evidence flags |
| 51 | [day51-change-control-log](tools/day51-change-control-log/) | Change-control ledger: open by status/category/risk, overdue implementation & effectiveness checks, high-risk-without-validation and fake-closure flags, next CC number |
| 52 | [day52-equipment-maint-due](tools/day52-equipment-maint-due/) | Equipment maintenance due list: last-service + interval (or ledger override), overdue/due-soon sorted by urgency, idle/retired excluded, ledger-error warnings |
| 53 | [day53-resin-temp-log](tools/day53-resin-temp-log/) | Resin storage temperature log: per-unit min/mean/max, out-of-range excursions merged into episodes with peak deviation & batches, logging-gap flags |
| 54 | [day54-workorder-merge](tools/day54-workorder-merge/) | Work-order CSV merge by id: exact dupes dropped, conflicting same-id rows held out with differing fields named, never silently overwritten |
| 55 | [day55-barcode-text-verify](tools/day55-barcode-text-verify/) | Pre-print barcode label check: Code 39/128 charset, EAN-13/UPC-A/ITF-14 check digits with corrections, duplicate-text alarm |
| 56 | [day56-date-shift-calc](tools/day56-date-shift-calc/) | Batch production/expiry dates: days/months (month-end clamped, leap-safe)/business days with holidays, EXPIRED/DUE-SOON flags |
| 58 | [day58-workorder-priority](tools/day58-workorder-priority/) | Work-order priority queue: overdue/rush/due-date/stage scoring, today's list vs shift capacity |
| 66 | [day66-print-failure-log](tools/day66-print-failure-log/) | Print-failure register: bilingual cause classification, Pareto, per-machine/device breakdown, wasted resin & lost time, repeat-job flags |
| 72 | [day72-qc-monthly-rollup](tools/day72-qc-monthly-rollup/) | Monthly QC rollup: first-pass yield, defect ppm, month-over-month delta, defect Pareto, non-reconciling rows named |
| 73 | [day73-capa-aging-chart](tools/day73-capa-aging-chart/) | CAPA aging buckets + ASCII chart by owner/source, stale flags, closed-cycle-time yardstick |
| 74 | [day74-doc-expiry-radar](tools/day74-doc-expiry-radar/) | Document/certificate expiry radar: EXPIRED/7/30/90-day bands, action list with owners, no-date findings |
| 75 | [day75-training-gap-report](tools/day75-training-gap-report/) | Training coverage gaps by role x skill: UNCOVERED/SHORT/SINGLE-POINT flags, expired-retrain-first and one-level-away cross-training lists |
| 76 | [day76-supplier-monthly](tools/day76-supplier-monthly/) | Monthly supplier scorecard from delivery log: fill/on-time/reject rates, weighted score, month-over-month trend, threshold & dropping flags |
| 77 | [day77-inventory-minmax](tools/day77-inventory-minmax/) | Safety stock / reorder point / max level for film & resin from daily use and lead-time variability, order qty in whole packs |
| 78 | [day78-shift-output-stats](tools/day78-shift-output-stats/) | Shift output by process x shift: planned/good/scrap/rework, yield, good/hour, OVERCOUNT/SHORT/BELOW-TARGET flags |
| 79 | [day79-energy-print-est](tools/day79-energy-print-est/) | kWh & cost per print/thermoforming job and per unit, idle draw, monthly projection, HIGH-SHARE flag |
| 80 | [day80-file-naming-lint](tools/day80-file-naming-lint/) | Case/model filename lint: spaces, non-ASCII, final/copy markers, case-only duplicates, reserved names (report only) |
| 85 | [day85-material-expiry-alert](tools/day85-material-expiry-alert/) | Film/resin lot expiry alert: effective expiry = min(label, opened + in-use life), EXPIRED/7/30-day bands, FEFO order, quarantine list |
| 86 | [day86-print-queue-planner](tools/day86-print-queue-planner/) | Multi-printer queue planner: priority/due ordering, any-job to earliest-free machine, LATE flags with minutes, per-machine utilization |

## Reconciliation / 三方对账

Directories, README index rows and ROADMAP plan lines all agree; every tool has README, main script and self-test.

目录、README 索引行与 ROADMAP 计划行三方一致；每个工具均有 README、主程序与自测。
