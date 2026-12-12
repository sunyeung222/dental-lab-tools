#!/usr/bin/env python3
"""Self-test for febio_bc_summary.py — synthetic .feb files only."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import febio_bc_summary as fbs

CHECKS = 0


def ok(cond, msg):
    global CHECKS
    CHECKS += 1
    if not cond:
        print(f"FAIL: {msg}")
        raise SystemExit(1)


def parse_xml(xml):
    with tempfile.NamedTemporaryFile("w", suffix=".feb", delete=False) as f:
        f.write(xml)
        name = f.name
    return fbs.parse(Path(name))


MESH = ('<Mesh><Nodes name="Obj"><node id="1">0,0,0</node></Nodes>'
        '<NodeSet name="fixed"><node id="1"/></NodeSet>'
        '<Surface name="top"><quad4 id="1">1,2,3,4</quad4></Surface>'
        '<Surface name="bottom"><quad4 id="2">5,6,7,8</quad4></Surface></Mesh>')


def model(*sections):
    return f'<febio_spec version="4.0">{MESH}{"".join(sections)}</febio_spec>'


# 1. sample parses clean with expected inventory
res = parse_xml(fbs.SAMPLE)
ok(not res["errors"] and not res["warnings"],
   f"sample clean: {res['errors']} {res['warnings']}")
ok(len(res["boundary"]) == 2 and len(res["loads"]) == 1
   and len(res["contacts"]) == 1, "sample inventory")
ok(res["boundary"][0]["dofs"] == ["x", "y", "z"], "zero-disp dofs")
ok(res["boundary"][1]["value"] == "-2.0" and res["boundary"][1]["lc"] == "1",
   "prescribed value + lc")
ok("GroundContact" in fbs.render(res), "render shows contact")

# 2. dangling node set (renamed after re-mesh) is an error naming defined sets
res = parse_xml(model(
    '<Boundary><bc name="Fix" type="zero displacement" '
    'node_set="fixed_bottom1"><x_dof>1</x_dof></bc></Boundary>'))
ok(any("fixed_bottom1" in e and "not defined" in e for e in res["errors"]),
   f"dangling node set: {res['errors']}")

# 3. undefined load curve; defined-but-unreferenced curve warning
res = parse_xml(model(
    '<Boundary><bc name="D" type="prescribed displacement" node_set="fixed">'
    '<dof>z</dof><value lc="7">-1</value></bc></Boundary>'
    '<LoadData><load_controller id="1" type="loadcurve"/></LoadData>'))
ok(any("lc=7" in e for e in res["errors"]), "undefined lc error")
ok(any("lc=1" in w and "never referenced" in w for w in res["warnings"]),
   "unreferenced lc warning")

# 4. contact: missing secondary, undefined surface, bad penalty/friction
res = parse_xml(model(
    '<Boundary><bc name="F" type="zero displacement" node_set="fixed">'
    '<z_dof>1</z_dof></bc></Boundary>'
    '<Contact><contact name="C1" type="sliding-elastic">'
    '<primary>top</primary><penalty>0</penalty>'
    '<friction_coeff>-0.5</friction_coeff></contact>'
    '<contact name="C2" type="tied"><primary>top</primary>'
    '<secondary>gone</secondary></contact></Contact>'))
errs = " | ".join(res["errors"])
ok("no secondary surface" in errs, "missing secondary")
ok("'gone'" in errs, "undefined contact surface")
ok("penalty 0 must be > 0" in errs, "penalty<=0 error")
ok(any("friction_coeff" in w for w in res["warnings"]), "friction warning")

# 5. legacy FEBio 3 tags: fix / prescribe / surface type=primary
res = parse_xml(model(
    '<Boundary><fix bc="x,y,z" node_set="fixed"/>'
    '<prescribe bc="z" node_set="fixed" lc="1">-1.5</prescribe></Boundary>'
    '<Contact><contact type="sliding-elastic">'
    '<surface type="primary">top</surface>'
    '<surface type="secondary">bottom</surface></contact></Contact>'
    '<LoadData><load_controller id="1" type="loadcurve"/></LoadData>'))
ok(not res["errors"], f"legacy clean: {res['errors']}")
ok(res["boundary"][0]["dofs"] == ["x", "y", "z"], "legacy fix dofs")
ok(res["contacts"][0]["primary"] == "top", "legacy contact primary")

# 6. no boundary at all -> rigid-body warning; duplicate names warning
res = parse_xml(model('<Loads><surface_load name="P" type="pressure" '
                      'surface="top"><pressure>0.1</pressure>'
                      '</surface_load></Loads>'))
ok(any("no boundary conditions" in w for w in res["warnings"]),
   "no-BC warning")
res = parse_xml(model(
    '<Boundary>'
    '<bc name="F" type="zero displacement" node_set="fixed"><z_dof>1</z_dof></bc>'
    '<bc name="F" type="zero displacement" node_set="fixed"><x_dof>1</x_dof></bc>'
    '</Boundary>'))
ok(any("duplicate boundary name 'F'" in w for w in res["warnings"]),
   "duplicate name warning")

# 7. prescribed without value; load on undefined surface
res = parse_xml(model(
    '<Boundary><bc name="D" type="prescribed displacement" '
    'node_set="fixed"><dof>z</dof></bc></Boundary>'
    '<Loads><surface_load name="P" type="pressure" surface="nope">'
    '<pressure>1</pressure></surface_load></Loads>'))
ok(any("no <value>" in w for w in res["warnings"]), "prescribed no value")
ok(any("undefined surface 'nope'" in e for e in res["errors"]),
   "load undefined surface")

# 8. unreadable inputs
for bad in ("", "not xml", "<febio_spec><Material/></febio_spec>"):
    with tempfile.NamedTemporaryFile("w", suffix=".feb", delete=False) as f:
        f.write(bad)
        name = f.name
    try:
        fbs.parse(Path(name))
        ok(False, f"bad input accepted: {bad!r}")
    except fbs.FebError:
        ok(True, "FebError raised")

# 9. CLI end-to-end
here = Path(__file__).parent
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    sample = subprocess.run([sys.executable, str(here / "febio_bc_summary.py"),
                             "--sample"], capture_output=True, text=True)
    ok(sample.returncode == 0 and "GroundContact" in sample.stdout, "--sample")
    (td / "model.feb").write_text(sample.stdout)
    run = subprocess.run([sys.executable, str(here / "febio_bc_summary.py"),
                          str(td / "model.feb")], capture_output=True, text=True)
    ok(run.returncode == 0 and "TOTAL: 2 BC(s)" in run.stdout,
       f"CLI summary: {run.stdout}")
    run = subprocess.run([sys.executable, str(here / "febio_bc_summary.py"),
                          str(td / "model.feb"), "--json"],
                         capture_output=True, text=True)
    ok(json.loads(run.stdout)["contacts"][0]["friction_coeff"] == "0.3",
       "CLI JSON")
    (td / "bad.feb").write_text(model(
        '<Boundary><bc name="F" type="zero displacement" node_set="gone">'
        '<z_dof>1</z_dof></bc></Boundary>'))
    run = subprocess.run([sys.executable, str(here / "febio_bc_summary.py"),
                          str(td / "bad.feb")], capture_output=True, text=True)
    ok(run.returncode == 1 and "ERROR" in run.stdout, "CLI error exit 1")
    run = subprocess.run([sys.executable, str(here / "febio_bc_summary.py"),
                          str(td / "nope.feb")], capture_output=True, text=True)
    ok(run.returncode == 2, "CLI missing exit 2")
run = subprocess.run([sys.executable, str(here / "febio_bc_summary.py"),
                      "--help"], capture_output=True, text=True)
ok(run.returncode == 0 and "--strict" in run.stdout, "--help")

print(f"febio-bc-summary self-test: {CHECKS} checks passed")
