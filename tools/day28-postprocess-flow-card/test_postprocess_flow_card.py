#!/usr/bin/env python3
"""Self-test: every allowed combo cards; unsafe combos are refused."""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from postprocess_flow_card import (ALLOWED, DEVICES, MATERIALS, make_card,
                                   render_markdown)

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "postprocess_flow_card.py")


def run(*argv):
    return subprocess.run([sys.executable, SCRIPT, *argv],
                          capture_output=True, text=True)


def refused(device, material, **kw):
    try:
        make_card(device, material, kw.pop("qty", 1), "", 6, 150,
                  kw.pop("sterilise", None))
    except ValueError as exc:
        return str(exc)
    raise AssertionError("not refused: %s/%s" % (device, material))


def main():
    # Every allowed combination produces a complete, signable card.
    combos = 0
    for device, materials in ALLOWED.items():
        for material in materials:
            card = make_card(device, material, 3, "CASE-1", 6, 150, None)
            combos += 1
            text = render_markdown(card)
            assert "Final QC" in text and "Pack & label" in text
            assert "Forbidden" in text and "IFU" in text
            holds = [s for s in card["steps"] if s["hold"]]
            assert len(holds) >= 2, (device, material, holds)
            assert all(s["record"] for s in card["steps"])
            # Patient-contact devices always carry a clean/disinfect or
            # sterilise hold point; models never claim one.
            step_text = " ".join(s["step"] for s in card["steps"])
            if DEVICES[device][1]:
                assert ("disinfect" in step_text
                        or "sterilise" in step_text), device
            else:
                assert "no disinfection/sterilisation claim" in step_text
    assert combos == 13, combos

    # Family-specific steps appear only where they belong.
    guide = make_card("surgical-guide", "guide-resin", 2, "", 6, 150, None)
    assert any("Sleeve" in s["step"] for s in guide["steps"])
    assert guide["cure_batches"] == 1 and guide["wash_solvent_ml"] == 300
    insole = make_card("insole", "pa12-powder", 4, "", 6, 150, None)
    assert insole["steps"][0]["step"].startswith("Depowder")
    assert insole["cure_batches"] is None
    aligner = make_card("aligner", "tpu-film", 20, "", 6, 150, None)
    assert any("NOT autoclavable" in s["step"] for s in aligner["steps"])
    assert any("autoclave" in f for f in aligner["forbidden"])

    # Batch arithmetic boundary: exactly capacity = 1, one over = 2.
    assert make_card("denture", "denture-resin", 6, "", 6, 150,
                     None)["cure_batches"] == 1
    assert make_card("denture", "denture-resin", 7, "", 6, 150,
                     None)["cure_batches"] == 2

    # Unsafe / unqualified combinations are refused with reasons.
    assert "not an allowed material" in refused("aligner", "model-resin")
    assert "not an allowed material" in refused("surgical-guide",
                                                "pla-filament")
    assert "must not be autoclaved" in refused(
        "aligner", "tpu-film", sterilise="autoclave")
    assert "must not be autoclaved" in refused(
        "anatomical-model", "pla-filament", sterilise="autoclave")
    assert "not an allowed material" in refused("brace", "petg-filament")
    # IFU-route resin may be autoclave-requested (cycle per IFU).
    make_card("surgical-guide", "guide-resin", 1, "", 6, 150, "autoclave")
    assert "qty" in refused("insole", "pa12-powder", qty=0)
    assert "unknown device" in refused("implant", "pa12-powder")

    # CLI end-to-end.
    out = run("--device", "surgical-guide", "--material", "guide-resin",
              "--qty", "8", "--case-id", "SG-261209-00007-3")
    assert out.returncode == 0, out.stderr
    assert "SG-261209-00007-3" in out.stdout
    assert "Post-cure batches" in out.stdout and "**2**" in out.stdout
    bad = run("--device", "aligner", "--material", "tpu-film",
              "--sterilise", "autoclave")
    assert bad.returncode == 2 and "REFUSED" in bad.stderr
    assert "Traceback" not in bad.stderr
    listed = run("--list")
    assert listed.returncode == 0 and "surgical-guide" in listed.stdout
    js = run("--device", "insole", "--material", "tpu-powder", "--json")
    assert json.loads(js.stdout)["device"] == "insole"

    print("OK postprocess-flow-card: 13 combos carded with hold points, "
          "autoclave/unqualified combos refused, batch arithmetic exact")


if __name__ == "__main__":
    main()
