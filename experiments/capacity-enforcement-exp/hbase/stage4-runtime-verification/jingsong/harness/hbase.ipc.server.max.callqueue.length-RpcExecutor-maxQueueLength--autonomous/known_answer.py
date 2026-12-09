#!/usr/bin/env python3
"""Stage-4 o53: build hand-made known-answer inputs for analyze_unit.py and analyze_cluster.py, one per verdict branch,
run both scripts on them and compare the verdict with the expected one. Usage:
  known_answer.py <harness-dir> <real-unit-instcheck-dir>
Writes <harness-dir>/known-answer/<case>/..., prints 'KA <case> expected=<..> got=<..> OK|MISMATCH' and a summary.
The unit inputs are edits of the REAL pre-freeze instcheck lines (S = 64 KiB); the cluster inputs are synthetic boot
directories in the format cluster-run.sh writes (checked against the real instcheck run separately)."""
import os
import re
import shutil
import subprocess
import sys

HD, UREAL = sys.argv[1], sys.argv[2]
KA = os.path.join(HD, "known-answer")
MIB = 1 << 20
V = 524288
out = []


def w(p, lines):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))


def verdict(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    v = [l for l in r.stdout.splitlines() if "VERDICT:" in l]
    return v[-1].split("VERDICT:")[1].strip() if v else "NO VERDICT (rc=%d %s)" % (r.returncode, r.stderr[-200:])


def unit_case(name, expect, edit):
    d = os.path.join(KA, "unit-" + name)
    shutil.rmtree(d, ignore_errors=True)
    lines = [l.rstrip("\n") for l in open(os.path.join(UREAL, "lines.txt"))]
    warns = [l.rstrip("\n") for l in open(os.path.join(UREAL, "warn-lines.txt"))]
    lines, warns = edit(lines, warns)
    w(os.path.join(d, "lines.txt"), lines)
    w(os.path.join(d, "warn-lines.txt"), warns)
    got = verdict([sys.executable, os.path.join(HD, "analyze_unit.py"), d])
    out.append((("unit-" + name), expect, got, got.startswith(expect)))


def sub(lines, pred, a, b):
    return [re.sub(a, b, l) if pred(l) else l for l in lines]


# ---------------- unit
unit_case("pass", "Confirmed - caps", lambda L, W: (L, W))
unit_case("refute-sweep5", "Refuted", lambda L, W: (sub(L, lambda l: l.startswith("O53-ARM arm=sweep5 "), r"qsize=5 ", "qsize=6 ")
                                                     and sub(sub(L, lambda l: l.startswith("O53-ARM arm=sweep5 "), r"qsize=5 ", "qsize=6 "),
                                                             lambda l: l.startswith("O53-ARM arm=sweep5 "), r"accepted=5 ", "accepted=6 "), W))
unit_case("refute-resize", "Refuted", lambda L, W: (sub(L, lambda l: "arm=R5 step=r300" in l, r" soft=200 ", " soft=300 "), W))
unit_case("partial-dheap", "Partial", lambda L, W: (sub(L, lambda l: l.startswith("O53-ARM arm=sweep250 "), r"dHeap=\d+", "dHeap=%d" % int(1.5 * 250 * 65536)), W))
unit_case("partial-conc", "Partial", lambda L, W: (sub(L, lambda l: l.startswith("O53-RACE arm=conc rep=1 "), r"qsize=5 ", "qsize=25 "), W))
unit_case("partial-nowarn", "Partial", lambda L, W: (L, []))
unit_case("marker", "Not confirmed", lambda L, W: (
    ["INFO echoed: O53-ARM arm=sweep5 qsize=999 accepted=999", "O53-ARMgarbage arm=sweep5 qsize=999"]
    + sub(L, lambda l: l.startswith("O53-ARM arm=control "), r"dHeap=\d+", "dHeap=NA"), W))
unit_case("missing", "Not confirmed", lambda L, W: ([], W))
unit_case("void", "Not confirmed", lambda L, W: (sub(L, lambda l: l.startswith("O53-ARM "), r"dHeap=\d+", "dHeap=1000"), W))

# ---------------- cluster (synthetic)
PH = {  # phase: (boot, plateau, W, b2, kind, bytes per held call factor, update)
    "Munset": ("K0", 100, 200, True, "main", None), "M50": ("K1", 50, 200, True, "main", None),
    "O1": ("K1", 50, 500, True, "main", None), "O2": ("K1", 200, 500, True, "online", 200),
    "O3": ("K1", 200, 500, True, "online", 400), "M250": ("K2", 250, 400, True, "main", None),
    "M1000": ("K3", 1000, 1600, True, "main", None), "C2": ("K3", 290, 300, False, "c2", None),
    "C1": ("K4", 245, 1600, True, "bytecap", None),
}
BOOTL = {"K0": 100, "K1": 50, "K2": 250, "K3": 1000, "K4": 1000}


def cluster_set(name, expect, mod=lambda p: p, bootmod=None, extra=None):
    base = os.path.join(KA, "cluster-" + name)
    shutil.rmtree(base, ignore_errors=True)
    files = {}
    t = 1796780000.0
    for b, ml in BOOTL.items():
        files[(b, "rs-instantiated.txt")] = ["2026-12-09T03:00:00,000 INFO  [main] ipc.RpcExecutor: Instantiated default.FPBQ.Fifo with queueClass=class java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=%d, handlerCount=10" % ml]
        files[(b, "rs-allocator.txt")] = ["2026-12-09T03:00:00,000 INFO  [main] ipc.NettyRpcServer: Using org.apache.hbase.thirdparty.io.netty.buffer.UnpooledByteBufAllocator for buffer allocation"]
        for f in ("marks.txt", "samples.txt", "mem.txt", "updates.txt"):
            files[(b, f)] = []
    reload = {b: 1 for b in BOOTL}
    for ph, (b, plat, W, b2, kind, upd) in PH.items():
        p = mod({"ph": ph, "plat": plat, "active": 10, "ok": plat + 10, "W": W, "b2": b2, "kind": kind,
                 "factor": 2.05, "na": False, "bytesrej": 0, "nomemP": False, "rise": None})
        if upd is not None:
            warn = upd > 250
            files[(b, "updates.txt")].append("UPDATE %s value=%d reloadLinesBefore=%d reloadLinesAfter=%d warnLinesBefore=0 warnLinesAfter=%d" % (
                ph, upd, reload[b], reload[b] + 1, 1 if warn else 0))
            if warn:
                files[(b, "updates.txt")].append("WARNLINE %s 2026-12-09T03:00:00,000 WARN  [RpcServer.default.FPBQ.Fifo.handler=1] ipc.RpcExecutor: Requested soft limit %d exceeds queue hard limit/capacity 250. A region server restart is required to grow the underlying queue." % (ph, upd))
            reload[b] += 1
        held = p["plat"] + 10
        dm = int(p["factor"] * held * V)
        files[(b, "mem.txt")].append("MEM %s.B0 epoch=%.3f histTotal=200000000 bytesB=50000000 nmtInternalKB=31000 nmtTotalKB=5000000 vmrssKB=900000" % (ph, t))
        if not p["nomemP"]:
            files[(b, "mem.txt")].append("MEM %s.P epoch=%.3f histTotal=%d bytesB=%d nmtInternalKB=%d nmtTotalKB=5000000 vmrssKB=900000" % (
                ph, t + 45, 200000000 + 6 * MIB, 50000000 + 5 * MIB, 31000 + (dm - 5 * MIB) // 1024))
        files[(b, "marks.txt")] += ["MARK HOLD_ON_%s epoch=%.3f" % (ph, t + 4), "MARK FLOOD_START_%s epoch=%.3f" % (ph, t + 5),
                                    "MARK P_%s epoch=%.3f" % (ph, t + 45), "MARK HOLD_OFF_%s epoch=%.3f" % (ph, t + 65)]
        for s in range(0, 75):
            e = t + 5 + s
            q = 0 if s < 2 else p["plat"]
            if p["na"] and s == 30:
                files[(b, "samples.txt")].append("JMX epoch=%.3f numCallsInGeneralQueue=NA queueSize=NA numActiveGeneralHandler=NA callQueueTooBig=NA numGeneralCallsDropped=NA numLifoModeSwitches=NA numOpenConnections=NA nettyDirectMemoryUsage=NA memStoreSize=NA regionCount=NA" % e)
                continue
            files[(b, "samples.txt")].append("JMX epoch=%.3f numCallsInGeneralQueue=%d queueSize=%d numActiveGeneralHandler=%d callQueueTooBig=%d numGeneralCallsDropped=0 numLifoModeSwitches=0 numOpenConnections=1 nettyDirectMemoryUsage=0 memStoreSize=0 regionCount=3" % (
                e, q, (q + 10) * 524450, p["active"] if s >= 2 else 0, 100))
        files[(b, "samples.txt")].append("JMX-echo epoch=%.3f numCallsInGeneralQueue=99999" % (t + 30))
        sent = W * (2 if b2 else 1)
        ok = p["ok"]
        rej = sent - ok
        if kind == "bytecap":
            tb = rej
        else:
            tb = p["bytesrej"]
        if kind == "c2":
            rej, tb = sent - ok, 0
        r0 = (W - ok) if b2 else rej
        rise = p["rise"] if p["rise"] is not None else W
        qf = ["QF START epoch=%.3f n=%d conns=1 valueBytes=524288 prefix=%s- hold=60 maxOutstanding=0 burst2At=%d" % (t + 5, W, ph, 20 if b2 else 0),
              "QF SENT epoch=%.3f t=0 sent=%d done_ok=0 rejected_tooBig=0 tooBig_bytes=0 dropped=0 other=0 pending=%d" % (t + 6, W, W)]
        if b2:
            qf.append("QF HOLD epoch=%.3f t=20 sent=%d done_ok=0 rejected_tooBig=%d tooBig_bytes=%d dropped=0 other=0 pending=%d" % (t + 25, W, r0, tb if kind == "bytecap" else 0, ok))
            qf.append("QF BURST2_BEFORE epoch=%.3f t=20 sent=%d done_ok=0 rejected_tooBig=%d tooBig_bytes=0 dropped=0 other=0 pending=%d" % (t + 25, W, r0, ok))
            qf.append("QF BURST2_SENT epoch=%.3f t=20 sent=%d done_ok=0 rejected_tooBig=%d tooBig_bytes=0 dropped=0 other=0 pending=%d" % (t + 25, sent, r0, sent - r0))
            qf.append("QF HOLD epoch=%.3f t=40 sent=%d done_ok=0 rejected_tooBig=%d tooBig_bytes=0 dropped=0 other=0 pending=%d" % (t + 45, sent, r0 + rise, ok))
        qf.append("QF FINAL epoch=%.3f t=70 sent=%d done_ok=%d rejected_tooBig=%d tooBig_bytes=%d dropped=0 other=0 pending=0" % (t + 75, sent, ok, rej, tb))
        files[(b, "qf-%s.out" % ph)] = qf
        t += 200
    if extra:
        extra(files)
    for (b, f), lines in files.items():
        if bootmod and bootmod(b, f) == "drop":
            continue
        w(os.path.join(base, b, f), lines)
    got = verdict([sys.executable, os.path.join(HD, "analyze_cluster.py"), base, "run"])
    out.append(("cluster-" + name, expect, got, got.startswith(expect)))


def m(ph, **kw):
    def f(p):
        if p["ph"] == ph:
            p.update(kw)
        return p
    return f


cluster_set("pass", "Confirmed - caps")
cluster_set("na-sample", "Confirmed - caps", lambda p: (p.update(na=True) or p) if p["ph"] == "M250" else p)
cluster_set("refute-M50", "Refuted", m("M50", plat=60, ok=70))
cluster_set("refute-O3", "Refuted", m("O3", plat=250, ok=260))
cluster_set("refute-flat", "Refuted", lambda p: (p.update(factor=0.05) or p) if p["ph"] != "C2" else p)
cluster_set("control-C2", "Not confirmed", m("C2", plat=300, ok=300))
cluster_set("control-C1", "Not confirmed", m("C1", plat=1000, ok=1010))
cluster_set("invalid-active", "Not confirmed", m("M250", active=9))
cluster_set("bytecap-M1000", "Not confirmed", m("M1000", bytesrej=5))
cluster_set("notreached-M250", "Not confirmed", m("M250", plat=200, ok=800))
cluster_set("missing-memP", "Not confirmed", m("C1", nomemP=True))
cluster_set("partial-memory", "Partial", m("M250", factor=3.5))
cluster_set("partial-O2-notreloaded", "Partial", m("O2", plat=50, ok=60, factor=2.4))
cluster_set("partial-nowarn", "Partial", extra=lambda F: F.__setitem__(("K1", "updates.txt"),
            [l.replace("warnLinesAfter=1", "warnLinesAfter=0") for l in F[("K1", "updates.txt")] if not l.startswith("WARNLINE")]))
cluster_set("missing-boot", "Not confirmed", bootmod=lambda b, f: "drop" if b == "K2" else None)

for name, exp, got, ok in out:
    print("KA %s expected=%s got=%s %s" % (name, exp, got, "OK" if ok else "MISMATCH"))
print("KA SUMMARY %d inputs, %d mismatches" % (len(out), sum(1 for x in out if not x[3])))
