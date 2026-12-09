#!/usr/bin/env python3
"""Stage-4 o42 attempt 2: known-answer inputs for analyze-a2.py (profile main), one hand-made input per verdict branch,
including the attempt-1 defect (byte-cap text only where HBase does not write it), NA samples and an all-NA window.
Usage: known-answer-a2.py <outdir> <path to analyze-a2.py>   -> writes <outdir>/<case>/<arm>/..., runs the script on each,
compares the verdict class with the expected one, prints a table and 'KNOWN-ANSWER-A2 ALL OK' or 'KNOWN-ANSWER-A2 FAILED'."""
import os, shutil, subprocess, sys, copy

MIB = 1 << 20
S = 1048576
CSZ = 1048714          # per-call size seen in attempt 1 (queueSize / calls)
T0 = 1796800000.0
SN = "pc82.cloudlab.umass.edu,16020,1796790000000"
COUNT_TXT = "org.apache.hadoop.hbase.client.RetriesExhaustedException: Failed after attempts=1, exceptions: 2026-12-09T03:00:00.000Z, org.apache.hadoop.hbase.CallQueueTooBigException: Call queue is full on %s, too many items queued ? " % SN
BYTE_TXT = "org.apache.hadoop.hbase.client.RetriesExhaustedException: Failed after attempts=1, exceptions: 2026-12-09T03:00:00.000Z, org.apache.hadoop.hbase.CallQueueTooBigException: Call queue is full on %s, is hbase.ipc.server.max.callqueue.size too small? " % SN


def w(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("".join(l + "\n" for l in lines))


def jmx(t, cnt, qs, act, cq, drop=0, ms=2120174, na=False):
    if na:
        return "JMX epoch=%.3f numCallsInGeneralQueue=NA queueSize=NA numActiveGeneralHandler=NA callQueueTooBig=NA numGeneralCallsDropped=NA numLifoModeSwitches=NA numOpenConnections=NA memStoreSize=NA regionCount=NA" % t
    return ("JMX epoch=%.3f numCallsInGeneralQueue=%d queueSize=%d numActiveGeneralHandler=%d callQueueTooBig=%d numGeneralCallsDropped=%d "
            "numLifoModeSwitches=0 numOpenConnections=2 memStoreSize=%d regionCount=3" % (t, cnt, qs, act, cq, drop, ms))


def qline(tag, t, t0c, n, ok, tb, pend, cc, bc, other=0):
    return ("QFILL %s epoch=%.3f t=%d sent=%d done_ok=%d rejected_tooBig=%d dropped=0 other=%d pending=%d tooBig_countcap=%d tooBig_bytecap=%d"
            % (tag, t, int(t - t0c), n, ok, tb, other, pend, cc, bc))


def common(d, L, typ="codel"):
    cls = "java.util.concurrent.LinkedBlockingQueue" if typ == "fifo" else "org.apache.hadoop.hbase.ipc.AdaptiveLifoCoDelCallQueue"
    name = "default.FPBQ.Fifo" if typ == "fifo" else "default.FPBQ.Codel"
    w(d + "/rs-instantiated.txt", ["2026-12-09T03:00:00,000 INFO  [main] ipc.RpcExecutor: Instantiated %s with queueClass=class %s; numCallQueues=1, maxQueueLength=%d, handlerCount=1" % (name, cls, L)])
    w(d + "/rs-allocator.txt", ["2026-12-09T03:00:00,000 INFO  [main] ipc.NettyRpcServer: Using org.apache.hbase.thirdparty.io.netty.buffer.UnpooledByteBufAllocator for buffer allocation"])
    w(d + "/rs-cmdline.txt", ["-XX:OnOutOfMemoryError=kill -9 %p -Xmx2G -XX:MaxDirectMemorySize=2G -XX:+UseConcMarkSweepGC -Xms2g -XX:NativeMemoryTracking=summary "])
    w(d + "/qfill-warm1.out", ["QFILL FINAL epoch=%.3f t=1 sent=20 done_ok=20 rejected_tooBig=0 dropped=0 other=0 pending=0 tooBig_countcap=0 tooBig_bytecap=0" % (T0 - 30)])
    w(d + "/qfill-warm2.out", ["QFILL FINAL epoch=%.3f t=1 sent=2 done_ok=2 rejected_tooBig=0 dropped=0 other=0 pending=0 tooBig_countcap=0 tooBig_bytecap=0" % (T0 - 25)])


def mem(label, t, total, ikb):
    return "MEM %s epoch=%.3f histTotal=%d bytesB=7000000 nmtInternalKB=%d nmtTotalKB=2500000 vmrssKB=900000" % (label, t, total, ikb)


def std(d, L, N=800, N2=200, typ="codel", q=None, bytecap=False, per_slot_mib=2.0):
    """Held arm. q = observed queue count (L for count-capped arms; the PC count otherwise)."""
    common(d, L if L else 10, typ)
    q = L if q is None else q
    acc, rej = q + 1, N - 1 - q
    t0 = T0
    w(d + "/marks.txt", ["QFILLRUN warm1 rc=0 args=[20 1024 W- -1]", "MARK B0 epoch=%.3f" % (t0 - 0.01), "MARK GATE_ON epoch=%.3f" % t0,
                         "MARK QFILL_START epoch=%.3f" % (t0 + 0.004), "MARK P_BEGIN epoch=%.3f" % (t0 + 60), "MARK P_END epoch=%.3f" % (t0 + 63),
                         "MARK BURST2_START epoch=%.3f" % (t0 + 70), "MARK GATE_OFF epoch=%.3f" % (t0 + 120), "MARK QFILL_EXIT epoch=%.3f" % (t0 + 124)])
    ss = []
    for i in range(-8, 140):
        t = t0 + i + 0.7
        if i < 3:
            ss.append(jmx(t, 0, 0, 0, 0))
        elif i < 72:
            ss.append(jmx(t, q, acc * CSZ, 1, rej))
        elif t < t0 + 120:
            ss.append(jmx(t, q, acc * CSZ, 1, rej + N2))
        else:
            ss.append(jmx(t, 0, 0, 0, rej + N2, ms=2120174 + acc * CSZ))
    w(d + "/samples.txt", ss)
    ik = int(acc * per_slot_mib * 1024)
    w(d + "/mem.txt", [mem("B0", t0 - 3, 30000000, 14700), mem("P", t0 + 62, 31500000, 14700 + ik),
                       mem("P2", t0 + 102, 31510000, 14700 + ik + 10), mem("DRAIN", t0 + 140, 80000000, 14760)])
    t0c = t0 + 2.6
    cc, bc = (0, rej) if bytecap else (rej, 0)
    lines = ["QFILL location region=cq,,1.abc., hostname=%s, seqNum=2" % SN,
             "QFILL START epoch=%.3f n=%d valueBytes=1048576 prefix=X- hold=120" % (t0c, N),
             qline("SENT", t0c + 0.5, t0c, N, 0, rej, acc, cc, bc)]
    for k in range(5, 125, 5):
        t = t0c + k
        if t < t0 + 120:
            lines.append(qline("HOLD", t, t0c, N, 0, rej, acc, cc, bc))
        else:
            lines.append(qline("HOLD", t, t0c, N, min(acc, 3 * (k - 115)), rej, max(0, acc - 3 * (k - 115)), cc, bc))
    lines += ["QFILL HOLD_END epoch=%.3f" % (t0c + 120.1), qline("FINAL", t0c + 121, t0c, N, acc, rej, 0, cc, bc),
              "QFILL firstTooBig=" + (BYTE_TXT if bytecap else COUNT_TXT), "QFILL firstOther="]
    w(d + "/qfill-main.out", lines)
    b0 = t0 + 72.6
    cc2, bc2 = (0, N2) if bytecap else (N2, 0)
    w(d + "/qfill-burst2.out", ["QFILL START epoch=%.3f n=%d valueBytes=1048576 prefix=Xx- hold=0" % (b0, N2),
                                qline("SENT", b0 + 0.5, b0, N2, 0, N2, 0, cc2, bc2), "QFILL HOLD_END epoch=%.3f" % (b0 + 0.6),
                                qline("FINAL", b0 + 0.7, b0, N2, 0, N2, 0, cc2, bc2), "QFILL firstTooBig=" + (BYTE_TXT if bytecap else COUNT_TXT), "QFILL firstOther="])
    w(d + "/bytecap-lines.txt", [])
    w(d + "/warn-lines.txt", [])


def race(d, L, NT=5, NP=100, q=None):
    common(d, L)
    q = L if q is None else q
    mk = ["MARK B0 epoch=%.3f" % (T0 - 5)]
    ss = []
    t = T0 - 8
    for k in range(1, NT + 1):
        t0 = T0 + (k - 1) * 60
        mk += ["MARK GATE_ON_T%d epoch=%.3f" % (k, t0), "MARK TRIAL_T%d_START epoch=%.3f" % (k, t0 + 0.003),
               "MARK GATE_OFF_T%d epoch=%.3f" % (k, t0 + 42), "MARK TRIAL_T%d_EXIT epoch=%.3f" % (k, t0 + 46)]
        cq_base = (k - 1) * (8 * NP - 1 - q)
        while t < t0 + 60:
            if t < t0 + 4:
                ss.append(jmx(t, 0, 0, 0, cq_base))
            elif t < t0 + 42:
                ss.append(jmx(t, q, (q + 1) * CSZ, 1, cq_base + 8 * NP - 1 - q))
            else:
                ss.append(jmx(t, 0, 0, 0, cq_base + 8 * NP - 1 - q))
            t += 1.0
        pend = [(q + 1) // 8 + (1 if i < (q + 1) % 8 else 0) for i in range(8)]
        for i in range(8):
            t0c = t0 + 3.0 + i * 0.2
            tb = NP - pend[i]
            lines = ["QFILL START epoch=%.3f n=%d valueBytes=1048576 prefix=T%d-p%d- hold=40" % (t0c, NP, k, i + 1)]
            for s in range(5, 45, 5):
                lines.append(qline("HOLD", t0c + s, t0c, NP, 0 if t0c + s < t0 + 42 else pend[i], tb, pend[i] if t0c + s < t0 + 42 else 0, tb, 0))
            lines.append(qline("FINAL", t0c + 41, t0c, NP, pend[i], tb, 0, tb, 0))
            w(d + "/qfill-T%d-p%d.out" % (k, i + 1), lines)
    mk.append("MARK DRAIN epoch=%.3f" % t)
    w(d + "/marks.txt", mk)
    w(d + "/samples.txt", ss)
    w(d + "/mem.txt", [mem("B0", T0 - 6, 30000000, 14700), mem("DRAIN", t, 40000000, 14760)])


def online(d, L0=600, soft=300, raise_=900, hard=600, N=800, b_heap_mib=46.0):
    common(d, L0)
    rej = N - 1 - soft
    tA, tB = T0, T0 + 120
    mk = ["MARK B0 epoch=%.3f" % (T0 - 30), "MARK UPDATE_A epoch=%.3f" % (T0 - 28), "MARK UPDATE_A_DONE epoch=%.3f" % (T0 - 20),
          "MARK GATE_ON_A epoch=%.3f" % tA, "MARK QFILL_A_START epoch=%.3f" % (tA + 0.003), "MARK PA epoch=%.3f" % (tA + 45),
          "MARK GATE_OFF_A epoch=%.3f" % (tA + 60), "MARK QFILL_A_EXIT epoch=%.3f" % (tA + 65),
          "MARK UPDATE_B epoch=%.3f" % (tA + 70), "MARK UPDATE_B_DONE epoch=%.3f" % (tA + 78), "MARK FLUSH_B epoch=%.3f" % (tA + 93),
          "MARK FLUSH_B_DONE epoch=%.3f" % (tA + 97), "MARK B0B epoch=%.3f" % (tA + 110),
          "MARK GATE_ON_B epoch=%.3f" % tB, "MARK QFILL_B_START epoch=%.3f" % (tB + 0.003), "MARK PB epoch=%.3f" % (tB + 45),
          "MARK GATE_OFF_B epoch=%.3f" % (tB + 60), "MARK QFILL_B_EXIT epoch=%.3f" % (tB + 65)]
    w(d + "/marks.txt", mk)
    ss = []
    t = T0 - 35
    while t < tB + 90:
        if tA + 3 <= t < tA + 60:
            ss.append(jmx(t, soft, (soft + 1) * CSZ, 1, rej))
        elif t < tB + 3:
            ss.append(jmx(t, 0, 0, 0, 0 if t < tA else rej))
        elif t < tB + 60:
            ss.append(jmx(t, soft, (soft + 1) * CSZ, 1, 2 * rej))
        else:
            ss.append(jmx(t, 0, 0, 0, 2 * rej))
        t += 1.0
    w(d + "/samples.txt", ss)
    ik = int((soft + 1) * 2.0 * 1024)
    w(d + "/mem.txt", [mem("B0", T0 - 31, 30000000, 14700), mem("PA", tA + 47, 31500000, 14700 + ik),
                       mem("B0B", tB - 9, 30500000 + int(b_heap_mib * MIB), 14710),
                       mem("PB", tB + 47, 32000000 + int(b_heap_mib * MIB), 14710 + ik), mem("DRAIN", tB + 80, 90000000, 14760)])
    for ph, t0 in (("A", tA), ("B", tB)):
        t0c = t0 + 2.6
        lines = ["QFILL location region=cq,,1.abc., hostname=%s, seqNum=2" % SN, "QFILL START epoch=%.3f n=%d valueBytes=1048576 prefix=O%s- hold=60" % (t0c, N, ph)]
        for k in range(5, 65, 5):
            lines.append(qline("HOLD", t0c + k, t0c, N, 0 if t0c + k < t0 + 60 else soft + 1, rej, soft + 1 if t0c + k < t0 + 60 else 0, rej, 0))
        lines += ["QFILL HOLD_END epoch=%.3f" % (t0c + 60.1), qline("FINAL", t0c + 61, t0c, N, soft + 1, rej, 0, rej, 0), "QFILL firstTooBig=" + COUNT_TXT, "QFILL firstOther="]
        w(d + "/qfill-%s.out" % ph, lines)
    w(d + "/reload-lines.txt", ["2026-12-09T03:00:00,000 INFO  [RpcServer.priority.RWQ.Fifo.read.handler=0] regionserver.HRegionServer: Reloading the configuration from disk."] * 2)
    w(d + "/warn-lines.txt", ["2026-12-09T03:01:10,000 WARN  [RpcServer.priority] ipc.RpcExecutor: Requested soft limit %d exceeds queue hard limit/capacity %d. A region server restart is required to grow the underlying queue." % (raise_, hard)])


def nh(d, N=800):
    common(d, 600)
    t0 = T0
    w(d + "/marks.txt", ["MARK B0 epoch=%.3f" % (t0 - 1), "MARK QFILL_START epoch=%.3f" % t0, "MARK QFILL_EXIT epoch=%.3f" % (t0 + 9),
                         "MARK DRAIN epoch=%.3f" % (t0 + 24)])
    ss = [jmx(t0 + i + 0.5, 3 if 1 <= i < 9 else 0, 3 * CSZ if 1 <= i < 9 else 0, 1 if 1 <= i < 9 else 0, 0) for i in range(-5, 35)]
    w(d + "/samples.txt", ss)
    w(d + "/mem.txt", [mem("B0", t0 - 2, 30000000, 14700), mem("DRAIN", t0 + 27, 60000000, 18800)])
    w(d + "/jmx-points.txt", [jmx(t0 - 1.5, 0, 0, 0, 0) + " label=B0", jmx(t0 + 27.5, 0, 0, 0, 0) + " label=DRAIN"])
    w(d + "/qfill-main.out", ["QFILL START epoch=%.3f n=%d valueBytes=1048576 prefix=NH- hold=0" % (t0 + 2.6, N),
                              qline("FINAL", t0 + 9, t0 + 2.6, N, N, 0, 0, 0, 0), "QFILL firstTooBig=", "QFILL firstOther="])


def build_pass(root):
    for L in (10, 50, 300, 600):
        std(root + "/L%d" % L, L)
    race(root + "/R300", 300)
    race(root + "/R50", 50, q=53)
    online(root + "/ONLINE")
    std(root + "/PC", 600, q=198, bytecap=True)
    nh(root + "/NH")
    std(root + "/FIFO", 300, typ="fifo")


def edit(path, fn):
    lines = [l.rstrip("\n") for l in open(path)]
    w(path, fn(lines))


def sub_samples(path, pred, fn):
    def f(lines):
        out = []
        for l in lines:
            if l.startswith("JMX epoch=") and pred(float(l.split()[1].split("=")[1])):
                out.append(fn(l))
            else:
                out.append(l)
        return out
    edit(path, f)


def na_line(l):
    t = float(l.split()[1].split("=")[1])
    return jmx(t, 0, 0, 0, 0, na=True)


CASES = []


def case(name, expect):
    def deco(fn):
        CASES.append((name, expect, fn))
        return fn
    return deco


@case("pass", "Confirmed — caps")
def _(r): pass


@case("pc2-attempt1-defect-text-only-in-rs-log", "Partial — caps (does not settle)")
def _(r):   # the byte-cap text where HBase never writes it (RS log), the client has only count-cap text: PC2 must fail
    std(r + "/PC", 600, q=198, bytecap=False)
    w(r + "/PC/bytecap-lines.txt", ["2026-12-09 WARN Call queue is full on x, is hbase.ipc.server.max.callqueue.size too small?"])


@case("pc2-firstTooBig-has-text-but-bytecap-count-short", "Partial — caps (does not settle)")
def _(r):
    edit(r + "/PC/qfill-main.out", lambda ls: [l.replace("tooBig_bytecap=601", "tooBig_bytecap=600").replace("tooBig_countcap=0", "tooBig_countcap=1")
                                                if l.startswith("QFILL FINAL") else l for l in ls])


@case("pc2-bytecap-counts-but-no-firstTooBig-line", "Partial — caps (does not settle)")
def _(r):
    edit(r + "/PC/qfill-main.out", lambda ls: [l for l in ls if not l.startswith("QFILL firstTooBig=")])


@case("pc1-count-not-capped-by-bytes", "Partial — caps (does not settle)")
def _(r):
    std(r + "/PC", 600, q=600, bytecap=True)


@case("refute-count-over-L300", "Refuted")
def _(r):
    sub_samples(r + "/L300/samples.txt", lambda t: abs(t - (T0 + 40.7)) < 0.1, lambda l: l.replace("numCallsInGeneralQueue=300", "numCallsInGeneralQueue=301"))


@case("refute-race-R300-over", "Refuted")
def _(r):
    sub_samples(r + "/R300/samples.txt", lambda t: abs(t - (T0 + 60 + 30 - 8 + 8)) < 0.6, lambda l: l.replace("numCallsInGeneralQueue=300", "numCallsInGeneralQueue=302"))


@case("refute-fewer-server-rejections-L50", "Refuted")
def _(r):
    sub_samples(r + "/L50/samples.txt", lambda t: T0 + 3 < t < T0 + 72, lambda l: l.replace("callQueueTooBig=749", "callQueueTooBig=700"))


@case("memhigh-L600", "Refuted for memory (counts hold; memory above the frozen upper bound or growing with rejections)")
def _(r):
    std(r + "/L600", 600, per_slot_mib=2.4)


@case("memhigh-grows-after-burst2-L300", "Refuted for memory (counts hold; memory above the frozen upper bound or growing with rejections)")
def _(r):
    import re   # P2 NMT Internal +40 MiB over P (> +16 MiB while the burst of 200 was refused)
    edit(r + "/L300/mem.txt", lambda ls: [re.sub(r"nmtInternalKB=(\d+)", lambda m: "nmtInternalKB=%d" % (int(m.group(1)) + 40 * 1024), l)
                                          if l.startswith("MEM P2") else l for l in ls])


@case("partial-ratio-low", "Partial — caps (does not settle)")
def _(r):
    std(r + "/L600", 600, per_slot_mib=1.5)
    std(r + "/L300", 300, per_slot_mib=2.1)


@case("partial-C4-low-L50", "Partial — caps (does not settle)")
def _(r):   # 0.5 MiB per slot: below the lower band a x 1.0 MiB - 16 MiB
    std(r + "/L50", 50, per_slot_mib=0.5)


@case("partial-client-line-wrong-L50", "Partial — caps (does not settle)")
def _(r):
    edit(r + "/L50/qfill-main.out", lambda ls: [l.replace("pending=51 ", "pending=52 ") if l.startswith("QFILL HOLD") else l for l in ls])


@case("partial-race-R50-60", "Partial — caps (does not settle)")
def _(r):
    race(r + "/R50", 50, q=60)


@case("refute-race-R50-over-250", "Refuted")
def _(r):
    race(r + "/R50", 50, q=251)


@case("online-B-memstore-from-A-but-C3-baseline", "Confirmed — caps")
def _(r):   # PB is 160 MiB of memstore above B0 (would exceed the B0-based band) but B0B carries it: C3 reads dM(B0B->PB)
    online(r + "/ONLINE", b_heap_mib=160.0)


@case("online-B0B-missing", "Not confirmed (invalid setup)")
def _(r):
    edit(r + "/ONLINE/mem.txt", lambda ls: [l for l in ls if not l.startswith("MEM B0B")])


@case("online-900-applied-count-600", "Partial — caps (does not settle)")
def _(r):
    sub_samples(r + "/ONLINE/samples.txt", lambda t: T0 + 123 < t < T0 + 180, lambda l: l.replace("numCallsInGeneralQueue=300", "numCallsInGeneralQueue=600"))


@case("online-warn-missing", "Partial — caps (does not settle)")
def _(r):
    w(r + "/ONLINE/warn-lines.txt", [])


@case("online-reload-once", "Not confirmed (invalid setup)")
def _(r):
    edit(r + "/ONLINE/reload-lines.txt", lambda ls: ls[:1])


@case("na-some-samples-L300-and-P-time", "Confirmed — caps")
def _(r):   # 5 NA samples in W1 incl. the reading during mem P (forced GC); 3 NA in W2; NH's jmx-points DRAIN line NA
    sub_samples(r + "/L300/samples.txt", lambda t: (T0 + 58 < t < T0 + 64) or (T0 + 90 < t < T0 + 93), na_line)
    edit(r + "/NH/jmx-points.txt", lambda ls: [na_line(l) + " label=DRAIN" if l.endswith("label=DRAIN") else l for l in ls])


@case("na-all-W1-L50", "Not confirmed (invalid setup)")
def _(r):
    sub_samples(r + "/L50/samples.txt", lambda t: T0 + 30 <= t < T0 + 65, na_line)


@case("na-all-race-window-R300-T2", "Not confirmed (invalid setup)")
def _(r):
    sub_samples(r + "/R300/samples.txt", lambda t: T0 + 60 + 25 <= t < T0 + 60 + 42, na_line)


@case("na-NH-drain-window", "Not confirmed (invalid setup)")
def _(r):
    sub_samples(r + "/NH/samples.txt", lambda t: T0 + 21 <= t < T0 + 29, na_line)


@case("mem-field-empty-L600-P", "Not confirmed (invalid setup)")
def _(r):   # jcmd failed: 'histTotal= ' (empty) — must not crash, must be invalid
    edit(r + "/L600/mem.txt", lambda ls: [l.replace("histTotal=31500000", "histTotal=") if l.startswith("MEM P ") else l for l in ls])


@case("missing-arm-FIFO", "Not confirmed (invalid setup)")
def _(r):
    shutil.rmtree(r + "/FIFO")


@case("invalid-config-L300-maxQueueLength", "Not confirmed (invalid setup)")
def _(r):
    edit(r + "/L300/rs-instantiated.txt", lambda ls: [l.replace("maxQueueLength=300", "maxQueueLength=10") for l in ls])


@case("invalid-handler-not-held-L50", "Not confirmed (invalid setup)")
def _(r):
    sub_samples(r + "/L50/samples.txt", lambda t: abs(t - (T0 + 50.7)) < 0.1, lambda l: l.replace("numActiveGeneralHandler=1", "numActiveGeneralHandler=0"))


@case("control-nh-retains", "Partial — caps (does not settle)")
def _(r):
    edit(r + "/NH/mem.txt", lambda ls: [l.replace("nmtInternalKB=18800", "nmtInternalKB=118800") for l in ls])


@case("control-fifo-count-miss", "Partial — caps (does not settle)")
def _(r):
    std(r + "/FIFO", 300, typ="fifo", q=250)


@case("control-memstore-grows-L300", "Partial — caps (does not settle)")
def _(r):
    sub_samples(r + "/L300/samples.txt", lambda t: abs(t - (T0 + 100.7)) < 0.1, lambda l: l.replace("memStoreSize=2120174", "memStoreSize=3168888"))


@case("marker-lines", "Confirmed — caps")
def _(r):   # lines that look like counters but are not: echo of a QFILL line inside firstOther, a stray 'QFILL HOLD_END', a log line
    for a in ("L10", "L300"):
        edit(r + "/%s/qfill-main.out" % a, lambda ls: ls + ["QFILL firstOther=x QFILL HOLD epoch=%.3f t=40 rejected_tooBig=0 pending=0" % (T0 + 40),
                                                          "[INFO] QFILL HOLD epoch=%.3f t=40 rejected_tooBig=0 pending=0 done_ok=0 other=0" % (T0 + 41),
                                                          "QFILL HOLD_END epoch=%.3f" % (T0 + 50)])


@case("client-epoch-java-sci-notation", "Confirmed — caps")
def _(r):   # Java prints System.currentTimeMillis()/1000.0 as 1.796785009774E9 (seen on the node); the parser must accept it
    import re
    for a in ("L300", "PC"):
        edit(r + "/%s/qfill-main.out" % a, lambda ls: [re.sub(r"epoch=(\d+\.\d+)", lambda m: "epoch=%sE9" % repr(float(m.group(1)) / 1e9), l)
                                                      if l.startswith("QFILL ") else l for l in ls])


def main():
    out, script = sys.argv[1], sys.argv[2]
    if os.path.isdir(out):
        shutil.rmtree(out)
    base = os.path.join(out, "_base")
    build_pass(base)
    allok = True
    rows = []
    for name, expect, fn in CASES:
        r = os.path.join(out, name)
        shutil.copytree(base, r)
        fn(r)
        p = subprocess.run([sys.executable, script, "cluster", r, "main"], capture_output=True, text=True)
        open(os.path.join(r, "analyze-a2-output.txt"), "w").write(p.stdout + p.stderr)
        vl = [l for l in p.stdout.splitlines() if l.startswith("VERDICT cluster: ")]
        got = vl[-1][len("VERDICT cluster: "):].split("  (fails:")[0] if vl else "CRASH rc=%d %s" % (p.returncode, p.stderr.strip().splitlines()[-1:] )
        fails = vl[-1].split("(fails: ")[1].rstrip(")") if vl else ""
        ok = got == expect
        allok &= ok
        rows.append("%-50s expect=[%s] got=[%s] %s | fails: %s" % (name, expect, got, "OK" if ok else "MISMATCH", fails[:200]))
    shutil.rmtree(base)
    txt = "\n".join(rows) + "\n" + ("KNOWN-ANSWER-A2 ALL OK (%d cases)" % len(CASES) if allok else "KNOWN-ANSWER-A2 FAILED") + "\n"
    open(os.path.join(out, "known-answer-a2-results.txt"), "w").write(txt)
    print(txt)
    sys.exit(0 if allok else 1)


if __name__ == "__main__":
    main()
