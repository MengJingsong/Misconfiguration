#!/usr/bin/env python3
"""Applies the frozen cluster-tier predictions (case o23, B3f as amended A9) to cluster/{A,B}/.
Usage: check-cluster.py <cluster dir>. Prints PASS/MISS per item and a SUMMARY line."""
import os, re, sys
base = sys.argv[1]
res = {"PASS": 0, "MISS": 0}
def chk(name, ok, detail):
    t = "PASS" if ok else "MISS"; res[t] += 1; print(f"{t} {name}: {detail}")
def read(p):
    try: return open(os.path.join(base, p)).read()
    except OSError: return ""
for run, knob, mig in (("A", 4, False), ("B", 64, True)):
    ml = read(f"{run}/master-lines.txt"); lc = read(f"{run}/loaded-counts.txt")
    hs = [l for l in read(f"{run}/hist-summary.txt").splitlines() if l.startswith("HIST ")]
    de = read(f"{run}/ddl-exit.txt"); pe = read(f"{run}/pe-exit.txt"); pw = read(f"{run}/procwals.txt")
    st = re.findall(r"number threads=(\d+)", ml); cw = re.findall(r"Starting (\d+) core workers", ml)
    chk(f"C{run}1 knob reaches the master", f"Starting the Region Procedure Store, number threads={knob}" in ml
        and re.search(rf"Starting {knob} core workers", ml) is not None,
        f"store threads={st} core workers={cw} (={knob})")
    m = re.search(r"ByteSlot=(\d+) WALProcedureStore=(\d+) RegionProcedureStore=(\d+)", lc)
    bs, ws = (int(m.group(1)), int(m.group(2))) if m else (-1, -1)
    want = 1 if mig else 0
    chk(f"C{run}2 class loading", bs == want and ws == want, f"[Loaded ByteSlot={bs} WALProcedureStore={ws} (={want} each)")
    migl = ["The old WALProcedureStore wal directory" in ml, "Migration of WALProcedureStore finished" in ml,
            "Migrated 0 existing procedures" in ml]
    chk(f"C{run}3 migration log lines", all(migl) if mig else not any(migl[:2]), f"exists/finished/migrated0={migl} (all {'present' if mig else 'absent'})")
    vals = [tuple(int(x) for x in re.search(r"ByteSlot=(\d+) WALProcedureStore=(\d+) RegionProcedureStore=(\d+)", h).groups()) for h in hs]
    wl = [h for h in hs if "phase=workload" in h]
    chk(f"C{run}4 histograms: ByteSlot 0, WALProcedureStore 0, RegionProcedureStore 1",
        len(vals) >= 3 and len(wl) >= 1 and all(v == (0, 0, 1) for v in vals),
        f"{len(vals)} histograms ({len(wl)} during workload); distinct (ByteSlot,WAL,Region)={sorted(set(vals))}")
    chk(f"C{run}5 workload completed", "DDL_EXIT 0" in de and "created tables: 200" in de and "PE_EXIT 0" in pe,
        f"{' '.join(de.split())} | {pe.strip()}")
    if mig:
        chk(f"C{run}6 MasterProcWALs deleted by the migration", "MasterProcWALs after init: absent" in pw, pw.strip().replace("\n", " | "))
print(f"SUMMARY PASS={res['PASS']} MISS={res['MISS']}")
