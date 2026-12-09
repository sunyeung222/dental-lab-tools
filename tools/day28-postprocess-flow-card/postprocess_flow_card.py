#!/usr/bin/env python3
"""Post-processing flow card generator: device x material -> travelling card.

A printed part is not a finished device. Between the printer and the
patient sit support removal, washing, drying, post-cure, polishing,
cleaning/disinfection or sterilisation, QC and packing -- and the right
sequence, and what is forbidden, depends on the device and the material:
a thermoformed aligner must never see an autoclave, a surgical guide's
sterilisation cycle is whatever its resin IFU validated and nothing else,
a PA12 insole needs depowdering before anything touches it, an anatomical
model needs none of the patient-contact steps at all. New operators
learn this by shadowing; a flow card that travels with the tray makes
the sequence explicit, signable, and auditable.

This tool generates that card (Markdown, print or tablet) from a
device/material combination table: ordered steps with hold points
(steps that must be signed before the tray moves on), the key parameter
to record at each step, forbidden operations for that combination, and
consumable/batch arithmetic for the quantity in hand (wash solvent,
post-cure batches at chamber capacity). Incompatible requests -- e.g.
autoclaving a thermoformed aligner, or a patient-contact device in a
non-biocompatible model resin -- are refused with the reason, not
quietly carded.

Parameters printed on the card are starting points for a local SOP, not
validated cycles: the card says so, and the material IFU / validated
process always wins. That honesty is part of the card.

打印件后处理流程卡生成（器械×材料组合表、停留点签核、禁用操作拦截）。
纯标准库。
"""
import argparse
import json
import math
import sys

# device -> (label, patient_contact, allowed materials)
DEVICES = {
    "aligner": ("clear aligner 隐形矫治器", True),
    "surgical-guide": ("surgical guide 手术导板", True),
    "denture": ("denture 活动义齿", True),
    "splint": ("occlusal splint 咬合板", True),
    "insole": ("orthotic insole 矫形鞋垫", True),
    "brace": ("external brace 外固定支具", True),
    "anatomical-model": ("anatomical model 术前解剖模型", False),
    "dental-model": ("dental working model 牙科工作模型", False),
}
# material -> (label, biocompatible_for_patient_contact, family)
MATERIALS = {
    "tpu-film": ("TPU thermoforming film 热成型膜片", True, "film"),
    "petg-film": ("PETG thermoforming film 热成型膜片", True, "film"),
    "guide-resin": ("biocompatible guide resin 导板树脂", True, "resin"),
    "denture-resin": ("denture base resin 义齿基托树脂", True, "resin"),
    "splint-resin": ("splint resin 咬合板树脂", True, "resin"),
    "model-resin": ("model resin 模型树脂", False, "resin"),
    "pa12-powder": ("PA12 powder 尼龙粉末(SLS/MJF)", True, "powder"),
    "tpu-powder": ("TPU powder 粉末(SLS)", True, "powder"),
    "pla-filament": ("PLA filament 线材(FDM)", False, "filament"),
    "petg-filament": ("PETG filament 线材(FDM)", False, "filament"),
}
# Which materials each device may be made from.
ALLOWED = {
    "aligner": {"tpu-film", "petg-film"},
    "surgical-guide": {"guide-resin"},
    "denture": {"denture-resin"},
    "splint": {"splint-resin", "petg-film"},
    "insole": {"pa12-powder", "tpu-powder"},
    "brace": {"pa12-powder"},  # uncertified filament excluded: skin-contact device
    "anatomical-model": {"model-resin", "pla-filament", "pa12-powder"},
    "dental-model": {"model-resin"},
}
# Sterilisation routes each family tolerates. "ifu" = only the cycle the
# material IFU validated; "none" = disinfection/cleaning only.
STERILISATION = {
    "film": "none",
    "resin": "ifu",
    "powder": "ifu",
    "filament": "none",
}


def build_steps(device, material):
    """Ordered (step, record_what, hold_point) for the combination."""
    family = MATERIALS[material][2]
    patient = DEVICES[device][1]
    steps = []
    if family == "powder":
        steps.append(("Depowder / 去粉: blast & brush all cavities, "
                      "recover powder per reuse ratio",
                      "powder lot + reuse ratio", False))
    if family == "resin":
        steps.append(("Drain & wash / 沥干清洗: solvent wash per resin "
                      "IFU (time + solvent recorded)",
                      "solvent, wash minutes", False))
        steps.append(("Dry fully / 彻底干燥 before post-cure "
                      "(wet surface = tacky, under-cured skin)",
                      "dry check initials", False))
        steps.append(("Post-cure / 后固化: full IFU cycle, parts not "
                      "touching, flip if IFU requires",
                      "cure unit, cycle minutes, batch no.", True))
        steps.append(("Support removal & finish / 去支撑修整: "
                      "no support scars on fitting surfaces",
                      "fitting-surface check", False))
    if family == "film":
        steps.append(("Trim to line / 沿标记线裁切, keep stage/arch "
                      "identity with the part at all times",
                      "case/stage re-verified", True))
        steps.append(("Edge polish / 边缘抛光: no sharp edge, no "
                      "heat-distorted rim",
                      "edge check initials", False))
    if family == "filament":
        steps.append(("Support removal & deburr / 去支撑去毛刺",
                      "surface check", False))
    if device == "denture":
        steps.append(("Fit & occlusion check on model / 上模型试戴咬合检查",
                      "fit verdict", True))
    if device == "surgical-guide":
        steps.append(("Sleeve seating check / 套筒就位检查: fully "
                      "seated, no rocking, drill passes freely",
                      "sleeve lot + check", True))
    if device == "anatomical-model":
        steps.append(("Scale & key-dimension verification / 比例与关键"
                      "尺寸核对 vs imaging data (a wrong-scale model "
                      "misleads the surgical plan)",
                      "scale + measured landmarks", True))
    if device == "dental-model":
        steps.append(("Arch identity & die check / 颌位身份与代型检查 "
                      "against the work order",
                      "arch/stage re-verified", True))
    if device == "insole":
        steps.append(("Thickness spot-check / 分区厚度抽检 vs order",
                      "measured zones", False))
    if patient:
        route = STERILISATION[family]
        if route == "ifu":
            steps.append(("Clean + sterilise ONLY by the cycle the "
                          "material IFU validated / 按材料IFU验证周期"
                          "清洗灭菌, no substituted cycle",
                          "cycle ID + load no.", True))
        else:
            steps.append(("Clean & disinfect per SOP / 按SOP清洗消毒 "
                          "(this material is NOT autoclavable)",
                          "agent, concentration, minutes", True))
    else:
        steps.append(("Wipe clean / 擦拭清洁 (non-patient-contact: "
                      "no disinfection/sterilisation claim)",
                      "initials", False))
    steps.append(("Final QC vs order / 终检: case ID, device, side/arch, "
                  "stage, quantity all match the work order",
                  "QC verdict + initials", True))
    steps.append(("Pack & label / 包装贴标: label from work order, "
                  "not hand-copied",
                  "label check", False))
    return steps


FORBIDDEN = {
    "film": ["autoclave / steam sterilisation (film distorts)",
             "solvent soak (stress-crazing)", "dry heat"],
    "resin": ["any sterilisation cycle not in the resin IFU",
              "skipping/shortening post-cure",
              "solvent other than the IFU wash solvent"],
    "powder": ["wet washing before depowdering (paste in cavities)",
               "unrecorded powder reuse beyond qualified ratio"],
    "filament": ["autoclave / steam (softens, warps)",
                 "patient-contact use unless the filament is "
                 "certified for it"],
}


def make_card(device, material, qty, case_id, cure_capacity,
              wash_ml_per_part, sterilise_request):
    if device not in DEVICES:
        raise ValueError("unknown device %r (see --list)" % device)
    if material not in MATERIALS:
        raise ValueError("unknown material %r (see --list)" % material)
    if qty < 1:
        raise ValueError("qty must be >= 1")
    if material not in ALLOWED[device]:
        raise ValueError(
            "%s is not an allowed material for %s (allowed: %s) -- "
            "refusing to card an unqualified combination"
            % (material, device, ", ".join(sorted(ALLOWED[device]))))
    patient = DEVICES[device][1]
    if patient and not MATERIALS[material][1]:
        raise ValueError("%s is not biocompatible-rated for "
                         "patient-contact %s" % (material, device))
    family = MATERIALS[material][2]
    if sterilise_request == "autoclave" and STERILISATION[family] != "ifu":
        raise ValueError(
            "autoclave requested but %s (%s family) must not be "
            "autoclaved -- clean/disinfect per SOP instead"
            % (material, family))
    steps = build_steps(device, material)
    batches = (math.ceil(qty / cure_capacity)
               if family == "resin" and cure_capacity else None)
    return {
        "device": device, "device_label": DEVICES[device][0],
        "material": material, "material_label": MATERIALS[material][0],
        "qty": qty, "case_id": case_id or "-",
        "patient_contact": patient,
        "steps": [{"n": i + 1, "step": s, "record": r, "hold": h}
                  for i, (s, r, h) in enumerate(steps)],
        "forbidden": FORBIDDEN[family],
        "cure_batches": batches,
        "wash_solvent_ml": (qty * wash_ml_per_part
                            if family == "resin" else None),
    }


def render_markdown(card):
    lines = ["# Post-processing flow card 后处理流程卡",
             "",
             "| field | value |", "|---|---|",
             "| case ID | %s |" % card["case_id"],
             "| device | %s |" % card["device_label"],
             "| material | %s |" % card["material_label"],
             "| qty | %d |" % card["qty"],
             "| patient contact | %s |"
             % ("yes" if card["patient_contact"] else "no"),
             ""]
    if card["cure_batches"] is not None:
        lines.append("- Post-cure batches 后固化批次: **%d** "
                     "(at chamber capacity)" % card["cure_batches"])
    if card["wash_solvent_ml"] is not None:
        lines.append("- Wash solvent estimate 清洗溶剂估算: **%d mL** "
                     "(planning figure, record actual)"
                     % card["wash_solvent_ml"])
    if card["cure_batches"] is not None or card["wash_solvent_ml"]:
        lines.append("")
    lines += ["## Steps 工序 (■ = hold point 停留点: sign before "
              "the tray moves on)", ""]
    for s in card["steps"]:
        mark = "■" if s["hold"] else "□"
        lines.append("%d. %s %s" % (s["n"], mark, s["step"]))
        lines.append("   - record 记录: %s | sign 签名: ______  "
                     "time 时间: ______" % s["record"])
    lines += ["", "## Forbidden for this combination 本组合禁用", ""]
    lines += ["- ⛔ " + f for f in card["forbidden"]]
    lines += ["",
              "> Parameters on this card are starting points for a "
              "local SOP, not validated cycles. The material IFU and "
              "the validated process always win; if they disagree "
              "with this card, stop and raise it.",
              "> 本卡参数为本地SOP起点,非验证周期;材料IFU与已验证工艺"
              "优先,不一致时停线上报。", ""]
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Generate a post-processing flow card for a "
                    "3D-printed device x material combination.")
    p.add_argument("--device", help="device key (see --list)")
    p.add_argument("--material", help="material key (see --list)")
    p.add_argument("--qty", type=int, default=1)
    p.add_argument("--case-id", default="")
    p.add_argument("--cure-capacity", type=int, default=6,
                   help="parts per post-cure chamber load")
    p.add_argument("--wash-ml-per-part", type=int, default=150,
                   help="wash solvent planning figure per resin part")
    p.add_argument("--sterilise", choices=["autoclave"],
                   help="request a sterilisation route (checked "
                        "against the material; refused if unsafe)")
    p.add_argument("--list", action="store_true",
                   help="list devices, materials and allowed pairs")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)

    if args.list:
        for device, (label, patient) in DEVICES.items():
            print("%-18s %s  materials: %s"
                  % (device, label, ", ".join(sorted(ALLOWED[device]))))
        return 0
    if not args.device or not args.material:
        p.error("--device and --material are required (or --list)")
    try:
        card = make_card(args.device, args.material, args.qty,
                         args.case_id, args.cure_capacity,
                         args.wash_ml_per_part, args.sterilise)
    except ValueError as exc:
        print("REFUSED: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(card, indent=2, ensure_ascii=False))
    else:
        print(render_markdown(card))
    return 0


if __name__ == "__main__":
    sys.exit(main())
