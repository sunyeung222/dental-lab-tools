#!/usr/bin/env python3
"""Self-test: clean plan, sequence/FDI/IPR/attachment error cases."""
import csv
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import aligner_stage_plan as m

checks = 0
def ok(cond, msg):
    global checks
    checks += 1
    assert cond, msg

def rows(text):
    return list(csv.DictReader(io.StringIO(text)))

# clean synthetic sample passes, duration math right
r = m.validate(rows(m.SAMPLE))
ok(not r["errors"] and not r["warnings"], r)
ok(r["summary"]["upper"]["stages"] == 3, r)
ok(r["summary"]["upper"]["total_wear_days"] == 24, r)  # 7+7+10
ok(r["ipr_totals_mm"] == {"12-13": 0.2, "32-33": 0.2}, r)

# FDI validity
ok(m.parse_fdi("13")[0] == 13 and m.parse_fdi("48")[0] == 48, "valid FDI")
for bad in ("19", "40", "51", "1", "ab", "99"):
    ok(m.parse_fdi(bad)[0] is None, f"bad FDI {bad}")
ok(m.tooth_arch(23) == "upper" and m.tooth_arch(36) == "lower", "arch")

HDR = "stage,arch,attachment_teeth,attachment_type,ipr_teeth,ipr_mm,wear_days\n"
# missing + duplicate stage
r = m.validate(rows(HDR + "1,upper,13,rect,,,7\n3,upper,13,rect,,,7\n"
                          "3,upper,13,rect,,,7\n"))
ok(any("missing stage" in e for e in r["errors"]), r)
ok(any("duplicate" in e for e in r["errors"]), r)
# wrong-arch attachment + nonexistent tooth
r = m.validate(rows(HDR + "1,upper,33;19,rect,,,7\n"))
ok(any("33 is lower" in e for e in r["errors"]), r)
ok(any("19 does not exist" in e for e in r["errors"]), r)
# attachment pairing both ways
r = m.validate(rows(HDR + "1,upper,13,,,,7\n2,upper,,rect,,,7\n"))
ok(sum("attachment" in e for e in r["errors"]) == 2, r)
# IPR decimal typo + cumulative cap + malformed contact
r = m.validate(rows(HDR + "1,upper,,,12-13,2.0,7\n"))
ok(any("decimal-point" in e for e in r["errors"]), r)
r = m.validate(rows(HDR + "1,upper,,,12-13,0.3,7\n2,upper,,,12-13,0.3,7\n"))
ok(any("cumulative 0.60" in w for w in r["warnings"]), r)
r = m.validate(rows(HDR + "1,upper,,,1213,0.2,7\n"))
ok(any("should look like" in e for e in r["errors"]), r)
# attachment vanish/reappear + wear outlier + arch count mismatch = warnings
r = m.validate(rows(HDR + "1,upper,13,rect,,,7\n2,upper,,,,,30\n"
                          "3,upper,13,rect,,,7\n1,lower,,,,,7\n"))
ok(any("reappears" in w for w in r["warnings"]), r)
ok(any("wear_days 30" in w for w in r["warnings"]), r)
ok(any("stage counts differ" in w for w in r["warnings"]), r)
ok(not r["errors"], r)
# bad arch / bad stage
r = m.validate(rows(HDR + "x,upper,,,,,7\n1,middle,,,,,7\n"))
ok(len(r["errors"]) >= 2, r)

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    good = td/"plan.csv"; good.write_text(m.SAMPLE)
    r = subprocess.run([sys.executable, str(HERE/"aligner_stage_plan.py"),
                        str(good)], capture_output=True, text=True)
    ok(r.returncode == 0 and "verdict: PASS" in r.stdout, r.stdout+r.stderr)
    bad = td/"bad.csv"
    bad.write_text(HDR + "1,upper,13,rect,12-13,2.0,7\n3,upper,13,rect,,,7\n")
    r = subprocess.run([sys.executable, str(HERE/"aligner_stage_plan.py"),
                        str(bad), "--json"], capture_output=True, text=True)
    ok(r.returncode == 1, r.stdout)
    ok(len(json.loads(r.stdout)["errors"]) >= 2, r.stdout)
    r = subprocess.run([sys.executable, str(HERE/"aligner_stage_plan.py"),
                        "--sample"], capture_output=True, text=True)
    ok(r.returncode == 0 and r.stdout.startswith("stage,arch"), "sample")
    r = subprocess.run([sys.executable, str(HERE/"aligner_stage_plan.py"),
                        str(td/"nope.csv")], capture_output=True, text=True)
    ok(r.returncode == 1 and "ERROR" in r.stderr, "missing")
    r = subprocess.run([sys.executable, str(HERE/"aligner_stage_plan.py"),
                        "--help"], capture_output=True, text=True)
    ok(r.returncode == 0 and "stage-plan" in r.stdout, "help")

print(f"PASS {checks} checks")
