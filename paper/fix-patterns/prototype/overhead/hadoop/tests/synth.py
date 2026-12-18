#!/usr/bin/env python3
"""Synthetic run directories in the oh-run.sh / oh-warmup.sh layout (formats copied from pc82 runs of 2026-12-18)."""
import json, os

LEDGER_HDR = ("epoch,mode,used,budget,external,phantom_bytes,site_held,family_held,top5_owners,refusals,gc_requests,"
              "gc_assists,assist_stw_ms,reaper_released_bytes,reaper_backlog,ledger_footprint_bytes,reclaims,"
              "reclaimed_bytes,victim_actions,owners,live_charges,phantom_refs,explicit_release_ignored,breaker_g1_runs")
T0 = 1797612800.0     # 2026-12-18 09:53:20 -0700
OFFSET_H = -7


def stamp(t):
    """GC-log date stamp in -0700 for epoch t."""
    import datetime
    tz = datetime.timezone(datetime.timedelta(hours=OFFSET_H))
    d = datetime.datetime.fromtimestamp(t, tz)
    return d.strftime("%Y-%m-%dT%H:%M:%S.") + "%03d" % (int(round(t * 1000)) % 1000) + "-0700"


def log4j(t):
    import datetime
    d = datetime.datetime.fromtimestamp(t, datetime.timezone.utc)
    return d.strftime("%Y-%m-%d %H:%M:%S,") + "%03d" % (int(round(t * 1000)) % 1000)


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def runlog(rd, params, events):
    """events: list of (t, text)."""
    head = " ".join("%s=%s" % kv for kv in params.items())
    rows = [(T0 - 30, head)] + events
    w(os.path.join(rd, "run.log"), "".join("%d 00:00:00 %s\n" % (int(t * 1000), x) for t, x in rows))


def gc_young(t, pause, ybefore=524800, yafter=20000):
    return ("%s: 5.0: [GC (Allocation Failure) [PSYoungGen: %dK->%dK(611840K)] %dK->%dK(2010112K), %.7f secs] "
            "[Times: user=0.10 sys=0.01, real=0.02 secs] \n" % (stamp(t), ybefore, yafter, ybefore, yafter, pause))


def gc_sysgc(t, pause):
    return ("%s: 9.0: [Full GC (System.gc()) [PSYoungGen: 1000K->0K(611840K)] [ParOldGen: 2000K->1500K(1398272K)] "
            "3000K->1500K(2010112K), [Metaspace: 20760K->20760K(1069056K)], %.7f secs] [Times: user=0.39 sys=0.01, "
            "real=0.04 secs] \n" % (stamp(t), pause))


def stopped(t, s):
    return ("%s: 5.1: Total time for which application threads were stopped: %.7f seconds, Stopping threads took: "
            "0.0000289 seconds\n" % (stamp(t), s))


def ledger_csv(rows):
    """rows: list of dicts with epoch, used, footprint, refusals, gc_assists, owners."""
    out = [LEDGER_HDR]
    for r in rows:
        out.append("%.3f,D1,%d,%d,0,0,H-C1.frame@Server:2544=%d,H-C1=%d,,%d,%d,%d,0,0,0,%d,0,0,0,%d,%d,0,0,0" % (
            r["epoch"], r.get("used", 0), r.get("budget", 1000000), r.get("used", 0), r.get("used", 0),
            r.get("refusals", 0), r.get("gc_requests", 0), r.get("gc_assists", 0), r.get("footprint", 0),
            r.get("owners", 1), r.get("live", 0)))
    return "\n".join(out) + "\n"


def make_run(root, name, wl="nnbench", arm="ON", heap="default", rnd=1, smoke=0, refuse=0, guard=0, evict=0,
             sysgc=0, dead=False, ops_per_s=10000.0):
    rd = os.path.join(root, name)
    p = {"RUN": name, "WL": wl, "ARM": arm, "CONFIG": "BASE" if arm in ("B1", "B2") else arm, "HEAP": heap,
         "ROUND": rnd, "SMOKE": smoke, "TS_ROWS": 10000000, "CF_CONTAINERS": 4}
    ev, cpu = [], ["# CLK_TCK 100 nproc 40"]
    t = T0
    phases = {"nnbench": ["nn-create", "nn-mkdirs", "nn-fileStatus"], "terasort": ["teragen", "terasort"],
              "cfail": ["cfail"]}[wl]
    spans = {}
    for ph in phases:
        ev.append((t, "PHASE %s BEGIN" % ph))
        cpu.append("%d %s:BEGIN 1000 100 2000 200 50000 400000" % (int(t * 1000), ph))
        t1 = t + 100.0
        cpu.append("%d %s:END 1500 200 2600 300 90000 800000" % (int(t1 * 1000), ph))
        ev.append((t1, "PHASE %s END rc=%d" % (ph, 0)))
        spans[ph] = (t, t1)
        t = t1 + 10
    ev.append((t, "daemons at stop: NN=%s DN=alive RM=alive NM=alive" % ("exited" if dead else "alive")))
    runlog(rd, p, ev)
    w(os.path.join(rd, "cpu.log"), "\n".join(cpu) + "\n")
    gcd = "nn" if wl == "nnbench" else "nm"
    first = spans[phases[0]]
    g = gc_young(first[0] + 10, 0.5) + stopped(first[0] + 10.6, 0.6) + gc_young(first[0] - 5, 9.0)
    for i in range(sysgc):
        g += gc_sysgc(first[0] + 20 + i, 0.25)
    w(os.path.join(rd, "%s-gc.log" % gcd), g)
    w(os.path.join(rd, "%s-gc.log" % ("nm" if gcd == "nn" else "nn")), "")
    # jstat: eden 1000 KB capacity, 100 KB/s allocation, a GC at +5 s (1 s samples)
    for d in ("nn", "nm"):
        w(os.path.join(rd, "vmstart-%s.txt" % d), "sun.rt.createVmBeginTime=%d\n" % int((first[0] - 100) * 1000))
        L = ["Timestamp        S0C    S1C    S0U    S1U      EC       EU        OC         OU       MC     MU    CCSC   "
             "CCSU   YGC     YGCT    FGC    FGCT     GCT   "]
        eu, ygc = 0.0, 0
        for s in range(0, 120):
            if s == 105:
                ygc += 1
                eu = 50.0
            elif s > 0:
                eu += 100.0
            L.append("  %8.1f 85504.0 85504.0  0.0    0.0   %8.1f %8.1f 1167872.0   18049.2   35416.0 34726.5 4440.0 "
                     "4228.2   %4d    0.059   0      0.000    0.165" % (100.0 + s, 100000.0 if s < 105 else 10050.0, eu, ygc))
        w(os.path.join(rd, "jstat-%s.log" % d), "\n".join(L) + "\n")
    if arm == "ON":
        for d in ("nn", "nm"):
            ld = os.path.join(rd, "ledger-%s" % d)
            rows = [{"epoch": T0 + i, "used": 100 * i, "footprint": 1000 + 10 * i, "owners": 2 + i,
                     "refusals": refuse if d == "nm" and i == 9 else 0} for i in range(10)]
            w(os.path.join(ld, "ledger.csv"), ledger_csv(rows))
            lg = "%.3f - - 0 0 1000000 D1 START xmx=1,h=0.15,ccache=0,lbase=0,families=2\n" % T0
            if d == "nm":
                lg += "".join("%.3f H-B13.listing@X - 5000 999000 1000000 D1 REFUSE\n" % (T0 + 5) for _ in range(refuse))
                he = "".join("%.3f H-B8.entry@IndexCache:102-103 JOB:job_1_0001 1536 8112 1048576 D1 EVICT count=4\n"
                             % (T0 + 6) for _ in range(evict))
                he += "".join("%.3f H-B13.listing@X - 0 0 0 D1 GUARD_OVERBUDGET count=1\n" % (T0 + 7) for _ in range(guard))
                w(os.path.join(ld, "hook-events.log"), he)
            w(os.path.join(ld, "ledger.log"), lg)
    w(os.path.join(rd, "histo-nm-end.txt"),
      " num     #instances         #bytes  class name\n----------------------------------------------\n"
      "   1:         10000        5000000  [C\n   2:            40           1920  a18.ledger.Owner\n"
      "   3:           200           6400  org.apache.hadoop.mapred.IndexCache$A18IndexInformation\n"
      "Total        123456       99999999\n")
    # cpu-samples.log (1 s): nn +5 ticks/s, nm +7 ticks/s, node busy +400 ticks/s
    w(os.path.join(rd, "cpu-samples.log"), "".join("%d %d %d %d %d\n" % (int((T0 - 30 + i) * 1000), 5 * i, 7 * i, 400 * i,
                                                                         4000 * i) for i in range(400)))
    if wl == "nnbench":
        for op in ("create", "mkdirs", "fileStatus"):
            a, b = spans["nn-" + op]
            # the client logs in UTC (as on pc82); measured section = [phase start + 10 s, phase start + 90 s]
            w(os.path.join(rd, "nnbench-%s.out" % op),
              "%s INFO namenode.NNThroughputBenchmark: Starting 100000 %s(s).\n"
              "%s INFO namenode.NNThroughputBenchmark: --- %s inputs ---\n"
              "%s INFO namenode.NNThroughputBenchmark: --- %s stats  ---\n"
              "%s INFO namenode.NNThroughputBenchmark: # operations: 100000\n"
              "%s INFO namenode.NNThroughputBenchmark: Elapsed Time: 80000\n"
              "%s INFO namenode.NNThroughputBenchmark:  Ops per sec: %.1f\n"
              "%s INFO namenode.NNThroughputBenchmark: Average Time: 6\n"
              % (log4j(a + 10), op, log4j(a + 90), op, log4j(a + 90), op, log4j(a + 90), log4j(a + 90), log4j(a + 90),
                 ops_per_s, log4j(b - 0.3)))
    if wl == "terasort":
        for f in ("teragen.out", "terasort.out"):
            w(os.path.join(rd, f), "INFO mapreduce.Job: Job job_1_0001 completed successfully\n")
        for jn, nm in (("TeraGen", "job_1_0001"), ("TeraSort", "job_1_0002")):
            L = ["Avro-Json", '{"type":"record"}',
                 json.dumps({"type": "JOB_SUBMITTED", "event": {"x.JobSubmitted": {"jobName": jn}}})]
            for i in range(4):
                a = "attempt_%s_m_%06d_0" % (nm, i)
                L.append(json.dumps({"type": "MAP_ATTEMPT_STARTED", "event": {"x.TaskAttemptStarted": {
                    "attemptId": a, "startTime": 1000}}}))
                L.append(json.dumps({"type": "MAP_ATTEMPT_FINISHED", "event": {"x.MapAttemptFinished": {
                    "attemptId": a, "taskStatus": "SUCCEEDED", "finishTime": 1000 + 1000 * (i + 1)}}}))
            if jn == "TeraSort":
                for i in range(2):
                    a = "attempt_%s_r_%06d_0" % (nm, i)
                    L.append(json.dumps({"type": "REDUCE_ATTEMPT_STARTED", "event": {"x.TaskAttemptStarted": {
                        "attemptId": a, "startTime": 2000}}}))
                    L.append(json.dumps({"type": "REDUCE_ATTEMPT_FINISHED", "event": {"x.ReduceAttemptFinished": {
                        "attemptId": a, "taskStatus": "SUCCEEDED", "shuffleFinishTime": 2500 + 500 * i,
                        "finishTime": 9000}}}))
            L.append(json.dumps({"type": "JOB_FINISHED", "event": {"x.JobFinished": {}}}))
            w(os.path.join(rd, "jhist", "%s.jhist" % nm), "\n".join(L) + "\n")
    if wl == "cfail":
        w(os.path.join(rd, "cfail-app.json"), json.dumps({"app": {"state": "FINISHED", "finalStatus": "FAILED",
                                                                  "elapsedTime": 20000}}))
        L = []
        for s in range(1, 6):   # container 1 = AM (ignored); 2..5 workers, even exit 1
            c = "container_1797612762709_0001_01_%06d" % s
            tr = T0 + s
            L.append("%s INFO containermanager.container.ContainerImpl: Container %s transitioned from SCHEDULED to "
                     "RUNNING" % (log4j(tr), c))
            if s >= 2 and s % 2 == 0:
                L.append("%s WARN nodemanager.ContainerExecutor: Exit code from container %s is : 1" % (log4j(tr + 0.5), c))
                L.append("%s INFO containermanager.container.ContainerImpl: Container %s transitioned from RUNNING to "
                         "EXITED_WITH_FAILURE" % (log4j(tr + 0.5 + 0.004 * s), c))
            elif s >= 2:
                L.append("%s INFO containermanager.container.ContainerImpl: Container %s transitioned from RUNNING to "
                         "EXITED_WITH_SUCCESS" % (log4j(tr + 0.3), c))
        w(os.path.join(rd, "logs", "hadoop-u-nodemanager-h.log"), "\n".join(L) + "\n")
    return rd


def make_warmup(root, name, heap, nn_used, nm_used, old_max_nn=1431830528, old_max_nm=1431830528, xmx=2147483648):
    rd = os.path.join(root, name)
    runlog(rd, {"RUN": name, "OH": "idle", "ARM": "OFF", "CONFIG": "OFF", "HEAP": heap}, [])
    for d, used, om in (("nn", nn_used, old_max_nn), ("nm", nm_used, old_max_nm)):
        w(os.path.join(rd, "warmup-%s.txt" % d), "heap_used_after_gc_bytes %d\nheap_used_after_histo_gc_bytes 1\n"
          "ledger_used \nmax_heap_flag %d\n" % (used, xmx))
        w(os.path.join(rd, "jmx-pools-%s.json" % d), json.dumps({"beans": [
            {"name": "java.lang:type=MemoryPool,name=PS Eden Space", "Usage": {"max": 1, "committed": 1}},
            {"name": "java.lang:type=MemoryPool,name=PS Old Gen", "Usage": {"max": om, "committed": om}}]}))
    return rd


# ------------------------------------------------------------------ Avro binary .jhist (Hadoop 3 default format)
def _zz(n):
    n = (n << 1) ^ (n >> 63)
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _s(x):
    b = x.encode()
    return _zz(len(b)) + b


JH_SCHEMA = {"type": "record", "name": "Event", "namespace": "x", "fields": [
    {"name": "type", "type": {"type": "enum", "name": "EventType", "symbols": [
        "JOB_SUBMITTED", "MAP_ATTEMPT_STARTED", "MAP_ATTEMPT_FINISHED", "REDUCE_ATTEMPT_STARTED",
        "REDUCE_ATTEMPT_FINISHED", "JOB_FINISHED"]}},
    {"name": "event", "type": [
        {"type": "record", "name": "JobSubmitted", "fields": [{"name": "jobName", "type": "string"},
                                                             {"name": "acls", "type": {"type": "map", "values": "string"}}]},
        {"type": "record", "name": "TaskAttemptStarted", "fields": [{"name": "attemptId", "type": "string"},
                                                                   {"name": "startTime", "type": "long"},
                                                                   {"name": "locality", "type": ["null", "string"]}]},
        {"type": "record", "name": "JhCounters", "fields": [{"name": "name", "type": "string"}, {"name": "groups", "type": {
            "type": "array", "items": {"type": "record", "name": "JhCounterGroup", "fields": [
                {"name": "name", "type": "string"}, {"name": "counts", "type": {"type": "array", "items": {
                    "type": "record", "name": "JhCounter", "fields": [{"name": "name", "type": "string"},
                                                                      {"name": "value", "type": "long"}]}}}]}}}]},
        {"type": "record", "name": "MapAttemptFinished", "fields": [
            {"name": "attemptId", "type": "string"}, {"name": "taskStatus", "type": "string"},
            {"name": "finishTime", "type": "long"}, {"name": "counters", "type": "JhCounters"},
            {"name": "clockSplits", "type": {"type": "array", "items": "int"}},
            {"name": "ratio", "type": "double"}, {"name": "ok", "type": "boolean"}]},
        {"type": "record", "name": "ReduceAttemptFinished", "fields": [
            {"name": "attemptId", "type": "string"}, {"name": "taskStatus", "type": "string"},
            {"name": "shuffleFinishTime", "type": "long"}, {"name": "finishTime", "type": "long"}]},
        {"type": "record", "name": "JobFinished", "fields": [{"name": "finishTime", "type": "long"}]}]}]}


def jhist_binary(path, job_name, maps, reduces):
    """maps: [(start, finish)], reduces: [(start, shuffle_finish, finish)] in ms."""
    import struct
    b = bytearray(_zz(0) + _zz(0) + _s(job_name) + _zz(1) + _s("k") + _s("v") + _zz(0))
    for i, (st, fi) in enumerate(maps):
        a = "attempt_1_m_%06d_0" % i
        b += _zz(1) + _zz(1) + _s(a) + _zz(st) + _zz(1) + _s("NODE_LOCAL")
        counters = _s("COUNTERS") + _zz(-1) + _zz(9) + _s("g") + _zz(1) + _s("c") + _zz(5) + _zz(0) + _zz(0)
        b += _zz(2) + _zz(3) + _s(a) + _s("SUCCEEDED") + _zz(fi) + counters + _zz(2) + _zz(7) + _zz(-3) + _zz(0)
        b += struct.pack("<d", 0.5) + b"\x01"
    for i, (st, sh, fi) in enumerate(reduces):
        a = "attempt_1_r_%06d_0" % i
        b += _zz(3) + _zz(1) + _s(a) + _zz(st) + _zz(0)
        b += _zz(4) + _zz(4) + _s(a) + _s("SUCCEEDED") + _zz(sh) + _zz(fi)
    b += _zz(5) + _zz(5) + _zz(99)
    w(path, "")
    with open(path, "wb") as f:
        f.write(b"Avro-Binary\n" + json.dumps(JH_SCHEMA).encode() + b"\n" + bytes(b))
