#!/usr/bin/env python3
"""Stage-4 o52: build hand-made known-answer inputs for analyze.py (unit and cluster, run mode) under
harness/known-answer/<case>/ and check the verdict of each against its expected verdict.
Usage: known-answer.py <harness dir>     (prints one line per case and 'KNOWN-ANSWER ALL OK' or 'KNOWN-ANSWER FAILED')
Cases (one per verdict branch, plus marker / NA / missing inputs):
  unit-pass, unit-marker, unit-refute, unit-count, unit-harness, unit-invalid, unit-missing, unit-online-refute
  cluster-pass, cluster-marker, cluster-na, cluster-refute, cluster-memory, cluster-instrument, cluster-limit,
  cluster-invalid, cluster-missing-mem, cluster-online-refute"""
import os, shutil, subprocess, sys

H = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
KA = os.path.join(H, "known-answer")
MIB = 1 << 20
SUREFIRE = "Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 20.1 s -- in org.apache.hadoop.hbase.ipc.%s\n"


def w(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(s)


# ------------------------------------------------------------------ unit
def desc(L, hard, cap=None):
    return ("name=default.FPBQ.Fifo numQueues=1 handlerCount=1 currentQueueLimit=%d queueHardLimit=%d "
            "queueClass=LinkedBlockingQueue capacity=%d" % (L, hard, hard if cap is None else cap))


def uline(tag, Ls, S=MIB, mod=None):
    L = 10 if Ls == "unset" else int(Ls)
    acc = 0 if L == 0 else L + 1
    d = dict(accepted=acc, rejected=400 - acc, queueLen=L, firstFalseAt=1 if L == 0 else L + 2, acceptAfterRefusal=0,
             started=0 if L == 0 else 1, queuedBytes=L * S, heapDeltaB=acc * (S + 16) + 3000, bytesBDeltaB=acc * (S + 16),
             queueLenAfterHisto=L, lim=L)
    if mod:
        d.update(mod)
    return ("O52-%s L=%s T=1 S=%d %s D=400 accepted=%d rejected=%d queueLen=%d firstFalseAt=%d acceptAfterRefusal=%d "
            "started=%d queuedBytes=%d heapDeltaB=%d bytesBDeltaB=%d queueLenAfterHisto=%d" % (
                tag, Ls, S, desc(d["lim"], max(d["lim"], 250)), d["accepted"], d["rejected"], d["queueLen"],
                d["firstFalseAt"], d["acceptAfterRefusal"], d["started"], d["queuedBytes"], d["heapDeltaB"],
                d["bytesBDeltaB"], d["queueLenAfterHisto"]))


def unit_lines(mods=None, drop=None, extra=()):
    mods = mods or {}
    out = ["O52-JVM mode=run pid=1 maxHeap=2051014656 args=[-Xmx2200m] gc=PS Scavenge,PS MarkSweep",
           "O52-HISTO label=W-L10-before total=1 bytesB=1", uline("W", "10")]
    for Ls in ("0", "5", "unset", "50", "100", "200", "300"):
        if drop == ("U", Ls):
            continue
        out.append(uline("U", Ls, mod=mods.get(("U", Ls))))
    for rep in range(1, 21):
        q = 50 + (1 if rep in (3, 9) else 0)
        out.append("O52-C L=50 rep=%d T=8 D=800 first=true started=1 accepted=%d rejected=%d queueLen=%d %s" % (
            rep, q, 800 - q, q, desc(50, 250)))
    out.append("O52-CSUM L=50 T=8 D=800 repeats=20 minQueueLen=50 maxQueueLen=51 queueLen=[...]")
    o2 = mods.get("O2", {})
    out += ["O52-O1 step=fill100 accepted=101 queueLen=100 %s" % desc(100, 250),
            "O52-O2 step=lowerTo20 accepted=%d queueLen=%d %s" % (o2.get("accepted", 0), o2.get("queueLen", 100), desc(20, 250)),
            "O52-O3 step=drainRefill20 queueLenAfterDrain=0 accepted=21 queueLen=20 %s" % desc(20, 250),
            "O52-O4 step=raiseTo400 accepted=0 queueLen=20 %s" % desc(20, 250),
            "O52-DC L=100 paced=true S=%d %s D=400 accepted=400 rejected=0 ran=400 maxQueueLenSeen=1 queueLen=0 "
            "paceTimeouts=0 heapDeltaB=900 bytesBDeltaB=0" % (MIB, desc(100, 250)),
            "O52-DCU L=100 paced=false S=%d %s D=400 accepted=150 rejected=250 ran=150 maxQueueLenSeen=100 queueLen=0 "
            "paceTimeouts=0 heapDeltaB=900 bytesBDeltaB=0" % (MIB, desc(100, 250)),
            uline("PH", "100", S=MIB // 2, mod=mods.get(("PH", "100"))),
            "O52-END elapsedMs=30000"]
    out += list(extra)
    return "\n".join(out) + "\n"


def unit_case(name, lines, sim_fail=False, warn=None):
    d = os.path.join(KA, name)
    w(os.path.join(d, "lines-TestCallQueueLengthCap.txt"), lines)
    w(os.path.join(d, "org.apache.hadoop.hbase.ipc.TestCallQueueLengthCap.txt"), SUREFIRE % "TestCallQueueLengthCap")
    s = SUREFIRE % "TestSimpleRpcScheduler"
    if sim_fail:
        s = s.replace("Failures: 0", "Failures: 1")
    w(os.path.join(d, "org.apache.hadoop.hbase.ipc.TestSimpleRpcScheduler.txt"), s.replace("Tests run: 1", "Tests run: 16"))
    w(os.path.join(d, "warn-lines.txt"), warn if warn is not None else
      "2026-12-09T03:00:00,000 WARN  [Main] ipc.RpcExecutor(464): Requested soft limit 400 exceeds queue hard "
      "limit/capacity 250. A region server restart is required to grow the underlying queue.\n")
    return d


# ------------------------------------------------------------------ cluster
T0 = 1796790000.0


def cl_start(root, arm, L, vb=MIB, admitted=None, pc=False, subs=("main",), mods=None):
    """One start dir with consistent readings. mods: dict of overrides."""
    mods = mods or {}
    d = os.path.join(root, arm)
    os.makedirs(d, exist_ok=True)
    adm = admitted if admitted is not None else L + 10
    w(os.path.join(d, "rs-instantiated.txt"), "" if mods.get("no_inst") else
      "2026-12-09T03:00:00,000 INFO  [main] ipc.RpcExecutor(203): Instantiated default.FPBQ.Fifo with queueClass=class "
      "java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=%d, handlerCount=10\n" % L)
    w(os.path.join(d, "rs-rpcserver.txt"), "2026-12-09T03:00:00,000 INFO  [main] ipc.RpcServerFactory(64): Creating "
      "org.apache.hadoop.hbase.ipc.SimpleRpcServer hosting hbase.pb.ClientService\n")
    w(os.path.join(d, "rs-cmdline.txt"), "-XX:+UseG1GC -Xmx3g -Xms3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary\n")
    w(os.path.join(d, "rs-conf-keys.txt"), "<name>hbase.server.allocator.pool.enabled</name><value>false</value>\n")
    w(os.path.join(d, "cq-warm1.out"), "CQ FINAL epoch=%.3f t=1 sent=20 done_ok=20 rejected_tooBig=0 tooBig_bytes=0 dropped=0 "
      "other=0 pending=0\n" % (T0 - 100))
    w(os.path.join(d, "cq-warm2.out"), "CQ FINAL epoch=%.3f t=1 sent=2 done_ok=2 rejected_tooBig=0 tooBig_bytes=0 dropped=0 "
      "other=0 pending=0\n" % (T0 - 90))
    marks, mem, samples = [], [], []
    tb = 0
    t = T0
    plan = []   # (sub, start, hold, N, q, adm, vb, bytes)
    for sub in subs:
        if sub == "main":
            q = mods.get("q_main", adm - 10)
            plan.append(("main", t, 120, 400, q, q + 10, vb, pc))
            t += 160
        elif sub == "race":
            q = mods.get("q_race", L + 1)
            plan.append(("race", t, 60, 400, q, q + 10, vb, False))
            t += 100
        elif sub == "online":
            q20 = mods.get("q_on20", 20)
            plan.append(("on20", t, 60, 400, q20, q20 + 10, vb, False))
            t += 100
            plan.append(("on400", t, 60, 400, 20, 30, vb, False))
            t += 100
        elif sub == "drain":
            plan.append(("drain", t, 0, 400, 0, 0, vb, False))
            t += 60
    end = t
    ev = []
    for (sub, ts, hold, N, q, a, v, byt) in plan:
        if sub == "drain":
            marks.append("MARK FLOOD_START_drain epoch=%.3f" % ts)
            marks.append("MARK FLOOD_EXIT_drain epoch=%.3f" % (ts + 40))
            w(os.path.join(d, "cq-drain.out"), "CQ SENT epoch=%.3f t=0 sent=400 done_ok=0 rejected_tooBig=0 tooBig_bytes=0 "
              "dropped=0 other=0 pending=400\nCQ FINAL epoch=%.3f t=40 sent=400 done_ok=%d rejected_tooBig=0 tooBig_bytes=0 "
              "dropped=0 other=0 pending=0\n" % (ts, ts + 40, mods.get("drain_ok", 400)))
            ev.append((ts, ts + 40, "drain", 0, 0))
            continue
        marks.append("MARK GATE_CLOSE_%s epoch=%.3f" % (sub, ts - 0.2))
        marks.append("MARK FLOOD_START_%s epoch=%.3f" % (sub, ts))
        marks.append("MARK GATE_OPEN_%s epoch=%.3f" % (sub, ts + hold))
        rej = N - a
        lines = ["CQ START epoch=%.3f n=%d" % (ts, N)]
        for s in range(5, hold + 1, 5):
            lines.append("CQ HOLD epoch=%.3f t=%d sent=%d done_ok=0 rejected_tooBig=%d tooBig_bytes=%d dropped=0 other=0 "
                         "pending=%d" % (ts + s + 0.05, s, N, rej, rej if byt else 0, a))
        lines.append("CQ FINAL epoch=%.3f t=%d sent=%d done_ok=%d rejected_tooBig=%d tooBig_bytes=%d dropped=0 other=0 "
                     "pending=0" % (ts + hold + 2, hold + 2, N, a, rej, rej if byt else 0))
        w(os.path.join(d, "cq-%s.out" % sub), "\n".join(lines) + "\n")
        ev.append((ts, ts + hold, sub, q, rej))
        base = 300.0 * MIB
        if sub == "main":
            dmb = mods.get("dm_main", (a + 10) * v + 2 * MIB)
            mem.append("MEM main.B0 epoch=%.3f histTotal=%d bytesB=%d bytesC=5 nmtInternalKB=20000 nmtTotalKB=1 vmrssKB=1"
                       % (ts - 10, base + 50 * MIB, base))
            if not mods.get("no_mem_P"):
                mem.append("MEM main.P epoch=%.3f histTotal=%d bytesB=%d bytesC=5 nmtInternalKB=20000 nmtTotalKB=1 "
                           "vmrssKB=1" % (ts + 30, base + 50 * MIB + dmb + 70 * MIB, base + dmb))
            mem.append("MEM main.P2 epoch=%.3f histTotal=%d bytesB=%d bytesC=5 nmtInternalKB=20000 nmtTotalKB=1 vmrssKB=1"
                       % (ts + 90, base + 50 * MIB + dmb, base + dmb))
    if mods.get("marker"):
        marks.append("MARK broken epoch=abc")
        marks.append("garbage MARK FLOOD_START_main epoch=1")
    reloads = 0
    if "online" in subs:
        reloads = 2
        w(os.path.join(d, "reload-lines.txt"), "x Reloading the configuration from disk.\n" * 2)
        w(os.path.join(d, "warn-lines.txt"), "2026 WARN [h] ipc.RpcExecutor(464): Requested soft limit 400 exceeds queue "
          "hard limit/capacity 250. A region server restart is required to grow the underlying queue.\n")
    tt = T0 - 20
    while tt < end:
        q, act, tbv = 0, 0, tb
        for (a0, a1, sub, qq, rej) in ev:
            if a0 + 2 <= tt < a1 and sub != "drain":
                q, act = qq, 10
            if tt >= a0 + 2 and sub != "drain":
                tbv += rej
        if q and mods.get("na_at") is not None and abs(tt - (T0 + mods["na_at"])) < 0.5:
            samples.append("JMX epoch=%.3f numCallsInGeneralQueue=NA numActiveHandler=NA numActiveGeneralHandler=NA "
                           "queueSize=NA callQueueTooBig=NA numOpenConnections=NA memStoreSize=NA regionCount=NA "
                           "bbaHeapAlloc=NA bbaPoolAlloc=NA" % tt)
        else:
            qsz = (q + 10) * (vb + 100) if act else 0
            samples.append("JMX epoch=%.3f numCallsInGeneralQueue=%d numActiveHandler=%d numActiveGeneralHandler=%d "
                           "queueSize=%d callQueueTooBig=%d numOpenConnections=1 memStoreSize=0 regionCount=3 "
                           "bbaHeapAlloc=1 bbaPoolAlloc=0" % (tt, q, act, act, qsz, tbv))
        if mods.get("marker") and int(tt) % 37 == 0:
            samples.append("JMX epoch=abc numCallsInGeneralQueue=999")
        tt += 1.0
    w(os.path.join(d, "marks.txt"), "\n".join(marks) + "\n")
    w(os.path.join(d, "mem.txt"), "\n".join(mem) + "\n")
    w(os.path.join(d, "samples.txt"), "\n".join(samples) + "\n")
    return d


def cluster_case(name, mods=None):
    mods = mods or {}
    root = os.path.join(KA, name)
    cl_start(root, "L10", 10, subs=("main", "race", "drain"), mods=mods.get("L10"))
    cl_start(root, "L50", 50, mods=mods.get("L50"))
    cl_start(root, "U100", 100, subs=("main", "online"), mods=mods.get("U100"))
    cl_start(root, "L200", 200, mods=mods.get("L200"))
    cl_start(root, "PC", 200, admitted=49, pc=True, mods=mods.get("PC"))
    cl_start(root, "SC", 100, vb=524288, mods=mods.get("SC"))
    return root


def verdict_of(args):
    out = subprocess.run([sys.executable, os.path.join(H, "analyze.py")] + args, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, universal_newlines=True).stdout
    v = [l for l in out.splitlines() if l.startswith("VERDICT ")]
    return (v[-1].split(": ", 1)[1].split("  (fails")[0] if v else "NO VERDICT (crash?)"), out


def main():
    if os.path.isdir(KA):
        shutil.rmtree(KA)
    cases = []
    cases.append(("unit-pass", ["unit", unit_case("unit-pass", unit_lines())], "Confirmed - caps"))
    cases.append(("unit-marker", ["unit", unit_case("unit-marker", unit_lines(extra=(
        "echo: O52-U L=50 accepted=999 queueLen=999", "O52-UX L=50 accepted=999", "O52-U", "O52-C L=50 rep=99")))],
        "Confirmed - caps"))
    cases.append(("unit-refute", ["unit", unit_case("unit-refute", unit_lines(mods={("U", "50"): dict(
        accepted=52, rejected=348, queueLen=51, queuedBytes=51 * MIB, heapDeltaB=52 * (MIB + 16))}))], "Refuted"))
    cases.append(("unit-count", ["unit", unit_case("unit-count", unit_lines(mods={("U", "unset"): dict(
        lim=12, accepted=13, rejected=387, queueLen=12, firstFalseAt=14, queueLenAfterHisto=12)}))],
        "Partial - caps (does not settle)"))
    cases.append(("unit-harness", ["unit", unit_case("unit-harness", unit_lines(mods={("U", "200"): dict(
        heapDeltaB=3000)}))], "Not confirmed (payload not retained by the harness)"))
    cases.append(("unit-invalid", ["unit", unit_case("unit-invalid", unit_lines(), sim_fail=True)],
                  "Not confirmed (invalid setup or limit not reached)"))
    cases.append(("unit-missing", ["unit", unit_case("unit-missing", unit_lines(drop=("U", "300")))],
                  "Not confirmed (invalid setup or limit not reached)"))
    cases.append(("unit-online-refute", ["unit", unit_case("unit-online-refute", unit_lines(mods={"O2": dict(
        accepted=5, queueLen=105)}))], "Refuted"))
    cases.append(("cluster-pass", ["cluster", cluster_case("cluster-pass")], "Confirmed - caps"))
    cases.append(("cluster-marker", ["cluster", cluster_case("cluster-marker", {"L50": dict(marker=True)})],
                  "Confirmed - caps"))
    cases.append(("cluster-na", ["cluster", cluster_case("cluster-na", {"L200": dict(na_at=50), "U100": dict(na_at=200)})],
                  "Confirmed - caps"))
    cases.append(("cluster-refute", ["cluster", cluster_case("cluster-refute", {"L50": dict(q_main=60)})], "Refuted"))
    cases.append(("cluster-memory", ["cluster", cluster_case("cluster-memory", {"L200": dict(
        dm_main=(220 - 30) * MIB)})], "Partial - caps (does not settle)"))
    cases.append(("cluster-instrument", ["cluster", cluster_case("cluster-instrument", {"PC": dict(q_main=190)})],
                  "Not confirmed (byte-cap positive control missed: instrument or setup broken)"))
    cases.append(("cluster-limit", ["cluster", cluster_case("cluster-limit", {"L200": dict(q_main=150)})],
                  "Not confirmed (invalid setup or limit not reached)"))
    cases.append(("cluster-invalid", ["cluster", cluster_case("cluster-invalid", {"L50": dict(no_inst=True)})],
                  "Not confirmed (invalid setup or limit not reached)"))
    cases.append(("cluster-missing-mem", ["cluster", cluster_case("cluster-missing-mem", {"L10": dict(no_mem_P=True)})],
                  "Not confirmed (invalid setup or limit not reached)"))
    cases.append(("cluster-online-refute", ["cluster", cluster_case("cluster-online-refute", {"U100": dict(q_on20=40)})],
                  "Refuted"))
    allok = True
    for name, args, exp in cases:
        got, out = verdict_of(args)
        ok = got == exp
        allok &= ok
        w(os.path.join(KA, name + ".analyze.txt"), out)
        print("%-24s expected=%-60s got=%-60s %s" % (name, exp, got, "OK" if ok else "MISMATCH"))
    print("KNOWN-ANSWER " + ("ALL OK" if allok else "FAILED"))
    sys.exit(0 if allok else 1)


if __name__ == "__main__":
    main()
