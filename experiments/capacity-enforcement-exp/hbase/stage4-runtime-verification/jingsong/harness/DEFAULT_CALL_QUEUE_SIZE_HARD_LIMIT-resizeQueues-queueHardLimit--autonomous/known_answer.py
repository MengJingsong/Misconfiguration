#!/usr/bin/env python3
"""Stage-4 o51: build hand-made known-answer inputs for analyze_unit.py and analyze_cluster.py under
harness/known-answer/, run both scripts on them and compare each verdict with the expected one.
Usage: known_answer.py <harness-dir> [<real-unit-instcheck-dir>] [<real-cluster-instcheck-dir>]
Prints one line per input: KA <name> expected=<prefix> got=<verdict> OK|MISMATCH; exit 1 on any mismatch.
"""
import os
import shutil
import subprocess
import sys

H = sys.argv[1]
KA = os.path.join(H, "known-answer")
S = 131072


def wr(p, lines):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))


def state(soft, hard, cap, ql, s=S):
    return "numQueues=1 queueClass=LinkedBlockingQueue soft=%d queueHardLimit=%d capacity=%d queueLen=%d queuedBytes=%d" % (
        soft, hard, cap, ql, ql * s)


def unit_lines(Hc, arms, races=None, s=S, heap_factor=1.001, histo_na=None):
    """arms: list of (arm, ctorL, hard, cap, [(step, accepted-or-softAfter, softAfterStep, qlenAfter)])"""
    out = ["O51-JVM pid=1 H=%d mode=full S=%d maxHeap=2306867200 args=[-Xmx2200m] gc=PS Scavenge,PS MarkSweep" % (Hc, s)]
    # warm-up arm W (ignored by the analysis)
    out.append("O51-ARM arm=W ctorL=-1 S=%d totalAccepted=100 %s heapBefore=1 heapAfter=2 heapDelta=1 queueLenAfterHisto=100 queuedBytesAtEnd=%d queueLenAtEnd=100" % (s, state(100, Hc, Hc, 100, s), 100 * s))
    for arm, ctorL, hard, cap, steps in arms:
        tot = 0
        soft0 = 100 if ctorL == -1 else ctorL
        out.append("O51-ARMSTART arm=%s ctorL=%d name=default.FPBQ.Fifo %s" % (arm, ctorL, state(soft0, hard, cap, 0, s)))
        soft, ql = soft0, 0
        for st, val, softAfter, qlen in steps:
            soft, ql = softAfter, qlen
            if st[0] == "r":
                out.append("O51-RESIZE arm=%s requested=%s softBefore=0 softAfter=%d queueHardLimit=%d" % (arm, st[1:], soft, hard))
                out.append("O51-STEP arm=%s step=%s %s" % (arm, st, state(soft, hard, cap, ql, s)))
            else:
                tot += val
                out.append("O51-STEP arm=%s step=%s n=%s accepted=%d %s" % (arm, st, st[1:], val, state(soft, hard, cap, ql, s)))
        hd = "NA" if histo_na == arm else str(int(ql * s * heap_factor + 50000))
        out.append("O51-ARM arm=%s ctorL=%d S=%d totalAccepted=%d %s heapBefore=5000000 heapAfter=9 heapDelta=%s queueLenAfterHisto=%d queuedBytesAtEnd=%d queueLenAtEnd=%d" % (
            arm, ctorL, s, tot, state(soft, hard, cap, ql, s), hd, ql, ql * s, ql))
    for arm, soft, cap, mn, mx in (races or []):
        out.append("O51-RACESUM arm=%s ctorL=0 soft=%d capacity=%d repeats=20 minQueueLen=%d maxQueueLen=%d queueLens=[%d,%d]" % (arm, soft, cap, mn, mx, mn, mx))
    out.append("O51-END H=%d elapsedMs=1" % Hc)
    return out


MAIN_ARMS = [
    ("U1", -1, 250, 250, [("f1000", 100, 100, 100)]),
    ("U2-200", -1, 250, 250, [("f1000", 100, 100, 100), ("r200", 0, 200, 100), ("f1000", 100, 200, 200)]),
    ("U2-250", -1, 250, 250, [("f1000", 100, 100, 100), ("r250", 0, 250, 100), ("f1000", 150, 250, 250), ("r1000", 0, 250, 250), ("f1000", 0, 250, 250)]),
    ("U2-251", -1, 250, 250, [("f1000", 100, 100, 100), ("r251", 0, 100, 100), ("f1000", 0, 100, 100)]),
    ("U2-1000", -1, 250, 250, [("f1000", 100, 100, 100), ("r1000", 0, 100, 100), ("f1000", 0, 100, 100)]),
    ("U3", 50, 250, 250, [("f1000", 50, 50, 50), ("r250", 0, 250, 50), ("f1000", 200, 250, 250), ("r251", 0, 250, 250), ("f1000", 0, 250, 250)]),
    ("U4", 1000, 1000, 1000, [("f4000", 1000, 1000, 1000)]),
    ("U5", -1, 250, 250, [("o1000", 250, 100, 250)]),
]
MAIN_RACES = [("U6-250", 250, 250, 250, 250), ("U6-100", 100, 250, 100, 112)]
MAIN_WARN = ["2026-12-09T01:50:01,000 WARN  [main] ipc.RpcExecutor: Requested soft limit %d exceeds queue hard limit/capacity 250. A region server restart is required to grow the underlying queue." % v
             for v in (1000, 251, 1000, 251)]
U7_ARMS = [
    ("U7a", -1, 500, 500, [("f1000", 100, 100, 100), ("r500", 0, 500, 100), ("f1000", 400, 500, 500)]),
    ("U7b", -1, 500, 500, [("f1000", 100, 100, 100), ("r501", 0, 100, 100), ("f1000", 0, 100, 100)]),
    ("U7c", 50, 500, 500, [("f1000", 50, 50, 50), ("r500", 0, 500, 50), ("f1000", 450, 500, 500), ("r501", 0, 500, 500), ("f1000", 0, 500, 500)]),
    ("U7d", -1, 500, 500, [("o1000", 500, 100, 500)]),
]
U7_WARN = ["x WARN  [main] ipc.RpcExecutor: Requested soft limit 501 exceeds queue hard limit/capacity 500. A region server restart is required to grow the underlying queue."] * 2


def build_unit():
    cases = []
    # pass
    d = os.path.join(KA, "unit-pass")
    wr(d + "/main/lines.txt", unit_lines(250, MAIN_ARMS, MAIN_RACES)); wr(d + "/main/warn-lines.txt", MAIN_WARN)
    wr(d + "/u7/lines.txt", unit_lines(500, U7_ARMS)); wr(d + "/u7/warn-lines.txt", U7_WARN)
    cases.append(("unit-pass", d + "/main", d + "/u7", "Confirmed - caps"))
    # refute: online 251 took effect in U2-251 (soft 251, 151 more accepted) and U7d plateau stays at 250
    arms = [a if a[0] != "U2-251" else ("U2-251", -1, 250, 250, [("f1000", 100, 100, 100), ("r251", 0, 251, 100), ("f1000", 150, 251, 250)]) for a in MAIN_ARMS]
    u7 = [a if a[0] != "U7d" else ("U7d", -1, 250, 250, [("o1000", 250, 100, 250)]) for a in U7_ARMS]
    d = os.path.join(KA, "unit-refute")
    wr(d + "/main/lines.txt", unit_lines(250, arms, MAIN_RACES)); wr(d + "/main/warn-lines.txt", MAIN_WARN[:1] + MAIN_WARN[2:])
    wr(d + "/u7/lines.txt", unit_lines(500, u7)); wr(d + "/u7/warn-lines.txt", U7_WARN)
    cases.append(("unit-refute", d + "/main", d + "/u7", "Refuted"))
    # partial: heap 1.5 x payload (memory not tied to count as assumed) -> other band fails
    d = os.path.join(KA, "unit-partial")
    wr(d + "/main/lines.txt", unit_lines(250, MAIN_ARMS, MAIN_RACES, heap_factor=1.5)); wr(d + "/main/warn-lines.txt", MAIN_WARN)
    wr(d + "/u7/lines.txt", unit_lines(500, U7_ARMS)); wr(d + "/u7/warn-lines.txt", U7_WARN)
    cases.append(("unit-partial", d + "/main", d + "/u7", "Partial"))
    # marker / malformed: a histogram Total missing (heapDelta=NA), an echoed line that only contains O51-ARM
    d = os.path.join(KA, "unit-marker")
    ln = unit_lines(250, MAIN_ARMS, MAIN_RACES, histo_na="U4")
    ln.insert(3, "[INFO] echo: grep -hE '^O51-' O51-ARM arm=U1 queueLenAtEnd=999")
    ln.insert(4, "O51-STEPgarbage")
    wr(d + "/main/lines.txt", ln); wr(d + "/main/warn-lines.txt", MAIN_WARN)
    wr(d + "/u7/lines.txt", unit_lines(500, U7_ARMS)); wr(d + "/u7/warn-lines.txt", U7_WARN)
    cases.append(("unit-marker", d + "/main", d + "/u7", "Not confirmed"))
    # missing: u7 run produced nothing (empty files)
    d = os.path.join(KA, "unit-missing")
    wr(d + "/main/lines.txt", unit_lines(250, MAIN_ARMS, MAIN_RACES)); wr(d + "/main/warn-lines.txt", MAIN_WARN)
    wr(d + "/u7/lines.txt", []); wr(d + "/u7/warn-lines.txt", [])
    cases.append(("unit-missing", d + "/main", d + "/u7", "Not confirmed"))
    # not reached: plateau never reached (executor draining): U1 accepted all 1000
    arms = [a if a[0] != "U1" else ("U1", -1, 250, 250, [("f1000", 1000, 100, 0)]) for a in MAIN_ARMS]
    d = os.path.join(KA, "unit-notreached")
    wr(d + "/main/lines.txt", unit_lines(250, arms, MAIN_RACES)); wr(d + "/main/warn-lines.txt", MAIN_WARN)
    wr(d + "/u7/lines.txt", unit_lines(500, U7_ARMS)); wr(d + "/u7/warn-lines.txt", U7_WARN)
    cases.append(("unit-notreached", d + "/main", d + "/u7", "Not confirmed"))
    return cases


# ---------------- cluster ----------------
PH = {  # phase: (boot, expected plateau, n)
    "C0": ("K0", 300, 4000), "C1": ("K0", 750, 4000), "C2": ("K0", 750, 4000),
    "C2a": ("K1", 300, 4000), "C2b": ("K1", 300, 4000), "C3": ("K2", 3000, 4000),
    "C4a": ("K3", 150, 4000), "C4b": ("K3", 750, 4000), "C4c": ("K3", 750, 4000)}
BOOTS = {"K0": (100, ["C0", "C1", "C2"], {"C1": 250, "C2": 1000}),
         "K1": (100, ["C2a", "C2b"], {"C2a": 251, "C2b": 1000}),
         "K2": (1000, ["C3"], {}),
         "K3": (50, ["C4a", "C4b", "C4c"], {"C4b": 250, "C4c": 251})}


def cluster_boot(d, boot, maxlen, phases, updates, plateau=None, ok=None, kfac=1.98, active=30, na_window=False,
                 tbytes=0, warn_missing=False, cap250=250):
    plateau = plateau or {}
    ok = ok or {}
    os.makedirs(d, exist_ok=True)
    wr(d + "/rs-instantiated.txt", ["2026-12-09T02:00:00,000 INFO  [main] ipc.RpcExecutor: Instantiated default.FPBQ.Fifo with queueClass=class java.util.concurrent.LinkedBlockingQueue; numCallQueues=3, maxQueueLength=%d, handlerCount=30" % maxlen])
    wr(d + "/rs-allocator.txt", ["2026-12-09T02:00:00,000 INFO  [main] ipc.NettyRpcServer: Using org.apache.hbase.thirdparty.io.netty.buffer.UnpooledByteBufAllocator for buffer allocation"])
    marks, samples, mem, upd = [], [], [], []
    t = 1000.0
    nmt0 = 50000
    reload_n, warn_n = 1, 0
    for ph in phases:
        E = plateau.get(ph, PH[ph][1])
        n = PH[ph][2]
        if ph in updates:
            v = updates[ph]
            refused = v > cap250
            nw = warn_n + (1 if (refused and not warn_missing) else 0)
            upd.append("UPDATE %s value=%d reloadLinesBefore=%d reloadLinesAfter=%d warnLinesBefore=%d warnLinesAfter=%d" % (ph, v, reload_n, reload_n + 1, warn_n, nw))
            if refused and not warn_missing:
                upd.append("WARNLINE %s 2026-12-09T02:00:00,000 WARN  [RS] ipc.RpcExecutor: Requested soft limit %d exceeds queue hard limit/capacity %d. A region server restart is required to grow the underlying queue." % (ph, v, cap250))
            reload_n += 1
            warn_n = nw
        N = (ok.get(ph, E + 30))
        dint_kb = int(kfac * N * S / 1024)
        mem.append("MEM %s.B0 epoch=%.3f histTotal=100000000 bytesB=20000000 nmtInternalKB=%d nmtTotalKB=3000000 vmrssKB=900000" % (ph, t, nmt0))
        marks.append("MARK HOLD_ON_%s epoch=%.3f" % (ph, t + 2))
        marks.append("MARK FLOOD_START_%s epoch=%.3f" % (ph, t + 2.1))
        for s in range(0, 75):
            ts_ = t + 2 + s
            if na_window and s == 30:
                samples.append("JMX epoch=%.3f numCallsInGeneralQueue=NA queueSize=NA numActiveGeneralHandler=NA callQueueTooBig=NA numGeneralCallsDropped=NA numLifoModeSwitches=NA numOpenConnections=NA memStoreSize=NA regionCount=NA" % ts_)
                continue
            q = 0 if s < 3 else (E if s < 61 else 0)
            a = 0 if s < 3 else (active if s < 61 else 0)
            samples.append("JMX epoch=%.3f numCallsInGeneralQueue=%d queueSize=%d numActiveGeneralHandler=%d callQueueTooBig=%d numGeneralCallsDropped=0 numLifoModeSwitches=0 numOpenConnections=1 memStoreSize=0 regionCount=3" % (
                ts_, q, (q + a) * 131300, a, 0 if s < 3 else n - N))
        marks.append("MARK P_%s epoch=%.3f" % (ph, t + 42))
        mem.append("MEM %s.P epoch=%.3f histTotal=150000000 bytesB=25000000 nmtInternalKB=%d nmtTotalKB=3500000 vmrssKB=1500000" % (ph, t + 45, nmt0 + dint_kb))
        marks.append("MARK HOLD_OFF_%s epoch=%.3f" % (ph, t + 62))
        marks.append("MARK FLOOD_EXIT_%s epoch=%.3f" % (ph, t + 66))
        wr(d + "/qf-%s.out" % ph, ["QF START epoch=%.3f n=%d conns=1 valueBytes=131072 prefix=%s- hold=60 maxOutstanding=0" % (t + 2.5, n, ph),
                                   "QF HOLD epoch=%.3f t=40 sent=%d done_ok=0 rejected_tooBig=%d tooBig_bytes=0 dropped=0 other=0 pending=%d" % (t + 42, n, n - N, N),
                                   "QF FINAL epoch=%.3f t=64 sent=%d done_ok=%d rejected_tooBig=%d tooBig_bytes=%d dropped=0 other=0 pending=0" % (t + 66, n, N, n - N, tbytes)])
        t += 100
    wr(d + "/marks.txt", marks)
    wr(d + "/samples.txt", samples)
    wr(d + "/mem.txt", mem)
    wr(d + "/updates.txt", upd)


def build_cluster():
    cases = []

    def mk(name, expect, **kw):
        d = os.path.join(KA, name)
        shutil.rmtree(d, ignore_errors=True)
        for b, (ml, phs, ups) in BOOTS.items():
            bk = dict(kw)
            # per-boot overrides
            for key in ("plateau", "ok"):
                if key in bk and isinstance(bk[key], dict):
                    bk[key] = {p: v for p, v in bk[key].items() if p in phs}
            if "only_boot" in bk:
                ob = bk.pop("only_boot")
                if ob != b:
                    bk = {}
            cluster_boot(os.path.join(d, b), b, ml, phs, ups, **bk)
        cases.append((name, d, expect))

    mk("cluster-pass", "Confirmed - caps")
    mk("cluster-refute", "Refuted", plateau={"C2": 1500 if False else 750, "C2b": 750}, ok={"C2b": 780})
    mk("cluster-control", "Not confirmed", plateau={"C3": 750}, ok={"C3": 780}, only_boot="K2")
    mk("cluster-invalid", "Not confirmed", active=20, only_boot="K0")
    mk("cluster-partial", "Partial", kfac=3.5, only_boot="K3")
    mk("cluster-na", "Confirmed - caps", na_window=True)
    mk("cluster-bytecap", "Not confirmed", tbytes=5, only_boot="K1")
    mk("cluster-nowarn", "Partial", warn_missing=True, only_boot="K1")
    # marker: a missing MEM P line in C1 (failed jcmd) -> MISSING -> Not confirmed
    d = os.path.join(KA, "cluster-marker")
    shutil.rmtree(d, ignore_errors=True)
    for b, (ml, phs, ups) in BOOTS.items():
        cluster_boot(os.path.join(d, b), b, ml, phs, ups)
    p = os.path.join(d, "K0", "mem.txt")
    ln = [l for l in open(p).read().split("\n") if l and not l.startswith("MEM C1.P")]
    ln.append("MEM C1.P epoch=1.0 histTotal=NA bytesB=NA nmtInternalKB=NA nmtTotalKB=NA vmrssKB=NA")
    open(p, "w").write("\n".join(ln) + "\n")
    cases.append(("cluster-marker", d, "Not confirmed"))
    return cases


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    v = [l for l in r.stdout.split("\n") if "VERDICT:" in l]
    return (v[-1].split("VERDICT:", 1)[1].strip() if v else "NO VERDICT (rc=%d): %s" % (r.returncode, r.stdout[-300:].replace("\n", " | "))), r.stdout


def main():
    bad = 0
    os.makedirs(KA, exist_ok=True)
    for name, m, u, exp in build_unit():
        got, out = run([sys.executable, os.path.join(H, "analyze_unit.py"), m, u])
        open(os.path.join(KA, name, "analysis.txt"), "w").write(out)
        ok = got.startswith(exp)
        bad += not ok
        print("KA %s expected=%s got=%s %s" % (name, exp, got[:160], "OK" if ok else "MISMATCH"))
    for name, d, exp in build_cluster():
        got, out = run([sys.executable, os.path.join(H, "analyze_cluster.py"), d, "run"])
        open(os.path.join(d, "analysis.txt"), "w").write(out)
        ok = got.startswith(exp)
        bad += not ok
        print("KA %s expected=%s got=%s %s" % (name, exp, got[:160], "OK" if ok else "MISMATCH"))
    print("KA SUMMARY mismatches=%d" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
