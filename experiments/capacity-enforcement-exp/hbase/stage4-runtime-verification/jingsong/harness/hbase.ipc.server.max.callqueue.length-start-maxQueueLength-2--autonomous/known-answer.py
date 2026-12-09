#!/usr/bin/env python3
"""Stage-4 o46: known-answer test of analyze.py (before the freeze). Generates hand-made inputs under
<harness>/known-answer/ (one per verdict branch, plus malformed / marker / NA lines) and checks the VERDICT prefix.
Usage: known-answer.py <harness dir>   -> prints one line per case and 'KA ALL OK' or 'KA FAILED'."""
import os, shutil, subprocess, sys

H = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
KA = os.path.join(H, "known-answer")
MIB = 1 << 20; HB1 = 1048592; S = 8388608


def unit_lines(over=None, memflat=False, release_miss=False, ctl_miss=False, malformed=False, drop_u3s=False, u2bad=False):
    L = ["O46-JVM pid=1 maxHeap=2306867200 args=[-Xmx2200m] gc=PS_Scavenge,PS_MarkSweep",
         "O46-HISTO label=W-L10-base total=1 bytesB=1",
         "O46-W L=10 maxQueueLength=10 handlers=1 offered=100 accepted=10 rejected=90 queueSize=10 execQueue=9 active=1 "
         "payloadHeldB=10485760 heldB=10600000 heldBytesB=10485900 queueSizeAfterRelease=0 releasedB=300000 releasedBytesB=100",
         "+ echo O46-U1 L=5 accepted=99   (an echoed line: must be ignored)"]
    for name, le in (("default", 10), ("1", 1), ("5", 5), ("20", 20), ("60", 60), ("200", 200)):
        a = min(le, 100)
        if over == name:
            a = le + 1
        held = a * HB1 + 3000
        if memflat and le <= 60:
            held = 100 * HB1
        if ctl_miss and le == 200:
            held = 40 * HB1
        rel = 5 * MIB if (release_miss and le == 20) else 2000
        hb = "abc" if (malformed and le == 5) else str(held)
        L.append("O46-U1 L=%s maxQueueLength=%d handlers=1 offered=100 accepted=%d rejected=%d queueSize=%d execQueue=%d "
                 "active=1 payloadHeldB=%d heldB=%s heldBytesB=%d queueSizeAfterRelease=0 releasedB=%d releasedBytesB=10"
                 % (name, le, a, 100 - a, a, a - 1, a * MIB, hb, a * HB1, rel))
    L.append("O46-U2 L=default maxQueueLength=40 rsReportMaxQueueLength=10 sampledReturned=%s sampledAccepted=11 "
             "sampledRejected=0 dispatcherState=WAITING callerRunsInStack=true rsReportQueueSize=12 rsReportQueue=10 "
             "finalReturned=30 finalAccepted=30 finalRejected=0 generalQueueSize=0 stackTop=x" % ("30" if u2bad else "11"))
    L.append("O46-U2 L=5 maxQueueLength=5 rsReportMaxQueueLength=5 sampledReturned=30 sampledAccepted=5 sampledRejected=25 "
             "dispatcherState=TERMINATED callerRunsInStack=false rsReportQueueSize=5 rsReportQueue=4 finalReturned=30 "
             "finalAccepted=5 finalRejected=25 generalQueueSize=0 stackTop=x")
    L.append("O46-U0 L=0 start=threw_java.lang.IllegalArgumentException:_null")
    for le in (5, 20):
        L.append("O46-U3CFG L=%d scheduler=MasterFifoRpcScheduler handlerCount=1 maxQueueLength=%d rpcServer=NettyRpcServer "
                 "baseQueueSize=0 baseCallQueueSizeInBytes=0" % (le, le))
        for k in (1, 2, 3):
            if drop_u3s and le == 20 and k == 3:
                continue
            L.append("O46-U3S L=%d sample=%d queueSize=%d generalQueueLength=%d active=1 callQueueSizeInBytes=%d "
                     "clientPending=%d clientTooBig=%d clientHeld=0 clientOther=0" % (le, k, le, le - 1, le * (4 * MIB + 400), le, 40 - le))
        L.append("O46-U3 L=%d maxQueueLength=%d offered=40 padBytes=4194304 held=%d tooBig=%d other=0 done=40 "
                 "afterReleaseQueueSize=0 afterReleaseCallQueueSizeInBytes=0 tablesCreated=0" % (le, le, le, 40 - le))
    L.append("O46-END elapsedMs=1")
    return L


def write_unit(name, **kw):
    d = os.path.join(KA, name); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "lines-unit.txt"), "w").write("\n".join(unit_lines(**kw)) + "\n")
    open(os.path.join(d, "lines-u3-config.txt"), "w").write(
        "x Using MasterFifoRpcScheduler as call queue; handlerCount=1; maxQueueLength=5; rsReportHandlerCount=1; rsReportMaxQueueLength=5\n"
        "x Using MasterFifoRpcScheduler as call queue; handlerCount=1; maxQueueLength=20; rsReportHandlerCount=1; rsReportMaxQueueLength=20\n"
        "x Using org.apache.hadoop.hbase.ipc.HeapByteBufAllocator for buffer allocation\n")
    return d


ARMS = [("A", 5, 5, None), ("D", 10, 10, None), ("B", 20, 20, None), ("C", 60, 60, None), ("C1", 200, 80, None),
        ("C2", 200, 24, "size")]


def write_cluster(name, over=None, ctl_miss=False, release_miss=False, malformed=False, all_na=False, memflat=False):
    base = os.path.join(KA, name)
    for arm, le, a, cap in ARMS:
        d = os.path.join(base, arm); os.makedirs(d, exist_ok=True)
        aa = a + 1 if over == arm else a
        open(os.path.join(d, "validity.txt"), "w").write("VALID L=%d size=%s\n" % (le, "209715200" if cap else "default"))
        open(os.path.join(d, "warmup.txt"), "w").write("WARMUP OK\n")
        b0 = 7223104
        held = aa * S + S + 30000
        if memflat and arm in ("C", "C1"):
            held = 5 * S + S
        if ctl_miss and arm == "C1":
            held = 80 * S * 5 // 2  # above the band but still above C (C1 > C holds)
        p = b0 + held
        dr = b0 + (40 * MIB if (release_miss and arm == "B") else 20000)
        pv = "notanumber" if (malformed and arm == "B") else str(p)
        open(os.path.join(d, "mem.txt"), "w").write(
            "MEM B0 epoch=1000.0 histTotal=30000000 bytesB=%d nmtInternalKB=1 nmtTotalKB=1 vmrssKB=1 jstatOU_KB=1\n"
            "MEM P epoch=1040.0 histTotal=1 bytesB=%s nmtInternalKB=1 nmtTotalKB=1 vmrssKB=1 jstatOU_KB=1\n"
            "MEM P2 epoch=1070.0 histTotal=1 bytesB=%d nmtInternalKB=1 nmtTotalKB=1 vmrssKB=1 jstatOU_KB=1\n"
            "MEM DRAIN epoch=1130.0 histTotal=1 bytesB=%d nmtInternalKB=1 nmtTotalKB=1 vmrssKB=1 jstatOU_KB=1\n" % (b0, pv, p, dr))
        open(os.path.join(d, "marks.txt"), "w").write(
            "MARK B0 epoch=1000.0\nMARK HOLD_ON epoch=1000.5\nMARK QFILL_START epoch=1000.6\nMARK WIN_BEGIN epoch=1020.0\n"
            "MARK WIN_END epoch=1090.0\nMARK RELEASE epoch=1090.1\nQFILLRUN main rc=0 args=[x]\n")
        sm = []
        for t in range(1000, 1131):
            if all_na or t % 17 == 0:
                sm.append("JMX epoch=%d.5 numCallsInGeneralQueue=NA numActiveHandler=NA numActiveGeneralHandler=NA queueSize=NA "
                          "callQueueTooBig=NA numOpenConnections=NA numCallsInPriorityQueue=NA" % t)
            else:
                sm.append("JMX epoch=%d.5 numCallsInGeneralQueue=%d numActiveHandler=1 numActiveGeneralHandler=1 queueSize=%d "
                          "callQueueTooBig=%d numOpenConnections=3 numCallsInPriorityQueue=0" % (t, aa - 1, aa * (S + 400), 80 - aa))
        open(os.path.join(d, "samples.txt"), "w").write("\n".join(sm) + "\n")
        open(os.path.join(d, "jmx-points.txt"), "w").write(
            "JMX epoch=1000 numCallsInGeneralQueue=0 numActiveHandler=0 numActiveGeneralHandler=0 queueSize=0 callQueueTooBig=0 "
            "numOpenConnections=2 numCallsInPriorityQueue=0 label=B0\n"
            "JMX epoch=1130 numCallsInGeneralQueue=0 numActiveHandler=0 numActiveGeneralHandler=0 queueSize=0 callQueueTooBig=%d "
            "numOpenConnections=2 numCallsInPriorityQueue=0 label=DRAIN\n" % (80 - aa))
        q = ["QFILL START epoch=1000.7 n=80 S=8388608 tag=%s hold=90" % arm,
             "QFILL SENT epoch=1001 t=0 sent=80 held=0 tooBigLen=0 tooBigSize=0 other=0 created=0 pending=80"]
        tl, ts = (0, 80 - aa) if cap else (80 - aa, 0)
        for t in range(5, 95, 5):
            q.append("QFILL HOLD epoch=%d t=%d sent=80 held=0 tooBigLen=%d tooBigSize=%d other=0 created=0 pending=%d"
                     % (1000 + t, t, tl, ts, aa))
        q.append("QFILL HOLD_END epoch=1090")
        q.append("QFILL FINAL epoch=1095 t=95 sent=80 held=%d tooBigLen=%d tooBigSize=%d other=0 created=0 pending=0" % (aa, tl, ts))
        q.append("OUTCOME epoch=1095 table=qfill_x_1 class=held")
        q.append("SUMMARY N=80 S=8388608 held=%d tooBig=%d other=0 tooBigLen=%d tooBigSize=%d created=0" % (aa, 80 - aa, tl, ts))
        open(os.path.join(d, "qfill-main.out"), "w").write("\n".join(q) + "\n")
    return base


CASES = [
    ("unit", "unit-pass", {}, "Confirmed — caps"),
    ("unit", "unit-overshoot", {"over": "20"}, "Refuted (the cap overshoots)"),
    ("unit", "unit-memflat", {"memflat": True}, "Refuted for memory"),
    ("unit", "unit-release-miss", {"release_miss": True}, "Partial — caps"),
    ("unit", "unit-control-miss", {"ctl_miss": True}, "Not confirmed (instrument"),
    ("unit", "unit-malformed", {"malformed": True}, "Not confirmed (invalid setup)"),
    ("unit", "unit-missing-u3-sample", {"drop_u3s": True}, "Not confirmed (invalid setup)"),
    ("unit", "unit-u2-miss", {"u2bad": True}, "Partial — caps"),
    ("cluster", "cluster-pass", {}, "Confirmed — caps"),
    ("cluster", "cluster-overshoot", {"over": "B"}, "Refuted (the cap overshoots)"),
    ("cluster", "cluster-memflat", {"memflat": True}, "Refuted for memory"),
    ("cluster", "cluster-control-miss", {"ctl_miss": True}, "Not confirmed (instrument"),
    ("cluster", "cluster-release-miss", {"release_miss": True}, "Partial — caps"),
    ("cluster", "cluster-malformed", {"malformed": True}, "Not confirmed (invalid setup)"),
    ("cluster", "cluster-all-na-jmx", {"all_na": True}, "Not confirmed (invalid setup)"),
]

if __name__ == "__main__":
    shutil.rmtree(KA, ignore_errors=True); os.makedirs(KA)
    allok = True
    for tier, name, kw, exp in CASES:
        d = write_unit(name, **kw) if tier == "unit" else write_cluster(name, **kw)
        out = subprocess.run([sys.executable, os.path.join(H, "analyze.py"), tier, d], capture_output=True, text=True).stdout
        open(os.path.join(KA, name + ".out"), "w").write(out)
        v = [l for l in out.splitlines() if l.startswith("VERDICT ")]
        got = v[-1].split(": ", 1)[1] if v else "(no verdict)"
        ok = got.startswith(exp)
        allok &= ok
        print("KA %-26s expect=%-34s got=%s %s" % (name, exp, got[:110], "OK" if ok else "FAIL"))
    print("KA ALL OK" if allok else "KA FAILED")
    sys.exit(0 if allok else 1)
