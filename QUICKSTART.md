# Quick start / 快速上手

91 command-line tools for 3D-printed medical-device production (aligners, dental models, guides, braces, insoles) and its quality system. Pure Python standard library; every tool runs the same way:

```bash
python3 tools/<tool-dir>/<script>.py --help    # options
python3 tools/<tool-dir>/<script>.py --sample  # synthetic demo (most tools)
```

共 91 个命令行工具，服务 3D 打印医疗器械生产（矫治器、牙科模型、导板、支具、鞋垫）及其质量体系。纯 Python 标准库；每个工具跑法一致：先 `--help` 看参数，多数工具 `--sample` 可看合成示例。全部示例数据为合成，不含公司/患者数据。

## STL & mesh / STL 与网格 (15)

| tool | what it does | run |
|---|---|---|
| [day01-stl-inspect](tools/day01-stl-inspect/) | Read-only STL health check: triangles, bounding box, volume, watertightness | `python3 tools/day01-stl-inspect/stl_inspect.py --help` |
| [day02-stl-thickness-sampler](tools/day02-stl-thickness-sampler/) | Thickness statistics from a point-measurement CSV: mean, range, out-of-tolerance points | `python3 tools/day02-stl-thickness-sampler/stl_thickness_sampler.py --help` |
| [day03-batch-rename-stl](tools/day03-batch-rename-stl/) | Batch-rename STL files to the production naming rule (dry run by default) | `python3 tools/day03-batch-rename-stl/batch_rename_stl.py --help` |
| [day04-stl-split-check](tools/day04-stl-split-check/) | Multi-solid / isolated-shell check: per-shell triangles, size, volume, dust flags | `python3 tools/day04-stl-split-check/stl_split_check.py --help` |
| [day05-model-nesting-grid](tools/day05-model-nesting-grid/) | Build-platform nesting estimate: how many footprints fit, utilization, placement grid | `python3 tools/day05-model-nesting-grid/model_nesting_grid.py --help` |
| [day06-stl-repair-report](tools/day06-stl-repair-report/) | Read-only pre-repair report: degenerate/duplicate/flipped faces, open & non-manifold edges | `python3 tools/day06-stl-repair-report/stl_repair_report.py --help` |
| [day15-febio-mesh-stats](tools/day15-febio-mesh-stats/) | FEBio .feb pre-flight: nodes/elements per set, material bindings, orphan & dangling references | `python3 tools/day15-febio-mesh-stats/febio_mesh_stats.py --help` |
| [day18-gcode-print-time](tools/day18-gcode-print-time/) | FDM G-code -> extrusion/travel time, layers, filament length/weight, footprint (lower-bound estimate) | `python3 tools/day18-gcode-print-time/gcode_print_time.py --help` |
| [day31-stl-scale-check](tools/day31-stl-scale-check/) | STL bounding box vs target size: per-axis deviation, PASS/WARN/FAIL, 25.4x/10x/110% scale-error diagnosis | `python3 tools/day31-stl-scale-check/stl_scale_check.py --help` |
| [day32-stl-z-height-slice](tools/day32-stl-z-height-slice/) | STL Z-slice profile: per-layer area, area jumps, empty layers, resin print-time estimate | `python3 tools/day32-stl-z-height-slice/stl_z_height_slice.py --help` |
| [day33-mesh-edge-audit](tools/day33-mesh-edge-audit/) | Mesh quality audit: edge-length distribution, micro/long edges, slivers, manifoldness | `python3 tools/day33-mesh-edge-audit/mesh_edge_audit.py --help` |
| [day50-stl-printability-batch](tools/day50-stl-printability-batch/) | Batch dental-STL printability verdict: watertightness, flipped normals, inch/mm size trap, wall-thickness estimate, overhang, dust shells | `python3 tools/day50-stl-printability-batch/stl_printability_batch.py --help` |
| [day62-stl-batch-report](tools/day62-stl-batch-report/) | Folder-wide STL health report: bbox/volume/open & non-manifold edges/degenerate faces, PASS/WARN/FAIL with reasons, inch-slip hint | `python3 tools/day62-stl-batch-report/stl_batch_report.py --help` |
| [day63-nesting-report-pdf](tools/day63-nesting-report-pdf/) | Nesting utilisation report (Markdown): per-job footprint vs platform, overfull/oversize/duplicate/low-utilisation flags | `python3 tools/day63-nesting-report-pdf/nesting_report.py --help` |
| [day67-support-volume-est](tools/day67-support-volume-est/) | STL overhang -> support resin estimate: projected area x mean height x fill, contact points, grams & cost (screening, not a slicer) | `python3 tools/day67-support-volume-est/support_volume_est.py --help` |

## Thermoforming & aligner / 热成型与矫治器 (9)

| tool | what it does | run |
|---|---|---|
| [day07-thermoforming-log](tools/day07-thermoforming-log/) | Thermoforming batch log: machine/film/temperature/times/cases, with recipe range check | `python3 tools/day07-thermoforming-log/thermoforming_log.py --help` |
| [day08-film-shrink-calc](tools/day08-film-shrink-calc/) | Thermoforming film draw ratio & local thinning estimate (screening approximation) | `python3 tools/day08-film-shrink-calc/film_shrink_calc.py --help` |
| [day09-postcure-timer](tools/day09-postcure-timer/) | Post-cure batch timer & due list: CURING / READY / OVERDUE | `python3 tools/day09-postcure-timer/postcure_timer.py --help` |
| [day34-aligner-stage-plan](tools/day34-aligner-stage-plan/) | Aligner stage-plan CSV validator: stage sequence, FDI attachments, IPR, wear days | `python3 tools/day34-aligner-stage-plan/aligner_stage_plan.py --help` |
| [day35-thermo-cycle-count](tools/day35-thermo-cycle-count/) | Thermoforming daily report: cycles, yield, film sheets by type, scrap Pareto, utilisation | `python3 tools/day35-thermo-cycle-count/thermo_cycle_count.py --help` |
| [day37-polish-time-est](tools/day37-polish-time-est/) | Polishing time estimate: edge perimeter x attachments x finish grade vs shift capacity / overflow | `python3 tools/day37-polish-time-est/polish_time_est.py --help` |
| [day64-thermoform-qc-join](tools/day64-thermoform-qc-join/) | Thermoforming log x thickness QC join by model_id: mean/min/thinning vs nominal film, floor flags, both orphan kinds | `python3 tools/day64-thermoform-qc-join/thermoform_qc_join.py --help` |
| [day65-aligner-tray-map](tools/day65-aligner-tray-map/) | Aligner tray slot map: stage-completeness check (gaps/duplicates/over-total), tray+slot assignment, tick-off grid | `python3 tools/day65-aligner-tray-map/aligner_tray_map.py --help` |
| [day82-forming-record-search](tools/day82-forming-record-search/) | Thermoforming history search across log CSVs: id-normalised case lookup, date/machine/film filters, hit summary with temp/heat ranges | `python3 tools/day82-forming-record-search/forming_record_search.py --help` |

## Insole & biomechanics / 鞋垫与生物力学 (15)

| tool | what it does | run |
|---|---|---|
| [day13-insole-size-grid](tools/day13-insole-size-grid/) | Foot length / EU / Mondopoint -> insole length, blank dimensions, grading table, asymmetry flag | `python3 tools/day13-insole-size-grid/insole_size_grid.py --help` |
| [day14-febio-log-extract](tools/day14-febio-log-extract/) | FEBio .log verdict: converged/failed steps, max t, COMPLETED/FAILED/INCOMPLETE, batch sweep table | `python3 tools/day14-febio-log-extract/febio_log_extract.py --help` |
| [day16-plantar-zone-map](tools/day16-plantar-zone-map/) | Plantar point cloud -> heel/midfoot/forefoot/toe shares, pressure shares, left-right asymmetry FLAG | `python3 tools/day16-plantar-zone-map/plantar_zone_map.py --help` |
| [day17-pressure-csv-peak](tools/day17-pressure-csv-peak/) | Plantar pressure time series -> per-zone peak/mean/PTI, frames above screening threshold, FLAG | `python3 tools/day17-pressure-csv-peak/pressure_csv_peak.py --help` |
| [day39-febio-mat-check](tools/day39-febio-mat-check/) | FEBio material sanity check: E/v/density ranges, Mooney-Rivlin & Ogden sign stability, derived mu/K, Pa-vs-MPa slip detection | `python3 tools/day39-febio-mat-check/febio_mat_check.py --help` |
| [day40-febio-bc-summary](tools/day40-febio-bc-summary/) | FEBio BC/load/contact summary with dangling node-set, surface and load-curve reference checks | `python3 tools/day40-febio-bc-summary/febio_bc_summary.py --help` |
| [day41-insole-thickness-map](tools/day41-insole-thickness-map/) | Insole zone-thickness table -> heatmap CSV (L/R, 0-1 normalised) + thin/thick/step/asymmetry checks | `python3 tools/day41-insole-thickness-map/insole_thickness_map.py --help` |
| [day42-foot-scan-bbox](tools/day42-foot-scan-bbox/) | Foot-scan point cloud -> robust bounding box, inch/rotated-axis traps, insole blank size with trim margins | `python3 tools/day42-foot-scan-bbox/foot_scan_bbox.py --help` |
| [day43-pressure-asymmetry](tools/day43-pressure-asymmetry/) | Left/right plantar pressure -> per-zone asymmetry index, load share, screening flags (relative, not absolute, gaps) | `python3 tools/day43-pressure-asymmetry/pressure_asymmetry.py --help` |
| [day44-gait-cycle-split](tools/day44-gait-cycle-split/) | Plantar-pressure time series -> gait cycles peak-to-peak: duration, cadence, peak, impulse, stance fraction, CV% | `python3 tools/day44-gait-cycle-split/gait_cycle_split.py --help` |
| [day68-insole-order-check](tools/day68-insole-order-check/) | Insole order check before design: cm/mm slip, size-vs-length, thickness taper, material hardness band, pair completeness, READY/HOLD | `python3 tools/day68-insole-order-check/insole_order_check.py --help` |
| [day69-febio-run-plan](tools/day69-febio-run-plan/) | FEBio sweep run plan: grid expansion with cap refusal, per-run .feb/.log names + commands, template placeholder check, wall-time estimate | `python3 tools/day69-febio-run-plan/febio_run_plan.py --help` |
| [day70-febio-result-compare](tools/day70-febio-result-compare/) | Two FEBio logs baseline vs new: verdict/time-reached/iteration regression flags with branchable exit code | `python3 tools/day70-febio-result-compare/febio_result_compare.py --help` |
| [day71-plantar-report](tools/day71-plantar-report/) | One-page Markdown plantar-pressure report: both feet per zone, asymmetry, peak screening flags, data gaps named not zero-filled | `python3 tools/day71-plantar-report/plantar_report.py --help` |
| [day81-brace-size-grid](tools/day81-brace-size-grid/) | Post-op brace sizing from limb circumference: XS-XXL bands, print scale vs base model, between-sizes/unit-slip/asymmetry flags | `python3 tools/day81-brace-size-grid/brace_size_grid.py --help` |

## Dental & surgical devices / 齿科与外科器械 (5)

| tool | what it does | run |
|---|---|---|
| [day57-guide-design-check](tools/day57-guide-design-check/) | Surgical-guide design check: sleeve-drill clearance, sleeve height, guide thickness, FDI sites, retention | `python3 tools/day57-guide-design-check/guide_design_check.py --help` |
| [day59-denture-base-thickness](tools/day59-denture-base-thickness/) | Denture-base thickness points per case/arch: mean/min/max/SD, thinnest point, thin/thick flags | `python3 tools/day59-denture-base-thickness/denture_base_thickness.py --help` |
| [day60-implant-spec-matrix](tools/day60-implant-spec-matrix/) | Implant fixture diameter x length matrix per system/platform: holes, duplicate ledger rows, out/low stock, expired lots | `python3 tools/day60-implant-spec-matrix/implant_spec_matrix.py --help` |
| [day83-suture-spec-table](tools/day83-suture-spec-table/) | Suture USP/metric/diameter lookup (incl. metric-2.5 gap) + inventory label-mismatch and expiry check | `python3 tools/day83-suture-spec-table/suture_spec_table.py --help` |
| [day84-preop-model-check](tools/day84-preop-model-check/) | Pre-op anatomical model pre-print check: scale deviation vs tolerance, inch/cm unit-slip named, left/right label and hollow-wall flags | `python3 tools/day84-preop-model-check/preop_model_check.py --help` |

## QMS & production / 质量体系与生产 (47)

| tool | what it does | run |
|---|---|---|
| [day10-resin-batch-trace](tools/day10-resin-batch-trace/) | Resin batch traceability: lots, usage per job/model, expiry & low-stock flags | `python3 tools/day10-resin-batch-trace/resin_batch_trace.py --help` |
| [day11-laser-mark-text](tools/day11-laser-mark-text/) | Laser-mark text with check character: device/date/seq/arch/stage, batch marks, read-back verification | `python3 tools/day11-laser-mark-text/laser_mark_text.py --help` |
| [day12-qc-sampling-plan](tools/day12-qc-sampling-plan/) | AQL single-sampling plans (normal inspection): code letter, n, Ac/Re, verdicts, batch CSV | `python3 tools/day12-qc-sampling-plan/qc_sampling_plan.py --help` |
| [day19-capa-tracker](tools/day19-capa-tracker/) | CAPA register CSV -> overdue/due-soon/effectiveness action list, aging buckets, data-quality warnings | `python3 tools/day19-capa-tracker/capa_tracker.py --help` |
| [day20-doc-control-index](tools/day20-doc-control-index/) | Controlled-document register -> validated current index, duplicate/future-effective/review-due warnings | `python3 tools/day20-doc-control-index/doc_control_index.py --help` |
| [day21-training-matrix](tools/day21-training-matrix/) | Training matrix -> overdue/due-soon/failed training and role-requirement gaps | `python3 tools/day21-training-matrix/training_matrix.py --help` |
| [day22-batch-record-pack](tools/day22-batch-record-pack/) | Batch-record cover/index page from device templates (aligner/guide/insole/denture/splint/model) or custom steps CSV | `python3 tools/day22-batch-record-pack/batch_record_pack.py --help` |
| [day23-supplier-score](tools/day23-supplier-score/) | Medical printing-material supplier scorecard: licence gate (expired = disqualified), delivery/quality/price weighting | `python3 tools/day23-supplier-score/supplier_score.py --help` |
| [day24-calibration-due](tools/day24-calibration-due/) | Measuring-equipment register -> overdue (stop-use) / due-soon / OK list, missing-certificate warnings | `python3 tools/day24-calibration-due/calibration_due.py --help` |
| [day25-sop-word-count](tools/day25-sop-word-count/) | SOP check: CJK+Latin word count, clause gaps/duplicates/orphans, required sections, placeholders | `python3 tools/day25-sop-word-count/sop_word_count.py --help` |
| [day26-case-id-checkdigit](tools/day26-case-id-checkdigit/) | Case IDs with Luhn mod-36 check character: issue batches, verify hand-copied IDs / CSV column, duplicate flag | `python3 tools/day26-case-id-checkdigit/case_id_checkdigit.py --help` |
| [day27-tray-label-gen](tools/day27-tray-label-gen/) | Work-order CSV -> validated tray labels: rush-first sort, OVERDUE marks, duplicate-tray rejection, checkbox steps | `python3 tools/day27-tray-label-gen/tray_label_gen.py --help` |
| [day28-postprocess-flow-card](tools/day28-postprocess-flow-card/) | Device x material post-processing flow card: hold points, forbidden ops, unsafe-combination refusal, cure-batch math | `python3 tools/day28-postprocess-flow-card/postprocess_flow_card.py --help` |
| [day29-material-usage-est](tools/day29-material-usage-est/) | Resin / thermoforming-film usage per part: bounding box x fill + supports + waste, film grid nesting & trim waste | `python3 tools/day29-material-usage-est/material_usage_est.py --help` |
| [day30-tools-index-gen](tools/day30-tools-index-gen/) | Tool index generator & checker: scan tools/ tree, build Markdown index from READMEs, flag missing/stale rows | `python3 tools/day30-tools-index-gen/tools_index_gen.py --help` |
| [day36-disinfect-log](tools/day36-disinfect-log/) | Cleaning/disinfection log: numbered blank sheet + checker (agent/concentration/contact/operator, SOP minimums) | `python3 tools/day36-disinfect-log/disinfect_log.py --help` |
| [day38-package-checklist](tools/day38-package-checklist/) | Packaging checklist + stage-completeness check: duplicate/missing stages, label mismatch, HOLD/READY per order | `python3 tools/day38-package-checklist/package_checklist.py --help` |
| [day45-csv-unit-convert](tools/day45-csv-unit-convert/) | QC CSV unit conversion by column (mil/mm/inch, psi/kPa, lbf/N): header rename, exact factors, cross-dimension refusal | `python3 tools/day45-csv-unit-convert/csv_unit_convert.py --help` |
| [day46-deviation-cap-chart](tools/day46-deviation-cap-chart/) | Deviation measurements -> Cp/Cpk + spec-marked histogram, OOS rate, small-n and zero-variance honesty guards | `python3 tools/day46-deviation-cap-chart/deviation_cap_chart.py --help` |
| [day47-complaint-log-class](tools/day47-complaint-log-class/) | Complaint log: bilingual keyword auto-classification, category/device/month counts, overdue-by-severity, vigilance-screen flags | `python3 tools/day47-complaint-log-class/complaint_log_class.py --help` |
| [day48-risk-matrix-gen](tools/day48-risk-matrix-gen/) | 5x5 severity x probability risk matrix (ISO 14971 practice): initial vs residual zones, ALARP/unacceptable list, missing-control flags | `python3 tools/day48-risk-matrix-gen/risk_matrix_gen.py --help` |
| [day49-audit-finding-tracker](tools/day49-audit-finding-tracker/) | Audit findings: open by grade/process/clause/owner, aging, overdue & due-soon, open majors, closed-without-evidence flags | `python3 tools/day49-audit-finding-tracker/audit_finding_tracker.py --help` |
| [day51-change-control-log](tools/day51-change-control-log/) | Change-control ledger: open by status/category/risk, overdue implementation & effectiveness checks, high-risk-without-validation and fake-closure flags, next CC number | `python3 tools/day51-change-control-log/change_control_log.py --help` |
| [day52-equipment-maint-due](tools/day52-equipment-maint-due/) | Equipment maintenance due list: last-service + interval (or ledger override), overdue/due-soon sorted by urgency, idle/retired excluded, ledger-error warnings | `python3 tools/day52-equipment-maint-due/equipment_maint_due.py --help` |
| [day53-resin-temp-log](tools/day53-resin-temp-log/) | Resin storage temperature log: per-unit min/mean/max, out-of-range excursions merged into episodes with peak deviation & batches, logging-gap flags | `python3 tools/day53-resin-temp-log/resin_temp_log.py --help` |
| [day54-workorder-merge](tools/day54-workorder-merge/) | Work-order CSV merge by id: exact dupes dropped, conflicting same-id rows held out with differing fields named, never silently overwritten | `python3 tools/day54-workorder-merge/workorder_merge.py --help` |
| [day55-barcode-text-verify](tools/day55-barcode-text-verify/) | Pre-print barcode label check: Code 39/128 charset, EAN-13/UPC-A/ITF-14 check digits with corrections, duplicate-text alarm | `python3 tools/day55-barcode-text-verify/barcode_text_verify.py --help` |
| [day56-date-shift-calc](tools/day56-date-shift-calc/) | Batch production/expiry dates: days/months (month-end clamped, leap-safe)/business days with holidays, EXPIRED/DUE-SOON flags | `python3 tools/day56-date-shift-calc/date_shift_calc.py --help` |
| [day58-workorder-priority](tools/day58-workorder-priority/) | Work-order priority queue: overdue/rush/due-date/stage scoring, today's list vs shift capacity | `python3 tools/day58-workorder-priority/workorder_priority.py --help` |
| [day61-mid-release-pack](tools/day61-mid-release-pack/) | Release-pack audit: completeness, day gaps/duplicates, root-index match, unfinished-marker & hard-coded-path scan, manifest | `python3 tools/day61-mid-release-pack/mid_release_pack.py --help` |
| [day66-print-failure-log](tools/day66-print-failure-log/) | Print-failure register: bilingual cause classification, Pareto, per-machine/device breakdown, wasted resin & lost time, repeat-job flags | `python3 tools/day66-print-failure-log/print_failure_log.py --help` |
| [day72-qc-monthly-rollup](tools/day72-qc-monthly-rollup/) | Monthly QC rollup: first-pass yield, defect ppm, month-over-month delta, defect Pareto, non-reconciling rows named | `python3 tools/day72-qc-monthly-rollup/qc_monthly_rollup.py --help` |
| [day73-capa-aging-chart](tools/day73-capa-aging-chart/) | CAPA aging buckets + ASCII chart by owner/source, stale flags, closed-cycle-time yardstick | `python3 tools/day73-capa-aging-chart/capa_aging_chart.py --help` |
| [day74-doc-expiry-radar](tools/day74-doc-expiry-radar/) | Document/certificate expiry radar: EXPIRED/7/30/90-day bands, action list with owners, no-date findings | `python3 tools/day74-doc-expiry-radar/doc_expiry_radar.py --help` |
| [day75-training-gap-report](tools/day75-training-gap-report/) | Training coverage gaps by role x skill: UNCOVERED/SHORT/SINGLE-POINT flags, expired-retrain-first and one-level-away cross-training lists | `python3 tools/day75-training-gap-report/training_gap_report.py --help` |
| [day76-supplier-monthly](tools/day76-supplier-monthly/) | Monthly supplier scorecard from delivery log: fill/on-time/reject rates, weighted score, month-over-month trend, threshold & dropping flags | `python3 tools/day76-supplier-monthly/supplier_monthly.py --help` |
| [day77-inventory-minmax](tools/day77-inventory-minmax/) | Safety stock / reorder point / max level for film & resin from daily use and lead-time variability, order qty in whole packs | `python3 tools/day77-inventory-minmax/inventory_minmax.py --help` |
| [day78-shift-output-stats](tools/day78-shift-output-stats/) | Shift output by process x shift: planned/good/scrap/rework, yield, good/hour, OVERCOUNT/SHORT/BELOW-TARGET flags | `python3 tools/day78-shift-output-stats/shift_output_stats.py --help` |
| [day79-energy-print-est](tools/day79-energy-print-est/) | kWh & cost per print/thermoforming job and per unit, idle draw, monthly projection, HIGH-SHARE flag | `python3 tools/day79-energy-print-est/energy_print_est.py --help` |
| [day80-file-naming-lint](tools/day80-file-naming-lint/) | Case/model filename lint: spaces, non-ASCII, final/copy markers, case-only duplicates, reserved names (report only) | `python3 tools/day80-file-naming-lint/file_naming_lint.py --help` |
| [day85-material-expiry-alert](tools/day85-material-expiry-alert/) | Film/resin lot expiry alert: effective expiry = min(label, opened + in-use life), EXPIRED/7/30-day bands, FEFO order, quarantine list | `python3 tools/day85-material-expiry-alert/material_expiry_alert.py --help` |
| [day86-print-queue-planner](tools/day86-print-queue-planner/) | Multi-printer queue planner: priority/due ordering, any-job to earliest-free machine, LATE flags with minutes, per-machine utilization | `python3 tools/day86-print-queue-planner/print_queue_planner.py --help` |
| [day87-repo-health-check](tools/day87-repo-health-check/) | Whole-repo self-test runner: discovers tools/day*/test_*.py, PASS/FAIL/TIMEOUT/MISSING-TEST table, exit 1 gates a release | `python3 tools/day87-repo-health-check/repo_health_check.py --help` |
| [day88-demo-data-gen](tools/day88-demo-data-gen/) | Deterministic synthetic demo dataset (forming/thickness/lots/jobs CSV + arch STL + manifest) with planted anomalies, feeds day64/day85/day86 | `python3 tools/day88-demo-data-gen/demo_data_gen.py --help` |
| [day89-quick-start-pack](tools/day89-quick-start-pack/) | One-page QUICKSTART.md generator: tools grouped by work area with run commands; --check verifies README/main/test/index completeness | `python3 tools/day89-quick-start-pack/quick_start_pack.py --help` |
| [day90-final-index](tools/day90-final-index/) | Final categorised INDEX.md generator + three-way reconciliation (dirs vs README rows vs ROADMAP), --check gates a release | `python3 tools/day90-final-index/final_index.py --help` |
| [day91-final-release](tools/day91-final-release/) | v1.0.0 release audit + notes generator: refuses readiness over an incomplete repo, coverage by work area, verify-it-yourself commands | `python3 tools/day91-final-release/final_release.py --help` |

## Whole-repo checks / 全仓检查

```bash
python3 tools/day87-repo-health-check/repo_health_check.py   # run every self-test
python3 tools/day88-demo-data-gen/demo_data_gen.py           # synthetic demo dataset
python3 tools/day89-quick-start-pack/quick_start_pack.py --check
```
