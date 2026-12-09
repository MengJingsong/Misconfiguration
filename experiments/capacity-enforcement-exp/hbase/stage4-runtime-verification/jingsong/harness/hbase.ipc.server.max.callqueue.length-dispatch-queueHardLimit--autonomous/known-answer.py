#!/usr/bin/env python3
"""Stage-4 o43: known-answer test of analyze.py (analysis-script freeze, 2026-12-08). Writes hand-made inputs under
<harness>/known-answer/<case>/ (one per verdict branch, plus marker/malformed lines), runs analyze.py on each and
compares the VERDICT line with the expected one. Usage: known-answer.py [<harness dir>]"""
import os, shutil, subprocess, sys

H = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(__file__))
KA = os.path.join(H, "known-answer")
MIB = 1 << 20
B1M = 1048592
S = 262144


def w(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)


# ---------------------------------------------------------------- unit inputs
def unit_lines(mod=None):
    L = ["O43-JVM pid=1 maxHeap=2306867200 args=[-Xmx2200m] gc=PS"]
    cap = lambda l: max(l, 250)
    D = lambda l: 550 if l == 400 else 400
    desc = lambda l, hard: ("name=default.BQ.Fifo numQueues=1 currentQueueLimit=%d queueHardLimit=%d "
                            "queueClass=LinkedBlockingQueue capacity=%d" % (2147483647 if hard else l, cap(l), cap(l)))
    L.append("O43-HISTO label=W-L10-before total=1 bytesB=1")
    L.append("O43-W L=10 variant=normal T=1 S=1048576 %s D=400 accepted=10 rejected=390 queueLen=10 summaryBytes=%d "
             "heapDeltaB=%d bytesBDeltaB=0 queueLenAfterHisto=10" % (desc(10, False), 10 * MIB, 10 * B1M))
    for tag, hard in (("N", False), ("H", True)):
        for l in (10, 100, 250, 400):
            a = cap(l) if hard else l
            if mod == "refute" and tag == "H" and l == 10:
                a = 260
            if mod == "count" and tag == "N" and l == 100:
                a = 99
            L.append("O43-%s L=%d variant=%s T=1 %s D=%d accepted=%d rejected=%d queueLen=%d firstFalseAt=%d "
                     "acceptAfterRefusal=0 summaryBytes=0 ran=0" % (tag, l, "hard-only" if hard else "normal",
                                                                    desc(l, hard), D(l), a, D(l) - a, a, a + 1))
    for l in (10, 100, 250, 400):
        Dr = 560 if l == 400 else 400
        for rep in range(1, 21):
            a = l + (3 if l < 250 and rep == 5 else 0)
            L.append("O43-R L=%d rep=%d T=16 D=%d accepted=%d rejected=%d queueLen=%d queueHardLimit=%d" %
                     (l, rep, Dr, a, Dr - a, a, cap(l)))
        L.append("O43-RSUM L=%d T=16 D=%d repeats=20 minAccepted=%d maxAccepted=%d accepted=[x]" % (l, Dr, l, l))
    for tag, l, hard, exp in [("M", x, False, x) for x in (10, 100, 250, 400)] + [("MH", 10, True, 250)]:
        h = exp * B1M + 50000
        if mod == "harness" and tag == "M" and l == 250:
            h = 3000
        L.append("O43-%s L=%d variant=%s T=1 S=1048576 %s D=%d accepted=%d rejected=%d queueLen=%d summaryBytes=%d "
                 "heapDeltaB=%d bytesBDeltaB=%d queueLenAfterHisto=%d" % (tag, l, "hard-only" if hard else "normal",
                                                                         desc(l, hard), D(l), exp, D(l) - exp, exp,
                                                                         exp * MIB, h, exp * B1M, exp))
    L.append("O43-P0 L=400 variant=normal T=1 S=0 %s D=550 accepted=400 rejected=150 queueLen=400 summaryBytes=0 "
             "heapDeltaB=60000 bytesBDeltaB=6400 queueLenAfterHisto=400" % desc(400, False))
    L.append("O43-DR L=10 paced=true %s D=400 accepted=400 rejected=0 ran=400 maxQueueLenSeen=1 queueLenAfterSettle=0 "
             "paceTimeouts=0" % desc(10, False))
    L.append("O43-DRU L=10 paced=false %s D=400 accepted=380 rejected=20 ran=380 maxQueueLenSeen=10 "
             "queueLenAfterSettle=0 paceTimeouts=0" % desc(10, False))
    if mod == "marker":
        L.append("echo: O43-H L=10 accepted=999 queueLen=999   (echoed source line, not at line start)")
        L.append("O43-HX garbage=1")
        L.append("O43-N")
    L.append("O43-END elapsedMs=1000")
    return "\n".join(L) + "\n"


def unit_case(name, mod, expect):
    d = os.path.join(KA, name)
    shutil.rmtree(d, ignore_errors=True)
    w(os.path.join(d, "lines-TestCallQueueHardLimit.txt"), unit_lines(mod))
    w(os.path.join(d, "org.apache.hadoop.hbase.ipc.TestCallQueueHardLimit.txt"),
      "Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 30 s\n")
    w(os.path.join(d, "org.apache.hadoop.hbase.ipc.TestSimpleRpcScheduler.txt"),
      "Tests run: %s, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 30 s\n" % ("0" if mod == "invalid" else "16"))
    return ("unit", d, expect)


# ---------------------------------------------------------------- cluster inputs
class Arm:
    def __init__(self, d, L, size=1073741824):
        self.d, self.L, self.t = d, L, 1000.0
        self.marks, self.samples, self.mem, self.tb = [], [], [], 0
        self.q, self.qs, self.active = 0, 0, 0
        os.makedirs(d, exist_ok=True)
        w(os.path.join(d, "rs-instantiated.txt"),
          "2026-12-08T00:00:00,000 INFO  [main] ipc.RpcExecutor: Instantiated default.FPBQ.Fifo with queueClass=class "
          "java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=%d, handlerCount=1\n" % L)
        w(os.path.join(d, "rs-allocator.txt"), "Using org.apache.hadoop.hbase.ipc.HeapByteBufAllocator for buffer allocation\n")
        w(os.path.join(d, "rs-cmdline.txt"), "-Xmx2g -XX:+UseG1GC -Xms2g -XX:NativeMemoryTracking=summary\n")
        w(os.path.join(d, "rs-conf-keys.txt"), "<name>hbase.netty.worker.count</name><value>8</value>\n")
        w(os.path.join(d, "cq-warm1.out"), "CQ FINAL epoch=1.0E3 t=0 sent=20 done_ok=20 rejected_tooBig=0 tooBig_bytes=0 "
          "dropped=0 other=0 pending=0\n")
        w(os.path.join(d, "cq-warm2.out"), "CQ FINAL epoch=1.0E3 t=0 sent=2 done_ok=2 rejected_tooBig=0 tooBig_bytes=0 "
          "dropped=0 other=0 pending=0\n")
        self.heap = 100 * MIB

    def mark(self, n):
        self.marks.append("MARK %s epoch=%.3f" % (n, self.t))

    def tick(self, sec):
        for _ in range(int(sec)):
            self.samples.append("JMX epoch=%.3f numCallsInGeneralQueue=%d queueSize=%d numActiveGeneralHandler=%d "
                                "callQueueTooBig=%d numGeneralCallsDropped=0 numLifoModeSwitches=0 numOpenConnections=1 "
                                "memStoreSize=0 regionCount=3" % (self.t, self.q, self.qs, self.active, self.tb))
            self.t += 1

    def memr(self, lab, extra=0):
        self.mem.append("MEM %s epoch=%.3f histTotal=%d bytesB=1 nmtInternalKB=%d nmtTotalKB=1 vmrssKB=1" %
                        (lab, self.t, self.heap + extra, 4096))

    def sub(self, sub, plateau, vb, hold, mem=True, per_slot=2.0, bytes_rej=False, marker=False):
        acc = plateau + 1
        rej = 700 - acc
        if mem:
            self.memr(sub + ".B0")
        self.tick(2)
        self.mark("GATE_CLOSE_" + sub)
        t0 = self.t
        self.mark("FLOOD_START_" + sub)
        self.q, self.qs, self.active, self.tb = plateau, acc * (vb + 120), 1, self.tb + rej
        out = ["CQ location conn=0 region=cq", "CQ START epoch=%.3f n=700" % t0]
        out.append("CQ SENT epoch=%.3f t=0 sent=700 done_ok=0 rejected_tooBig=%d tooBig_bytes=%d dropped=0 other=0 "
                   "pending=%d" % (t0, rej, rej if bytes_rej else 0, acc))
        for s in range(5, hold + 1, 5):
            out.append("CQ HOLD epoch=%.3f t=%d sent=700 done_ok=0 rejected_tooBig=%d tooBig_bytes=%d dropped=0 "
                       "other=0 pending=%d" % (t0 + s, s, rej, rej if bytes_rej else 0, acc))
        if marker:
            out.append("CQ HOLD_END epoch=%.3f" % (t0 + hold))
            self.samples.append("JMX epoch=abc numCallsInGeneralQueue=999")
            self.marks.append("MARK P_BEGIN_main_garbage epoch=xyz")
        out.append("CQ FINAL epoch=%.3f t=%d sent=700 done_ok=%d rejected_tooBig=%d tooBig_bytes=0 dropped=0 other=0 "
                   "pending=0" % (t0 + hold + 5, hold + 5, acc, rej))
        w(os.path.join(self.d, "cq-%s.out" % sub), "\n".join(out) + "\n")
        self.tick(30)
        if mem:
            self.memr(sub + ".P", int(acc * vb * per_slot))
        self.tick(hold - 30)
        self.mark("GATE_OPEN_" + sub)
        self.q, self.qs, self.active = 0, 0, 0
        self.tick(5)
        self.mark("FLOOD_EXIT_" + sub)

    def drain(self):
        self.mark("FLOOD_START_drain")
        self.q = 3
        self.tick(5)
        self.q = 0
        w(os.path.join(self.d, "cq-drain.out"), "CQ FINAL epoch=%.3f t=5 sent=700 done_ok=700 rejected_tooBig=0 "
          "tooBig_bytes=0 dropped=0 other=0 pending=0\n" % self.t)
        self.mark("FLOOD_EXIT_drain")
        self.tick(3)

    def close(self):
        w(os.path.join(self.d, "marks.txt"), "\n".join(self.marks) + "\n")
        w(os.path.join(self.d, "samples.txt"), "\n".join(self.samples) + "\n")
        w(os.path.join(self.d, "mem.txt"), "\n".join(self.mem) + "\n")


def cluster_case(name, mod, expect):
    root = os.path.join(KA, name)
    shutil.rmtree(root, ignore_errors=True)
    for L in (10, 100, 250, 400):
        a = Arm(os.path.join(root, "L%d" % L), L)
        if mod == "invalid" and L == 100:
            w(os.path.join(a.d, "rs-instantiated.txt"), "nothing\n")
        a.tick(5)
        pl = 260 if (mod == "refute" and L == 250) else L
        a.sub("main", pl, S, 179 if False else 180, marker=(mod == "marker"))
        if L in (10, 250):
            a.sub("race", L + (4 if L == 10 else 0), S, 60, mem=False)
        if L == 10:
            a.drain()
        if L == 400:
            a.sub("on50", 50, S, 90, mem=False)
            a.sub("on1000", 50, S, 90, mem=False)
            w(os.path.join(a.d, "reload-lines.txt"), "Reloading the configuration from disk.\nReloading the configuration from disk.\n")
            w(os.path.join(a.d, "warn-lines.txt"), "WARN Requested soft limit 1000 exceeds queue hard limit/capacity 400. "
              "A region server restart is required to grow the underlying queue.\n")
        a.close()
    p = Arm(os.path.join(root, "PC"), 400)
    p.tick(5)
    p.sub("main", 125 if mod == "control" else 126, S, 180, bytes_rej=True)
    p.close()
    s = Arm(os.path.join(root, "SC"), 400)
    s.tick(5)
    s.sub("main", 400, 1024, 180, per_slot=1.5)
    s.close()
    return ("cluster", root, expect)


CASES = [
    unit_case("unit-pass", None, "Confirmed - caps"),
    unit_case("unit-marker", "marker", "Confirmed - caps"),
    unit_case("unit-refute", "refute", "Refuted"),
    unit_case("unit-count", "count", "Partial - caps (does not settle)"),
    unit_case("unit-harness", "harness", "Not confirmed (payload not retained by the harness, B2g row 6)"),
    unit_case("unit-invalid", "invalid", "Not confirmed (invalid setup)"),
    cluster_case("cluster-pass", None, "Confirmed - caps"),
    cluster_case("cluster-marker", "marker", "Confirmed - caps"),
    cluster_case("cluster-refute", "refute", "Refuted"),
    cluster_case("cluster-control", "control", "Partial - caps (does not settle)"),
    cluster_case("cluster-invalid", "invalid", "Not confirmed (invalid setup)"),
]

if __name__ == "__main__":
    allok = True
    for tier, d, expect in CASES:
        out = subprocess.run([sys.executable, os.path.join(H, "analyze.py"), tier, d], capture_output=True, text=True).stdout
        v = [l for l in out.splitlines() if l.startswith("VERDICT ")]
        got = v[-1].split(": ", 1)[1].split("  (fails")[0] if v else "NO VERDICT"
        ok = got == expect
        allok &= ok
        print("KA %-16s expect=[%s] got=[%s] %s   %s" % (os.path.basename(d), expect, got, "OK" if ok else "MISMATCH",
                                                       v[-1].split("(fails: ")[1].rstrip(")") if v else ""))
    print("KNOWN-ANSWER " + ("ALL OK" if allok else "FAILED"))
    sys.exit(0 if allok else 1)
