#!/usr/bin/env python3
"""Self-test: template shape, clean sample, error/warning cases, CLI."""
import csv
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import disinfect_log as m

checks = 0
def ok(cond, msg):
    global checks
    checks += 1
    assert cond, msg

def rows(text):
    return list(csv.DictReader(io.StringIO(text)))

# template: header + N numbered blank rows, checker skips blanks
t = m.template(3)
ok(t.splitlines()[0] == ",".join(m.FIELDS), t)
ok("B-0001" in t and "B-0003" in t and len(t.splitlines()) == 4, t)
ok(m.check(rows(t))["records"] == 0, "blank rows skipped")

# clean sample passes; counts right
r = m.check(rows(m.SAMPLE), {"immersion": 10, "uv": 5})
ok(not r["errors"] and not r["warnings"], r)
ok(r["records"] == 4 and r["batches"] == 4, r)
ok(r["by_method"]["uv"] == 1 and r["by_operator"]["op-a"] == 2, r)

HDR = ",".join(m.FIELDS) + "\n"
# chemical without agent/concentration; missing operator/contact
r = m.check(rows(HDR + "2026-12-11,09:00,B1,aligner,immersion,,,15,,pass\n"))
ok(sum("without" in e for e in r["errors"]) == 2, r)
ok(any("missing operator" in e for e in r["errors"]), r)
# short contact vs configured minimum; unknown method; duplicate batch; fail
r = m.check(rows(HDR + "2026-12-11,09:00,B1,aligner,uv,,,2,op-a,pass\n"
                       "2026-12-11,09:20,B1,aligner,plasma,,,5,op-a,fail\n"),
            {"uv": 5})
ok(any("below your configured minimum" in w for w in r["warnings"]), r)
ok(any("unknown method" in w for w in r["warnings"]), r)
ok(any("recorded 2 times" in w for w in r["warnings"]), r)
ok(any("recorded FAIL" in w for w in r["warnings"]), r)
# nonsense numbers are errors
r = m.check(rows(HDR + "2026-12-11,09:00,B1,aligner,wipe,alcohol,170,-1,op-a,ok\n"))
ok(any("outside (0,100]" in e for e in r["errors"]), r)
ok(any("<= 0" in e for e in r["errors"]), r)
ok(any("not pass/fail" in e for e in r["errors"]), r)
# UV row needs no agent/concentration (boundary: non-chemical)
r = m.check(rows(HDR + "2026-12-11,09:00,B1,aligner,uv,,,10,op-a,pass\n"))
ok(not r["errors"], r)

# CLI end-to-end
with tempfile.TemporaryDirectory() as td:
    p = Path(td) / "log.csv"
    p.write_text(m.SAMPLE, encoding="utf-8")
    out = subprocess.run([sys.executable, str(HERE / "disinfect_log.py"), str(p),
                          "--min-contact", "immersion=20", "--json"],
                         capture_output=True, text=True)
    rep = json.loads(out.stdout)
    ok(out.returncode == 0 and any("below" in w for w in rep["warnings"]), rep)
    out = subprocess.run([sys.executable, str(HERE / "disinfect_log.py"),
                          "--template", "5"], capture_output=True, text=True)
    ok(out.returncode == 0 and "B-0005" in out.stdout, out.stdout)
    p.write_text(HDR + "2026-12-11,09:00,B1,aligner,spray,,,,,pass\n",
                 encoding="utf-8")
    out = subprocess.run([sys.executable, str(HERE / "disinfect_log.py"), str(p)],
                         capture_output=True, text=True)
    ok(out.returncode == 1 and "verdict: FAIL" in out.stdout, out.stdout)

print(f"OK {checks} checks")
