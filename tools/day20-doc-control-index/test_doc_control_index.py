#!/usr/bin/env python3
"""Self-test: synthetic register with planted audit findings + edge cases."""
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
TOOL = HERE / "doc_control_index.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def main():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        reg = td / "docs.csv"
        r = run("--template", "--out", str(reg))
        assert r.returncode == 0, r.stderr
        idx = td / "index.md"
        r = run(str(reg), "--today", "2026-12-08", "--out", str(idx),
                "--out-csv", str(td / "index.csv"))
        assert r.returncode == 0, r.stderr
        out = r.stdout
        assert "7 documents, 6 current" in out, out
        # planted findings
        assert "effective_date 2027-01-15 is in the future" in out, out
        assert "review overdue since 2026-11-01" in out, out
        assert "review due 2026-12-20" in out, out
        assert "missing owner for WI-IN-001" in out, out
        assert "version 'A' is not numeric" in out, out
        assert "SOP-QA-001 has no review_due_date" in out, out
        # obsolete version must not appear in the current index
        md = idx.read_text(encoding="utf-8")
        assert "SOP-PR-001" in md and "| 3.0 |" in md and "| 2.0 |" not in md, md
        with open(td / "index.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 6, rows

        # JSON mode
        r = run(str(reg), "--today", "2026-12-08", "--json")
        data = json.loads(r.stdout)
        assert data["current"] == 6 and len(data["warnings"]) >= 6, data

        # edge: two current versions of one doc + duplicate row
        bad = td / "bad.csv"
        bad.write_text(
            "doc_id,title,version,effective_date,owner,category,status,review_due_date\n"
            "SOP-1,Printing,1.0,2026-01-01,qa,sop,current,2027-01-01\n"
            "SOP-1,Printing,2.0,2026-06-01,qa,sop,current,2027-06-01\n"
            "SOP-1,Printing,2.0,2026-06-01,qa,sop,current,2027-06-01\n",
            encoding="utf-8")
        r = run(str(bad), "--today", "2026-12-08")
        assert "multiple current versions of SOP-1" in r.stdout, r.stdout
        assert "duplicate doc_id+version SOP-1 v2.0" in r.stdout, r.stdout

        # edge: missing column / empty file are hard errors, not silent
        broken = td / "broken.csv"
        broken.write_text("doc_id,title\nSOP-1,X\n", encoding="utf-8")
        r = run(str(broken))
        assert r.returncode == 2 and "missing required columns" in r.stderr, r.stderr
        empty = td / "empty.csv"
        empty.write_text("", encoding="utf-8")
        r = run(str(empty))
        assert r.returncode == 2, r.stderr

        r = run("--help")
        assert r.returncode == 0 and "controlled-document" in r.stdout
    print("test_doc_control_index: ALL PASS")


if __name__ == "__main__":
    main()
