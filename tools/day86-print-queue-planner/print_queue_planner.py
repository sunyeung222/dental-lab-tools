#!/usr/bin/env python3
"""Multi-printer job queue planner with due-time check.

Batch-of-one dental printing lives or dies on queue discipline: which
job goes on which printer, in what order, and will it finish before
the courier / clinic deadline? This tool takes a job list, sorts by
priority then due time, greedily assigns "any" jobs to the earliest
free machine (jobs pinned to a machine queue on that machine even if
another sits idle -- e.g. validated resin/machine combinations), and
flags LATE jobs with the overrun in minutes. Exit 1 if any job is
late, exit 2 on bad input such as an unknown machine name.
"""
import argparse, csv, io, sys
from datetime import date, datetime, time, timedelta

SAMPLE = """job_id,machine,est_minutes,due,priority
J-101,P1,90,10:00,1
J-102,any,60,09:30,2
J-103,any,180,11:00,2
J-104,P2,45,13:00,3
"""
REQUIRED = ["job_id", "machine", "est_minutes", "due"]


def parse_moment(s, base_date, what):
    """Accept 'HH:MM' (on base_date) or 'YYYY-MM-DD HH:MM'."""
    s = (s or "").strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    try:
        hh, mm = s.split(":")
        return datetime.combine(base_date, time(int(hh), int(mm)))
    except (ValueError, AttributeError):
        raise ValueError(f"{what}: bad time {s!r} "
                         "(want HH:MM or YYYY-MM-DD HH:MM)")


def fmt(moment, base_date):
    if moment.date() == base_date:
        return moment.strftime("%H:%M")
    return moment.strftime("%Y-%m-%d %H:%M")


def plan(rows, machines, start):
    base_date = start.date()
    jobs, seen = [], set()
    for row in rows:
        job_id = (row.get("job_id") or "").strip()
        machine = (row.get("machine") or "").strip()
        if not job_id:
            raise ValueError("row with empty job_id")
        if job_id in seen:
            raise ValueError(f"duplicate job_id {job_id}")
        seen.add(job_id)
        if machine.lower() != "any" and machine not in machines:
            raise ValueError(f"{job_id}: unknown machine {machine!r} "
                             f"(known: {', '.join(machines)}, or 'any')")
        try:
            est = float(row["est_minutes"])
        except (TypeError, ValueError):
            raise ValueError(f"{job_id}: est_minutes "
                             f"{row.get('est_minutes')!r} is not a number")
        if est <= 0:
            raise ValueError(f"{job_id}: est_minutes must be > 0")
        due = parse_moment(row.get("due"), base_date, f"{job_id} due")
        prio_raw = (row.get("priority") or "").strip()
        try:
            priority = int(prio_raw) if prio_raw else 999
        except ValueError:
            raise ValueError(f"{job_id}: priority {prio_raw!r} "
                             "is not an integer")
        jobs.append({"job_id": job_id, "machine": machine, "est": est,
                     "due": due, "priority": priority})
    jobs.sort(key=lambda j: (j["priority"], j["due"], j["job_id"]))
    free_at = {m: start for m in machines}
    scheduled = []
    for j in jobs:
        if j["machine"].lower() == "any":
            machine = min(machines, key=lambda m: (free_at[m],
                                                   machines.index(m)))
        else:
            machine = j["machine"]
        begin = max(free_at[machine], start)
        finish = begin + timedelta(minutes=j["est"])
        free_at[machine] = finish
        late = max(0.0, (finish - j["due"]).total_seconds() / 60)
        scheduled.append({**j, "assigned": machine, "begin": begin,
                          "finish": finish, "late": late})
    return scheduled


def main():
    p = argparse.ArgumentParser(
        description="Plan a multi-printer job queue: priority/due order, "
                    "greedy 'any' assignment, LATE flagging.")
    p.add_argument("--csv", help="jobs CSV: job_id,machine,est_minutes,due"
                                 "[,priority]  (machine = name or 'any'; "
                                 "due = HH:MM or YYYY-MM-DD HH:MM)")
    p.add_argument("--sample", action="store_true",
                   help="plan built-in synthetic job list")
    p.add_argument("--machines", default="P1,P2",
                   help="comma-separated machine list (default P1,P2)")
    p.add_argument("--start", default="08:00",
                   help="shift start HH:MM or YYYY-MM-DD HH:MM "
                        "(default 08:00 today)")
    p.add_argument("--out", help="write schedule to this CSV")
    a = p.parse_args()
    machines = [m.strip() for m in a.machines.split(",") if m.strip()]
    if not machines:
        print("error: --machines is empty", file=sys.stderr)
        return 2
    try:
        start = parse_moment(a.start, date.today(), "--start")
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.sample:
        text = SAMPLE
    elif a.csv:
        try:
            with open(a.csv, newline="", encoding="utf-8-sig") as f:
                text = f.read()
        except OSError as e:
            print(f"error: cannot read {a.csv}: {e}", file=sys.stderr)
            return 2
    else:
        p.print_help()
        return 2
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        print(f"error: CSV missing column(s): {', '.join(missing)}",
              file=sys.stderr)
        return 2
    try:
        scheduled = plan(list(reader), machines, start)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    base_date = start.date()
    late_count = 0
    for j in scheduled:
        status = "OK"
        if j["late"] > 0:
            late_count += 1
            status = f"LATE by {j['late']:g} min"
        print(f"{j['job_id']} {j['assigned']} "
              f"{fmt(j['begin'], base_date)}-{fmt(j['finish'], base_date)} "
              f"due {fmt(j['due'], base_date)} {status}")
    if scheduled:
        latest = max(j["finish"] for j in scheduled)
        window = (latest - start).total_seconds() / 60
        for m in machines:
            mine = [j for j in scheduled if j["assigned"] == m]
            busy = sum(j["est"] for j in mine)
            util = busy / window * 100 if window > 0 else 0.0
            print(f"{m}: {len(mine)} jobs, busy {busy:g} min, "
                  f"utilization {util:.1f}% of shift window")
        print(f"summary: {len(scheduled)} jobs, {late_count} LATE, "
              f"latest finish {fmt(latest, base_date)}")
    else:
        print("summary: 0 jobs, 0 LATE")
    if a.out:
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["job_id", "machine", "start", "finish", "due",
                        "status", "late_minutes"])
            for j in scheduled:
                w.writerow([j["job_id"], j["assigned"],
                            fmt(j["begin"], base_date),
                            fmt(j["finish"], base_date),
                            fmt(j["due"], base_date),
                            "LATE" if j["late"] > 0 else "OK",
                            f"{j['late']:g}"])
    return 1 if late_count else 0


if __name__ == "__main__":
    sys.exit(main())
