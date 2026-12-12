#!/usr/bin/env python3
"""febio-bc-summary — Day 40 of dental-lab-tools.

Summarise the boundary conditions, loads, contacts and constraints in
a FEBio .feb file, and catch dangling references before the run:
node sets / surfaces that no longer exist, load curves that were
never defined, contacts missing a side.

Real pain point: after re-meshing an insole or aligner model in a
pre-processor, the node set named "fixed_bottom" quietly becomes
"fixed_bottom1", a contact's secondary surface is renamed, or a load
curve id is renumbered. The .feb still looks fine in a text editor;
FEBio only complains once the job starts — on a remote queue that
means discovering the typo from an error log instead of results.
This tool prints, in one screen, every BC/load/contact with its
target set, dofs, value and load curve, cross-checks each reference
against the sets actually defined in <Mesh> and the load controllers
in <LoadData>, and flags the classic setup mistakes: no boundary
condition at all (rigid-body motion), a contact with one side
missing, negative friction, non-positive penalty.

What it parses (FEBio 4, plus common FEBio 3 legacy tags):
  * <Mesh> set names: <NodeSet>, <Surface>, <ElementSet>, and the
    named <Nodes>/<Elements> blocks
  * <Boundary><bc name type node_set> with x/y/z_dof flags, or
    prescribed dof/value (+ lc attribute); legacy <fix>/<prescribe>
  * <Loads><nodal_load>/<surface_load>/<body_load> with surface /
    node_set target, dof, value/pressure (+ lc)
  * <Contact><contact name type> primary/secondary surfaces (text
    content or surface type="primary" child), penalty, friction_coeff
  * <Constraints> entries by name/type
  * <LoadData><load_controller id> definitions

Checks:
  ERROR (exit 1): BC/load referencing an undefined node set/surface;
    contact primary/secondary missing or undefined; lc="N"
    referencing an undefined load controller; penalty <= 0.
  WARNING (exit 0, exit 1 with --strict): no <Boundary> entries at
    all; duplicate BC/contact names; friction_coeff < 0 or > 2;
    prescribed BC or load with no value; load controller defined
    but never referenced.
  Unreadable input (not XML, empty, no <Mesh>): exit 2.

Usage:
    python3 febio_bc_summary.py model.feb
    python3 febio_bc_summary.py model.feb --json
    python3 febio_bc_summary.py --sample > model.feb
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<febio_spec version="4.0">
  <Mesh>
    <Nodes name="Object1"><node id="1">0,0,0</node></Nodes>
    <NodeSet name="fixed_bottom"><node id="1"/></NodeSet>
    <NodeSet name="top_nodes"><node id="2"/></NodeSet>
    <Surface name="insole_bottom"><quad4 id="1">1,2,3,4</quad4></Surface>
    <Surface name="ground_top"><quad4 id="2">5,6,7,8</quad4></Surface>
  </Mesh>
  <Boundary>
    <bc name="FixBottom" type="zero displacement" node_set="fixed_bottom">
      <x_dof>1</x_dof><y_dof>1</y_dof><z_dof>1</z_dof>
    </bc>
    <bc name="Compress" type="prescribed displacement" node_set="top_nodes">
      <dof>z</dof><value lc="1">-2.0</value><relative>0</relative>
    </bc>
  </Boundary>
  <Loads>
    <surface_load name="Pressure" type="pressure" surface="insole_bottom">
      <pressure lc="1">0.05</pressure>
    </surface_load>
  </Loads>
  <Contact>
    <contact name="GroundContact" type="sliding-elastic">
      <primary>insole_bottom</primary>
      <secondary>ground_top</secondary>
      <penalty>100</penalty>
      <friction_coeff>0.3</friction_coeff>
    </contact>
  </Contact>
  <LoadData>
    <load_controller id="1" type="loadcurve">
      <interpolate>LINEAR</interpolate>
      <points><point>0,0</point><point>1,1</point></points>
    </load_controller>
  </LoadData>
</febio_spec>
"""


class FebError(Exception):
    """Input cannot be read as a FEBio model at all (exit 2)."""


def tag_of(el) -> str:
    return el.tag.rsplit("}", 1)[-1]


def child_text(el, name: str) -> str | None:
    for child in el:
        if tag_of(child) == name:
            return (child.text or "").strip() or None
    return None


def parse(path: Path) -> dict:
    if not path.is_file():
        raise FebError(f"file not found: {path}")
    if path.stat().st_size == 0:
        raise FebError(f"empty file: {path}")
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise FebError(f"not well-formed XML: {exc}") from exc

    sections = {tag_of(c): c for c in root}
    if "Mesh" not in sections:
        raise FebError("no <Mesh> section in file")

    node_sets, surfaces, elem_sets = set(), set(), set()
    for el in sections["Mesh"]:
        t, name = tag_of(el), el.get("name")
        if not name:
            continue
        if t in ("NodeSet", "Nodes"):
            node_sets.add(name)
        elif t == "Surface":
            surfaces.add(name)
        elif t in ("ElementSet", "Elements"):
            elem_sets.add(name)

    load_curves = {}
    if "LoadData" in sections:
        for el in sections["LoadData"]:
            if tag_of(el) == "load_controller" and el.get("id") is not None:
                load_curves[str(el.get("id"))] = el.get("type") or "loadcurve"

    result = {"node_sets": sorted(node_sets), "surfaces": sorted(surfaces),
              "element_sets": sorted(elem_sets),
              "load_curves": load_curves,
              "boundary": [], "loads": [], "contacts": [],
              "constraints": [], "errors": [], "warnings": []}
    referenced_lc: set[str] = set()

    def check_lc(owner: str, lc: str | None) -> None:
        if lc is None:
            return
        referenced_lc.add(str(lc))
        if str(lc) not in load_curves:
            result["errors"].append(
                f"{owner} references load curve lc={lc}, "
                "which is not defined in <LoadData>")

    def value_and_lc(el, *names: str):
        for child in el:
            if tag_of(child) in names:
                return (child.text or "").strip() or None, child.get("lc")
        return None, None

    if "Boundary" in sections:
        for el in sections["Boundary"]:
            t = tag_of(el)
            if t == "bc":
                dofs = [d for d in ("x", "y", "z")
                        if (child_text(el, f"{d}_dof") or "0") not in ("0", "")]
                dof = child_text(el, "dof")
                if dof:
                    dofs = [dof]
                value, lc = value_and_lc(el, "value")
                entry = {"name": el.get("name") or "(unnamed)",
                         "type": el.get("type") or "(no type)",
                         "node_set": el.get("node_set"),
                         "dofs": dofs, "value": value, "lc": lc}
            elif t in ("fix", "prescribe"):  # FEBio 3 legacy
                entry = {"name": el.get("name") or f"(legacy {t})",
                         "type": t, "node_set": el.get("node_set"),
                         "dofs": (el.get("bc") or "").split(",") if el.get("bc") else [],
                         "value": (el.text or "").strip() or el.get("scale"),
                         "lc": el.get("lc")}
            else:
                continue
            result["boundary"].append(entry)
            if entry["node_set"] and entry["node_set"] not in node_sets:
                result["errors"].append(
                    f"boundary '{entry['name']}' references node set "
                    f"'{entry['node_set']}', not defined in <Mesh> "
                    f"(defined: {sorted(node_sets)})")
            if "prescribed" in entry["type"] and entry["value"] is None:
                result["warnings"].append(
                    f"boundary '{entry['name']}' is prescribed but has no <value>")
            check_lc(f"boundary '{entry['name']}'", entry["lc"])

    if "Loads" in sections:
        for el in sections["Loads"]:
            t = tag_of(el)
            if t not in ("nodal_load", "surface_load", "body_load"):
                continue
            value, lc = value_and_lc(el, "value", "pressure", "force")
            entry = {"name": el.get("name") or "(unnamed)",
                     "kind": t, "type": el.get("type") or "(no type)",
                     "node_set": el.get("node_set"),
                     "surface": el.get("surface"),
                     "dof": child_text(el, "dof"),
                     "value": value, "lc": lc}
            result["loads"].append(entry)
            if entry["node_set"] and entry["node_set"] not in node_sets:
                result["errors"].append(
                    f"load '{entry['name']}' references undefined node set "
                    f"'{entry['node_set']}'")
            if entry["surface"] and entry["surface"] not in surfaces:
                result["errors"].append(
                    f"load '{entry['name']}' references undefined surface "
                    f"'{entry['surface']}'")
            if value is None:
                result["warnings"].append(
                    f"load '{entry['name']}' has no value/pressure")
            check_lc(f"load '{entry['name']}'", lc)

    if "Contact" in sections:
        for el in sections["Contact"]:
            if tag_of(el) != "contact":
                continue
            primary = child_text(el, "primary")
            secondary = child_text(el, "secondary")
            for child in el:  # FEBio 3 style <surface type="primary">name
                if tag_of(child) == "surface":
                    if child.get("type") == "primary":
                        primary = primary or (child.text or "").strip() or None
                    elif child.get("type") == "secondary":
                        secondary = secondary or (child.text or "").strip() or None
            entry = {"name": el.get("name") or "(unnamed)",
                     "type": el.get("type") or "(no type)",
                     "primary": primary, "secondary": secondary,
                     "penalty": child_text(el, "penalty"),
                     "friction_coeff": child_text(el, "friction_coeff")}
            result["contacts"].append(entry)
            for side in ("primary", "secondary"):
                surf = entry[side]
                if not surf:
                    result["errors"].append(
                        f"contact '{entry['name']}' has no {side} surface")
                elif surf not in surfaces:
                    result["errors"].append(
                        f"contact '{entry['name']}' {side} surface '{surf}' "
                        f"is not defined in <Mesh> (defined: {sorted(surfaces)})")
            if entry["penalty"] is not None:
                try:
                    if float(entry["penalty"]) <= 0:
                        result["errors"].append(
                            f"contact '{entry['name']}' penalty "
                            f"{entry['penalty']} must be > 0")
                except ValueError:
                    result["errors"].append(
                        f"contact '{entry['name']}' penalty "
                        f"{entry['penalty']!r} is not numeric")
            if entry["friction_coeff"] is not None:
                try:
                    mu = float(entry["friction_coeff"])
                    if mu < 0 or mu > 2:
                        result["warnings"].append(
                            f"contact '{entry['name']}' friction_coeff "
                            f"{mu:g} is outside [0, 2] — check the value")
                except ValueError:
                    result["warnings"].append(
                        f"contact '{entry['name']}' friction_coeff "
                        f"{entry['friction_coeff']!r} is not numeric")

    if "Constraints" in sections:
        for el in sections["Constraints"]:
            result["constraints"].append(
                {"name": el.get("name") or "(unnamed)", "type": tag_of(el)})

    if not result["boundary"]:
        result["warnings"].append(
            "no boundary conditions at all — rigid-body motion / singular "
            "system unless contacts/constraints hold the model")
    for kind in ("boundary", "contacts"):
        names = [e["name"] for e in result[kind]]
        for name in sorted({n for n in names if names.count(n) > 1}):
            result["warnings"].append(f"duplicate {kind} name '{name}'")
    for lc in sorted(set(load_curves) - referenced_lc):
        result["warnings"].append(
            f"load curve lc={lc} is defined but never referenced")
    return result


def render(result: dict) -> str:
    lines = [f"sets: {len(result['node_sets'])} node set(s) "
             f"{result['node_sets']}, {len(result['surfaces'])} surface(s) "
             f"{result['surfaces']}, load curve(s) "
             f"{sorted(result['load_curves'])}"]
    for e in result["boundary"]:
        extra = f" value={e['value']}" if e["value"] is not None else ""
        extra += f" lc={e['lc']}" if e["lc"] else ""
        lines.append(f"BC      {e['name']} ({e['type']}) on "
                     f"'{e['node_set']}' dofs={','.join(e['dofs']) or '-'}{extra}")
    for e in result["loads"]:
        target = e["surface"] or e["node_set"] or "-"
        extra = f" value={e['value']}" if e["value"] is not None else ""
        extra += f" lc={e['lc']}" if e["lc"] else ""
        lines.append(f"LOAD    {e['name']} ({e['kind']}/{e['type']}) on "
                     f"'{target}'{extra}")
    for e in result["contacts"]:
        lines.append(f"CONTACT {e['name']} ({e['type']}): "
                     f"{e['primary']} <-> {e['secondary']} "
                     f"penalty={e['penalty']} friction={e['friction_coeff']}")
    for e in result["constraints"]:
        lines.append(f"CONSTR  {e['name']} ({e['type']})")
    for e in result["errors"]:
        lines.append(f"ERROR: {e}")
    for w in result["warnings"]:
        lines.append(f"warning: {w}")
    lines.append(f"TOTAL: {len(result['boundary'])} BC(s), "
                 f"{len(result['loads'])} load(s), "
                 f"{len(result['contacts'])} contact(s), "
                 f"{len(result['constraints'])} constraint(s), "
                 f"{len(result['errors'])} error(s), "
                 f"{len(result['warnings'])} warning(s)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Summarise FEBio boundary/load/contact definitions "
                    "and check for dangling set / load-curve references.")
    ap.add_argument("feb_file", nargs="?", help="FEBio .feb model file")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--strict", action="store_true",
                    help="warnings also fail (exit 1)")
    ap.add_argument("--sample", action="store_true",
                    help="print a synthetic sample .feb and exit")
    args = ap.parse_args(argv)

    if args.sample:
        print(SAMPLE, end="")
        return 0
    if not args.feb_file:
        ap.error("feb_file is required (or use --sample)")
    try:
        result = parse(Path(args.feb_file))
    except FebError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(render(result))
    if result["errors"] or (args.strict and result["warnings"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
