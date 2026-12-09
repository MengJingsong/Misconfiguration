#!/usr/bin/env python3
"""Stage-4 o44, amendment A8: known-answer inputs for analyze-a8.py (copy of known-answer.py; the MEM lines carry
bytesB = histTotal - 22,500,000, and one more case, cluster-transient-total, has a +120 MiB non-[B transient in the
Total at P of arm A: analyze-a8.py must still give Confirmed). Inputs (one per verdict branch it can produce, plus malformed/marker lines).
Usage: known-answer.py <out-dir>   writes <out-dir>/unit-*.txt and <out-dir>/cluster-*/<arm>/..., runs analyze.py on each,
and prints 'KA <name> expect=<verdict prefix> got=<verdict> OK|FAIL' and 'KA ALL OK' or 'KA FAILED'."""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
MIB = 1 << 20
HB1 = 1048592
S = 4194304
SF = S + 16 + 145 + 7        # a frame of 4,194,449 B in a histogram (aligned to 8)
SV = S + 16


def unit_lines(mut=None):
    L = ["O44-JVM pid=1 maxHeap=2306867200 args=[-Xmx2200m] gc=PS Scavenge,PS MarkSweep",
         "+ echo O44-U L=10 accepted=999 (an echoed command line: must be ignored)",
         "O44-W L=10 maxQueueLength=10 handlers=2 offered=400 accepted=10 rejected=390 queueSize=10 execQueue=8 active=2 "
         "queueSizeAfterHisto=10 payloadHeldB=10485760 heldB=19000000 heldBytesB=1 queueSizeAfterRelease=0 releasedB=9000000 releasedBytesB=1"]
    for name, lm in (("1", 1), ("10", 10), ("default", 20), ("50", 50), ("200", 200), ("1000", 1000)):
        a = min(lm, 400)
        d = dict(L=name, maxQueueLength=lm, handlers=2, offered=400, accepted=a, rejected=400 - a, queueSize=a,
                 execQueue=max(a - 2, 0), active=min(a, 2), queueSizeAfterHisto=a, payloadHeldB=a * MIB,
                 heldB=a * HB1 + 300000, heldBytesB=a * HB1, queueSizeAfterRelease=0, releasedB=120000, releasedBytesB=0)
        if mut:
            mut(name, d)
        L.append("O44-U " + " ".join("%s=%s" % (k, v) for k, v in d.items()))
    L.append("O44-UC L=50 threads=16 offered=400 accepted=50 rejected=350 queueSize=50 execQueue=48 active=2 maxTransientQueueSize=58")
    L.append("O44-U0 L=0 start=threw java.lang.IllegalArgumentException: null")
    L.append("O44-END elapsedMs=1")
    return L


def m_over(name, d):
    if name == "10":
        d.update(accepted=11, rejected=389, queueSize=11, execQueue=9)


def m_flat(name, d):
    if name != "1000":
        d.update(heldB=400 * HB1)


def m_rel(name, d):
    if name == "50":
        d.update(releasedB=5 * MIB)


def m_ctl(name, d):
    if name == "1000":
        d.update(heldB=100 * MIB)


def m_bad(name, d):
    if name == "50":
        d.update(heldB="abc")


def write_arm(root, arm, leff, held, mut=None):
    d = os.path.join(root, arm)
    os.makedirs(d, exist_ok=True)
    t0 = 1000.0
    run = min(held, 4)
    b0 = 26000000
    P = b0 + held * SF + run * SV + 400000
    st = dict(rej=128 - held, held=held, active=4, maxheld=held, p=P, p2=P, drain=b0 + 300000, cq=128 - held,
              sched="handlerCount=4; maxQueueLength=%d" % leff, pool=0, msg="Call queue is full on x, too many items queued ?")
    if arm == "C2":
        st["msg"] = "Call queue is full on x, is hbase.ipc.server.max.callqueue.size too small?"
    if mut:
        mut(arm, st)
    open(os.path.join(d, "rs-scheduler.txt"), "w").write(
        "2026-12-08T23:10:00,000 INFO  [main] ipc.FifoRpcScheduler: Using FifoRpcScheduler as user call queue; %s\n" % st["sched"])
    open(os.path.join(d, "rs-rpcserver.txt"), "w").write("... ipc.RpcServerFactory: Creating org.apache.hadoop.hbase.ipc.SimpleRpcServer hosting x\n")
    open(os.path.join(d, "rs-conf-keys.txt"), "w").write("<name>hbase.server.allocator.pool.enabled</name><value>false</value>\n")
    open(os.path.join(d, "rs-cmdline.txt"), "w").write("-Xms3g -Xmx3g -XX:+UseParallelGC -XX:NativeMemoryTracking=summary\n")
    marks = ["QFILLRUN warm1 rc=0 args=[20 1024 x -1]", "QFILLRUN warm2 rc=0 args=[3 4194304 x -1]",
             "MARK B0 epoch=%.3f" % (t0 - 1), "MARK GATE_ON epoch=%.3f" % (t0 - 0.5), "MARK QFILL_START epoch=%.3f" % t0,
             "MARK WIN_BEGIN epoch=%.3f" % (t0 + 20), "MARK WIN_END epoch=%.3f" % (t0 + 90), "MARK GATE_OFF epoch=%.3f" % (t0 + 90),
             "MARK QFILL_EXIT epoch=%.3f" % (t0 + 95), "MARK B0x epoch=notanumber"]
    open(os.path.join(d, "marks.txt"), "w").write("\n".join(marks) + "\n")
    OFF = 22500000
    tr = st.get("transient", 0)
    mem = ["MEM B0 epoch=%.3f histTotal=%d bytesB=%d nmtInternalKB=1 nmtTotalKB=1 vmrssKB=1" % (t0 - 2, b0, b0 - OFF),
           "MEM P epoch=%.3f histTotal=%d bytesB=%d nmtInternalKB=1 nmtTotalKB=1 vmrssKB=1" % (t0 + 40, st["p"] + tr, st["p"] - OFF),
           "MEM P2 epoch=%.3f histTotal=%d bytesB=%d nmtInternalKB=1 nmtTotalKB=1 vmrssKB=1" % (t0 + 70, st["p2"], st["p2"] - OFF),
           "MEM DRAIN epoch=%.3f histTotal=%d bytesB=%d nmtInternalKB=1 nmtTotalKB=1 vmrssKB=1" % (t0 + 110, st["drain"], st["drain"] - OFF)]
    if st.get("dropdrain"):
        mem = mem[:3]
    open(os.path.join(d, "mem.txt"), "w").write("\n".join(mem) + "\n")

    def j(ep, q, a, cq, lab=None):
        return "JMX epoch=%.3f numCallsInGeneralQueue=%d numActiveHandler=%d numActiveGeneralHandler=%d queueSize=1 " \
               "callQueueTooBig=%d numOpenConnections=2 memStoreSize=0 regionCount=3 bbaHeapAlloc=1 bbaPoolAlloc=%d%s" % (
                   ep, q, a, a, cq, st["pool"], (" label=" + lab) if lab else "")
    ss = [j(t0 - 3 + i, 0, 0, 0) for i in range(3)]
    for i in range(20, 90):
        q = st["held"] - st["active"]
        if i == 50:
            q = st["maxheld"] - st["active"]
        ss.append(j(t0 + i, q, st["active"], st["cq"]))
    ss.append("JMX epoch=%.3f numCallsInGeneralQueue=NA numActiveHandler=NA" % (t0 + 91))
    open(os.path.join(d, "samples.txt"), "w").write("\n".join(ss) + "\n")
    open(os.path.join(d, "jmx-points.txt"), "w").write(
        j(t0 - 2, 0, 0, 0, "B0") + "\n" + j(t0 + 40, st["held"] - 4, 4, st["cq"], "P") + "\n" + j(t0 + 110, 0, 0, st["cq"], "DRAIN") + "\n")
    q = ["QFILL location region=qtest", "QFILL START epoch=%.3f n=128" % (t0 + 3),
         "QFILL SENT epoch=%.3f t=0 sent=128 done_ok=0 rejected_tooBig=0 dropped=0 other=0 pending=128" % (t0 + 3)]
    for s in range(5, 90, 5):
        q.append("QFILL HOLD epoch=%.3f t=%d sent=128 done_ok=0 rejected_tooBig=%d dropped=0 other=0 pending=%d" % (
            t0 + 3 + s, s, st["rej"], 128 - st["rej"]))
    q.append("QFILL HOLD_END epoch=%.3f" % (t0 + 93))
    q.append("QFILL FINAL epoch=%.3f t=92 sent=128 done_ok=%d rejected_tooBig=%d dropped=0 other=0 pending=0" % (
        t0 + 94, 128 - st["rej"], st["rej"]))
    q.append("QFILL firstTooBig=org.apache.hadoop.hbase.CallQueueTooBigException: %s" % st["msg"])
    q.append("QFILL firstOther=")
    open(os.path.join(d, "qfill-main.out"), "w").write("\n".join(q) + "\n")


ARMS = (("A", 16, 16), ("D", 40, 40), ("B", 48, 48), ("C", 96, 96), ("C1", 1000, 128), ("C2", 1000, 31))


def cluster_dir(root, mut=None):
    for a, leff, held in ARMS:
        write_arm(root, a, leff, held, mut)


def c_over(arm, st):
    if arm == "A":
        st["maxheld"] = 17


def c_ctl(arm, st):
    if arm == "C1":
        st["p"] = st["p2"] = 26000000 + 300 * MIB


def c_bad(arm, st):
    if arm == "B":
        st["dropdrain"] = True


def c_partial(arm, st):
    if arm == "D":
        st["drain"] = 26000000 + 40 * MIB


def c_trans(arm, st):
    if arm == "A":
        st["transient"] = 120 * MIB


def main(out):
    os.makedirs(out, exist_ok=True)
    cases = []
    for name, mut, exp in (("unit-pass", None, "Confirmed — caps"), ("unit-overshoot", m_over, "Refuted (the cap overshoots)"),
                           ("unit-memflat", m_flat, "Refuted for memory"), ("unit-release-miss", m_rel, "Partial — caps"),
                           ("unit-control-miss", m_ctl, "Not confirmed (instrument"), ("unit-malformed", m_bad, "Not confirmed (invalid setup)")):
        p = os.path.join(out, name + ".txt")
        open(p, "w").write("\n".join(unit_lines(mut)) + "\n")
        cases.append((name, ["unit", p], exp))
    for name, mut, exp in (("cluster-pass", None, "Confirmed — caps"), ("cluster-overshoot", c_over, "Refuted (the cap overshoots)"),
                           ("cluster-control-miss", c_ctl, "Not confirmed (instrument"), ("cluster-release-miss", c_partial, "Partial — caps"),
                           ("cluster-malformed", c_bad, "Not confirmed (invalid setup)"),
                           ("cluster-transient-total", c_trans, "Confirmed — caps")):
        p = os.path.join(out, name)
        cluster_dir(p, mut)
        cases.append((name, ["cluster", p], exp))
    allok = True
    for name, args, exp in cases:
        r = subprocess.run([sys.executable, os.path.join(HERE, "analyze-a8.py")] + args, capture_output=True, text=True)
        v = [l for l in r.stdout.splitlines() if l.startswith("VERDICT ")]
        got = v[-1].split(": ", 1)[1] if v else "NO VERDICT rc=%d %s" % (r.returncode, r.stderr[-300:])
        ok = got.startswith(exp)
        allok &= ok
        print("KA %s expect=%s got=%s %s" % (name, exp, got, "OK" if ok else "FAIL"))
    print("KA ALL OK" if allok else "KA FAILED")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
