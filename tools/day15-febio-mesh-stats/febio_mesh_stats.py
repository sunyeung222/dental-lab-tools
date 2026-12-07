#!/usr/bin/env python3
"""febio-mesh-stats — Day 15 of dental-lab-tools.

Pre-flight check of a FEBio .feb model file: node/element counts per
set, material list, which element sets use which material, and the
structural mistakes that otherwise only surface after the solver
starts.

Real pain point: an orthotic-insole or clear-aligner FEBio model is
easily tens of MB. After re-meshing or swapping a parameter set, the
questions before launching a run are simple — how many nodes, how
many hex8/tet4/tri3 elements in each part, which material is bound
to which part, is there a leftover material that nothing references,
or worse, a part bound to a material that no longer exists? FEBio
only complains about the last one once the run starts, which on a
remote machine means queueing, waiting, and finding an error log
instead of results. This tool answers all of it in about a second,
before the run is launched.

What it parses (FEBio 3/4 common structure, streamed with
xml.etree so large files do not need to fit in memory as a tree):
  * <Mesh><Nodes name="..."><node id="..."/> ... node sets
  * <Mesh><Elements name="..." type="hex8|tet4|tri3|quad4|...">
        <elem id="..."/> ... element sets
  * <Material><material id="..." name="..." type="..."/> materials
  * <MeshDomains><SolidDomain name="..." mat="..."/> (also
    ShellDomain / BeamDomain / ...) binding element sets to
    materials; the mat value is matched against material name first,
    then material id (older files), and the legacy mat attribute on
    <Elements> itself is honoured too.

Checks:
  * ERROR (exit 1): an element set bound to a material that does not
    exist; a MeshDomain naming an element set that does not exist;
    duplicate node id, duplicate element id, duplicate material id.
  * WARNING (exit 0, or exit 1 with --strict): orphan material
    (defined, referenced by nothing — usually a leftover from an
    earlier parameter set); element set with no material bound;
    empty element/node set.
  * Unreadable input (not XML, empty file, no <Mesh> section):
    clear message, exit 2.

Usage:
    python3 febio_mesh_stats.py model.feb
    python3 febio_mesh_stats.py model.feb --json
    python3 febio_mesh_stats.py model.feb --strict
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


class FebError(Exception):
    """Input cannot be read as a FEBio model at all (exit 2)."""


def parse_feb(path: Path) -> dict:
    """Stream-parse a .feb file into counts, sets, materials, bindings."""
    if not path.is_file():
        raise FebError(f"file not found: {path}")
    if path.stat().st_size == 0:
        raise FebError(f"empty file: {path}")

    root_tag = None
    febio_version = None
    saw_mesh = False
    node_sets: list[dict] = []       # {name, count}
    elem_sets: list[dict] = []       # {name, type, count, mat_attr}
    materials: list[dict] = []       # {id, name, type}
    domains: list[dict] = []         # {domain, name, mat}
    node_ids: Counter = Counter()
    elem_ids: Counter = Counter()

    stack: list[str] = []
    current_node_set: dict | None = None
    current_elem_set: dict | None = None

    try:
        context = ET.iterparse(str(path), events=("start", "end"))
        for event, elem in context:
            tag = elem.tag.rsplit("}", 1)[-1]  # strip any namespace
            if event == "start":
                if root_tag is None:
                    root_tag = tag
                    febio_version = elem.get("version")
                parent = stack[-1] if stack else None
                if tag == "Mesh":
                    saw_mesh = True
                elif tag == "Nodes" and "Mesh" in stack:
                    current_node_set = {"name": elem.get("name") or "(unnamed)",
                                        "count": 0}
                    node_sets.append(current_node_set)
                elif tag == "Elements" and "Mesh" in stack:
                    current_elem_set = {
                        "name": elem.get("name") or "(unnamed)",
                        "type": elem.get("type") or "(no type)",
                        "count": 0,
                        "mat_attr": elem.get("mat"),
                    }
                    elem_sets.append(current_elem_set)
                elif tag == "material" and parent == "Material":
                    materials.append({
                        "id": elem.get("id"),
                        "name": elem.get("name") or "(unnamed)",
                        "type": elem.get("type") or "(no type)",
                    })
                elif tag.endswith("Domain") and parent == "MeshDomains":
                    domains.append({
                        "domain": tag,
                        "name": elem.get("name") or "(unnamed)",
                        "mat": elem.get("mat"),
                    })
                stack.append(tag)
            else:  # end event
                if tag == "node" and current_node_set is not None:
                    current_node_set["count"] += 1
                    nid = elem.get("id")
                    if nid is not None:
                        node_ids[nid] += 1
                elif tag == "elem" and current_elem_set is not None:
                    current_elem_set["count"] += 1
                    eid = elem.get("id")
                    if eid is not None:
                        elem_ids[eid] += 1
                elif tag == "Nodes":
                    current_node_set = None
                elif tag == "Elements":
                    current_elem_set = None
                if stack and stack[-1] == tag:
                    stack.pop()
                elem.clear()
    except ET.ParseError as exc:
        raise FebError(f"not well-formed XML ({exc}): {path}") from exc
    except OSError as exc:
        raise FebError(f"cannot read {path}: {exc}") from exc

    if not saw_mesh:
        raise FebError(
            f"no <Mesh> section found (root element <{root_tag}>) — "
            f"is this a FEBio .feb file? {path}")

    return {
        "file": str(path),
        "root_tag": root_tag,
        "febio_version": febio_version,
        "node_sets": node_sets,
        "elem_sets": elem_sets,
        "materials": materials,
        "domains": domains,
        "node_ids": node_ids,
        "elem_ids": elem_ids,
    }


def analyse(raw: dict) -> dict:
    """Resolve material bindings and run the structural checks."""
    warnings: list[dict] = []
    errors: list[dict] = []

    def warn(code: str, message: str) -> None:
        warnings.append({"code": code, "message": message})

    def error(code: str, message: str) -> None:
        errors.append({"code": code, "message": message})

    if raw["root_tag"] != "febio_spec":
        warn("unexpected-root",
             f"root element is <{raw['root_tag']}>, expected <febio_spec>")

    materials = raw["materials"]
    by_name = {}
    by_id = {}
    for mat in materials:
        by_name.setdefault(mat["name"], mat)
        if mat["id"] is not None:
            if mat["id"] in by_id:
                error("duplicate-material-id",
                      f"material id {mat['id']} is defined more than once "
                      f"('{by_id[mat['id']]['name']}' and '{mat['name']}')")
            by_id.setdefault(mat["id"], mat)

    def resolve(ref: str | None) -> dict | None:
        """mat= may carry a material name (FEBio 4) or id (older files)."""
        if ref is None:
            return None
        return by_name.get(ref) or by_id.get(ref)

    # Bindings: MeshDomains first, legacy Elements mat= as fallback.
    domain_binding: dict[str, dict] = {}
    elem_set_names = {es["name"] for es in raw["elem_sets"]}
    for dom in raw["domains"]:
        if dom["name"] not in elem_set_names:
            error("domain-unknown-element-set",
                  f"{dom['domain']} '{dom['name']}' does not match any "
                  f"<Elements> set in the mesh")
            continue
        domain_binding[dom["name"]] = dom

    total_elements = sum(es["count"] for es in raw["elem_sets"])
    elem_sets_out = []
    material_use: dict[str, list[dict]] = {m["name"]: [] for m in materials}
    for es in raw["elem_sets"]:
        dom = domain_binding.get(es["name"])
        ref = dom["mat"] if dom else es["mat_attr"]
        bound_via = (dom["domain"] if dom
                     else "Elements mat attribute" if es["mat_attr"] else None)
        mat = resolve(ref)
        if es["count"] == 0:
            warn("empty-element-set",
                 f"element set '{es['name']}' ({es['type']}) contains "
                 f"no elements")
        if ref is None:
            warn("element-set-no-material",
                 f"element set '{es['name']}' ({es['type']}, "
                 f"{es['count']} elements) has no material bound "
                 f"(no MeshDomain, no mat attribute)")
        elif mat is None:
            error("unknown-material",
                  f"element set '{es['name']}' is bound via {bound_via} "
                  f"to material '{ref}', which is not defined in "
                  f"<Material>")
        else:
            material_use[mat["name"]].append(
                {"element_set": es["name"], "elements": es["count"]})
        elem_sets_out.append({
            "name": es["name"],
            "type": es["type"],
            "elements": es["count"],
            "material_ref": ref,
            "material": mat["name"] if mat else None,
            "bound_via": bound_via,
        })

    materials_out = []
    for mat in materials:
        used_by = material_use[mat["name"]]
        used_elements = sum(u["elements"] for u in used_by)
        if not used_by:
            warn("orphan-material",
                 f"material '{mat['name']}' (id {mat['id']}, "
                 f"type {mat['type']}) is defined but referenced by "
                 f"no element set — leftover from an earlier "
                 f"parameter set?")
        materials_out.append({
            "id": mat["id"],
            "name": mat["name"],
            "type": mat["type"],
            "referenced_by": used_by,
            "elements": used_elements,
            "share_pct": (round(100.0 * used_elements / total_elements, 1)
                          if total_elements else 0.0),
        })

    for ns in raw["node_sets"]:
        if ns["count"] == 0:
            warn("empty-node-set",
                 f"node set '{ns['name']}' contains no nodes")

    def duplicate_report(counter: Counter, kind: str) -> list[str]:
        dups = sorted((i for i, c in counter.items() if c > 1),
                      key=lambda s: (len(s), s))
        if dups:
            shown = ", ".join(dups[:10])
            more = f" (+{len(dups) - 10} more)" if len(dups) > 10 else ""
            error(f"duplicate-{kind}-id",
                  f"{len(dups)} duplicate {kind} id(s): {shown}{more}")
        return dups

    dup_nodes = duplicate_report(raw["node_ids"], "node")
    dup_elems = duplicate_report(raw["elem_ids"], "element")

    return {
        "file": raw["file"],
        "febio_version": raw["febio_version"],
        "nodes": {
            "total": sum(ns["count"] for ns in raw["node_sets"]),
            "sets": raw["node_sets"],
            "duplicate_ids": dup_nodes,
        },
        "elements": {
            "total": total_elements,
            "sets": elem_sets_out,
            "duplicate_ids": dup_elems,
        },
        "materials": materials_out,
        "warnings": warnings,
        "errors": errors,
    }


def print_report(report: dict) -> None:
    version = report["febio_version"]
    print(f"{report['file']}"
          + (f"  (febio_spec version {version})" if version else ""))
    nodes = report["nodes"]
    print(f"\nNodes: {nodes['total']} total")
    for ns in nodes["sets"]:
        print(f"  {ns['name']:<28} {ns['count']:>10}")
    elements = report["elements"]
    print(f"\nElements: {elements['total']} total")
    for es in elements["sets"]:
        mat = es["material"] or (
            f"?? '{es['material_ref']}' (not defined)"
            if es["material_ref"] else "(no material bound)")
        print(f"  {es['name']:<28} {es['type']:<8} {es['elements']:>10}"
              f"   material: {mat}")
    print("\nMaterials:")
    if not report["materials"]:
        print("  (none defined)")
    for mat in report["materials"]:
        if mat["referenced_by"]:
            used = ", ".join(
                f"{u['element_set']} ({u['elements']})"
                for u in mat["referenced_by"])
            print(f"  [{mat['id']}] {mat['name']}  type={mat['type']}"
                  f"  -> {used}  = {mat['elements']} elements"
                  f" ({mat['share_pct']}%)")
        else:
            print(f"  [{mat['id']}] {mat['name']}  type={mat['type']}"
                  f"  -> not referenced by any element set")
    for w in report["warnings"]:
        print(f"\nWARNING: {w['message']}")
    for e in report["errors"]:
        print(f"\nERROR: {e['message']}")
    if report["errors"]:
        print(f"\nResult: {len(report['errors'])} error(s), "
              f"{len(report['warnings'])} warning(s) — fix before running.")
    elif report["warnings"]:
        print(f"\nResult: no errors, {len(report['warnings'])} warning(s).")
    else:
        print("\nResult: clean — no errors, no warnings.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="febio_mesh_stats.py",
        description="Pre-flight check of a FEBio .feb file: node/element "
                    "counts per set, material bindings, orphan materials, "
                    "dangling material references and duplicate ids — "
                    "before the solver run, not after.")
    parser.add_argument("feb_file", help="path to the .feb model file")
    parser.add_argument("--json", action="store_true",
                        help="emit the report as JSON instead of text")
    parser.add_argument("--strict", action="store_true",
                        help="treat warnings (e.g. orphan materials) as "
                             "failures too (exit 1)")
    args = parser.parse_args(argv)

    try:
        report = analyse(parse_feb(Path(args.feb_file)))
    except FebError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print_report(report)

    if report["errors"]:
        return 1
    if args.strict and report["warnings"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
