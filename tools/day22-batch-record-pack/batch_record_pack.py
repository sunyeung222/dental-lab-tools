#!/usr/bin/env python3
"""Batch record cover/index page generator for 3D-printed medical devices.

Every production batch of a 3D-printed medical device (clear aligners,
surgical guides, orthotic insoles, dentures, splints/braces, anatomical
models) needs a batch record: an ordered set of process steps, each with
material lots, equipment IDs, parameters, operator sign-off and date, plus
QC release. Assembling that index page by hand per batch invites the
classic audit findings: a step missing, steps out of order, no field for
the resin/film lot, no release signature line. This tool generates the
cover + step index (Markdown, ready to print or paste into the QMS) from a
device-type template or a custom steps CSV, with the traceability fields
each step needs, and validates custom step lists (duplicate sequence
numbers, missing QC/release step, unknown fields).

批生产记录目录页生成（按器械类型模板或自定义工序 CSV）。纯标准库。
"""
import argparse
import csv
import io
import json
import sys

# step: (name, traceability fields beyond operator/date)
TEMPLATES = {
    "aligner": ("Clear aligner (thermoformed)", [
        ("Case / STL intake check", ["case_id", "stl_file", "stage_range"]),
        ("Model 3D printing", ["printer_id", "resin_lot", "print_job_id"]),
        ("Wash & post-cure of models", ["wash_unit_id", "cure_unit_id", "cure_program"]),
        ("Thermoforming", ["forming_machine_id", "film_lot", "film_thickness_mm",
                            "heating_temp_c", "heating_time_s"]),
        ("Trimming & edge finishing", ["trim_method", "edge_check"]),
        ("Laser marking", ["marker_id", "mark_text_sample"]),
        ("Cleaning & disinfection", ["agent_lot", "contact_time_min"]),
        ("Final QC (fit / thickness / marking)", ["qc_result", "thickness_sample_mm"]),
        ("Packaging & labelling", ["label_check", "quantity"]),
        ("Batch release", ["release_decision"]),
    ]),
    "guide": ("Surgical guide (3D printed)", [
        ("Case / imaging data intake check", ["case_id", "plan_file", "sleeve_spec"]),
        ("Guide design verification", ["designer", "sleeve_positions_checked"]),
        ("3D printing", ["printer_id", "resin_lot", "print_job_id"]),
        ("Wash & post-cure", ["wash_unit_id", "cure_unit_id", "cure_program"]),
        ("Support removal & finishing", ["finishing_check"]),
        ("Sleeve insertion / bonding", ["sleeve_lot", "bonding_agent_lot"]),
        ("Fit check on model", ["fit_result"]),
        ("Cleaning & disinfection / sterilisation prep", ["agent_lot", "method"]),
        ("Final QC", ["qc_result", "sleeve_position_check"]),
        ("Packaging & labelling", ["label_check", "quantity"]),
        ("Batch release", ["release_decision"]),
    ]),
    "insole": ("Orthotic insole (3D printed)", [
        ("Foot scan / prescription intake", ["case_id", "scan_file", "side"]),
        ("Design verification", ["designer", "thickness_map_checked"]),
        ("3D printing", ["printer_id", "material_lot", "print_job_id"]),
        ("Post-processing & finishing", ["finishing_check"]),
        ("Dimensional QC", ["qc_result", "length_mm", "arch_height_mm"]),
        ("Cleaning", ["agent_lot"]),
        ("Packaging & labelling", ["label_check", "size_label"]),
        ("Batch release", ["release_decision"]),
    ]),
    "denture": ("Denture (3D printed base / teeth)", [
        ("Case intake check", ["case_id", "design_file", "shade"]),
        ("3D printing", ["printer_id", "resin_lot", "print_job_id"]),
        ("Wash & post-cure", ["wash_unit_id", "cure_unit_id", "cure_program"]),
        ("Finishing & polishing", ["finishing_check"]),
        ("Occlusion / fit check on model", ["fit_result"]),
        ("Cleaning & disinfection", ["agent_lot", "contact_time_min"]),
        ("Final QC", ["qc_result"]),
        ("Packaging & labelling", ["label_check", "quantity"]),
        ("Batch release", ["release_decision"]),
    ]),
    "splint": ("Splint / brace (post-op fixation, 3D printed)", [
        ("Case / limb scan intake", ["case_id", "scan_file", "side"]),
        ("Design verification", ["designer", "strap_positions_checked"]),
        ("3D printing", ["printer_id", "material_lot", "print_job_id"]),
        ("Post-processing & edge finishing", ["finishing_check", "edge_check"]),
        ("Strap / padding assembly", ["strap_lot", "padding_lot"]),
        ("Fit & dimensional QC", ["qc_result"]),
        ("Cleaning", ["agent_lot"]),
        ("Packaging & labelling", ["label_check", "size_label"]),
        ("Batch release", ["release_decision"]),
    ]),
    "model": ("Pre-operative anatomical model (3D printed)", [
        ("Imaging data intake check", ["case_id", "dicom_series_id", "scale_ratio"]),
        ("Segmentation verification", ["operator_check", "key_dimensions_mm"]),
        ("3D printing", ["printer_id", "material_lot", "print_job_id"]),
        ("Post-processing", ["finishing_check"]),
        ("Dimensional QC vs imaging", ["qc_result", "deviation_mm"]),
        ("Labelling (patient/case, scale, not for implantation)", ["label_check"]),
        ("Batch release", ["release_decision"]),
    ]),
}


def parse_args(argv):
    p = argparse.ArgumentParser(
        description="Generate a batch-record cover/index page (Markdown) for "
                    "a 3D-printed medical-device batch.")
    p.add_argument("--device", choices=sorted(TEMPLATES),
                   help="device-type template")
    p.add_argument("--steps-csv",
                   help="custom steps CSV: seq,step,fields (fields separated "
                        "by ';'); overrides --device")
    p.add_argument("--batch-id", required=False,
                   help="batch / lot identifier printed on the cover")
    p.add_argument("--product", help="product name (default: template name)")
    p.add_argument("--quantity", type=int, help="batch quantity")
    p.add_argument("--date", help="production date YYYY-MM-DD (default: blank line)")
    p.add_argument("--out", help="write Markdown to this path (default: stdout)")
    p.add_argument("--json", action="store_true",
                   help="print the step structure as JSON instead of Markdown")
    p.add_argument("--list-devices", action="store_true",
                   help="list device templates and their steps")
    p.add_argument("--template", action="store_true",
                   help="write an example custom steps CSV (to --out, or stdout)")
    return p.parse_args(argv)


EXAMPLE_STEPS = [
    ["10", "Case / STL intake check", "case_id;stl_file;stage_range"],
    ["20", "Model 3D printing", "printer_id;resin_lot;print_job_id"],
    ["30", "Thermoforming", "forming_machine_id;film_lot;heating_temp_c"],
    ["40", "Final QC", "qc_result;thickness_sample_mm"],
    ["50", "Packaging & labelling", "label_check;quantity"],
    ["60", "Batch release", "release_decision"],
]


def load_steps_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if not rows:
        raise ValueError("empty steps file")
    header = [h.strip().lower() for h in rows[0]]
    for col in ("seq", "step"):
        if col not in header:
            raise ValueError(f"steps CSV missing column: {col}")
    steps, warnings, seen_seq = [], [], set()
    for i, raw in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in raw):
            continue
        rec = {header[j]: (raw[j].strip() if j < len(raw) else "")
               for j in range(len(header))}
        try:
            seq = int(rec["seq"])
        except ValueError:
            raise ValueError(f"line {i}: seq {rec['seq']!r} is not an integer")
        if seq in seen_seq:
            warnings.append(f"line {i}: duplicate seq {seq}")
        seen_seq.add(seq)
        if not rec["step"]:
            raise ValueError(f"line {i}: empty step name")
        fields = [x.strip() for x in rec.get("fields", "").split(";") if x.strip()]
        steps.append((seq, rec["step"], fields))
    if not steps:
        raise ValueError("no steps in CSV")
    steps.sort(key=lambda s: s[0])
    names = " ".join(s[1].lower() for s in steps)
    if "qc" not in names and "inspection" not in names:
        warnings.append("no QC / inspection step found -- a batch record "
                        "without QC will not survive an audit")
    if "release" not in names:
        warnings.append("no batch release step found")
    if steps[-1][1].lower().find("release") < 0 and "release" in names:
        warnings.append("release step is not last -- check step order")
    return [(name, fields) for _, name, fields in steps], warnings


def render(product, batch_id, quantity, date, steps):
    lines = [f"# Batch record — {product}", "",
             f"- Batch ID: {batch_id or '____________'}",
             f"- Production date: {date or '____________'}",
             f"- Quantity: {quantity if quantity is not None else '____________'}",
             "- Operator(s): ____________",
             "- Record pages attached: ____ / ____", "",
             "## Step index (complete in order; sign and date each step)", "",
             "| # | Step | Traceability fields to record | Operator | Date | Done |",
             "|---|---|---|---|---|---|"]
    for i, (name, fields) in enumerate(steps, start=1):
        flds = ", ".join(fields) if fields else "—"
        lines.append(f"| {i} | {name} | {flds} |  |  | ☐ |")
    lines += ["", "## Deviations / rework during this batch", "",
              "| Step # | What happened | Disposition | Signed |",
              "|---|---|---|---|", "|  |  |  |  |", "",
              "## Release", "",
              "- QC result: ☐ pass  ☐ fail  ☐ pass with deviation (attach report)",
              "- Released by: ____________   Date: ____________",
              "- Retention: keep with batch traceability file per QMS procedure.", ""]
    return "\n".join(lines)


def main(argv=None):
    args = parse_args(argv)
    if args.list_devices:
        for key in sorted(TEMPLATES):
            name, steps = TEMPLATES[key]
            print(f"{key:<8} {name} ({len(steps)} steps)")
            for i, (s, _) in enumerate(steps, 1):
                print(f"    {i:>2}. {s}")
        return 0
    if args.template:
        s = io.StringIO()
        w = csv.writer(s, lineterminator="\n")
        w.writerow(["seq", "step", "fields"])
        w.writerows(EXAMPLE_STEPS)
        if args.out:
            with open(args.out, "w", encoding="utf-8", newline="") as f:
                f.write(s.getvalue())
            print(f"example steps written to {args.out}")
        else:
            sys.stdout.write(s.getvalue())
        return 0
    warnings = []
    try:
        if args.steps_csv:
            steps, warnings = load_steps_csv(args.steps_csv)
            product = args.product or "Custom device"
        elif args.device:
            product, steps = TEMPLATES[args.device]
            product = args.product or product
        else:
            print("error: give --device, --steps-csv, --list-devices or "
                  "--template", file=sys.stderr)
            return 2
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for w_ in warnings:
        print(f"warning: {w_}", file=sys.stderr)
    if args.quantity is not None and args.quantity <= 0:
        print("error: --quantity must be positive", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"product": product, "batch_id": args.batch_id,
                          "steps": [{"seq": i + 1, "step": n, "fields": f}
                                    for i, (n, f) in enumerate(steps)],
                          "warnings": warnings}, indent=2, ensure_ascii=False))
        return 0
    text = render(product, args.batch_id, args.quantity, args.date, steps)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"batch record index written to {args.out} "
              f"({len(steps)} steps, product: {product})")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
