#!/usr/bin/env python3
"""Stage-4 o42: known-answer check of analyze.py on hand-made inputs (before any reading).
Usage: known-answer.py <analyze.py> <dir for the inputs (kept: harness/known-answer/)>.
Each case writes its input, runs analyze.py, and compares the VERDICT line with the expected one.
Prints one line per case and ALL OK / FAILED."""
import os, subprocess, sys, shutil

AN, KA = sys.argv[1], sys.argv[2]
MIB = 1 << 20
B1M = 1048592
S = 1048576


# ------------------------------------------------------------------ unit inputs
def unit_lines(mod=None):
    L = ["O42-JVM pid=1 maxHeap=3221225472 args=[-Xmx3g] gc=PS Scavenge,PS MarkSweep"]
    L.append("O42-HISTO label=W-L50-before total=1 bytesB=1")
    for c in (250, 300, 600):
        L.append("O42-D C=%d offered=800 accepted=%d rejected=%d firstFalseAt=%d acceptAfterRefusal=0 size=%d heapDeltaB=%d bytesBDeltaB=0"
                 % (c, c, 800 - c, c + 1, c, c * B1M + 150 * c))
    for tag, cls in (("S", "AdaptiveLifoCoDelCallQueue"), ("SF", "LinkedBlockingQueue")):
        for l in (50, 250, 300, 600):
            L.append("O42-%s type=x L=%d executor=default.FPBQ.X queueClass=%s numQueues=1 currentQueueLimit=%d hardLimit=%d "
                     "firstDispatch=true handlerEntered=true activeGeneralHandlers=1 dispatched=799 accepted=%d rejected=%d queueLen=%d "
                     "queueLenAfterHisto=%d heapDeltaB=%d bytesBDeltaB=0 callsDropped=0 ranDuringHold=0 droppedDuringHold=0"
                     % (tag, l, cls, l, max(l, 250), l, 799 - l, l, l, (l + 1) * B1M + 200 * l))
            L.append("O42-%s-AFTER L=%d ran=%d dropped=0" % (tag, l, l + 1))
    for l in (50, 300, 600):
        for t in range(1, 21):
            q = 53 if (l == 50 and t == 7) else l
            L.append("O42-R L=%d trial=%d executor=default.FPBQ.Codel queueClass=AdaptiveLifoCoDelCallQueue numQueues=1 currentQueueLimit=%d "
                     "hardLimit=%d firstDispatch=true handlerEntered=true activeGeneralHandlers=1 T=8 dispatched=800 accepted=%d rejected=%d "
                     "queueLen=%d maxSeen=%d callsDropped=0 ranDuringHold=0" % (l, t, l, max(l, 250), q, 800 - q, q, q))
    L.append("O42-END elapsedMs=1000")
    if mod:
        L = mod(L)
    return L


def rep(L, prefix, old, new):
    return [x.replace(old, new) if x.startswith(prefix) else x for x in L]


UNIT_CASES = [
    ("unit-pass", None, "Confirmed — caps"),
    ("unit-refute-direct-over", lambda L: rep(L, "O42-D C=300 ", "accepted=300 rejected=500", "accepted=301 rejected=499"), "Refuted"),
    ("unit-refute-race-over", lambda L: rep(L, "O42-R L=300 trial=4 ", "queueLen=300 maxSeen=300", "queueLen=301 maxSeen=301"), "Refuted"),
    ("unit-partial-heap", lambda L: rep(L, "O42-S type=x L=300 ", "heapDeltaB=%d" % (301 * B1M + 200 * 300), "heapDeltaB=%d" % (250 * B1M)), "Partial"),
    ("unit-memhigh", lambda L: rep(L, "O42-S type=x L=600 ", "heapDeltaB=%d" % (601 * B1M + 200 * 600), "heapDeltaB=%d" % (799 * B1M)), "Refuted for memory"),
    ("unit-invalid-handler", lambda L: rep(L, "O42-S type=x L=50 ", "handlerEntered=true", "handlerEntered=false"), "Not confirmed"),
    ("unit-race50-overshoot-58", lambda L: rep(L, "O42-R L=50 trial=2 ", "queueLen=50 maxSeen=50", "queueLen=58 maxSeen=58"), "Partial"),
    # marker/echo lines that look like result lines must be ignored (order 15 lesson)
    ("unit-marker-lines", lambda L: L + ["O42-HISTO label=D-C250-after total=9 bytesB=9",
                                         "O42-D-ECHO C=250 accepted=999", "[INFO] O42-S type=x L=50 accepted=999"], "Confirmed — caps"),
    ("unit-missing-arm", lambda L: [x for x in L if not x.startswith("O42-D C=600 ")], "Not confirmed"),
]


# ------------------------------------------------------------------ cluster inputs
def w(p, s):
    open(p, "w").write(s)


def cfg(d, L, typ="codel"):
    cls = "java.util.concurrent.LinkedBlockingQueue" if typ == "fifo" else "org.apache.hadoop.hbase.ipc.AdaptiveLifoCoDelCallQueue"
    name = "Fifo" if typ == "fifo" else "Codel"
    w(os.path.join(d, "rs-instantiated.txt"), "2026-12-08T23:10:51,033 INFO  [main] ipc.RpcExecutor: Instantiated default.FPBQ.%s with "
      "queueClass=class %s; numCallQueues=1, maxQueueLength=%d, handlerCount=1\n" % (name, cls, L))
    w(os.path.join(d, "rs-allocator.txt"), "INFO ipc.NettyRpcServer: Using org.apache.hbase.thirdparty.io.netty.buffer.UnpooledByteBufAllocator for buffer allocation\n")
    w(os.path.join(d, "rs-cmdline.txt"), "-XX:OnOutOfMemoryError=kill -9 %p -Xmx2G -XX:MaxDirectMemorySize=2G -XX:+UseConcMarkSweepGC -Xms2g -XX:NativeMemoryTracking=summary\n")
    w(os.path.join(d, "qfill-warm1.out"), "QFILL FINAL epoch=1.0E3 t=0 sent=20 done_ok=20 rejected_tooBig=0 dropped=0 other=0 pending=0\n")
    w(os.path.join(d, "qfill-warm2.out"), "QFILL FINAL epoch=1.0E3 t=0 sent=2 done_ok=2 rejected_tooBig=0 dropped=0 other=0 pending=0\n")


def jmx(e, q, qs, act, tb, ms=2119251, drop=0):
    return ("JMX epoch=%.3f numCallsInGeneralQueue=%d queueSize=%d numActiveGeneralHandler=%d callQueueTooBig=%d "
            "numGeneralCallsDropped=%d numLifoModeSwitches=0 numOpenConnections=2 memStoreSize=%d regionCount=3\n" % (e, q, qs, act, tb, drop, ms))


def std_dir(root, arm, L, typ="codel", q=None, perslot=2.0, grow=0, burst2_over=0, count2=None, admit_over=0):
    d = os.path.join(root, arm); os.makedirs(d, exist_ok=True)
    cfg(d, L, typ)
    q = L if q is None else q
    acc = q + 1
    t0 = 1000.0
    w(os.path.join(d, "marks.txt"), "MARK B0 epoch=%.3f\nMARK GATE_ON epoch=%.3f\nMARK QFILL_START epoch=%.3f\nMARK P_BEGIN epoch=%.3f\n"
      "MARK BURST2_START epoch=%.3f\nMARK GATE_OFF epoch=%.3f\nMARK QFILL_EXIT epoch=%.3f\nQFILLRUN warm1 rc=0 args=[x]\n"
      % (t0 - 5, t0 - 1, t0, t0 + 60, t0 + 70, t0 + 120, t0 + 140))
    dm = int(acc * perslot * MIB)
    w(os.path.join(d, "mem.txt"),
      "MEM B0 epoch=1 histTotal=60000000 bytesB=10000000 nmtInternalKB=30000 nmtTotalKB=1 vmrssKB=1\n"
      "MEM P epoch=2 histTotal=%d bytesB=10000000 nmtInternalKB=%d nmtTotalKB=1 vmrssKB=1\n"
      "MEM P2 epoch=3 histTotal=%d bytesB=10000000 nmtInternalKB=%d nmtTotalKB=1 vmrssKB=1\n"
      "MEM DRAIN epoch=4 histTotal=70000000 bytesB=10000000 nmtInternalKB=31000 nmtTotalKB=1 vmrssKB=1\n"
      % (60000000 + 3 * MIB, 30000 + (dm - 3 * MIB) // 1024, 60000000 + 3 * MIB, 30000 + (dm - 3 * MIB + grow) // 1024))
    with open(os.path.join(d, "samples.txt"), "w") as f:
        for t in range(-10, 125):
            hold = 0 <= t < 120
            tb = (799 - q) + (200 if t >= 72 else 0) if hold and t >= 1 else 0
            qq = q + (burst2_over if t >= 72 else 0) if hold and t >= 1 else 0
            if count2 is not None and t >= 72 and hold:
                qq = count2
            f.write(jmx(t0 + t, qq + (admit_over if hold and t >= 1 else 0), acc * (S + 120) if hold and t >= 1 else 0, 1 if hold else 0, tb))
    with open(os.path.join(d, "qfill-main.out"), "w") as f:
        f.write("QFILL START epoch=1.0E3 n=800 valueBytes=1048576 prefix=x hold=120\n")
        f.write("QFILL SENT epoch=%.1f t=0 sent=800 done_ok=0 rejected_tooBig=%d dropped=0 other=0 pending=%d\n" % (t0 + 1, 799 - q, acc))
        for t in range(5, 121, 5):
            f.write("QFILL HOLD epoch=%.1f t=%d sent=800 done_ok=0 rejected_tooBig=%d dropped=0 other=0 pending=%d\n" % (t0 + t + 0.2, t, 799 - q, acc))
        f.write("QFILL HOLD_END epoch=%.1f\n" % (t0 + 121))
        f.write("QFILL FINAL epoch=%.1f t=130 sent=800 done_ok=%d rejected_tooBig=%d dropped=0 other=0 pending=0\n" % (t0 + 130, acc, 799 - q))
    w(os.path.join(d, "qfill-burst2.out"), "QFILL SENT epoch=1071.0 t=0 sent=200 done_ok=0 rejected_tooBig=150 dropped=0 other=0 pending=50\n"
      "QFILL HOLD_END epoch=1071.5\nQFILL FINAL epoch=1072.0 t=1 sent=200 done_ok=0 rejected_tooBig=200 dropped=0 other=0 pending=0\n")
    w(os.path.join(d, "bytecap-lines.txt"), "Call queue is full on pc75,16020,1, is hbase.ipc.server.max.callqueue.size too small?\n" if arm == "PC" else "")
    w(os.path.join(d, "warn-lines.txt"), "")


def race_dir(root, arm, L, qs=None):
    d = os.path.join(root, arm); os.makedirs(d, exist_ok=True)
    cfg(d, L)
    qs = qs or [L] * 5
    mk = "MARK B0 epoch=900.000\n"
    tb = 0
    with open(os.path.join(d, "samples.txt"), "w") as f:
        f.write(jmx(899, 0, 0, 0, 0))
        for k in range(1, 6):
            t0 = 1000.0 + 100 * k
            mk += "MARK GATE_ON_T%d epoch=%.3f\nMARK TRIAL_T%d_START epoch=%.3f\nMARK GATE_OFF_T%d epoch=%.3f\nMARK TRIAL_T%d_EXIT epoch=%.3f\n" % (
                k, t0 - 0.5, k, t0, k, t0 + 42, k, t0 + 50)
            q = qs[k - 1]
            for t in range(-3, 60):
                hold = 0 <= t < 42
                if t >= 3 and hold:
                    cur = tb + 799 - q
                elif t >= 42:
                    cur = tb + 799 - q
                else:
                    cur = tb
                f.write(jmx(t0 + t, q if (hold and t >= 3) else 0, (q + 1) * S if hold and t >= 3 else 0, 1 if hold else 0, cur))
            tb += 799 - q
            pend = [q // 8 + (1 if i < (q + 1) % 8 else 0) for i in range(8)]
            pend[0] += (q + 1) - sum(pend)
            for i in range(1, 9):
                p = pend[i - 1]
                w(os.path.join(d, "qfill-T%d-p%d.out" % (k, i)),
                  "QFILL SENT epoch=%.1f t=0 sent=100 done_ok=0 rejected_tooBig=%d dropped=0 other=0 pending=%d\n"
                  "QFILL HOLD epoch=%.1f t=30 sent=100 done_ok=0 rejected_tooBig=%d dropped=0 other=0 pending=%d\nQFILL HOLD_END epoch=%.1f\n"
                  % (t0 + 2, 100 - p, p, t0 + 30.5, 100 - p, p, t0 + 41))
    w(os.path.join(d, "marks.txt"), mk)


def online_dir(root, qb=300, warn="Requested soft limit 900 exceeds queue hard limit/capacity 600. A region server restart is required"):
    d = os.path.join(root, "ONLINE"); os.makedirs(d, exist_ok=True)
    cfg(d, 600)
    st = {"A": 1100.0, "B": 1300.0}
    mk = {"B0": 995.0, "UPDATE300": 1000.0, "UPDATE300_DONE": 1005.0, "UPDATE900": 1200.0, "UPDATE900_DONE": 1205.0}
    for p, x in st.items():
        mk["QFILL_%s_START" % p] = x; mk["GATE_OFF_%s" % p] = x + 60; mk["P" + p] = x + 45
    w(os.path.join(d, "marks.txt"), "".join("MARK %s epoch=%.3f\n" % kv for kv in mk.items()))
    w(os.path.join(d, "mem.txt"), "MEM B0 epoch=1 histTotal=60000000 bytesB=1 nmtInternalKB=30000 nmtTotalKB=1 vmrssKB=1\n"
      "MEM PA epoch=2 histTotal=63000000 bytesB=1 nmtInternalKB=%d nmtTotalKB=1 vmrssKB=1\n"
      "MEM PB epoch=3 histTotal=63000000 bytesB=1 nmtInternalKB=%d nmtTotalKB=1 vmrssKB=1\n" % (30000 + 602 * 1024, 30000 + 2 * (qb + 1) * 1024))
    with open(os.path.join(d, "samples.txt"), "w") as f:
        tb = 0
        for t in range(990, 1400):
            q = 0; act = 0
            for p, x in st.items():
                if x + 1 <= t < x + 60:
                    q = 300 if p == "A" else qb; act = 1
            if t >= st["A"] + 1:
                tb = 499
            if t >= st["B"] + 1:
                tb = 499 + (799 - qb)
            f.write(jmx(t, q, (q + 1) * S if q else 0, act, tb))
    for p, x in st.items():
        qq = 300 if p == "A" else qb
        w(os.path.join(d, "qfill-%s.out" % p), "".join(
            "QFILL HOLD epoch=%.1f t=%d sent=800 done_ok=0 rejected_tooBig=%d dropped=0 other=0 pending=%d\n" % (x + t + 0.3, t, 799 - qq, qq + 1)
            for t in range(5, 61, 5)) + "QFILL HOLD_END epoch=%.1f\n" % (x + 61))
    w(os.path.join(d, "reload-lines.txt"), "INFO Reloading the configuration from disk.\nINFO Reloading the configuration from disk.\n")
    w(os.path.join(d, "warn-lines.txt"), (warn + "\n") if warn else "")


def nh_dir(root, internal_after=31000):
    d = os.path.join(root, "NH"); os.makedirs(d, exist_ok=True)
    cfg(d, 600)
    w(os.path.join(d, "marks.txt"), "MARK B0 epoch=1.0\nMARK QFILL_START epoch=2.0\nMARK QFILL_EXIT epoch=9.0\nMARK DRAIN epoch=25.0\n")
    w(os.path.join(d, "mem.txt"), "MEM B0 epoch=1 histTotal=60000000 bytesB=1 nmtInternalKB=30000 nmtTotalKB=1 vmrssKB=1\n"
      "MEM DRAIN epoch=25 histTotal=200000000 bytesB=1 nmtInternalKB=%d nmtTotalKB=1 vmrssKB=1\n" % internal_after)
    w(os.path.join(d, "jmx-points.txt"), jmx(1, 0, 0, 0, 0).rstrip("\n") + " label=B0\n" + jmx(25, 0, 0, 0, 3).rstrip("\n") + " label=DRAIN\n")


def cluster_root(name, mod=None):
    root = os.path.join(KA, name)
    shutil.rmtree(root, ignore_errors=True); os.makedirs(root)
    for L in (10, 50, 300, 600):
        std_dir(root, "L%d" % L, L)
    race_dir(root, "R300", 300)
    race_dir(root, "R50", 50, qs=[50, 52, 50, 50, 51])
    online_dir(root)
    std_dir(root, "PC", 600, q=198)
    nh_dir(root)
    std_dir(root, "FIFO", 300, typ="fifo")
    if mod:
        mod(root)
    return [root]


CLUSTER_CASES = [
    ("cluster-pass", None, "Confirmed — caps"),
    ("cluster-refute-count-over", lambda r: std_dir(r, "L300", 300, admit_over=1), "Refuted"),
    ("cluster-refute-race-over", lambda r: race_dir(r, "R300", 300, qs=[300, 300, 301, 300, 300]), "Refuted"),
    ("cluster-memhigh-dM", lambda r: std_dir(r, "L600", 600, perslot=2.5), "Refuted for memory"),
    ("cluster-memhigh-grows-with-rejections", lambda r: std_dir(r, "L300", 300, grow=40 * MIB), "Refuted for memory"),
    ("cluster-partial-ratio-low", lambda r: std_dir(r, "L600", 600, perslot=1.2), "Partial"),
    ("cluster-online-900-applied", lambda r: online_dir(r, qb=600, warn=""), "Partial"),
    ("cluster-control-pc-miss", lambda r: std_dir(r, "PC", 600, q=600), "Partial"),
    ("cluster-control-nh-retains", lambda r: nh_dir(r, internal_after=30000 + 200 * 1024), "Partial"),
    ("cluster-invalid-config", lambda r: cfg(os.path.join(r, "L50"), 10), "Not confirmed"),
    ("cluster-marker-lines", lambda r: open(os.path.join(r, "L50", "qfill-main.out"), "a").write(
        "QFILL HOLD_END epoch=1000.5\nQFILL location region=cq,,1.x, hostname=pc75\nQFILL firstTooBig=org.apache.hadoop.hbase.CallQueueTooBigException: Call queue is full\n"),
     "Confirmed — caps"),
    ("cluster-missing-arm", lambda r: shutil.rmtree(os.path.join(r, "FIFO")), "Not confirmed"),
]


def vmatch(v, exp):
    """Exact verdict class: the text between 'VERDICT <tier>: ' and '  (fails'."""
    t = v.split(": ", 1)[-1].split("  (fails")[0]
    if exp == "Refuted":
        return t == "Refuted"
    return t == exp or t.startswith(exp)


def run(mode, args):
    p = subprocess.run([sys.executable, AN, mode] + args, capture_output=True, text=True)
    v = [l for l in p.stdout.splitlines() if l.startswith("VERDICT")]
    return (v[-1] if v else "NO VERDICT: " + p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "NO VERDICT"), p.stdout


def main():
    os.makedirs(KA, exist_ok=True)
    allok = True
    for name, mod, exp in UNIT_CASES:
        d = os.path.join(KA, name); os.makedirs(d, exist_ok=True)
        f = os.path.join(d, "lines.txt"); open(f, "w").write("\n".join(unit_lines(mod)) + "\n")
        v, out = run("unit", [f])
        open(os.path.join(d, "analyze-output.txt"), "w").write(out)
        ok = vmatch(v, exp)
        allok &= ok
        print("%-40s expect=%-22s got=%s  %s" % (name, exp, v[:110], "OK" if ok else "MISMATCH"))
    for name, mod, exp in CLUSTER_CASES:
        args = cluster_root(name, mod)
        v, out = run("cluster", args)
        open(os.path.join(KA, name, "analyze-output.txt"), "w").write(out)
        ok = vmatch(v, exp)
        allok &= ok
        print("%-40s expect=%-22s got=%s  %s" % (name, exp, v[:110], "OK" if ok else "MISMATCH"))
    print("KNOWN-ANSWER " + ("ALL OK" if allok else "FAILED"))
    sys.exit(0 if allok else 1)


if __name__ == "__main__":
    main()
