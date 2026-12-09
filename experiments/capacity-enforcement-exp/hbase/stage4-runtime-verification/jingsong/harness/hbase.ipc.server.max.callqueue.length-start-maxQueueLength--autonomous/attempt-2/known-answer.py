#!/usr/bin/env python3
"""Stage-4 order 45, ATTEMPT 2: known-answer test of analyze.py (analysis-script freeze rule). Derived from attempt 1's
known-answer-v2.py. Writes hand-made inputs under <out>/ (one per verdict branch, plus the attempt-1 failure shapes),
runs analyze.py on each and checks the VERDICT prefix.
Every cluster input carries the real client line format (epoch printed as 1.79678E9 by Java's Double.toString) and a
POST-GATE HOLD line (t=90, epoch after GATE_OFF, ok = n, pending 0), which the attempt-1 frozen script read as an overshoot.
Usage: known-answer.py <out-dir>   -> one KA line per input and "KA ALL OK" / "KA FAILED"."""
import os, subprocess, sys, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
MIB = 1 << 20
ARMS = {
    "unit": [("U", "4", 4, 2, 150, 148, 0, 2147483648), ("U", "default", 20, 18, 150, 132, 0, 2147483648),
             ("U", "100", 100, 98, 150, 52, 0, 2147483648), ("C1", "100000", 100000, 150, 150, 0, 0, 2147483648),
             ("C2", "100000", 100000, 31, 150, 0, 119, 33554432)],
    "unit-ic": [("U", "4", 4, 2, 30, 28, 0, 2147483648), ("U", "default", 20, 18, 30, 12, 0, 2147483648),
                ("C1", "100000", 100000, 40, 40, 0, 0, 2147483648), ("C2", "100000", 100000, 7, 30, 0, 23, 8388608)],
}

def unit_lines(mode="unit", mod=None, place="direct"):
    """place: where the held frames sit (direct = Netty direct pool, heap = heap pool, none = invisible)."""
    out = ["O45-JVM pid=1 mode=run maxHeap=3", "+ echo O45-HOLD tag=U L=4 queueSize=999 (echoed shell line, ignored)",
           "[INFO] junk line"]
    for tag, ln, L, a, n, el, eb, cap in [("W", "10", 10, 8, 150, 142, 0, 2147483648)] + ARMS[mode]:
        frames = a * 2 * MIB
        tot = 60000 + (frames if place == "heap" else 0)
        dch = frames if place == "direct" else 0
        h = dict(tag=tag, L=ln, maxQueueLength=L, offered=n, queueSize=a + 2, execQueue=a, active=2,
                 callQueueBytes=a * 1048627, ok=0, tooBigLen=el, tooBigBytes=eb, tooBigOther=0, other=0,
                 done=n - a, pending=a, serverTooBigDelta=n - a, queueSizeAfterHisto=a + 2, activeAfterHisto=2,
                 pausesDone=0, heldTotalB=tot, heldBytesB=tot - 60000, heldCharsC=0,
                 poolChunkB=tot - 60000, poolRunB=tot - 60000, poolChunkSize=4194304, dirChunkB=dch, dirRunB=dch,
                 heldAllB=tot + dch, poolOk=1, dirPinnedB=a * 1048627, nettyGlobalDirectB=dch, floodSendMs=100,
                 sampleAfterPauseMs=5000)
        fi = dict(tag=tag, L=ln, ok=a, tooBigLen=el, tooBigBytes=eb, tooBigOther=0, other=0, done=n, pending=0,
                  pausesDone=2, queueSize=0, serverTooBigDelta=n - a, releasedTotalB=MIB, releasedBytesB=0,
                  poolChunkRelB=0, dirChunkRelB=4194304, dirPinnedRelB=0)
        c = dict(tag=tag, L=ln, serverClass="org.apache.hadoop.hbase.ipc.NettyRpcServer",
                 allocator="org.apache.hadoop.hbase.ipc.HeapByteBufAllocator", maxQueueLength=L, handlers=2,
                 maxQueueSizeInBytes=cap, offered=n)
        if mod:
            mod(tag, ln, c, h, fi)
        j = lambda d: " ".join("%s=%s" % kv for kv in d.items())
        out += ["O45-CONF " + j(c), "O45-PAUSES tag=%s L=%s active=2 queueSize=2 waitMs=100" % (tag, ln),
                "O45-HOLD " + j(h), "O45-FINAL " + j(fi) + " firstLen=org.x: Call queue is full on a, too many items "
                "queued ? firstBytes= firstOther="]
    out.append("O45-Z L=0 maxQueueLength=0 start=threw java.lang.IllegalArgumentException at "
               "java.util.concurrent.ArrayBlockingQueue.<init>(ArrayBlockingQueue.java:270)")
    return out

def write_unit(d, mods, mode="unit", place="direct"):
    """mods: dict rep -> mod function (or 'missing' / list of raw lines)."""
    for r in range(1, (3 if mode == "unit" else 1) + 1):
        m = mods.get(r)
        if m == "missing":
            continue
        os.makedirs(os.path.join(d, "rep%d" % r), exist_ok=True)
        lines = m if isinstance(m, list) else unit_lines(mode, m, place)
        open(os.path.join(d, "rep%d" % r, "lines.txt"), "w").write("\n".join(lines) + "\n")

CL = {
    "cluster": [("A", 16, 16, 640, 624, 0), ("D", 80, 80, 640, 560, 0), ("B", 320, 320, 640, 320, 0),
                ("C1", 100000, 640, 640, 0, 0), ("C2", 100000, 63, 640, 0, 577)],
    "cluster-ic": [("ICA", 16, 16, 40, 24, 0), ("ICC1", 100000, 64, 64, 0, 0), ("ICC2", 100000, 15, 40, 0, 25)],
}

def jepoch(x):
    """Java Double.toString of an epoch in seconds, e.g. 1.796775980161E9."""
    s = ("%.3f" % x).rstrip("0").rstrip(".")
    ip, _, fp = s.partition(".")
    return "%s.%s%sE%d" % (ip[0], ip[1:], fp, len(ip) - 1)

def write_cluster(d, mode="cluster", mod=None):
    for arm, L, n, N, el, eb in CL[mode]:
        p = os.path.join(d, arm)
        os.makedirs(p, exist_ok=True)
        st = dict(held=[n] * 70, active=8, dB=(n * 2 + 8) * MIB, dB2=(n * 2 + 8) * MIB, dN=8 * 1024, dN2=8 * 1024,
                  hold=dict(sent=N, ok=0, tooBigLen=el, tooBigBytes=eb, tooBigOther=0, other=0, pending=n),
                  final=dict(sent=N, ok=n, tooBigLen=el, tooBigBytes=eb, tooBigOther=0, other=0, pending=0),
                  na=False, allna=False, dropP=False, nmtNA=False, prelast=85, cmdline="-Xms6g -Xmx6g -XX:+UseParallelGC -XX:NativeMemoryTracking=summary")
        if mod:
            mod(arm, st)
        e0 = 1796775892.5
        open(os.path.join(p, "marks.txt"), "w").write("\n".join([
            "MARK B0 epoch=%.3f" % e0, "MARK GATE_ON epoch=%.3f" % (e0 + 0.01), "MARK QFILL_START epoch=%.3f" % (e0 + 0.02),
            "MARK WIN_BEGIN epoch=%.3f" % (e0 + 20), "MARK WIN_END epoch=%.3f" % (e0 + 90),
            "MARK GATE_OFF epoch=%.3f" % (e0 + 90.003), "FLOODRUN main rc=0", "MARK QFILL_EXIT epoch=notanumber"]) + "\n")
        sm = ["JMX epoch=%.3f numCallsInGeneralQueue=0 numActiveHandler=0 numActiveGeneralHandler=0 queueSize=0"
              % (e0 + 1)]
        for i, h in enumerate(st["held"]):
            if st["allna"]:
                sm.append("JMX epoch=%.3f numCallsInGeneralQueue=NA numActiveHandler=NA" % (e0 + 20.5 + i))
            else:
                sm.append("JMX epoch=%.3f numCallsInGeneralQueue=%d numActiveHandler=%d numActiveGeneralHandler=8 "
                          "queueSize=1 callQueueTooBig=0" % (e0 + 20.5 + i, h - st["active"], st["active"]))
        if st["na"]:
            sm.append("JMX epoch=%.3f numCallsInGeneralQueue=NA numActiveHandler=NA" % (e0 + 50.2))
        open(os.path.join(p, "samples.txt"), "w").write("\n".join(sm) + "\n")
        base, nb = 3 * MIB, 54772
        mem = ["MEM B0 epoch=1 histTotal=100 bytesB=%d charsC=1 nmtInternalKB=%d nmtTotalKB=1 vmrssKB=1" % (base, nb)]
        if not st["dropP"]:
            mem.append("MEM P epoch=2 histTotal=100 bytesB=%d charsC=1 nmtInternalKB=%s nmtTotalKB=1 vmrssKB=1" % (
                base + st["dB"], "NA" if st["nmtNA"] else nb + st["dN"]))
        mem.append("MEM P2 epoch=3 histTotal=100 bytesB=%d charsC=1 nmtInternalKB=%d nmtTotalKB=1 vmrssKB=1" % (
            base + st["dB2"], nb + st["dN2"]))
        mem.append("MEM DRAIN epoch=4 histTotal=100 bytesB=%d charsC=1 nmtInternalKB=%d nmtTotalKB=1 vmrssKB=1" % (base, nb))
        open(os.path.join(p, "mem.txt"), "w").write("\n".join(mem) + "\n")
        j = lambda dd: " ".join("%s=%s" % kv for kv in dd.items())
        c0 = e0 + 2.6   # the client's own t0 starts ~2.6 s after the shell's (JVM start, location, Put building)
        fl = ["FLOOD location x", "FLOOD START epoch=%s n=%d" % (jepoch(c0), N),
              "FLOOD SENT epoch=%s t=0 " % jepoch(c0 + 0.3) + j(st["hold"])]
        for t in range(5, st["prelast"] + 1, 5):
            fl.append("FLOOD HOLD epoch=%s t=%d " % (jepoch(c0 + t), t) + j(st["hold"]))
        fl.append("FLOOD HOLD epoch=%s t=90 " % jepoch(c0 + 90) + j(st["final"]))   # post-gate line
        fl += ["FLOOD HOLD_END epoch=%s" % jepoch(c0 + 90), "FLOOD FINAL epoch=%s t=95 " % jepoch(c0 + 92) + j(st["final"])]
        open(os.path.join(p, "flood-main.out"), "w").write("\n".join(fl) + "\n")
        open(os.path.join(p, "flood-warm1.out"), "w").write("FLOOD FINAL epoch=1 t=1 sent=20 ok=20 tooBigLen=0 pending=0\n")
        open(os.path.join(p, "flood-warm2.out"), "w").write("FLOOD FINAL epoch=1 t=1 sent=3 ok=3 tooBigLen=0 pending=0\n")
        open(os.path.join(p, "rs-scheduler.txt"), "w").write(
            "2026 INFO Using FifoRpcScheduler as user call queue; handlerCount=8; maxQueueLength=%d\n" % L)
        open(os.path.join(p, "rs-rpcserver.txt"), "w").write(
            "Creating org.apache.hadoop.hbase.ipc.NettyRpcServer hosting x\n"
            "Using org.apache.hadoop.hbase.ipc.HeapByteBufAllocator for buffer allocation\n")
        open(os.path.join(p, "rs-cmdline.txt"), "w").write(st["cmdline"] + "\n")

def main(out):
    shutil.rmtree(out, ignore_errors=True)
    cases = []
    # ---------------------------------------------------------------- unit
    def mk(name, mods, expect, mode="unit", place="direct"):
        d = os.path.join(out, "%s-%s" % (mode, name)); write_unit(d, mods, mode, place); cases.append((mode, d, expect))
    mk("pass-direct", {}, "Confirmed — caps")
    mk("pass-heap", {}, "Confirmed — caps", place="heap")
    mk("pass-mixed", {2: None}, "Confirmed — caps", place="direct")
    write_unit(os.path.join(out, "unit-pass-mixed"), {}, "unit", "direct")
    for r in (2,):   # rep 2 with every frame on the heap pool
        open(os.path.join(out, "unit-pass-mixed", "rep%d" % r, "lines.txt"), "w").write("\n".join(unit_lines("unit", None, "heap")) + "\n")
    mk("attempt1-invisible", {}, "Not confirmed (a control failed", place="none")   # attempt-1 D1 shape: ~0 MiB everywhere
    def over(tag, ln, c, h, fi):
        if (tag, ln) == ("U", "4"):
            h.update(queueSize=5, queueSizeAfterHisto=5, execQueue=3, pending=3, tooBigLen=147, done=147)
            fi.update(ok=3, tooBigLen=147)
    mk("overshoot", {2: over}, "Refuted (the cap overshoots")
    def flat(tag, ln, c, h, fi):
        h["heldAllB"] = 300 * MIB
    mk("memflat", {1: flat, 2: flat, 3: flat}, "Refuted for memory")
    def flatlow(tag, ln, c, h, fi):
        h["heldAllB"] = 20 * MIB
    mk("memflat-c1low", {1: flatlow, 2: flatlow, 3: flatlow}, "Not confirmed (a control failed")
    def miss(tag, ln, c, h, fi):
        if (tag, ln) == ("U", "100"):
            h["heldAllB"] = 450 * MIB   # above 4 x 98 + 12.4
    mk("membandmiss", {1: miss, 2: miss, 3: miss}, "Partial — caps")
    def ctl(tag, ln, c, h, fi):
        if tag == "C2":
            h.update(queueSize=40, queueSizeAfterHisto=40, execQueue=38, pending=38, tooBigBytes=112, done=112)
            fi.update(ok=38, tooBigBytes=112)
    mk("controlmiss", {3: ctl}, "Not confirmed (a control failed")
    def bad(tag, ln, c, h, fi):
        if (tag, ln) == ("U", "default"):
            h["heldAllB"] = "abc"
    mk("malformed", {1: bad}, "Not confirmed (invalid setup)")
    def poolfail(tag, ln, c, h, fi):
        if (tag, ln) == ("U", "100"):
            h.update(poolOk=0, dirChunkB=0, heldAllB=h["heldTotalB"])
    mk("poolfail", {2: poolfail}, "Not confirmed (invalid setup)")
    mk("missingrep", {3: "missing"}, "Not confirmed (invalid setup)")
    def under(tag, ln, c, h, fi):
        if (tag, ln) == ("U", "100"):
            h.update(queueSize=90, queueSizeAfterHisto=90, execQueue=88, pending=88, tooBigLen=62, done=62)
            fi.update(ok=88, tooBigLen=62)
    mk("countsoff", {1: under}, "Not confirmed (counts differ")
    zl = [l for l in unit_lines() if not l.startswith("O45-Z")] + ["O45-Z L=0 maxQueueLength=0 start=started"]
    mk("line63", {1: zl}, "Partial — caps")
    mk("pass", {}, "Confirmed — caps", mode="unit-ic")
    mk("overshoot", {1: over}, "Refuted (the cap overshoots", mode="unit-ic")
    # ---------------------------------------------------------------- cluster
    def mkc(name, mod, expect, mode="cluster"):
        d = os.path.join(out, "%s-%s" % (mode, name)); write_cluster(d, mode, mod); cases.append((mode, d, expect))
    def na(arm, st):
        st["na"] = True
    mkc("pass", na, "Confirmed — caps")   # one NA sample + post-gate t=90 line (attempt-1 D2 shape) in every arm
    def direct(arm, st):   # frames placed in the direct pool: d[B small, NMT Internal carries them
        st["dN"] = st["dN2"] = (st["dB"] // MIB - 8) * 1024 + 8 * 1024
        st["dB"] = st["dB2"] = 8 * MIB
    mkc("pass-direct", direct, "Confirmed — caps")
    def cov(arm, st):
        if arm == "A":
            st["held"][30] = 17
    mkc("overshoot", cov, "Refuted (the cap overshoots")
    def cok(arm, st):   # a pre-gate client line shows a completed put while gated (bypass)
        if arm == "D":
            st["hold"].update(ok=1, pending=79)
    mkc("client-bypass", cok, "Refuted (the cap overshoots")
    def cflat(arm, st):
        st["dB"] = st["dB2"] = 1290 * MIB
    mkc("memflat", cflat, "Refuted for memory")
    def cctl(arm, st):
        if arm == "C1":
            st["dB"] = st["dB2"] = 300 * MIB
    mkc("controlmiss", cctl, "Not confirmed (a control failed")
    def cmiss(arm, st):
        if arm == "D":
            st["dB"] = 400 * MIB   # above 4 x 80 + 36
    mkc("membandmiss", cmiss, "Partial — caps")
    def cmal(arm, st):
        if arm == "B":
            st["dropP"] = True
    mkc("malformed", cmal, "Not confirmed (invalid setup)")
    def cnmtna(arm, st):
        if arm == "A":
            st["nmtNA"] = True
    mkc("nmt-na", cnmtna, "Not confirmed (invalid setup)")
    def callna(arm, st):
        if arm == "C2":
            st["allna"] = True
    mkc("jmx-all-na", callna, "Not confirmed (invalid setup)")
    def clate(arm, st):   # no pre-gate client line in the late window (client printed nothing after t=40)
        if arm == "B":
            st["prelast"] = 40
    mkc("no-late-pregate-line", clate, "Not confirmed (invalid setup)")
    def cnonmt(arm, st):
        if arm == "C1":
            st["cmdline"] = "-Xms6g -Xmx6g -XX:+UseParallelGC"
    mkc("no-nmt-flag", cnonmt, "Not confirmed (invalid setup)")
    mkc("pass", na, "Confirmed — caps", mode="cluster-ic")
    def icmiss(arm, st):
        if arm == "ICC2":
            st["held"] = [15] * 35 + [16] * 35
    mkc("controlmiss", icmiss, "Not confirmed (a control failed", mode="cluster-ic")
    allok = True
    for mode, d, expect in cases:
        r = subprocess.run([sys.executable, os.path.join(HERE, "analyze.py"), mode, d], capture_output=True, text=True)
        v = [l for l in r.stdout.splitlines() if l.startswith("VERDICT")]
        got = v[-1] if v else "NO VERDICT: " + r.stderr[-300:]
        ok = got.split(": ", 1)[-1].startswith(expect)
        allok &= ok
        print("KA %-34s expect=[%s] got=[%s] %s" % (os.path.basename(d), expect, got[:170], "OK" if ok else "FAIL"))
    print("KA ALL OK" if allok else "KA FAILED")
    return 0 if allok else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "known-answer")))
