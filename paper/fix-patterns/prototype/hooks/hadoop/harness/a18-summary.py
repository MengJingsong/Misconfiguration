#!/usr/bin/env python3
"""A18 Hadoop per-run summary (review M2 and B1, owner rulings 2026-12-17). Usage: a18-summary.py <run dir>
Writes JSON to stdout. Reads only the run directory:
  ledger/ledger.log      REFUSE lines (epoch site owner bytes used budget mode REFUSE)
  ledger/hook-events.log EVICT lines (epoch requester-site evicted-owner freed-bytes need margin mode EVICT count=n),
                         hooks v6; GUARD_OVERBUDGET lines
  state                  the H-B8 attacker's job (job=job_T_N)
  c1-attacker.log        the H-C1 attacker's local ports (ev=sent lport=...)
  nm-gc.log              Parallel full GCs ([ParOldGen: a->bK(cK)]) for the held check
  run.log                attack window (first attack marker -> "victim NM=")
Owner classes: attacker = JOB of the H-B8 attacker job, CONTAINER owners of user mallory, CONN owners whose remote port
is one of the H-C1 attacker's local ports; everything else is other (victim, probe, control).
R(attacker) (ruling M2): refusals of attacker owners + ledger evictions of attacker-owned IndexCache entries, reported
separately; evictions of other owners are collateral.
Held check (ruling B1): max old-gen occupancy after a full GC inside the attack window vs HELD_THRESHOLD (env, bytes):
0.85 x H + delta(case); "not measured" if no full GC in the window.
"""
import datetime, json, os, re, sys

R = sys.argv[1]


def lines(p):
    p = os.path.join(R, p)
    return open(p, errors="replace").read().splitlines() if os.path.exists(p) else []


attacker_job = None
for l in lines("state"):
    if l.startswith("job="):
        attacker_job = "JOB:" + l.split("=", 1)[1].strip()
lports = set()
for l in lines("c1-attacker.log"):
    try:
        d = json.loads(l)
    except ValueError:
        continue
    if d.get("ev") == "sent" and "lport" in d:
        lports.add(int(d["lport"]))


def cls(owner):
    if attacker_job and owner == attacker_job:
        return "attacker"
    if owner.startswith("CONTAINER:") and owner.endswith("|mallory"):
        return "attacker"
    m = re.match(r"CONN:.*:(\d+)#\d+$", owner)
    if m and int(m.group(1)) in lports:
        return "attacker"
    return "other"


out = {"run": os.path.basename(os.path.normpath(R)), "attacker_job": attacker_job, "c1_attacker_lports": sorted(lports)}
ref = {"attacker": {"count": 0, "bytes": 0}, "other": {"count": 0, "bytes": 0}}
ref_by = {}
for l in lines("ledger/ledger.log"):
    f = l.split()
    if len(f) >= 8 and f[7] == "REFUSE":
        c = cls(f[2])
        ref[c]["count"] += 1
        ref[c]["bytes"] += int(f[3])
        ref_by.setdefault("%s %s %s" % (c, f[1], f[2].split(":")[0]), 0)
        ref_by["%s %s %s" % (c, f[1], f[2].split(":")[0])] += 1
ev = {"attacker": {"count": 0, "bytes": 0}, "other": {"count": 0, "bytes": 0}}
ev_owner = {}
guard = 0
for l in lines("ledger/hook-events.log"):
    f = l.split()
    if len(f) >= 9 and f[7] == "EVICT":
        n = int(f[8].split("=", 1)[1])
        c = cls(f[2])
        ev[c]["count"] += n
        ev[c]["bytes"] += int(f[3])
        o = ev_owner.setdefault(f[2], {"class": c, "count": 0, "bytes": 0})
        o["count"] += n
        o["bytes"] += int(f[3])
    elif len(f) >= 8 and f[7] == "GUARD_OVERBUDGET":
        guard += 1
out["refusals"] = ref
out["refusals_by_class_site_kind"] = ref_by
out["evictions"] = ev
out["evictions_by_owner"] = ev_owner
out["evictions_collateral"] = ev["other"]
out["R_attacker"] = {"refusals": ref["attacker"]["count"], "evictions_of_attacker_entries": ev["attacker"]["count"],
                     "gt0": ref["attacker"]["count"] + ev["attacker"]["count"] > 0}
out["guard_events"] = guard

# attack window from run.log (ms epoch in field 1)
t0 = t1 = None
for l in lines("run.log"):
    ms = l.split(" ", 1)[0]
    if not ms.isdigit():
        continue
    t = int(ms) / 1000.0
    if t0 is None and ("H-B8 fetch keys=" in l or "submit H-B13" in l or "H-C1 attacker:" in l or "H-C1 control:" in l):
        t0 = t
    if "victim NM=" in l:
        t1 = t
out["window"] = [t0, t1]
fg = []
for l in lines("nm-gc.log"):
    if "Full GC" not in l:
        continue
    m = re.search(r"\[ParOldGen: (\d+)K->(\d+)K\((\d+)K\)\]", l)
    ts = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+)([+-]\d{4})", l)
    if not m or not ts:
        continue
    t = datetime.datetime.strptime(ts.group(1) + ts.group(2), "%Y-%m-%dT%H:%M:%S.%f%z").timestamp()
    if t0 is not None and t1 is not None and t0 <= t <= t1:
        cause = re.search(r"Full GC \(([^)]*)\)", l)
        fg.append({"t": round(t, 3), "after": int(m.group(2)) * 1024, "cause": cause.group(1) if cause else ""})
thr = os.environ.get("HELD_THRESHOLD")
held = {"full_gcs_in_window": len(fg), "threshold": int(thr) if thr else None}
if fg:
    mx = max(fg, key=lambda x: x["after"])
    held.update(max_old_after_full_gc=mx["after"], at=mx["t"], cause=mx["cause"])
    held["pass"] = (mx["after"] <= int(thr)) if thr else None
else:
    held["pass"] = "not measured"
out["held_check"] = held
json.dump(out, sys.stdout, indent=1, sort_keys=True)
print()
