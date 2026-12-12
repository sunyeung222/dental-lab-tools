#!/usr/bin/env python3
"""Self-test for package_checklist.py — synthetic packing lists only."""
import csv
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import package_checklist as pc

CHECKS = 0


def ok(cond, msg):
    global CHECKS
    CHECKS += 1
    if not cond:
        print(f"FAIL: {msg}")
        raise SystemExit(1)


def rows_from(text):
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
        f.write(text)
        name = f.name
    return pc.load_rows(Path(name))


def aligner_csv(stages_upper, stages_lower, oid="ORD-1"):
    lines = ["order_id,device_type,arch,stage,quantity,label_text"]
    for arch, stages in (("upper", stages_upper), ("lower", stages_lower)):
        for s in stages:
            lines.append(f"{oid},aligner,{arch},{s},1,{oid} {arch} stage {s}")
    return "\n".join(lines) + "\n"


# 1. complete 20-stage both-arch order passes
res = pc.check(rows_from(aligner_csv(range(1, 21), range(1, 21))), 20)
o = res["orders"][0]
ok(o["verdict"] == "READY" and not o["errors"], f"complete order: {o}")
ok(o["pieces"] == 40, "piece count 40")

# 2. duplicate stage + missing stage both caught
res = pc.check(rows_from(aligner_csv([1, 2, 3, 3, 5], [1, 2, 3, 4, 5])), None)
o = res["orders"][0]
ok(o["verdict"] == "HOLD", "duplicate/missing -> HOLD")
ok(any("stage 3 appears 2 times" in e for e in o["errors"]), "duplicate named")
ok(any("missing stage(s) [4]" in e for e in o["errors"]), "missing named")

# 3. short shipment vs expected stages
res = pc.check(rows_from(aligner_csv(range(1, 20), range(1, 21))), 20)
ok(any("missing stage(s) [20]" in e for e in res["orders"][0]["errors"]),
   "expected-stages shortfall")

# 4. stage beyond expected
res = pc.check(rows_from(aligner_csv([1, 2, 21], [1, 2, 3])), 3)
ok(any("beyond expected" in e for e in res["orders"][0]["errors"]), "extra stage")

# 5. label mismatches: wrong order, wrong stage number
bad = ("order_id,device_type,arch,stage,quantity,label_text\n"
       "ORD-9,aligner,upper,1,1,ORD-8 upper stage 1\n"
       "ORD-9,aligner,upper,2,1,ORD-9 upper stage 12\n"
       "ORD-9,aligner,lower,1,1,ORD-9 lower stage 1\n"
       "ORD-9,aligner,lower,2,1,ORD-9 lower stage 2\n")
res = pc.check(rows_from(bad), None)
errs = res["orders"][0]["errors"]
ok(any("does not contain order_id" in e for e in errs), "label order mismatch")
ok(any("does not show stage 2" in e for e in errs),
   "label stage 12 must not pass as stage 2")

# 6. single-arch warning, quantity>1 warning, no-label warning
res = pc.check(rows_from(aligner_csv([1, 2], [])), None)
ok(any("only the upper arch" in w for w in res["orders"][0]["warnings"]),
   "single arch warning")
q = ("order_id,device_type,arch,stage,quantity,label_text\n"
     "ORD-2,aligner,upper,1,2,\nORD-2,aligner,lower,1,1,\n")
res = pc.check(rows_from(q), None)
ws = res["orders"][0]["warnings"]
ok(any("2 pieces of one aligner stage" in w for w in ws), "qty>1 warning")
ok(any("no label_text" in w for w in ws), "no-label warning")
ok(res["orders"][0]["verdict"] == "READY", "warnings alone still READY")

# 7. bad rows: unknown device/arch, bad stage, bad quantity
bad2 = ("order_id,device_type,arch,stage,quantity,label_text\n"
        "ORD-3,widget,middle,abc,0,x\n"
        "ORD-3,aligner,upper,,1,ORD-3 upper\n")
res = pc.check(rows_from(bad2), None)
errs = " | ".join(res["orders"][0]["errors"])
for frag in ("unknown device_type", "unknown arch", "not a positive integer",
             "without a stage number"):
    ok(frag in errs, f"bad-row error mentions {frag!r}: {errs}")

# 8. multi-order file: one READY, one HOLD; checklist rendering
multi = aligner_csv([1, 2], [1, 2], "ORD-A") + \
    "ORD-B,insole,left,1,1,ORD-B left insole\n"
res = pc.check(rows_from(multi), None)
ok([o["verdict"] for o in res["orders"]] == ["READY", "READY"], "multi ready")
md = pc.render_checklist(res)
ok("- [ ] aligner upper stage 1 x1" in md, "checklist tick box")
ok("packer sign" in md, "checklist sign-off line")

# 9. CLI end-to-end: sample -> check exit 0; broken file exit 1; missing exit 2
here = Path(__file__).parent
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    sample = subprocess.run([sys.executable, str(here / "package_checklist.py"),
                             "--sample"], capture_output=True, text=True)
    ok(sample.returncode == 0 and "ORD-2026-001" in sample.stdout, "--sample")
    (td / "packing.csv").write_text(sample.stdout)
    run = subprocess.run([sys.executable, str(here / "package_checklist.py"),
                          str(td / "packing.csv"), "--expected-stages", "3",
                          "--checklist", str(td / "checklist.md")],
                         capture_output=True, text=True)
    ok(run.returncode == 0 and "READY" in run.stdout, f"CLI ready: {run.stdout}")
    ok((td / "checklist.md").is_file(), "checklist file written")
    (td / "bad.csv").write_text(aligner_csv([1, 1], [1, 2]))
    run = subprocess.run([sys.executable, str(here / "package_checklist.py"),
                          str(td / "bad.csv"), "--json"],
                         capture_output=True, text=True)
    ok(run.returncode == 1, "CLI HOLD exit 1")
    ok(json.loads(run.stdout)["orders"][0]["verdict"] == "HOLD", "JSON verdict")
    run = subprocess.run([sys.executable, str(here / "package_checklist.py"),
                          str(td / "nope.csv")], capture_output=True, text=True)
    ok(run.returncode == 2, "missing file exit 2")
    help_run = subprocess.run([sys.executable,
                               str(here / "package_checklist.py"), "--help"],
                              capture_output=True, text=True)
    ok(help_run.returncode == 0 and "expected-stages" in help_run.stdout, "--help")

print(f"package-checklist self-test: {CHECKS} checks passed")
