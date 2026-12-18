#!/usr/bin/env python3
"""Self-test for workorder_priority.py. Plain asserts, synthetic data only."""
import csv
import os
import subprocess
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import workorder_priority as wp

HERE = os.path.dirname(os.path.abspath(__file__))
TODAY = date(2026, 12, 18)
passed = 0


def check(cond, label):
    global passed
    assert cond, label
    passed += 1


def load(text):
    warnings = []
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False,
                                     encoding="utf-8") as fh:
        fh.write(text)
        path = fh.name
    try:
        orders, excluded, bad = wp.load_orders(path, TODAY, warnings.append)
    finally:
        os.unlink(path)
    return orders, excluded, bad, warnings


# --- realistic full flow: a morning board for a small aligner/guide lab ---
orders, excluded, bad, warnings = load(wp.SAMPLE)
check(len(orders) == 6, "6 open orders from sample")
check(excluded == 2, "shipped + cancelled excluded but counted")
check(bad == 0 and not warnings, "sample has no bad rows or warnings")

ranked = wp.rank_orders(orders, capacity_hours=5.0)
ids = [o["order_id"] for o in ranked]
check(ids[0] == "WO-2601", "overdue aligner set ranks first")
check(ids[1] == "WO-2602", "rush guide due today at qc ranks second")
check(ids.index("WO-2604") < ids.index("WO-2603"),
      "pack-stage job due tomorrow beats print-stage job due today? "
      "no: due-today print (30+2) vs pack due-in-1 (25+12) -> pack first")
check(ids[-1] == "WO-2605", "design-stage job due in 3 days ranks last")
check(all(o["rank"] == i + 1 for i, o in enumerate(ranked)), "ranks 1..n")

# capacity: greedy fit, overflow does not consume hours
by_id = {o["order_id"]: o for o in ranked}
check(by_id["WO-2601"]["plan"] == "TODAY", "top job fits today")
scheduled = sum(o["est_hours"] for o in ranked if o["plan"] == "TODAY")
check(scheduled <= 5.0, "scheduled hours within capacity")
check(any(o["plan"] == "OVERFLOW" for o in ranked),
      "5 h capacity leaves overflow from 9.3 h of open work")
cums = [o["cum_scheduled_hours"] for o in ranked]
check(cums == sorted(cums) and cums[-1] == round(scheduled, 3),
      "cumulative scheduled hours monotone and end at scheduled total")

# scoring rules in isolation
check(wp.priority_score(-1, False, 0) > wp.priority_score(0, True, 7),
      "any overdue beats rush due-today ship-ready")
check(wp.priority_score(-5, False, 0) > wp.priority_score(-1, False, 0),
      "more overdue scores higher")
check(wp.priority_score(0, False, 6) > wp.priority_score(0, False, 1),
      "later stage weighted up at equal due date")
check(wp.priority_score(10, True, 0) > wp.priority_score(10, False, 0),
      "rush adds priority")
check(wp.priority_score(30, False, 0) == 0,
      "far-future non-rush design job scores zero")

# stage aliases + unknown stage kept with warning
orders, excluded, bad, warnings = load(
    "order_id,device,due_date,stage,rush,est_hours\n"
    "A1,guide,2026-12-18,washing,yes,1\n"
    "A2,model,2026-12-18,teleport,no,1\n"
    "A3,retainer,2026-12-18,completed,no,1\n")
check([o["stage"] for o in orders] == ["postprocess", "teleport"],
      "alias normalised, unknown stage kept")
check(excluded == 1, "stage=completed excluded")
check(any("unknown stage" in w for w in warnings), "unknown stage warned")
check(orders[1]["stage_index"] == -1, "unknown stage gets no weighting")

# --- abnormal / boundary cases ---
orders, excluded, bad, warnings = load(
    "order_id,device,due_date,stage,rush,est_hours,status,note\n"
    "B1,aligner,not-a-date,print,no,1,open,bad date\n"
    "B2,aligner,2026-12-18,print,no,-2,open,negative hours\n"
    ",aligner,2026-12-18,print,no,1,open,missing id\n"
    "B3,aligner,2026/12/18,qc,maybe,0,open,zero hours + odd rush flag\n"
    "B3,aligner,2026-12-19,qc,no,1,open,duplicate id\n"
    "\n")
check(bad == 3, "three bad rows skipped, batch not aborted")
check(len(orders) == 2, "good rows survive bad neighbours")
check(any("unknown rush" in w for w in warnings), "odd rush flag warned")
check(any("duplicate" in w for w in warnings), "duplicate id warned, kept")

# deterministic tie-break: identical jobs sort by order_id, every run
orders, _, _, _ = load(
    "order_id,device,due_date,stage,rush,est_hours\n"
    "C9,model,2026-12-20,print,no,1\n"
    "C1,model,2026-12-20,print,no,1\n"
    "C5,model,2026-12-20,print,no,1\n")
check([o["order_id"] for o in wp.rank_orders(orders, 8)] == ["C1", "C5", "C9"],
      "ties break by order_id deterministically")

# capacity edges: zero capacity, exact fit, big job skipped for small one
orders, _, _, _ = load(
    "order_id,device,due_date,stage,rush,est_hours\n"
    "D1,guide,2026-12-17,print,no,9\n"
    "D2,retainer,2026-12-18,pack,no,0.5\n")
ranked = wp.rank_orders(orders, capacity_hours=0)
check(all(o["plan"] == "OVERFLOW" for o in ranked), "zero capacity: all overflow")
ranked = wp.rank_orders(orders, capacity_hours=8)
check(ranked[0]["plan"] == "OVERFLOW" and ranked[1]["plan"] == "TODAY",
      "9 h top job overflows an 8 h shift, small later job pulled in")
orders, _, _, _ = load(
    "order_id,device,due_date,stage,rush,est_hours\n"
    "E1,model,2026-12-18,print,no,4\n"
    "E2,model,2026-12-18,print,no,4\n")
ranked = wp.rank_orders(orders, capacity_hours=8)
check(all(o["plan"] == "TODAY" for o in ranked), "exact capacity fit is TODAY")

# empty / header-only input
orders, excluded, bad, warnings = load("order_id,due_date,stage,est_hours\n")
check(orders == [] and excluded == 0 and bad == 0, "header-only file is empty, not an error")

# --- CLI end to end ---
def run(*argv):
    return subprocess.run([sys.executable, os.path.join(HERE, "workorder_priority.py"),
                           *argv], capture_output=True, text=True)

r = run("--help")
check(r.returncode == 0 and "capacity" in r.stdout, "--help works")
r = run("--sample")
check(r.returncode == 0 and r.stdout.startswith("order_id,"), "--sample prints CSV")

with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "orders.csv")
    out = os.path.join(td, "ranked.csv")
    with open(src, "w", encoding="utf-8") as fh:
        fh.write(wp.SAMPLE)
    r = run(src, "--today", "2026-12-18", "--capacity-hours", "5",
            "--out", out)
    check(r.returncode == 1, "exit 1 when an open order is overdue")
    check("WO-2601" in r.stdout and "OVERFLOW" in r.stdout,
          "console list shows ranked orders with plan")
    check("2 completed/shipped/cancelled excluded" in r.stdout,
          "summary counts excluded orders")
    with open(out, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    check(len(rows) == 6 and rows[0]["order_id"] == "WO-2601"
          and rows[0]["plan"] == "TODAY", "--out CSV ranked, top job first")
    r = run(src, "--today", "2026-12-10", "--capacity-hours", "40")
    check(r.returncode == 0, "exit 0 when nothing overdue")
    r = run(os.path.join(td, "missing.csv"))
    check(r.returncode == 2, "missing input file exits 2, no traceback")
    r = run(src, "--capacity-hours", "-1")
    check(r.returncode == 2, "negative capacity rejected")

print(f"all {passed} checks passed")
