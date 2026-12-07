"""Self-test for febio_mesh_stats.py.

Synthetic FEBio models, shaped like a real orthotic-insole run:
- insole model: hex8 insole body (120) + tet4 foot (300) + tri3
  contact shell (80) = 500 elements, 350 nodes in two node sets,
  three materials bound via MeshDomains (SolidDomain/ShellDomain)
  plus one orphan material left over from an earlier parameter set
  -> counts/shares asserted, orphan WARNING, exit 0; --strict exit 1;
  --json parsed and asserted field by field
- bad file: element set bound to a material that does not exist
  -> ERROR, exit 1 (the failure this tool exists to catch pre-run)
- duplicate node id and duplicate element id -> ERROR, exit 1
- legacy style: material bound by the mat="1" id attribute on
  <Elements> itself, plus an empty element set -> resolves, WARNING
- boundary: garbage text, empty file, XML without <Mesh>, missing
  file -> clear error, exit 2; --help works
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "febio_mesh_stats.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def nodes_xml(name, first_id, count):
    lines = [f'    <Nodes name="{name}">']
    for i in range(count):
        nid = first_id + i
        lines.append(f'      <node id="{nid}">'
                     f'{i % 50}.0,{i % 30}.0,{i % 10}.0</node>')
    lines.append("    </Nodes>")
    return "\n".join(lines)


def elems_xml(name, etype, first_id, count, nodes_per_elem, node_pool,
              mat=None):
    mat_attr = f' mat="{mat}"' if mat else ""
    lines = [f'    <Elements name="{name}" type="{etype}"{mat_attr}>']
    for i in range(count):
        eid = first_id + i
        conn = ",".join(str(node_pool[(i * nodes_per_elem + j)
                                      % len(node_pool)])
                        for j in range(nodes_per_elem))
        lines.append(f'      <elem id="{eid}">{conn}</elem>')
    lines.append("    </Elements>")
    return "\n".join(lines)


def insole_model(orphan=True, foot_mat="FootTissue"):
    """hex8 insole + tet4 foot + tri3 contact shell, 500 elements."""
    insole_nodes = list(range(1, 201))        # 200 nodes
    foot_nodes = list(range(201, 351))        # 150 nodes
    orphan_xml = ('    <material id="4" name="OldTPU_v1" '
                  'type="neo-Hookean"/>\n') if orphan else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<febio_spec version="4.0">
  <Material>
    <material id="1" name="InsoleTPU" type="neo-Hookean"/>
    <material id="2" name="FootTissue" type="Mooney-Rivlin"/>
    <material id="3" name="ContactShell" type="elastic"/>
{orphan_xml}  </Material>
  <Mesh>
{nodes_xml("InsoleNodes", 1, 200)}
{nodes_xml("FootNodes", 201, 150)}
{elems_xml("InsoleBody", "hex8", 1, 120, 8, insole_nodes)}
{elems_xml("Foot", "tet4", 1001, 300, 4, foot_nodes)}
{elems_xml("ContactSurface", "tri3", 2001, 80, 3, insole_nodes)}
  </Mesh>
  <MeshDomains>
    <SolidDomain name="InsoleBody" mat="InsoleTPU"/>
    <SolidDomain name="Foot" mat="{foot_mat}"/>
    <ShellDomain name="ContactSurface" mat="ContactShell"/>
  </MeshDomains>
</febio_spec>
"""


def write(tmp, name, text):
    path = Path(tmp) / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_insole_model_counts_and_orphan_warning():
    with tempfile.TemporaryDirectory() as tmp:
        feb = write(tmp, "insole.feb", insole_model())
        r = run(feb)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "Nodes: 350 total" in r.stdout, r.stdout
        assert "Elements: 500 total" in r.stdout, r.stdout
        assert "InsoleBody" in r.stdout and "hex8" in r.stdout, r.stdout
        assert "120" in r.stdout and "300" in r.stdout, r.stdout
        assert "WARNING" in r.stdout and "OldTPU_v1" in r.stdout, r.stdout
        assert "ERROR" not in r.stdout, r.stdout
        # --strict turns the orphan warning into a failure
        r_strict = run(feb, "--strict")
        assert r_strict.returncode == 1, r_strict.stdout + r_strict.stderr


def test_json_report_fields_and_shares():
    with tempfile.TemporaryDirectory() as tmp:
        feb = write(tmp, "insole.feb", insole_model())
        r = run(feb, "--json")
        assert r.returncode == 0, r.stdout + r.stderr
        report = json.loads(r.stdout)
        assert report["febio_version"] == "4.0", report
        assert report["nodes"]["total"] == 350, report
        assert {s["name"]: s["count"] for s in report["nodes"]["sets"]} == {
            "InsoleNodes": 200, "FootNodes": 150}, report
        assert report["elements"]["total"] == 500, report
        sets = {s["name"]: s for s in report["elements"]["sets"]}
        assert sets["InsoleBody"]["type"] == "hex8", sets
        assert sets["InsoleBody"]["elements"] == 120, sets
        assert sets["InsoleBody"]["material"] == "InsoleTPU", sets
        assert sets["Foot"]["material"] == "FootTissue", sets
        assert sets["ContactSurface"]["bound_via"] == "ShellDomain", sets
        mats = {m["name"]: m for m in report["materials"]}
        assert mats["InsoleTPU"]["elements"] == 120, mats
        assert mats["InsoleTPU"]["share_pct"] == 24.0, mats
        assert mats["FootTissue"]["share_pct"] == 60.0, mats
        assert mats["ContactShell"]["share_pct"] == 16.0, mats
        assert mats["OldTPU_v1"]["referenced_by"] == [], mats
        assert [w["code"] for w in report["warnings"]] == [
            "orphan-material"], report
        assert report["errors"] == [], report


def test_clean_model_no_warnings():
    with tempfile.TemporaryDirectory() as tmp:
        feb = write(tmp, "clean.feb", insole_model(orphan=False))
        r = run(feb)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "WARNING" not in r.stdout, r.stdout
        assert "clean" in r.stdout, r.stdout


def test_unknown_material_reference_is_error():
    with tempfile.TemporaryDirectory() as tmp:
        feb = write(tmp, "bad.feb",
                    insole_model(orphan=False, foot_mat="DeletedMaterial"))
        r = run(feb)
        assert r.returncode == 1, r.stdout + r.stderr
        assert "ERROR" in r.stdout, r.stdout
        assert "DeletedMaterial" in r.stdout, r.stdout
        assert "Foot" in r.stdout, r.stdout


def test_duplicate_ids_are_errors():
    model = insole_model(orphan=False)
    # duplicate node id 7 (already in InsoleNodes) and element id 1001
    model = model.replace(
        "</Mesh>",
        '    <Nodes name="ExtraNodes">\n'
        '      <node id="7">0,0,0</node>\n'
        "    </Nodes>\n"
        '    <Elements name="Extra" type="tet4">\n'
        '      <elem id="1001">1,2,3,4</elem>\n'
        "    </Elements>\n"
        "  </Mesh>")
    with tempfile.TemporaryDirectory() as tmp:
        feb = write(tmp, "dup.feb", model)
        r = run(feb)
        assert r.returncode == 1, r.stdout + r.stderr
        assert "duplicate node id" in r.stdout, r.stdout
        assert "duplicate element id" in r.stdout, r.stdout


def test_legacy_mat_attribute_and_empty_set():
    model = f"""<?xml version="1.0"?>
<febio_spec version="3.0">
  <Material>
    <material id="1" name="AlignerPETG" type="neo-Hookean"/>
  </Material>
  <Mesh>
{nodes_xml("AlignerNodes", 1, 60)}
{elems_xml("AlignerShell", "quad4", 1, 40, 4, list(range(1, 61)), mat="1")}
    <Elements name="EmptyPart" type="hex8">
    </Elements>
  </Mesh>
</febio_spec>
"""
    with tempfile.TemporaryDirectory() as tmp:
        feb = write(tmp, "legacy.feb", model)
        r = run(feb, "--json")
        assert r.returncode == 0, r.stdout + r.stderr
        report = json.loads(r.stdout)
        sets = {s["name"]: s for s in report["elements"]["sets"]}
        # mat="1" resolved by material id, not name
        assert sets["AlignerShell"]["material"] == "AlignerPETG", sets
        assert sets["AlignerShell"]["type"] == "quad4", sets
        codes = [w["code"] for w in report["warnings"]]
        assert "empty-element-set" in codes, report
        assert "element-set-no-material" in codes, report
        assert report["errors"] == [], report


def test_unreadable_inputs():
    with tempfile.TemporaryDirectory() as tmp:
        garbage = write(tmp, "garbage.feb", "this is not xml at all {{{")
        r = run(garbage)
        assert r.returncode == 2, r.stdout + r.stderr
        assert "not well-formed XML" in r.stderr, r.stderr

        empty = write(tmp, "empty.feb", "")
        r = run(empty)
        assert r.returncode == 2, r.stdout + r.stderr
        assert "empty file" in r.stderr, r.stderr

        no_mesh = write(tmp, "nomesh.feb",
                        '<?xml version="1.0"?>\n'
                        '<febio_spec version="4.0"><Material/></febio_spec>\n')
        r = run(no_mesh)
        assert r.returncode == 2, r.stdout + r.stderr
        assert "no <Mesh> section" in r.stderr, r.stderr

        r = run(str(Path(tmp) / "does-not-exist.feb"))
        assert r.returncode == 2, r.stdout + r.stderr
        assert "file not found" in r.stderr, r.stderr


def test_help():
    r = run("--help")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "--json" in r.stdout and "--strict" in r.stdout, r.stdout


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"\n{len(tests)} tests passed.")
