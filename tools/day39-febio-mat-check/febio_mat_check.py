#!/usr/bin/env python3
"""febio-mat-check — Day 39 of dental-lab-tools.

Sanity-check the material parameters inside a FEBio .feb file before
launching a run: Young's modulus / Poisson ratio / density ranges,
Mooney-Rivlin and Ogden stability signs, missing required parameters,
and derived shear/bulk moduli so a units slip is visible at a glance.

Real pain point: FEBio happily runs with E = 2.5e9 in a model built in
mm/MPa (that is 2.5 GPa typed in Pa), with v = 0.5 exactly (singular),
or with a Mooney-Rivlin c1 pasted with the wrong sign — and the run
either diverges after an hour in a queue or, worse, converges to
plausible-looking nonsense. In insole/aligner work the materials are
soft polymers and tissue-like solids, so the plausible ranges are
known; anything orders of magnitude outside them deserves a second
look before compute is spent. This tool lists every material, its
parameters, derived mu/K where defined, and flags the suspicious
ones. It never edits the file.

Assumed unit system: mm - MPa - tonne (the FEBio convention most
dental/biomechanics models use), so E and c1/c2 are read as MPa and
density as tonne/mm^3 (water = 1e-9). If your model uses SI (Pa,
kg/m^3), pass --units si and the range checks scale accordingly.

Checks:
  ERROR (exit 1): E <= 0; v >= 0.5 or v <= -1; density <= 0;
    Mooney-Rivlin c1 + c2 <= 0 or bulk k <= 0; Ogden m_i = 0 or
    c_i = 0; a known material type missing a required parameter;
    non-numeric parameter value.
  WARNING (exit 0, exit 1 with --strict): E outside the plausible
    band for soft/hard device materials (possible Pa-vs-MPa slip is
    called out explicitly); v in [0.49, 0.5) (near-incompressible,
    volumetric locking risk with low-order elements); v < 0
    (auxetic — intentional?); negative c1 or c2 alone; Ogden
    c_i * m_i <= 0 (Drucker stability); k/mu ratio > 1000 (nearly
    incompressible penalty); density far from water-like values;
    unknown material type (parameters listed, not range-checked).
  Nested materials (solid mixture components, biphasic solid phase,
  etc.) are checked recursively and shown indented.

Usage:
    python3 febio_mat_check.py model.feb
    python3 febio_mat_check.py model.feb --units si --json
    python3 febio_mat_check.py --sample > model.feb
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<febio_spec version="4.0">
  <Material>
    <material id="1" name="TPU_film" type="neo-Hookean">
      <density>1.21e-9</density>
      <E>1800</E>
      <v>0.42</v>
    </material>
    <material id="2" name="EVA_insole" type="Mooney-Rivlin">
      <density>0.95e-9</density>
      <c1>0.35</c1>
      <c2>0.12</c2>
      <k>50</k>
    </material>
    <material id="3" name="PDL" type="Ogden">
      <density>1.05e-9</density>
      <c1>0.20</c1><m1>2.5</m1>
      <c2>0.05</c2><m2>6.0</m2>
      <k>20</k>
    </material>
  </Material>
  <Mesh>
    <Nodes name="Object1"><node id="1">0,0,0</node></Nodes>
  </Mesh>
</febio_spec>
"""

# required numeric params per known type (lower-cased type names)
REQUIRED = {
    "neo-hookean": ["E", "v"],
    "elastic": ["E", "v"],
    "isotropic elastic": ["E", "v"],
    "mooney-rivlin": ["c1", "c2", "k"],
    "ogden": ["c1", "m1", "k"],
    "yeoh": ["c1", "c2", "c3", "k"],
    "veronda-westmann": ["c1", "c2", "k"],
    "arruda-boyce": ["mu", "lambda_m", "k"],
    "gent": ["mu", "Jm", "k"],
    "holmes-mow": ["E", "v", "beta"],
}
PARAM_TAGS = {"density", "E", "v", "c1", "c2", "c3", "m1", "m2", "m3",
              "k", "mu", "lambda", "lambda_m", "Jm", "beta", "G", "K"}


class FebError(Exception):
    """Input cannot be read as a FEBio model at all (exit 2)."""


def parse_materials(path: Path) -> list[dict]:
    if not path.is_file():
        raise FebError(f"file not found: {path}")
    if path.stat().st_size == 0:
        raise FebError(f"empty file: {path}")
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise FebError(f"not well-formed XML: {exc}") from exc
    section = None
    for child in root:
        if child.tag.rsplit("}", 1)[-1] == "Material":
            section = child
            break
    if section is None:
        raise FebError("no <Material> section in file")
    mats = [parse_one(el, depth=0) for el in section
            if el.tag.rsplit("}", 1)[-1] == "material"]
    if not mats:
        raise FebError("<Material> section contains no <material> entries")
    return mats


def parse_one(el, depth: int) -> dict:
    params: dict[str, str] = {}
    children = []
    for child in el:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "material":
            children.append(parse_one(child, depth + 1))
        elif tag in PARAM_TAGS:
            params[tag] = (child.text or "").strip()
        elif len(child) == 0 and (child.text or "").strip():
            params.setdefault(tag, (child.text or "").strip())
    return {"id": el.get("id"), "name": el.get("name") or "(unnamed)",
            "type": el.get("type") or "(no type)", "depth": depth,
            "params_raw": params, "children": children}


def check_material(mat: dict, units: str) -> dict:
    """Annotate one material (recursively) with values, derived, flags."""
    scale = 1e6 if units == "si" else 1.0       # Pa vs MPa
    dens_water = 1000.0 if units == "si" else 1e-9
    errors: list[str] = []
    warnings: list[str] = []
    values: dict[str, float] = {}
    for tag, raw in mat["params_raw"].items():
        try:
            values[tag] = float(raw)
        except ValueError:
            errors.append(f"parameter <{tag}> value {raw!r} is not numeric")
    mtype = mat["type"].strip().lower()
    required = REQUIRED.get(mtype)
    if required is None:
        if mat["depth"] == 0 or values:
            warnings.append(f"unknown material type {mat['type']!r} — "
                            "parameters listed but not range-checked")
    else:
        for tag in required:
            if tag not in values and tag not in mat["params_raw"]:
                errors.append(f"{mat['type']} is missing required <{tag}>")

    def modulus_band(value_mpa: float, label: str) -> None:
        if value_mpa <= 0:
            errors.append(f"{label} = {value_mpa:g} MPa must be > 0")
        elif value_mpa > 300_000:
            hint = (" — looks like Pa typed into an MPa model"
                    if units == "mpa" and value_mpa > 1e7 else "")
            warnings.append(
                f"{label} = {value_mpa:g} MPa is stiffer than steel{hint}")
        elif value_mpa < 1e-4:
            warnings.append(
                f"{label} = {value_mpa:g} MPa is softer than any solid "
                "device material — units slip?")

    derived: dict[str, float] = {}
    if "E" in values:
        e_mpa = values["E"] / scale
        modulus_band(e_mpa, "E")
        if "v" in values:
            v = values["v"]
            if v >= 0.5 or v <= -1:
                errors.append(f"v = {v:g} is outside (-1, 0.5) — singular/"
                              "non-physical for isotropic elasticity")
            else:
                if v >= 0.49:
                    warnings.append(f"v = {v:g} is near-incompressible — "
                                    "volumetric locking risk, check element choice")
                if v < 0:
                    warnings.append(f"v = {v:g} < 0 (auxetic) — intentional?")
                if e_mpa > 0:
                    derived["mu_MPa"] = e_mpa / (2 * (1 + v))
                    derived["K_MPa"] = e_mpa / (3 * (1 - 2 * v))
    elif "v" in values and not (values["v"] < 0.5 and values["v"] > -1):
        errors.append(f"v = {values['v']:g} is outside (-1, 0.5)")

    if mtype == "mooney-rivlin" and "c1" in values and "c2" in values:
        c1, c2 = values["c1"] / scale, values["c2"] / scale
        if c1 < 0 or c2 < 0:
            warnings.append(f"negative Mooney-Rivlin coefficient "
                            f"(c1={c1:g}, c2={c2:g} MPa) — sign slip?")
        if c1 + c2 <= 0:
            errors.append(f"c1 + c2 = {c1 + c2:g} MPa <= 0 — no shear stiffness")
        else:
            derived["mu_MPa"] = 2 * (c1 + c2)
    if mtype == "ogden":
        for i in (1, 2, 3):
            c, m = values.get(f"c{i}"), values.get(f"m{i}")
            if c is not None and c == 0:
                errors.append(f"Ogden c{i} = 0 — term contributes nothing")
            if m is not None and m == 0:
                errors.append(f"Ogden m{i} = 0 — degenerate term")
            if c is not None and m is not None and c * m <= 0:
                warnings.append(f"Ogden c{i}*m{i} <= 0 — Drucker stability "
                                "violated, check signs")
    if "k" in values:
        k_mpa = values["k"] / scale
        if k_mpa <= 0:
            errors.append(f"bulk modulus k = {k_mpa:g} MPa must be > 0")
        elif "mu_MPa" in derived and derived["mu_MPa"] > 0:
            ratio = k_mpa / derived["mu_MPa"]
            derived["k_over_mu"] = ratio
            if ratio > 1000:
                warnings.append(f"k/mu = {ratio:.0f} — penalty is very stiff, "
                                "expect slow convergence / locking")
    if "density" in values:
        d = values["density"]
        if d <= 0:
            errors.append(f"density = {d:g} must be > 0")
        elif not (0.1 * dens_water <= d <= 20 * dens_water):
            warnings.append(
                f"density = {d:g} is far from water-like "
                f"({dens_water:g} in {units} units) — units slip?")

    mat.update({"values": values, "derived": derived,
                "errors": errors, "warnings": warnings})
    for child in mat["children"]:
        check_material(child, units)
    return mat


def flatten(mats: list[dict]):
    for mat in mats:
        yield mat
        yield from flatten(mat["children"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Sanity-check FEBio material parameters (ranges, "
                    "stability signs, derived mu/K).")
    ap.add_argument("feb_file", nargs="?", help="FEBio .feb model file")
    ap.add_argument("--units", choices=("mpa", "si"), default="mpa",
                    help="unit system of the model (default mpa: mm-MPa-tonne)")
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
        mats = parse_materials(Path(args.feb_file))
    except FebError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for mat in mats:
        check_material(mat, args.units)
    flat = list(flatten(mats))
    errors = sum(len(m["errors"]) for m in flat)
    warnings = sum(len(m["warnings"]) for m in flat)
    if args.json:
        def strip(m):
            return {k: v for k, v in m.items() if k != "params_raw"} | \
                   {"children": [strip(c) for c in m["children"]]}
        print(json.dumps({"units": args.units,
                          "materials": [strip(m) for m in mats],
                          "errors": errors, "warnings": warnings},
                         indent=2, ensure_ascii=False))
    else:
        for m in flat:
            indent = "  " * m["depth"]
            params = ", ".join(f"{k}={v:g}" for k, v in m["values"].items())
            derived = ", ".join(f"{k}={v:.4g}" for k, v in m["derived"].items())
            print(f"{indent}[{m['id']}] {m['name']} ({m['type']}): {params}"
                  + (f"  -> {derived}" if derived else ""))
            for e in m["errors"]:
                print(f"{indent}  ERROR: {e}")
            for w in m["warnings"]:
                print(f"{indent}  warning: {w}")
        print(f"TOTAL: {len(flat)} material(s), {errors} error(s), "
              f"{warnings} warning(s) [units: {args.units}]")
    if errors or (args.strict and warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
