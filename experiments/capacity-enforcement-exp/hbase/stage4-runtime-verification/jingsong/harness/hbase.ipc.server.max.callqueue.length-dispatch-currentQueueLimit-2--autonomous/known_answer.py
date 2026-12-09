#!/usr/bin/env python3
"""Stage-4 o54: build hand-made known-answer inputs for analyze_unit.py and analyze_cluster.py (run mode), run both
scripts on them and compare each VERDICT with the expected branch. Usage: known_answer.py <harness-dir> <out-dir>"""
import os, subprocess, sys, shutil

H, OUT = sys.argv[1], sys.argv[2]
SC = 1048656

def unit_lines(mod=None):
    L = []
    L.append("O54-JVM mode=run pid=1 maxHeap=1908932608 args=[-Xmx2g] gc=PS Scavenge,PS MarkSweep")
    L.append("O54-W name=default.BQ.Fifo numCallQueues=1 numQueues=1 currentQueueLimit=100 queueHardLimit=250 queueClass=LinkedBlockingQueue capacity=250 N=400 accepted=100 firstFalseAt=101 queueLen=100 heapDeltaB=%d bytesBDeltaB=0 fatCalls=100" % (100 * SC))
    L.append("O54-S1 handlerCount=30 maxQueueLength=-1 name=default.BQ.Fifo numCallQueues=3 numQueues=3 currentQueueLimit=100 queueHardLimit=250 queueClass=LinkedBlockingQueue capacity=250")
    for l0 in (5, 100, 300):
        acc = min(400, l0); hard = max(l0, 250); heap = acc * SC + 120000
        if mod == "refute" and l0 == 100:
            acc = 101
        if mod == "harness" and l0 == 300:
            heap = 1000
        L.append("O54-S2 L0=%d name=default.BQ.Fifo numCallQueues=1 numQueues=1 currentQueueLimit=%d queueHardLimit=%d queueClass=LinkedBlockingQueue capacity=%d N=400 accepted=%d firstFalseAt=%d queueLen=%d heapDeltaB=%d bytesBDeltaB=0 fatCalls=%d"
                 % (l0, l0, hard, hard, acc, l0 + 1, acc, heap, acc))
        L.append("O54-S2D L0=%d queueLen=0 drainDeltaB=110000 fatCalls=0" % l0)
    res = [("20", 20), ("400", 20), ("240", 240), ("unset", 240), ("0", 0)]
    steps = {"a": (100, 100, 100), "b": (0, 100, 20), "c": (20, 20, 20), "d": (0, 20, 20), "e": (220, 240, 240), "g": (0, 0, 0)}
    order = ["a", ("R", 0), "b", "c", ("R", 1), "d", ("R", 2), "e", ("R", 3), "f", ("R", 4), "g"]
    for o in order:
        if isinstance(o, tuple):
            s, v = res[o[1]]
            L.append("O54-RESIZE set=%s currentQueueLimit=%d queueHardLimit=250" % (s, v))
        elif o == "f":
            L.append("O54-S3 step=f currentQueueLimit=240 queueLen=240")
        else:
            a, q, lim = steps[o]
            if mod == "partial" and o == "b":
                q = 99
            L.append("O54-S3 step=%s name=default.BQ.Fifo numCallQueues=1 numQueues=1 currentQueueLimit=%d queueHardLimit=250 queueClass=LinkedBlockingQueue capacity=250 N=400 accepted=%d firstFalseAt=1 queueLen=%d heapDeltaB=%d bytesBDeltaB=0 fatCalls=%d"
                     % (o, lim, a, q, q * SC + 50000, q))
    for r in range(1, 21):
        ql = 57 if r == 3 else 52
        L.append("O54-S4 rep=%d L0=50 T=8 N=800 accepted=%d queueLen=%d" % (r, ql, ql))
    L.append("O54-S4SUM repeats=20 minQueueLen=52 maxQueueLen=57 queueLens=[]")
    if mod == "marker":
        L.append("O54-S2X L0=100 accepted=999 queueLen=999")
        L.append("O54-HISTO label=echo O54-S2 L0=100 accepted=999 total=1")
    if mod != "invalid":
        L.append("O54-END elapsedMs=1000")
    return L

def write_unit(d, mod):
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "lines-TestO54CallQueueLength.txt"), "w").write("\n".join(unit_lines(mod)) + "\n")
    open(os.path.join(d, "warn-lines.txt"), "w").write("2026 WARN [main] ipc.RpcExecutor(464): Requested soft limit 400 exceeds queue hard limit/capacity 250. A region server restart is required to grow the underlying queue.\n")
    open(os.path.join(d, "org.apache.hadoop.hbase.ipc.TestO54CallQueueLength.txt"), "w").write("Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 30 s -- in org.apache.hadoop.hbase.ipc.TestO54CallQueueLength\n")

def write_phase(d, inst, segs, mem, updates=(), warn=0, mod=None, cap=False):
    """segs: list of (start_s, end_s, queue, queueSize); mem: {label: internalKB}"""
    os.makedirs(d, exist_ok=True)
    T0 = 1796790000.0
    open(os.path.join(d, "rs-instantiated.txt"), "w").write(
        "2026 INFO [main] ipc.RpcExecutor: Instantiated default.FPBQ.Fifo with queueClass=class java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=%d, handlerCount=4\n" % inst)
    open(os.path.join(d, "rs-allocator.txt"), "w").write("2026 INFO [main] ipc.NettyRpcServer: Using org.apache.hbase.thirdparty.io.netty.buffer.UnpooledByteBufAllocator for buffer allocation\n")
    open(os.path.join(d, "rs-cp-loaded.txt"), "w").write("2026 INFO coprocessor.CoprocessorHost: System coprocessor o54.SlowPutObserver loaded, priority=536870911.\n")
    end = max(s[1] for s in segs)
    open(os.path.join(d, "marks.txt"), "w").write("MARK B0 epoch=%.3f\nMARK PE_START epoch=%.3f\nMARK PE_EXIT epoch=%.3f\n" % (T0 - 1, T0, T0 + end + 1)
                                               + ("MARK broken\n" if mod == "marker" else ""))
    with open(os.path.join(d, "samples.txt"), "w") as f:
        tb = 10
        for t in range(-20, int(end) + 15):
            q, qs, act = 0, 0, 0
            for (a, b, qq, qqs) in segs:
                if a <= t < b:
                    q, qs, act = qq, qqs, 4
            if t >= 0:
                tb += 0 if mod == "unsat" else 3
            if mod == "na" and t == 100:
                f.write("JMX epoch=%.3f numCallsInGeneralQueue=NA queueSize=NA numActiveGeneralHandler=NA callQueueTooBig=NA numCallsInPriorityQueue=NA numOpenConnections=NA nettyDirectMemoryUsage=NA memStoreSize=NA regionCount=NA\n" % (T0 + t))
                continue
            if mod == "marker" and t == 101:
                f.write("JMX epoch=abc numCallsInGeneralQueue=999\n")
            f.write("JMX epoch=%.3f numCallsInGeneralQueue=%d queueSize=%d numActiveGeneralHandler=%d callQueueTooBig=%d numCallsInPriorityQueue=0 numOpenConnections=3 nettyDirectMemoryUsage=8388608 memStoreSize=1 regionCount=3\n"
                    % (T0 + t, q, qs, act, tb))
    with open(os.path.join(d, "mem.txt"), "w") as f:
        for k, v in mem.items():
            f.write("MEM %s epoch=%.3f nmtInternalKB=%d nmtTotalKB=1 histTotal=1 nettyServerCalls=0 callRunners=0 vmrssKB=1\n" % (k, T0, v))
    for u in updates:
        open(os.path.join(d, "update-%s.out" % u), "w").write("UPDATECONF OK server=x priority=100 rpcMs=500 epoch=1\n")
    open(os.path.join(d, "warn-lines.txt"), "w").write(
        "2026 WARN [h] ipc.RpcExecutor: Requested soft limit 400 exceeds queue hard limit/capacity 250. A region server restart is required.\n" * warn)

F = 1048737
def held_kb(h):
    return h * 2048 + 700

def write_cluster(root, mod=None):
    B0 = 14000
    for name, L in (("D", 40), ("L10", 10), ("L50", 50), ("L200", 200)):
        q = L; qs = (L + 4) * F
        mx_extra = 3 if (mod == "refute" and name == "L50") else 0
        segs = [(0, 60, L, qs), (60, 180, q, qs)]
        if mx_extra:
            segs = [(0, 30, L + mx_extra, qs), (30, 60, L, qs), (60, 180, L, qs)]
        memP = B0 + held_kb(L + 4)
        if mod == "partial" and name == "L10":
            memP = B0 + 5000
        inst = L if not (mod == "invalid" and name == "L200") else 999
        sub = mod if (mod in ("na", "marker") and name == "L50") or (mod == "unsat" and name == "D") else None
        if mod == "unsat" and name == "D":
            segs = [(0, 180, 20, 24 * F)]
        write_phase(os.path.join(root, name), inst, segs, {"B0": B0, "P": memP}, mod=sub)
    write_phase(os.path.join(root, "PC"), 200, [(0, 180, 59, 63 * F)], {"B0": B0, "P": B0 + held_kb(63)})
    segs = [(0, 90, 200, 204 * F), (90, 130, 100, 104 * F), (130, 270, 20, 24 * F), (270, 320, 120, 124 * F), (320, 480, 240, 244 * F)]
    write_phase(os.path.join(root, "ON"), 200, segs,
                {"B0": B0, "P200": B0 + held_kb(204), "P20": B0 + held_kb(24), "P400": B0 + held_kb(24), "P240": B0 + held_kb(244)},
                updates=("20", "400", "240"), warn=1)

def run(script, d, mode="run"):
    p = subprocess.run([sys.executable, os.path.join(H, script), d, mode], capture_output=True, text=True)
    v = [l for l in p.stdout.splitlines() if l.startswith("VERDICT")]
    return (v[0] if v else "NO VERDICT (rc=%d, %s)" % (p.returncode, p.stderr.strip().splitlines()[-1:] )), p.stdout

cases = []
shutil.rmtree(OUT, ignore_errors=True)
for mod, exp in ((None, "Confirmed - caps"), ("marker", "Confirmed - caps"), ("refute", "Refuted"), ("partial", "Partial"),
                 ("harness", "Not confirmed"), ("invalid", "Not confirmed")):
    d = os.path.join(OUT, "unit-" + (mod or "pass")); write_unit(d, mod)
    cases.append(("analyze_unit.py", d, exp))
for mod, exp in ((None, "Confirmed - caps"), ("marker", "Confirmed - caps"), ("na", "Confirmed - caps"), ("refute", "Refuted"),
                 ("partial", "Partial"), ("invalid", "Not confirmed"), ("unsat", "Not confirmed")):
    d = os.path.join(OUT, "cluster-" + (mod or "pass")); write_cluster(d, mod)
    cases.append(("analyze_cluster.py", d, exp))
allok = True
for script, d, exp in cases:
    v, out = run(script, d)
    ok = exp in v
    allok &= ok
    open(d + ".out.txt", "w").write(out)
    print("%-18s %-26s expected=%-18s got=%s  %s" % (script, os.path.basename(d), exp, v, "OK" if ok else "FAIL"))
print("KNOWN-ANSWER %s" % ("ALL OK" if allok else "FAILED"))
