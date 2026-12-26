#!/usr/bin/env python3
import subprocess, sys, tempfile, os
HERE = os.path.dirname(os.path.abspath(__file__))
def run(*args):
    return subprocess.run([sys.executable, os.path.join(HERE, "forming_record_search.py"), *args],
                          capture_output=True, text=True)
r = run("--sample", "--case", "case-000102")  # separator/case-insensitive
assert r.returncode == 0 and "2 hit(s)" in r.stdout and "REMAKE=1" in r.stdout, r.stdout
r = run("--sample", "--machine", "tf-1", "--from", "2026-12-22", "--to", "2026-12-31")
assert "1 hit(s)" in r.stdout and "CASE_000104" in r.stdout, r.stdout  # bad-date row excluded
r = run("--sample", "--film", "petg")
assert "2 hit(s)" in r.stdout and "FAIL=1" in r.stdout and "temp_c:" in r.stdout, r.stdout
r = run("--sample", "--case", "CASE-999999")
assert r.returncode == 1 and "0 hit(s)" in r.stdout, r.stdout
r = run("--sample", "--from", "22/12/2026")
assert r.returncode == 2, r.stdout + r.stderr
with tempfile.TemporaryDirectory() as d:
    cn = os.path.join(d, "cn.csv"); out = os.path.join(d, "hits.csv")
    open(cn, "w", encoding="utf-8").write(
        "病例编号,日期,机台,膜片,操作者,温度,加热时间,结果\nCASE-7,2026-12-20,TF-1,TPU,op-a,168,42,PASS\n")
    r = run(cn, "--case", "CASE7", "--out", out)
    assert r.returncode == 0 and "1 hit(s)" in r.stdout, r.stdout
    assert "CASE-7" in open(out, encoding="utf-8").read()
    r = run(os.path.join(d, "missing.csv"))
    assert r.returncode == 2
print("PASS forming-record-search")
