#!/usr/bin/env python3
"""Stage-4 o54, unit tier (B2 as amended A3, 2026-12-08): apply the frozen bands to the probe's O54- lines.
Usage: analyze_unit.py <dir> [run|instcheck]
<dir> holds lines-TestO54CallQueueLength.txt, warn-lines.txt and the surefire report
org.apache.hadoop.hbase.ipc.TestO54CallQueueLength.txt. Prints one CHECK line per band and a final VERDICT line.
Bands (A3): counts exact as B2f; heap delta (jcmd GC.class_histogram Total, live) within +-16 MiB (filed tolerance) of
queueLen x 1,048,656 B (byte[1 MiB] 1,048,592 + FatCall 40 + LinkedBlockingQueue$Node 24); drained readings within
+-16 MiB of their baseline; race queueLen in [50, 57] in every repeat; exactly one hard-limit WARN (value 400, cap 250).
Verdict mapping (A3): Not confirmed (invalid) if the surefire counts / O54-END / any expected line is missing or a 1 MiB
row with >= 50 accepted calls shows < 50 % of its payload retained (test bug, B2g last row); Refuted - does not cap if a
count exceeds its limit, the hard-limit guard fails (step d), an online lower/raise is not applied (RESIZE 20/240, step
e), the race exceeds 57, or a heap delta exceeds queueLen x 1,048,656 B + 16 MiB; Partial - caps on any other miss
(eviction on lowering, step f, a lower-side heap/drain miss, WARN count); Confirmed - caps if every band holds."""
import re, sys, os

MIB = 1 << 20
SC = 1048656          # retained heap per queued 1 MiB FatCall (A3)
TOL = 16 * MIB        # filed tolerance (B2f), also the drain-control tolerance (B2h)
WARN = "Requested soft limit 400 exceeds queue hard limit/capacity 250"

def kv(line):
    return dict(re.findall(r"(\w+)=(-?\d+)", line))

def main():
    d = sys.argv[1]; mode = sys.argv[2] if len(sys.argv) > 2 else "run"
    res = []   # (name, ok, cls, note) cls in claim|guard|side|valid|heapup|harness
    def chk(name, ok, cls, note):
        res.append((name, bool(ok), cls, note))
        print("CHECK %-28s %-4s [%s] %s" % (name, "PASS" if ok else "FAIL", cls, note))
    try:
        lines = [l.rstrip("\n") for l in open(os.path.join(d, "lines-TestO54CallQueueLength.txt"))]
    except OSError:
        lines = []
    lines = [l for l in lines if l.startswith("O54-")]
    try:
        warn = sum(1 for l in open(os.path.join(d, "warn-lines.txt")) if WARN in l)
    except OSError:
        warn = -1
    try:
        rep = open(os.path.join(d, "org.apache.hadoop.hbase.ipc.TestO54CallQueueLength.txt")).read()
        m = re.search(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)", rep)
        sf = tuple(int(x) for x in m.groups()) if m else None
    except OSError:
        sf = None
    chk("surefire", sf is not None and sf[0] == 1 and sf[1] == 0 and sf[2] == 0 and sf[3] == 0, "valid", "counts=%s" % (sf,))
    chk("end-line", any(l.startswith("O54-END ") for l in lines), "valid", "O54-END present")

    def first(prefix):
        for l in lines:
            if l.startswith(prefix + " ") or l == prefix:
                return kv(l)
        return None

    def heap(name, r, qlen, cls_extra=""):
        if r is None:
            chk(name + ".heap", False, "valid", "line missing"); return
        h = int(r["heapDeltaB"]); exp = qlen * SC
        if qlen >= 50 and h < 0.5 * exp:
            chk(name + ".heap", False, "harness", "heapDeltaB=%d < 50%% of %d (payload not retained)" % (h, exp)); return
        if h > exp + TOL:
            chk(name + ".heap", False, "heapup", "heapDeltaB=%d > %d + 16 MiB" % (h, exp)); return
        chk(name + ".heap", abs(h - exp) <= TOL, "side", "heapDeltaB=%d expected %d +- 16 MiB (%.2f MiB vs %.2f)" % (h, exp, h / MIB, exp / MIB))

    s1 = first("O54-S1")
    if s1 is None:
        chk("S1", False, "valid", "line missing")
    else:
        chk("S1", s1.get("numCallQueues") == "3" and s1.get("currentQueueLimit") == "100" and s1.get("queueHardLimit") == "250",
            "side", "numCallQueues=%s currentQueueLimit=%s queueHardLimit=%s (pred 3/100/250)" % (s1.get("numCallQueues"), s1.get("currentQueueLimit"), s1.get("queueHardLimit")))

    s2vals = [(3, 10)] if mode == "instcheck" else [(5, 400), (100, 400), (300, 400)]
    for l0, n in s2vals:
        r = first("O54-S2 L0=%d" % l0)
        dd = first("O54-S2D L0=%d" % l0)
        if r is None or dd is None:
            chk("S2.L%d" % l0, False, "valid", "line missing"); continue
        a, q, hl = int(r["accepted"]), int(r["queueLen"]), int(r["queueHardLimit"])
        exp = min(n, l0)
        if a > l0 or q > l0:
            chk("S2.L%d.count" % l0, False, "claim", "accepted=%d queueLen=%d > L0=%d" % (a, q, l0))
        else:
            chk("S2.L%d.count" % l0, a == exp and q == exp and hl == max(l0, 250) and int(r["firstFalseAt"]) == (l0 + 1 if n > l0 else -1),
                "side", "accepted=%d queueLen=%d hard=%d firstFalseAt=%s (pred %d/%d/%d/%d)" % (a, q, hl, r["firstFalseAt"], exp, exp, max(l0, 250), l0 + 1 if n > l0 else -1))
        heap("S2.L%d" % l0, r, q)
        chk("S2.L%d.drain" % l0, int(dd["queueLen"]) == 0 and abs(int(dd["drainDeltaB"])) <= TOL, "side",
            "queueLen=%s drainDeltaB=%s (|.| <= 16 MiB)" % (dd["queueLen"], dd["drainDeltaB"]))

    resizes = [kv(l) for l in lines if l.startswith("O54-RESIZE ")]
    rset = [(re.search(r"set=(\S+)", l).group(1), kv(l)) for l in lines if l.startswith("O54-RESIZE ")]
    if mode == "instcheck":
        ok = len(rset) == 1 and rset[0][0] == "400" and rset[0][1]["currentQueueLimit"] == "3"
        chk("IC.resize400", ok, "guard", "resizes=%s (pred set=400 -> limit stays 3)" % [(s, k.get("currentQueueLimit")) for s, k in rset])
    else:
        exp_res = [("20", "20"), ("400", "20"), ("240", "240"), ("unset", "240"), ("0", "0")]
        got = [(s, k.get("currentQueueLimit")) for s, k in rset]
        if len(got) != 5:
            chk("S3.resize", False, "valid", "resize lines %s" % got)
        else:
            chk("S3.resize20", got[0] == exp_res[0], "claim", "set 20 -> limit %s" % got[0][1])
            chk("S3.resize400", got[1] == exp_res[1], "guard", "set 400 -> limit %s (pred stays 20)" % got[1][1])
            chk("S3.resize240", got[2] == exp_res[2], "claim", "set 240 -> limit %s" % got[2][1])
            chk("S3.f.unset", got[3] == exp_res[3], "side", "unset -> limit %s (pred stays 240)" % got[3][1])
            chk("S3.resize0", got[4] == exp_res[4], "claim", "set 0 -> limit %s" % got[4][1])
        pred = {"a": (100, 100), "b": (0, 100), "c": (20, 20), "d": (0, 20), "e": (220, 240), "g": (0, 0)}
        lim = {"a": 100, "b": 20, "c": 20, "d": 20, "e": 240, "g": 0}
        for st in "abcdeg":
            r = first("O54-S3 step=%s" % st)
            if r is None:
                chk("S3.%s" % st, False, "valid", "line missing"); continue
            a, q = int(r["accepted"]), int(r["queueLen"])
            pa, pq = pred[st]
            if st == "b" and q < 100 and a == 0:
                chk("S3.b.count", False, "side", "queueLen=%d < 100 after lowering (eviction; trace wrong, claim holds)" % q)
            elif st == "e" and a < pa:
                chk("S3.e.count", False, "claim", "accepted=%d < 220 (online raise not applied)" % a)
            elif a > pa or (q > lim[st] and st != "b") or (st == "b" and q > 100):
                chk("S3.%s.count" % st, False, "claim" if st != "d" else "guard", "accepted=%d queueLen=%d (pred %d/%d)" % (a, q, pa, pq))
            else:
                chk("S3.%s.count" % st, a == pa and q == pq, "side", "accepted=%d queueLen=%d (pred %d/%d)" % (a, q, pa, pq))
            heap("S3.%s" % st, r, q)
        f = first("O54-S3 step=f")
        chk("S3.f.line", f is not None and f.get("currentQueueLimit") == "240", "side", "step f %s" % f)

    reps = [kv(l) for l in lines if l.startswith("O54-S4 rep=")]
    nrep = 2 if mode == "instcheck" else 20
    if len(reps) != nrep:
        chk("S4", False, "valid", "repeats=%d (pred %d)" % (len(reps), nrep))
    else:
        ql = [int(r["queueLen"]) for r in reps]
        if max(ql) > 57:
            chk("S4.race", False, "claim", "queueLens=%s max %d > 57" % (ql, max(ql)))
        else:
            chk("S4.race", min(ql) >= 50, "side", "queueLens=%s in [50, 57]" % ql)
    chk("WARN400", warn == 1, "side", "hard-limit WARN lines=%d (pred 1)" % warn)

    fails = [r for r in res if not r[1]]
    cls = set(r[2] for r in fails)
    if "valid" in cls or "harness" in cls:
        v = "Not confirmed (invalid run: %s)" % ",".join(r[0] for r in fails if r[2] in ("valid", "harness"))
    elif cls & {"claim", "guard", "heapup"}:
        v = "Refuted - does not cap (%s)" % ",".join(r[0] for r in fails if r[2] in ("claim", "guard", "heapup"))
    elif fails:
        v = "Partial - caps (%s)" % ",".join(r[0] for r in fails)
    else:
        v = "Confirmed - caps"
    print("SUMMARY checks=%d pass=%d fail=%d" % (len(res), len(res) - len(fails), len(fails)))
    print("VERDICT unit %s" % v)

if __name__ == "__main__":
    main()
