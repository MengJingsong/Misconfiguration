#!/usr/bin/env python3
"""Stage-4 order 45: known-answer test of analyze-v2.py (written 2026-12-08 after the cluster readings; = known-answer.py
with a post-gate HOLD line, epoch after GATE_OFF, added to every cluster input). Original doc:
known-answer test of analyze.py (analysis-script freeze rule, 2026-12-08).
Writes hand-made inputs under <out>/ (one per verdict branch), runs analyze.py on each and checks the VERDICT prefix.
Usage: known-answer.py <out-dir>   -> prints one KA line per input and "KA ALL OK" / "KA FAILED"."""
import os, subprocess, sys, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
MIB = 1 << 20
ARMS = [("U", "4", 4, 2, 148, 0, 2147483648), ("U", "default", 20, 18, 132, 0, 2147483648),
        ("U", "100", 100, 98, 52, 0, 2147483648), ("C1", "100000", 100000, 150, 0, 0, 2147483648),
        ("C2", "100000", 100000, 31, 0, 119, 33554432)]

def unit_lines(mod=None):
    """mod(tag, lname, fields_dict) may edit HOLD/FINAL fields; returns list of lines."""
    out = ["O45-JVM pid=1 mode=run maxHeap=3", "+ echo O45-HOLD tag=U L=4 queueSize=999 (echoed shell line, ignored)",
           "[INFO] junk line"]
    for tag, ln, L, a, el, eb, cap in [("W", "10", 10, 8, 142, 0, 2147483648)] + ARMS:
        h = dict(tag=tag, L=ln, maxQueueLength=L, offered=150, queueSize=a + 2, execQueue=a, active=2,
                 callQueueBytes=a * 1048600, ok=0, tooBigLen=el, tooBigBytes=eb, tooBigOther=0, other=0,
                 done=150 - a, pending=a, serverTooBigDelta=150 - a, queueSizeAfterHisto=a + 2, activeAfterHisto=2,
                 pausesDone=0, heldTotalB=a * 2 * MIB + MIB, heldBytesB=a * 2 * MIB, heldCharsC=0,
                 poolChunkB=a * 2 * MIB, poolRunB=a * 2 * MIB, poolChunkSize=4194304, floodSendMs=100,
                 sampleAfterPauseMs=5000)
        fi = dict(tag=tag, L=ln, ok=a, tooBigLen=el, tooBigBytes=eb, tooBigOther=0, other=0, done=150, pending=0,
                  pausesDone=2, queueSize=0, serverTooBigDelta=150 - a, releasedTotalB=MIB, releasedBytesB=0,
                  poolChunkRelB=0)
        c = dict(tag=tag, L=ln, serverClass="org.apache.hadoop.hbase.ipc.NettyRpcServer",
                 allocator="org.apache.hadoop.hbase.ipc.HeapByteBufAllocator", maxQueueLength=L, handlers=2,
                 maxQueueSizeInBytes=cap, offered=150)
        if mod:
            mod(tag, ln, c, h, fi)
        j = lambda d: " ".join("%s=%s" % kv for kv in d.items())
        out += ["O45-CONF " + j(c), "O45-PAUSES tag=%s L=%s active=2 queueSize=2 waitMs=100" % (tag, ln),
                "O45-HOLD " + j(h), "O45-FINAL " + j(fi) + " firstLen=org.x: Call queue is full on a, too many items "
                "queued ? firstBytes= firstOther="]
    out.append("O45-Z L=0 maxQueueLength=0 start=threw java.lang.IllegalArgumentException at "
               "java.util.concurrent.ArrayBlockingQueue.<init>(ArrayBlockingQueue.java:270)")
    return out

def write_unit(d, mods):
    """mods: dict rep -> mod function (or 'missing' / list of raw lines)."""
    for r in (1, 2, 3):
        m = mods.get(r)
        if m == "missing":
            continue
        os.makedirs(os.path.join(d, "rep%d" % r), exist_ok=True)
        lines = m if isinstance(m, list) else unit_lines(m)
        open(os.path.join(d, "rep%d" % r, "lines.txt"), "w").write("\n".join(lines) + "\n")

CL = [("A", 16, 16, 624, 0), ("D", 80, 80, 560, 0), ("B", 320, 320, 320, 0), ("C1", 100000, 640, 0, 0),
      ("C2", 100000, 63, 0, 577)]

def write_cluster(d, mod=None):
    for arm, L, n, el, eb in CL:
        p = os.path.join(d, arm)
        os.makedirs(p, exist_ok=True)
        st = dict(held=[n] * 70, active=8, dB=(n * 2 + 8) * MIB, dB2=(n * 2 + 8) * MIB, hold=dict(ok=0,
                  tooBigLen=el, tooBigBytes=eb, tooBigOther=0, other=0, pending=n), final=dict(ok=n, tooBigLen=el,
                  tooBigBytes=eb, tooBigOther=0, other=0, pending=0), na=False, dropP=False)
        if mod:
            mod(arm, st)
        e0 = 1000.0
        open(os.path.join(p, "marks.txt"), "w").write("\n".join([
            "MARK B0 epoch=%.3f" % e0, "MARK GATE_ON epoch=%.3f" % (e0 + 1), "MARK QFILL_START epoch=%.3f" % (e0 + 2),
            "MARK WIN_BEGIN epoch=%.3f" % (e0 + 22), "MARK WIN_END epoch=%.3f" % (e0 + 92),
            "MARK GATE_OFF epoch=%.3f" % (e0 + 92.1), "QFILLRUN main rc=0", "MARK QFILL_EXIT epoch=notanumber"]) + "\n")
        sm = ["JMX epoch=%.3f numCallsInGeneralQueue=0 numActiveHandler=0 numActiveGeneralHandler=0 queueSize=0"
              % (e0 + 3)]
        for i, h in enumerate(st["held"]):
            sm.append("JMX epoch=%.3f numCallsInGeneralQueue=%d numActiveHandler=%d numActiveGeneralHandler=8 "
                      "queueSize=1 callQueueTooBig=0" % (e0 + 22.5 + i, h - st["active"], st["active"]))
        if st["na"]:
            sm.append("JMX epoch=%.3f numCallsInGeneralQueue=NA numActiveHandler=NA" % (e0 + 50.2))
        open(os.path.join(p, "samples.txt"), "w").write("\n".join(sm) + "\n")
        base = 50 * MIB
        mem = ["MEM B0 epoch=1 histTotal=100 bytesB=%d charsC=1" % base]
        if not st["dropP"]:
            mem.append("MEM P epoch=2 histTotal=100 bytesB=%d charsC=1" % (base + st["dB"]))
        mem.append("MEM P2 epoch=3 histTotal=100 bytesB=%d charsC=1" % (base + st["dB2"]))
        mem.append("MEM DRAIN epoch=4 histTotal=100 bytesB=%d charsC=1" % base)
        open(os.path.join(p, "mem.txt"), "w").write("\n".join(mem) + "\n")
        j = lambda dd: " ".join("%s=%s" % kv for kv in dd.items())
        open(os.path.join(p, "flood-main.out"), "w").write("\n".join([
            "FLOOD location x", "FLOOD SENT epoch=1 t=0 sent=640 " + j(st["hold"]),
            "FLOOD HOLD epoch=1090.000 t=85 sent=640 " + j(st["hold"]),
            "FLOOD HOLD epoch=1094.600 t=90 sent=640 " + j(st["final"]), "FLOOD HOLD_END epoch=1094.7",
            "FLOOD FINAL epoch=4 t=95 sent=640 " + j(st["final"])]) + "\n")
        open(os.path.join(p, "flood-warm1.out"), "w").write("FLOOD FINAL epoch=1 t=1 sent=20 ok=20 tooBigLen=0 pending=0\n")
        open(os.path.join(p, "flood-warm2.out"), "w").write("FLOOD FINAL epoch=1 t=1 sent=3 ok=3 tooBigLen=0 pending=0\n")
        open(os.path.join(p, "rs-scheduler.txt"), "w").write(
            "2026 INFO Using FifoRpcScheduler as user call queue; handlerCount=8; maxQueueLength=%d\n" % L)
        open(os.path.join(p, "rs-rpcserver.txt"), "w").write(
            "Creating org.apache.hadoop.hbase.ipc.NettyRpcServer hosting x\n"
            "Using org.apache.hadoop.hbase.ipc.HeapByteBufAllocator for buffer allocation\n")
        open(os.path.join(p, "rs-cmdline.txt"), "w").write("-Xms6g -Xmx6g -XX:+UseParallelGC\n")

def main(out):
    shutil.rmtree(out, ignore_errors=True)
    cases = []
    # ---- unit
    def mk(name, mods, expect):
        d = os.path.join(out, "unit-" + name); write_unit(d, mods); cases.append(("unit", d, expect))
    mk("pass", {}, "Confirmed — caps")
    def over(tag, ln, c, h, fi):
        if (tag, ln) == ("U", "4"):
            h.update(queueSize=5, queueSizeAfterHisto=5, execQueue=3, pending=3, tooBigLen=147, done=147)
            fi.update(ok=3, tooBigLen=147)
    mk("overshoot", {2: over}, "Refuted (the cap overshoots")
    def flat(tag, ln, c, h, fi):
        h["heldTotalB"] = 300 * MIB
    mk("memflat", {1: flat, 2: flat, 3: flat}, "Refuted for memory")
    def miss(tag, ln, c, h, fi):
        if (tag, ln) == ("U", "100"):
            h["heldTotalB"] = 450 * MIB   # above 4 x 98 + 12.4
    def flatlow(tag, ln, c, h, fi):
        h["heldTotalB"] = 20 * MIB
    mk("memflat-c1low", {1: flatlow, 2: flatlow, 3: flatlow}, "Not confirmed (a control failed")
    mk("membandmiss", {1: miss, 2: miss, 3: miss}, "Partial — caps")
    def ctl(tag, ln, c, h, fi):
        if tag == "C2":
            h.update(queueSize=40, queueSizeAfterHisto=40, execQueue=38, pending=38, tooBigBytes=112, done=112)
            fi.update(ok=38, tooBigBytes=112)
    mk("controlmiss", {3: ctl}, "Not confirmed (a control failed")
    def bad(tag, ln, c, h, fi):
        if (tag, ln) == ("U", "default"):
            h["heldTotalB"] = "abc"
    mk("malformed", {1: bad}, "Not confirmed (invalid setup)")
    mk("missingrep", {3: "missing"}, "Not confirmed (invalid setup)")
    def under(tag, ln, c, h, fi):
        if (tag, ln) == ("U", "100"):
            h.update(queueSize=90, queueSizeAfterHisto=90, execQueue=88, pending=88, tooBigLen=62, done=62)
            fi.update(ok=88, tooBigLen=62)
    mk("countsoff", {1: under}, "Not confirmed (counts differ")
    zl = [l for l in unit_lines() if not l.startswith("O45-Z")] + ["O45-Z L=0 maxQueueLength=0 start=started"]
    mk("line63", {1: zl}, "Partial — caps")
    # ---- cluster
    def mkc(name, mod, expect):
        d = os.path.join(out, "cluster-" + name); write_cluster(d, mod); cases.append(("cluster", d, expect))
    def na(arm, st):
        st["na"] = True
    mkc("pass", na, "Confirmed — caps")
    def cov(arm, st):
        if arm == "A":
            st["held"][30] = 17
    mkc("overshoot", cov, "Refuted (the cap overshoots")
    def cflat(arm, st):
        st["dB"] = st["dB2"] = 1290 * MIB
    mkc("memflat", cflat, "Refuted for memory")
    def cctl(arm, st):
        if arm == "C1":
            st["dB"] = st["dB2"] = 300 * MIB
    mkc("controlmiss", cctl, "Not confirmed (a control failed")
    def cmiss(arm, st):
        if arm == "D":
            st["dB"] = 400 * MIB   # above 4 x 80 + 28
    mkc("membandmiss", cmiss, "Partial — caps")
    def cmal(arm, st):
        if arm == "B":
            st["dropP"] = True
    mkc("malformed", cmal, "Not confirmed (invalid setup)")
    allok = True
    for tier, d, expect in cases:
        r = subprocess.run([sys.executable, os.path.join(HERE, "analyze-v2.py"), tier, d], capture_output=True, text=True)
        v = [l for l in r.stdout.splitlines() if l.startswith("VERDICT")]
        got = v[-1] if v else "NO VERDICT: " + r.stderr[-300:]
        ok = got.split(": ", 1)[-1].startswith(expect)
        allok &= ok
        print("KA %-28s expect=[%s] got=[%s] %s" % (os.path.basename(d), expect, got[:160], "OK" if ok else "FAIL"))
    print("KA ALL OK" if allok else "KA FAILED")
    return 0 if allok else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "known-answer")))
