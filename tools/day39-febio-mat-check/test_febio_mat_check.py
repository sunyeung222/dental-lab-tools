#!/usr/bin/env python3
"""Self-test for febio_mat_check.py — synthetic .feb files only."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import febio_mat_check as fmc

CHECKS = 0


def ok(cond, msg):
    global CHECKS
    CHECKS += 1
    if not cond:
        print(f"FAIL: {msg}")
        raise SystemExit(1)


def check_xml(body, units="mpa"):
    xml = f'<febio_spec version="4.0"><Material>{body}</Material></febio_spec>'
    with tempfile.NamedTemporaryFile("w", suffix=".feb", delete=False) as f:
        f.write(xml)
        name = f.name
    mats = fmc.parse_materials(Path(name))
    for m in mats:
        fmc.check_material(m, units)
    return list(fmc.flatten(mats))


# 1. sample file: 3 materials, clean, derived moduli correct
with tempfile.NamedTemporaryFile("w", suffix=".feb", delete=False) as f:
    f.write(fmc.SAMPLE)
    sample_path = f.name
mats = fmc.parse_materials(Path(sample_path))
for m in mats:
    fmc.check_material(m, "mpa")
flat = list(fmc.flatten(mats))
ok(len(flat) == 3, "sample has 3 materials")
ok(all(not m["errors"] and not m["warnings"] for m in flat),
   f"sample clean: {[(m['errors'], m['warnings']) for m in flat]}")
tpu = flat[0]
ok(abs(tpu["derived"]["mu_MPa"] - 1800 / (2 * 1.42)) < 1e-6, "mu = E/2(1+v)")
ok(abs(tpu["derived"]["K_MPa"] - 1800 / (3 * 0.16)) < 1e-6, "K = E/3(1-2v)")
eva = flat[1]
ok(abs(eva["derived"]["mu_MPa"] - 0.94) < 1e-9, "Mooney mu = 2(c1+c2)")

# 2. Pa typed into MPa model -> stiff warning with hint
flat = check_xml('<material id="1" name="x" type="neo-Hookean">'
                 '<E>2.5e9</E><v>0.4</v></material>')
ok(any("Pa typed into an MPa model" in w for w in flat[0]["warnings"]),
   "Pa/MPa slip called out")
# same numbers are fine in SI
flat = check_xml('<material id="1" name="x" type="neo-Hookean">'
                 '<density>1200</density><E>2.5e9</E><v>0.4</v></material>',
                 units="si")
ok(not flat[0]["errors"] and not flat[0]["warnings"], "SI units clean")

# 3. v = 0.5 singular error; v = 0.495 locking warning; v < 0 warning
flat = check_xml('<material id="1" name="x" type="elastic">'
                 '<E>10</E><v>0.5</v></material>')
ok(any("outside (-1, 0.5)" in e for e in flat[0]["errors"]), "v=0.5 error")
flat = check_xml('<material id="1" name="x" type="elastic">'
                 '<E>10</E><v>0.495</v></material>')
ok(any("locking" in w for w in flat[0]["warnings"]), "v~0.5 locking warning")
flat = check_xml('<material id="1" name="x" type="elastic">'
                 '<E>10</E><v>-0.2</v></material>')
ok(any("auxetic" in w for w in flat[0]["warnings"]), "auxetic warning")

# 4. missing required parameter, non-numeric value, E <= 0
flat = check_xml('<material id="1" name="x" type="neo-Hookean">'
                 '<E>10</E></material>')
ok(any("missing required <v>" in e for e in flat[0]["errors"]), "missing v")
flat = check_xml('<material id="1" name="x" type="elastic">'
                 '<E>stiff</E><v>0.3</v></material>')
ok(any("not numeric" in e for e in flat[0]["errors"]), "non-numeric E")
flat = check_xml('<material id="1" name="x" type="elastic">'
                 '<E>-5</E><v>0.3</v></material>')
ok(any("must be > 0" in e for e in flat[0]["errors"]), "E<=0 error")

# 5. Mooney-Rivlin sign problems; Ogden stability
flat = check_xml('<material id="1" name="x" type="Mooney-Rivlin">'
                 '<c1>-0.3</c1><c2>0.1</c2><k>10</k></material>')
ok(any("c1 + c2" in e for e in flat[0]["errors"]), "c1+c2<=0 error")
ok(any("negative" in w for w in flat[0]["warnings"]), "negative c1 warning")
flat = check_xml('<material id="1" name="x" type="Ogden">'
                 '<c1>0.2</c1><m1>-3</m1><k>10</k></material>')
ok(any("Drucker" in w for w in flat[0]["warnings"]), "Ogden c*m<=0 warning")
flat = check_xml('<material id="1" name="x" type="Ogden">'
                 '<c1>0.2</c1><m1>0</m1><k>10</k></material>')
ok(any("m1 = 0" in e for e in flat[0]["errors"]), "Ogden m=0 error")

# 6. huge k/mu and density units slip
flat = check_xml('<material id="1" name="x" type="Mooney-Rivlin">'
                 '<density>1000</density><c1>0.1</c1><c2>0.05</c2>'
                 '<k>10000</k></material>')
ok(any("k/mu" in w for w in flat[0]["warnings"]), "k/mu warning")
ok(any("density" in w for w in flat[0]["warnings"]), "density slip warning")

# 7. nested mixture component checked recursively; unknown type warning
flat = check_xml(
    '<material id="1" name="mix" type="solid mixture">'
    '<material id="2" name="phase" type="elastic"><E>5</E><v>0.6</v></material>'
    '</material>')
ok(len(flat) == 2 and flat[1]["depth"] == 1, "nested material found")
ok(any("outside" in e for e in flat[1]["errors"]), "nested v error caught")

# 8. unreadable inputs raise FebError
for bad in ("", "not xml", '<febio_spec><Mesh/></febio_spec>'):
    with tempfile.NamedTemporaryFile("w", suffix=".feb", delete=False) as f:
        f.write(bad)
        name = f.name
    try:
        fmc.parse_materials(Path(name))
        ok(False, f"bad input accepted: {bad!r}")
    except fmc.FebError:
        ok(True, "FebError raised")

# 9. CLI end-to-end
here = Path(__file__).parent
run = subprocess.run([sys.executable, str(here / "febio_mat_check.py"),
                      sample_path], capture_output=True, text=True)
ok(run.returncode == 0 and "TPU_film" in run.stdout
   and "mu_MPa" in run.stdout, f"CLI sample: {run.stdout}")
run = subprocess.run([sys.executable, str(here / "febio_mat_check.py"),
                      sample_path, "--json"], capture_output=True, text=True)
ok(json.loads(run.stdout)["errors"] == 0, "CLI JSON")
with tempfile.TemporaryDirectory() as td:
    bad = Path(td) / "bad.feb"
    bad.write_text('<febio_spec><Material>'
                   '<material id="1" name="x" type="elastic">'
                   '<E>10</E><v>0.5</v></material></Material></febio_spec>')
    run = subprocess.run([sys.executable, str(here / "febio_mat_check.py"),
                          str(bad)], capture_output=True, text=True)
    ok(run.returncode == 1 and "ERROR" in run.stdout, "CLI error exit 1")
    run = subprocess.run([sys.executable, str(here / "febio_mat_check.py"),
                          str(Path(td) / "nope.feb")],
                         capture_output=True, text=True)
    ok(run.returncode == 2, "CLI missing file exit 2")
run = subprocess.run([sys.executable, str(here / "febio_mat_check.py"),
                      "--help"], capture_output=True, text=True)
ok(run.returncode == 0 and "--units" in run.stdout, "--help")

print(f"febio-mat-check self-test: {CHECKS} checks passed")
