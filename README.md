# dental-lab-tools

Small, practical tools from a clear-aligner production floor — one new tool every day.
Built by a clear-aligner production technician & independent researcher.

Topics: dental 3D printing, clear-aligner manufacturing, thermoforming,
orthotic insoles, FEBio workflows, and medical-device QMS paperwork.

Rules for this repo:
- Every tool is small, single-purpose, and runnable (pure Python stdlib where possible).
- Every tool ships with a README and a self-test.
- Only synthetic / public example data. No company data, no patient data. Ever.

## Tools
| Day | Tool | What it does |
|---|---|---|
| 01 | [stl-inspect](tools/day01-stl-inspect/) | Read-only STL health check: triangles, bounding box, volume, watertightness |
| 02 | [stl-thickness-sampler](tools/day02-stl-thickness-sampler/) | Thickness statistics from a point-measurement CSV: mean, range, out-of-tolerance points |
| 03 | [batch-rename-stl](tools/day03-batch-rename-stl/) | Batch-rename STL files to the production naming rule (dry run by default) |
| 04 | [stl-split-check](tools/day04-stl-split-check/) | Multi-solid / isolated-shell check: per-shell triangles, size, volume, dust flags |
| 05 | [model-nesting-grid](tools/day05-model-nesting-grid/) | Build-platform nesting estimate: how many footprints fit, utilization, placement grid |
| 06 | [stl-repair-report](tools/day06-stl-repair-report/) | Read-only pre-repair report: degenerate/duplicate/flipped faces, open & non-manifold edges |
| 07 | [thermoforming-log](tools/day07-thermoforming-log/) | Thermoforming batch log: machine/film/temperature/times/cases, with recipe range check |
| 08 | [film-shrink-calc](tools/day08-film-shrink-calc/) | Thermoforming film draw ratio & local thinning estimate (screening approximation) |
| 09 | [postcure-timer](tools/day09-postcure-timer/) | Post-cure batch timer & due list: CURING / READY / OVERDUE |
| 10 | [resin-batch-trace](tools/day10-resin-batch-trace/) | Resin batch traceability: lots, usage per job/model, expiry & low-stock flags |
| 11 | [laser-mark-text](tools/day11-laser-mark-text/) | Laser-mark text with check character: device/date/seq/arch/stage, batch marks, read-back verification |
| 12 | [qc-sampling-plan](tools/day12-qc-sampling-plan/) | AQL single-sampling plans (normal inspection): code letter, n, Ac/Re, verdicts, batch CSV |
| 13 | [insole-size-grid](tools/day13-insole-size-grid/) | Foot length / EU / Mondopoint -> insole length, blank dimensions, grading table, asymmetry flag |
| 14 | [febio-log-extract](tools/day14-febio-log-extract/) | FEBio .log verdict: converged/failed steps, max t, COMPLETED/FAILED/INCOMPLETE, batch sweep table |
| 15 | [febio-mesh-stats](tools/day15-febio-mesh-stats/) | FEBio .feb pre-flight: nodes/elements per set, material bindings, orphan & dangling references |
| 16 | [plantar-zone-map](tools/day16-plantar-zone-map/) | Plantar point cloud -> heel/midfoot/forefoot/toe shares, pressure shares, left-right asymmetry FLAG |
| 17 | [pressure-csv-peak](tools/day17-pressure-csv-peak/) | Plantar pressure time series -> per-zone peak/mean/PTI, frames above screening threshold, FLAG |
| 18 | [gcode-print-time](tools/day18-gcode-print-time/) | FDM G-code -> extrusion/travel time, layers, filament length/weight, footprint (lower-bound estimate) |
| 19 | [capa-tracker](tools/day19-capa-tracker/) | CAPA register CSV -> overdue/due-soon/effectiveness action list, aging buckets, data-quality warnings |

| 20 | [doc-control-index](tools/day20-doc-control-index/) | Controlled-document register -> validated current index, duplicate/future-effective/review-due warnings |

| 21 | [training-matrix](tools/day21-training-matrix/) | Training matrix -> overdue/due-soon/failed training and role-requirement gaps |

| 22 | [batch-record-pack](tools/day22-batch-record-pack/) | Batch-record cover/index page from device templates (aligner/guide/insole/denture/splint/model) or custom steps CSV |
| 23 | [supplier-score](tools/day23-supplier-score/) | Medical printing-material supplier scorecard: licence gate (expired = disqualified), delivery/quality/price weighting |
| 24 | [calibration-due](tools/day24-calibration-due/) | Measuring-equipment register -> overdue (stop-use) / due-soon / OK list, missing-certificate warnings |
| 25 | [sop-word-count](tools/day25-sop-word-count/) | SOP check: CJK+Latin word count, clause gaps/duplicates/orphans, required sections, placeholders |

| 26 | [case-id-checkdigit](tools/day26-case-id-checkdigit/) | Case IDs with Luhn mod-36 check character: issue batches, verify hand-copied IDs / CSV column, duplicate flag |

| 27 | [tray-label-gen](tools/day27-tray-label-gen/) | Work-order CSV -> validated tray labels: rush-first sort, OVERDUE marks, duplicate-tray rejection, checkbox steps |

| 28 | [postprocess-flow-card](tools/day28-postprocess-flow-card/) | Device x material post-processing flow card: hold points, forbidden ops, unsafe-combination refusal, cure-batch math |

| 29 | [material-usage-est](tools/day29-material-usage-est/) | Resin / thermoforming-film usage per part: bounding box x fill + supports + waste, film grid nesting & trim waste |

| 30 | [tools-index-gen](tools/day30-tools-index-gen/) | Tool index generator & checker: scan tools/ tree, build Markdown index from READMEs, flag missing/stale rows |

| 31 | [stl-scale-check](tools/day31-stl-scale-check/) | STL bounding box vs target size: per-axis deviation, PASS/WARN/FAIL, 25.4x/10x/110% scale-error diagnosis |

| 32 | [stl-z-height-slice](tools/day32-stl-z-height-slice/) | STL Z-slice profile: per-layer area, area jumps, empty layers, resin print-time estimate |

| 33 | [mesh-edge-audit](tools/day33-mesh-edge-audit/) | Mesh quality audit: edge-length distribution, micro/long edges, slivers, manifoldness |

| 34 | [aligner-stage-plan](tools/day34-aligner-stage-plan/) | Aligner stage-plan CSV validator: stage sequence, FDI attachments, IPR, wear days |

| 35 | [thermo-cycle-count](tools/day35-thermo-cycle-count/) | Thermoforming daily report: cycles, yield, film sheets by type, scrap Pareto, utilisation |

| 36 | [disinfect-log](tools/day36-disinfect-log/) | Cleaning/disinfection log: numbered blank sheet + checker (agent/concentration/contact/operator, SOP minimums) |

| 37 | [polish-time-est](tools/day37-polish-time-est/) | Polishing time estimate: edge perimeter x attachments x finish grade vs shift capacity / overflow |

| 38 | [package-checklist](tools/day38-package-checklist/) | Packaging checklist + stage-completeness check: duplicate/missing stages, label mismatch, HOLD/READY per order |

| 39 | [febio-mat-check](tools/day39-febio-mat-check/) | FEBio material sanity check: E/v/density ranges, Mooney-Rivlin & Ogden sign stability, derived mu/K, Pa-vs-MPa slip detection |

| 40 | [febio-bc-summary](tools/day40-febio-bc-summary/) | FEBio BC/load/contact summary with dangling node-set, surface and load-curve reference checks |

| 41 | [insole-thickness-map](tools/day41-insole-thickness-map/) | Insole zone-thickness table -> heatmap CSV (L/R, 0-1 normalised) + thin/thick/step/asymmetry checks |

| 42 | [foot-scan-bbox](tools/day42-foot-scan-bbox/) | Foot-scan point cloud -> robust bounding box, inch/rotated-axis traps, insole blank size with trim margins |

| 43 | [pressure-asymmetry](tools/day43-pressure-asymmetry/) | Left/right plantar pressure -> per-zone asymmetry index, load share, screening flags (relative, not absolute, gaps) |

| 44 | [gait-cycle-split](tools/day44-gait-cycle-split/) | Plantar-pressure time series -> gait cycles peak-to-peak: duration, cadence, peak, impulse, stance fraction, CV% |

| 45 | [csv-unit-convert](tools/day45-csv-unit-convert/) | QC CSV unit conversion by column (mil/mm/inch, psi/kPa, lbf/N): header rename, exact factors, cross-dimension refusal |

| 46 | [deviation-cap-chart](tools/day46-deviation-cap-chart/) | Deviation measurements -> Cp/Cpk + spec-marked histogram, OOS rate, small-n and zero-variance honesty guards |

| 47 | [complaint-log-class](tools/day47-complaint-log-class/) | Complaint log: bilingual keyword auto-classification, category/device/month counts, overdue-by-severity, vigilance-screen flags |

| 48 | [risk-matrix-gen](tools/day48-risk-matrix-gen/) | 5x5 severity x probability risk matrix (ISO 14971 practice): initial vs residual zones, ALARP/unacceptable list, missing-control flags |

| 49 | [audit-finding-tracker](tools/day49-audit-finding-tracker/) | Audit findings: open by grade/process/clause/owner, aging, overdue & due-soon, open majors, closed-without-evidence flags |

| 50 | [stl-printability-batch](tools/day50-stl-printability-batch/) | Batch dental-STL printability verdict: watertightness, flipped normals, inch/mm size trap, wall-thickness estimate, overhang, dust shells |

| 51 | [change-control-log](tools/day51-change-control-log/) | Change-control ledger: open by status/category/risk, overdue implementation & effectiveness checks, high-risk-without-validation and fake-closure flags, next CC number |

| 52 | [equipment-maint-due](tools/day52-equipment-maint-due/) | Equipment maintenance due list: last-service + interval (or ledger override), overdue/due-soon sorted by urgency, idle/retired excluded, ledger-error warnings |

| 53 | [resin-temp-log](tools/day53-resin-temp-log/) | Resin storage temperature log: per-unit min/mean/max, out-of-range excursions merged into episodes with peak deviation & batches, logging-gap flags |

| 54 | [workorder-merge](tools/day54-workorder-merge/) | Work-order CSV merge by id: exact dupes dropped, conflicting same-id rows held out with differing fields named, never silently overwritten |

| 55 | [barcode-text-verify](tools/day55-barcode-text-verify/) | Pre-print barcode label check: Code 39/128 charset, EAN-13/UPC-A/ITF-14 check digits with corrections, duplicate-text alarm |

| 56 | [date-shift-calc](tools/day56-date-shift-calc/) | Batch production/expiry dates: days/months (month-end clamped, leap-safe)/business days with holidays, EXPIRED/DUE-SOON flags |

| 57 | [guide-design-check](tools/day57-guide-design-check/) | Surgical-guide design check: sleeve-drill clearance, sleeve height, guide thickness, FDI sites, retention |

| 58 | [workorder-priority](tools/day58-workorder-priority/) | Work-order priority queue: overdue/rush/due-date/stage scoring, today's list vs shift capacity |

| 59 | [denture-base-thickness](tools/day59-denture-base-thickness/) | Denture-base thickness points per case/arch: mean/min/max/SD, thinnest point, thin/thick flags |

| 60 | [implant-spec-matrix](tools/day60-implant-spec-matrix/) | Implant fixture diameter x length matrix per system/platform: holes, duplicate ledger rows, out/low stock, expired lots |

| 61 | [mid-release-pack](tools/day61-mid-release-pack/) | Release-pack audit: completeness, day gaps/duplicates, root-index match, unfinished-marker & hard-coded-path scan, manifest |

| 62 | [stl-batch-report](tools/day62-stl-batch-report/) | Folder-wide STL health report: bbox/volume/open & non-manifold edges/degenerate faces, PASS/WARN/FAIL with reasons, inch-slip hint |

| 63 | [nesting-report-pdf](tools/day63-nesting-report-pdf/) | Nesting utilisation report (Markdown): per-job footprint vs platform, overfull/oversize/duplicate/low-utilisation flags |

| 64 | [thermoform-qc-join](tools/day64-thermoform-qc-join/) | Thermoforming log x thickness QC join by model_id: mean/min/thinning vs nominal film, floor flags, both orphan kinds |

| 65 | [aligner-tray-map](tools/day65-aligner-tray-map/) | Aligner tray slot map: stage-completeness check (gaps/duplicates/over-total), tray+slot assignment, tick-off grid |

| 66 | [print-failure-log](tools/day66-print-failure-log/) | Print-failure register: bilingual cause classification, Pareto, per-machine/device breakdown, wasted resin & lost time, repeat-job flags |

| 67 | [support-volume-est](tools/day67-support-volume-est/) | STL overhang -> support resin estimate: projected area x mean height x fill, contact points, grams & cost (screening, not a slicer) |

| 68 | [insole-order-check](tools/day68-insole-order-check/) | Insole order check before design: cm/mm slip, size-vs-length, thickness taper, material hardness band, pair completeness, READY/HOLD |

| 69 | [febio-run-plan](tools/day69-febio-run-plan/) | FEBio sweep run plan: grid expansion with cap refusal, per-run .feb/.log names + commands, template placeholder check, wall-time estimate |

| 70 | [febio-result-compare](tools/day70-febio-result-compare/) | Two FEBio logs baseline vs new: verdict/time-reached/iteration regression flags with branchable exit code |

| 71 | [plantar-report](tools/day71-plantar-report/) | One-page Markdown plantar-pressure report: both feet per zone, asymmetry, peak screening flags, data gaps named not zero-filled |

| 72 | [qc-monthly-rollup](tools/day72-qc-monthly-rollup/) | Monthly QC rollup: first-pass yield, defect ppm, month-over-month delta, defect Pareto, non-reconciling rows named |

| 73 | [capa-aging-chart](tools/day73-capa-aging-chart/) | CAPA aging buckets + ASCII chart by owner/source, stale flags, closed-cycle-time yardstick |

| 74 | [doc-expiry-radar](tools/day74-doc-expiry-radar/) | Document/certificate expiry radar: EXPIRED/7/30/90-day bands, action list with owners, no-date findings |

| 75 | [training-gap-report](tools/day75-training-gap-report/) | Training coverage gaps by role x skill: UNCOVERED/SHORT/SINGLE-POINT flags, expired-retrain-first and one-level-away cross-training lists |

| 76 | [supplier-monthly](tools/day76-supplier-monthly/) | Monthly supplier scorecard from delivery log: fill/on-time/reject rates, weighted score, month-over-month trend, threshold & dropping flags |

| 77 | [inventory-minmax](tools/day77-inventory-minmax/) | Safety stock / reorder point / max level for film & resin from daily use and lead-time variability, order qty in whole packs |

| 78 | [shift-output-stats](tools/day78-shift-output-stats/) | Shift output by process x shift: planned/good/scrap/rework, yield, good/hour, OVERCOUNT/SHORT/BELOW-TARGET flags |

| 79 | [energy-print-est](tools/day79-energy-print-est/) | kWh & cost per print/thermoforming job and per unit, idle draw, monthly projection, HIGH-SHARE flag |

| 80 | [file-naming-lint](tools/day80-file-naming-lint/) | Case/model filename lint: spaces, non-ASCII, final/copy markers, case-only duplicates, reserved names (report only) |

| 81 | [brace-size-grid](tools/day81-brace-size-grid/) | Post-op brace sizing from limb circumference: XS-XXL bands, print scale vs base model, between-sizes/unit-slip/asymmetry flags |

| 82 | [forming-record-search](tools/day82-forming-record-search/) | Thermoforming history search across log CSVs: id-normalised case lookup, date/machine/film filters, hit summary with temp/heat ranges |

| 83 | [suture-spec-table](tools/day83-suture-spec-table/) | Suture USP/metric/diameter lookup (incl. metric-2.5 gap) + inventory label-mismatch and expiry check |

| 84 | [preop-model-check](tools/day84-preop-model-check/) | Pre-op anatomical model pre-print check: scale deviation vs tolerance, inch/cm unit-slip named, left/right label and hollow-wall flags |

| 85 | [material-expiry-alert](tools/day85-material-expiry-alert/) | Film/resin lot expiry alert: effective expiry = min(label, opened + in-use life), EXPIRED/7/30-day bands, FEFO order, quarantine list |

| 86 | [print-queue-planner](tools/day86-print-queue-planner/) | Multi-printer queue planner: priority/due ordering, any-job to earliest-free machine, LATE flags with minutes, per-machine utilization |

| 87 | [repo-health-check](tools/day87-repo-health-check/) | Whole-repo self-test runner: discovers tools/day*/test_*.py, PASS/FAIL/TIMEOUT/MISSING-TEST table, exit 1 gates a release |

| 88 | [demo-data-gen](tools/day88-demo-data-gen/) | Deterministic synthetic demo dataset (forming/thickness/lots/jobs CSV + arch STL + manifest) with planted anomalies, feeds day64/day85/day86 |

| 89 | [quick-start-pack](tools/day89-quick-start-pack/) | One-page QUICKSTART.md generator: tools grouped by work area with run commands; --check verifies README/main/test/index completeness |

| 90 | [final-index](tools/day90-final-index/) | Final categorised INDEX.md generator + three-way reconciliation (dirs vs README rows vs ROADMAP), --check gates a release |

| 91 | [final-release](tools/day91-final-release/) | v1.0.0 release audit + notes generator: refuses readiness over an incomplete repo, coverage by work area, verify-it-yourself commands |

Full 30-day plan: [ROADMAP.md](ROADMAP.md)

## License
MIT
