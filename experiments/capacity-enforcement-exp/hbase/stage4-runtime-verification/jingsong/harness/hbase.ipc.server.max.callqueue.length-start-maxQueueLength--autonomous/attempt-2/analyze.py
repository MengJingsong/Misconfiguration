#!/usr/bin/env python3
"""Stage-4 order 45, ATTEMPT 2 analysis script (part of attempt-2-design.md; frozen with it, before any attempt-2 reading).
Derived from attempt 1's analyze-v2.py. Changes from attempt 1 (each tied to an attempt-1 defect):
  * unit memory reading = heldAllB = histogram Total delta + Netty direct-pool chunk-bytes delta of the server channel
    allocator (heap AND direct together; attempt-1 defect D1). Validity also needs poolOk=1 (the pool reader worked).
  * cluster memory reading = d[B (live histogram) + d NMT Internal committed (heap AND direct together).
  * cluster client reading = the last "FLOOD HOLD" line whose epoch is BEFORE the WIN_END mark (written immediately
    before the gate file is removed, so before GATE_OFF) and at least 30 s after WIN_BEGIN (attempt-1 defect D2: the
    frozen script read the client's t=90 line, printed 2.5-2.6 s after gate-off). The client's own t= label is not used.
  * modes unit-ic / cluster-ic apply the same checks and bands to the pre-freeze instrument check (smaller N).
Bands, counts and the verdict mapping are otherwise attempt 1's.

Usage:  analyze.py unit <unit-dir>          (<unit-dir>/rep1/lines.txt, rep2/..., rep3/...)
        analyze.py unit-ic <ic-dir>         (<ic-dir>/rep1/lines.txt)
        analyze.py cluster <cluster-out>    (<cluster-out>/<arm>/{marks.txt,samples.txt,mem.txt,flood-main.out,
                                             flood-warm1.out,flood-warm2.out,rs-scheduler.txt,rs-rpcserver.txt,rs-cmdline.txt})
        analyze.py cluster-ic <ic-out>      (arms ICA, ICC1, ICC2)
Prints one PASS/FAIL/RECORDED line per check and a final "VERDICT <tier>: <row>" line.
Only lines that START with the instrument prefix (O45-, FLOOD, MARK, JMX, MEM) are read; anything else is ignored.
"""
import os, re, sys, statistics

MIB = 1 << 20
KV = re.compile(r"(\w+)=(\S+)")

def kv(line, stop=None):
    if stop and stop in line:
        line = line.split(stop, 1)[0]
    return dict(KV.findall(line))

def num(d, k):
    """int/float of d[k] (accepts 1.796E9 style); None if absent or malformed."""
    try:
        v = d[k]
        return float(v) if ("." in v or "e" in v.lower()) else int(v)
    except Exception:
        return None

class Report:
    def __init__(self):
        self.fails = []   # (kind, name)
        self.lines = []
    def check(self, ok, kind, name, detail):
        self.lines.append("%s %-50s kind=%-10s %s" % ("PASS" if ok else "FAIL", name, kind, detail))
        if not ok:
            self.fails.append((kind, name))
        return ok
    def rec(self, name, detail):
        self.lines.append("RECORDED %s: %s" % (name, detail))
    def has(self, *kinds):
        return any(k in kinds for k, _ in self.fails)

# --------------------------------------------------------------------------------------------------------------- unit
# (tag, L name, effective L, admitted echoes a, offered N, expected tooBigLen, expected tooBigBytes, maxQueueSizeInBytes)
UNIT = {
    "unit": dict(reps=3, arms=[
        ("U", "4", 4, 2, 150, 148, 0, 2147483648),
        ("U", "default", 20, 18, 150, 132, 0, 2147483648),
        ("U", "100", 100, 98, 150, 52, 0, 2147483648),
        ("C1", "100000", 100000, 150, 150, 0, 0, 2147483648),
        ("C2", "100000", 100000, 31, 150, 0, 119, 33554432)],
        capped=[("U", "4"), ("U", "default"), ("U", "100")]),
    "unit-ic": dict(reps=1, arms=[
        ("U", "4", 4, 2, 30, 28, 0, 2147483648),
        ("U", "default", 20, 18, 30, 12, 0, 2147483648),
        ("C1", "100000", 100000, 40, 40, 0, 0, 2147483648),
        ("C2", "100000", 100000, 7, 30, 0, 23, 8388608)],
        capped=[("U", "4"), ("U", "default")]),
}

def unit_band(a):
    """Held request memory, heap + Netty direct pool (heldAllB), MiB, for a admitted 1 MiB echoes."""
    return (1.0 * a - 10.0, 4.0 * a + 12.0 + 0.004 * a)

def parse_unit_rep(path):
    arms, z = {}, None
    with open(path, errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line.startswith("O45-"):
                continue
            head = line.split(" ", 1)[0]
            d = kv(line, stop=" firstLen=")
            if head == "O45-Z":
                z = line
                continue
            if head not in ("O45-CONF", "O45-PAUSES", "O45-HOLD", "O45-FINAL"):
                continue
            key = (d.get("tag"), d.get("L"))
            arms.setdefault(key, {})[head[4:]] = d
    return arms, z

def analyze_unit(udir, mode):
    spec = UNIT[mode]
    R = Report()
    reps = []
    for r in range(1, spec["reps"] + 1):
        p = os.path.join(udir, "rep%d" % r, "lines.txt")
        if not os.path.exists(p):
            R.check(False, "validity", "rep%d lines.txt present" % r, p)
            continue
        reps.append((r, parse_unit_rep(p)))
    held = {}  # key -> list of MiB per rep
    for r, (arms, z) in reps:
        for tag, lname, L, a, n, eLen, eBytes, cap in spec["arms"]:
            key = (tag, lname)
            nm = "r%d %s L=%s" % (r, tag, lname)
            g = arms.get(key, {})
            c, pz, h, fi = g.get("CONF"), g.get("PAUSES"), g.get("HOLD"), g.get("FINAL")
            if not (c and pz and h and fi):
                R.check(False, "validity", nm + " lines present", "CONF/PAUSES/HOLD/FINAL=%s" % [bool(x) for x in (c, pz, h, fi)])
                continue
            vals = {k: num(h, k) for k in ("queueSize", "execQueue", "active", "ok", "tooBigLen", "tooBigBytes",
                                           "tooBigOther", "other", "pending", "queueSizeAfterHisto",
                                           "activeAfterHisto", "pausesDone", "heldAllB", "poolOk", "offered")}
            fv = {k: num(fi, k) for k in ("ok", "tooBigLen", "tooBigBytes", "tooBigOther", "other", "pending",
                                          "pausesDone")}
            if any(v is None for v in list(vals.values()) + list(fv.values())) or num(c, "maxQueueLength") is None:
                R.check(False, "validity", nm + " readings parse", "malformed value in HOLD/FINAL/CONF")
                continue
            okv = (c.get("serverClass", "").endswith(".NettyRpcServer")
                   and c.get("allocator", "").endswith(".HeapByteBufAllocator")
                   and num(c, "maxQueueLength") == L and num(c, "maxQueueSizeInBytes") == cap
                   and vals["offered"] == n and vals["poolOk"] == 1
                   and num(pz, "active") == 2 and vals["activeAfterHisto"] == 2 and vals["pausesDone"] == 0
                   and vals["queueSizeAfterHisto"] == vals["queueSize"] and fv["pending"] == 0
                   and fv["pausesDone"] == 2)
            R.check(okv, "validity", nm + " setup", "server=%s alloc=%s maxQueueLength=%s cap=%s offered=%s poolOk=%s "
                    "pauses=%s/%s qsAfterHisto=%s pausesDone(hold/final)=%s/%s finalPending=%s" % (
                        c.get("serverClass", "?").split(".")[-1], c.get("allocator", "?").split(".")[-1],
                        c.get("maxQueueLength"), c.get("maxQueueSizeInBytes"), vals["offered"], vals["poolOk"],
                        pz.get("active"), vals["activeAfterHisto"], vals["queueSizeAfterHisto"], vals["pausesDone"],
                        fv["pausesDone"], fv["pending"]))
            control = tag in ("C1", "C2")
            kind = "control" if control else "count"
            if not control:
                R.check(vals["queueSize"] <= L and vals["pending"] <= L - 2 and vals["ok"] == 0, "overshoot",
                        nm + " no overshoot", "queueSize=%d<=%d pending=%d<=%d okWhilePaused=%d" % (
                            vals["queueSize"], L, vals["pending"], L - 2, vals["ok"]))
            exp = dict(queueSize=a + 2, execQueue=a, active=2, ok=0, tooBigLen=eLen, tooBigBytes=eBytes,
                       tooBigOther=0, other=0, pending=a)
            got = {k: vals[k] for k in exp}
            R.check(got == exp, kind, nm + " counts at HOLD", "got=%s exp=%s" % (got, exp))
            fexp = dict(ok=a, tooBigLen=eLen, tooBigBytes=eBytes, tooBigOther=0, other=0)
            fgot = {k: fv[k] for k in fexp}
            R.check(fgot == fexp, kind, nm + " counts at FINAL", "got=%s exp=%s" % (fgot, fexp))
            held.setdefault(key, []).append(vals["heldAllB"] / MIB)
            R.rec(nm + " other readings", "heldTotalB=%s dirChunkB=%s dirRunB=%s dirPinnedB=%s nettyGlobalDirectB=%s "
                  "poolChunkB=%s poolRunB=%s heldBytesB=%s heldCharsC=%s callQueueBytes=%s serverTooBigDelta(hold/final)=%s/%s "
                  "releasedTotalB=%s dirChunkRelB=%s" % (
                      h.get("heldTotalB"), h.get("dirChunkB"), h.get("dirRunB"), h.get("dirPinnedB"),
                      h.get("nettyGlobalDirectB"), h.get("poolChunkB"), h.get("poolRunB"), h.get("heldBytesB"),
                      h.get("heldCharsC"), h.get("callQueueBytes"), h.get("serverTooBigDelta"),
                      fi.get("serverTooBigDelta"), fi.get("releasedTotalB"), fi.get("dirChunkRelB")))
        R.check(z is not None and "start=threw java.lang.IllegalArgumentException" in z, "line63",
                "r%d Z L=0 start() throws IllegalArgumentException" % r, (z or "missing")[:200])
    med = {}
    for tag, lname, L, a, n, eLen, eBytes, cap in spec["arms"]:
        key = (tag, lname)
        v = held.get(key, [])
        if len(v) != spec["reps"]:
            R.check(False, "validity", "%s L=%s all reps" % key, "n=%d need %d" % (len(v), spec["reps"]))
            continue
        m = statistics.median(v)
        med[key] = m
        lo, hi = unit_band(a)
        kind = {"C1": "instrument", "C2": "control"}.get(tag, "memory")
        R.check(lo <= m <= hi, kind, "%s L=%s held heap+direct (median)" % key,
                "median=%.2f MiB reps=%s band=[%.2f,%.2f] MiB a=%d; %.3f MiB/admitted call" % (
                    m, ["%.2f" % x for x in v], lo, hi, a, m / a))
    seqk = spec["capped"] + [("C1", "100000")]
    if all(k in med for k in seqk):
        seq = [med[k] for k in seqk]
        R.check(all(seq[i] < seq[i + 1] for i in range(len(seq) - 1)), "memory", "held memory monotonic in L",
                "%s: %s MiB" % ([k[1] for k in seqk], ["%.1f" % x for x in seq]))
        flat = med[("U", "4")] >= 0.5 * med[("C1", "100000")]
        R.check(not flat, "memflat", "L=4 held memory below half of uncapped",
                "L=4 %.1f MiB vs uncapped %.1f MiB" % (med[("U", "4")], med[("C1", "100000")]))
    return R, verdict("unit", R)

# ------------------------------------------------------------------------------------------------------------ cluster
# arm -> (effective L, held n (lo, hi), offered N, expected tooBigLen, expected tooBigBytes (None = N - n), role)
CLUSTER = {
    "cluster": dict(arms=[
        ("A", 16, (16, 16), 640, 624, 0, "capped"),
        ("D", 80, (80, 80), 640, 560, 0, "capped"),
        ("B", 320, (320, 320), 640, 320, 0, "capped"),
        ("C1", 100000, (640, 640), 640, 0, 0, "C1"),
        ("C2", 100000, (62, 63), 640, 0, None, "C2")]),
    "cluster-ic": dict(arms=[
        ("ICA", 16, (16, 16), 40, 24, 0, "capped"),
        ("ICC1", 100000, (64, 64), 64, 0, 0, "C1"),
        ("ICC2", 100000, (14, 15), 40, 0, None, "C2")]),
}
LATE = 30.0   # the client line used must be at least this many seconds after WIN_BEGIN

def cl_band(n):
    """Held request memory on the RS, d[B + d NMT Internal (heap + direct), MiB, for n held 1 MiB puts (8 running)."""
    return (1.0 * n - 4.0, 4.0 * n + 36.0)

def read_prefixed(path, prefix):
    out = []
    if not os.path.exists(path):
        return out
    with open(path, errors="replace") as f:
        for line in f:
            if line.startswith(prefix):
                out.append(line.rstrip("\n"))
    return out

def memval(d):
    """bytes of [B + NMT Internal committed (KB -> B); None if either is missing/malformed."""
    b, k = num(d, "bytesB"), num(d, "nmtInternalKB")
    if b is None or k is None:
        return None
    return b + 1024 * k

def analyze_cluster(cdir, mode):
    spec = CLUSTER[mode]
    R = Report()
    dP = {}
    roles = {}
    for arm, L, (nlo, nhi), N, eLen, eBytes, role in spec["arms"]:
        roles[role if role != "capped" else arm] = arm
        d = os.path.join(cdir, arm)
        control = role in ("C1", "C2")
        kind = "control" if control else "count"
        marks = {}
        for m in read_prefixed(os.path.join(d, "marks.txt"), "MARK "):
            p = m.split()
            e = num(kv(m), "epoch")
            if len(p) >= 2 and e is not None:
                marks[p[1]] = e
        need = ["B0", "QFILL_START", "WIN_BEGIN", "WIN_END", "GATE_OFF"]
        if not all(k in marks for k in need):
            R.check(False, "validity", arm + " marks present", "have=%s" % sorted(marks))
            continue
        sched = " ".join(read_prefixed(os.path.join(d, "rs-scheduler.txt"), ""))
        rpcs = " ".join(read_prefixed(os.path.join(d, "rs-rpcserver.txt"), ""))
        cmd = " ".join(read_prefixed(os.path.join(d, "rs-cmdline.txt"), ""))
        w1 = read_prefixed(os.path.join(d, "flood-warm1.out"), "FLOOD FINAL")
        w2 = read_prefixed(os.path.join(d, "flood-warm2.out"), "FLOOD FINAL")
        warm = bool(w1) and " ok=20 " in w1[-1] and bool(w2) and " ok=3 " in w2[-1]
        valid = (("handlerCount=8; maxQueueLength=%d" % L) in sched and "NettyRpcServer" in rpcs
                 and "HeapByteBufAllocator for buffer allocation" in rpcs and "-Xmx6g" in cmd
                 and "UseParallelGC" in cmd and "NativeMemoryTracking=summary" in cmd and warm)
        R.check(valid, "validity", "%s config (L=%d, Netty heap, 8 handlers, 6g, NMT)" % (arm, L),
                "sched=[%s] warm=%s" % (sched[-60:], warm))
        samples = []
        for s in read_prefixed(os.path.join(d, "samples.txt"), "JMX "):
            k = kv(s)
            e, a, q = num(k, "epoch"), num(k, "numActiveHandler"), num(k, "numCallsInGeneralQueue")
            if e is None or a is None or q is None:
                continue   # NA / malformed sample (failed JMX read): skipped
            samples.append((e, a, q))
        win = [(a, q) for e, a, q in samples if marks["WIN_BEGIN"] <= e <= marks["WIN_END"]]
        span = [(a + q) for e, a, q in samples if marks["QFILL_START"] <= e <= marks["GATE_OFF"]]
        if len(win) < 10:
            R.check(False, "validity", arm + " JMX window samples", "n=%d (<10)" % len(win))
            continue
        R.check(all(a == 8 for a, q in win), "validity", arm + " handlers held (numActiveHandler=8)",
                "n=%d values=%s" % (len(win), sorted(set(a for a, q in win))))
        heldv = sorted(set(a + q for a, q in win))
        if not control:
            R.check(max(span) <= L, "overshoot", arm + " no overshoot (JMX max held <= L)",
                    "max over gate=%s L=%d" % (max(span), L))
        R.check(all(nlo <= x <= nhi for x in heldv), kind, "%s JMX held calls in window" % arm,
                "values=%s exp=[%d,%d]" % (heldv, nlo, nhi))
        n = heldv[-1]
        holds = read_prefixed(os.path.join(d, "flood-main.out"), "FLOOD HOLD ")
        fins = read_prefixed(os.path.join(d, "flood-main.out"), "FLOOD FINAL")
        if not holds or not fins:
            R.check(False, "validity", arm + " flood lines present", "hold=%d final=%d" % (len(holds), len(fins)))
            continue
        gated = [h for h in holds if num(kv(h), "epoch") is not None and num(kv(h), "epoch") < marks["WIN_END"]]
        if not gated or num(kv(gated[-1]), "epoch") < marks["WIN_BEGIN"] + LATE:
            R.check(False, "validity", arm + " client HOLD line before gate-off, late in window",
                    "none (pre-gate lines=%d, last epoch=%s, need >= WIN_BEGIN+%.0f=%.3f)" % (
                        len(gated), kv(gated[-1]).get("epoch") if gated else None, LATE, marks["WIN_BEGIN"] + LATE))
            continue
        hk, fk = kv(gated[-1]), kv(fins[-1])
        hv = {k: num(hk, k) for k in ("ok", "tooBigLen", "tooBigBytes", "tooBigOther", "other", "pending", "sent")}
        fv = {k: num(fk, k) for k in ("ok", "tooBigLen", "tooBigBytes", "tooBigOther", "other", "pending")}
        if any(v is None for v in list(hv.values()) + list(fv.values())):
            R.check(False, "validity", arm + " flood lines parse", "malformed")
            continue
        R.check(hv["sent"] == N, "validity", arm + " client offered N", "sent=%s N=%d" % (hv["sent"], N))
        sel = "t=%s epoch=%s (WIN_END-%.2f s; GATE_OFF %.3f)" % (hk.get("t"), hk.get("epoch"),
                                                                  marks["WIN_END"] - num(hk, "epoch"), marks["GATE_OFF"])
        if not control:
            R.check(hv["ok"] == 0 and hv["pending"] <= L, "overshoot", arm + " client: no put done/pending > L while gated",
                    "ok=%d pending=%d L=%d [%s]" % (hv["ok"], hv["pending"], L, sel))
        eb = (N - n) if eBytes is None else eBytes
        exp = dict(ok=0, tooBigLen=eLen, tooBigBytes=eb, tooBigOther=0, other=0, pending=n)
        got = {k: hv[k] for k in exp}
        R.check(got == exp, kind, "%s client at last pre-gate HOLD line" % arm, "got=%s exp=%s [%s]" % (got, exp, sel))
        fexp = dict(ok=n, tooBigLen=eLen, tooBigBytes=eb, tooBigOther=0, other=0, pending=0)
        fgot = {k: fv[k] for k in fexp}
        R.check(fgot == fexp, kind, arm + " client FINAL", "got=%s exp=%s" % (fgot, fexp))
        mem = {}
        for m in read_prefixed(os.path.join(d, "mem.txt"), "MEM "):
            p = m.split()
            if len(p) >= 2:
                mem[p[1]] = kv(m)
        b0 = memval(mem.get("B0", {}))
        lo, hi = cl_band(n)
        mk = {"C1": "instrument", "C2": "control"}.get(role, "memory")
        for lab in ("P", "P2"):
            v = memval(mem.get(lab, {}))
            if b0 is None or v is None:
                R.check(False, "validity", "%s MEM %s present" % (arm, lab), "B0=%s %s=%s" % (b0, lab, v))
                continue
            dm = (v - b0) / MIB
            if lab == "P":
                dP[arm] = dm
            db = (num(mem[lab], "bytesB") - num(mem["B0"], "bytesB")) / MIB
            dn = (num(mem[lab], "nmtInternalKB") - num(mem["B0"], "nmtInternalKB")) / 1024.0
            R.check(lo <= dm <= hi, mk, "%s d([B+NMT Internal)(%s)" % (arm, lab),
                    "d=%.2f MiB (d[B %.2f + dNMT %.2f) band=[%.1f,%.1f] n=%d; %.3f MiB/held call" % (
                        dm, db, dn, lo, hi, n, dm / max(n, 1)))
        dr = memval(mem.get("DRAIN", {}))
        R.rec(arm + " other readings", "d(DRAIN)=%s MiB histTotal(B0,P,P2,DRAIN)=%s bytesB=%s nmtInternalKB=%s vmrssKB=%s" % (
            "%.2f" % ((dr - b0) / MIB) if (dr is not None and b0 is not None) else "NA",
            [mem.get(l, {}).get("histTotal") for l in ("B0", "P", "P2", "DRAIN")],
            [mem.get(l, {}).get("bytesB") for l in ("B0", "P", "P2", "DRAIN")],
            [mem.get(l, {}).get("nmtInternalKB") for l in ("B0", "P", "P2", "DRAIN")],
            [mem.get(l, {}).get("vmrssKB") for l in ("B0", "P", "P2", "DRAIN")]))
    capped = [a for a, L, nn, N, el, eb, role in spec["arms"] if role == "capped"]
    c1 = roles.get("C1")
    if c1 and all(k in dP for k in capped + [c1]):
        seq = [dP[k] for k in capped + [c1]]
        R.check(all(seq[i] < seq[i + 1] for i in range(len(seq) - 1)), "memory", "d(P) monotonic in L",
                "%s: %s MiB" % (capped + [c1], ["%.1f" % x for x in seq]))
        R.check(not (dP[capped[0]] >= 0.5 * dP[c1]), "memflat", "%s d(P) below half of %s" % (capped[0], c1),
                "%s %.1f vs %s %.1f MiB" % (capped[0], dP[capped[0]], c1, dP[c1]))
    return R, verdict("cluster", R)

def verdict(tier, R):
    f = [n for _, n in R.fails]
    if R.has("validity"):
        v = "Not confirmed (invalid setup)"
    elif R.has("overshoot"):
        v = "Refuted (the cap overshoots: more calls held than L)"
    elif R.has("memflat") and not R.has("instrument"):
        # flat memory while the uncapped control C1 shows the workload pins memory (B2g/B3g "refuted for memory")
        v = "Refuted for memory (count capped, memory does not follow L)"
    elif R.has("control", "instrument", "memflat"):
        v = "Not confirmed (a control failed: workload or instrument)"
    elif R.has("count"):
        v = "Not confirmed (counts differ from the prediction without overshoot)"
    elif R.has("memory", "line63"):
        v = "Partial — caps (does not settle)"
    else:
        v = "Confirmed — caps"
    return "VERDICT %s: %s  (fails: %s)" % (tier, v, ", ".join(f) if f else "none")

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("unit", "unit-ic", "cluster", "cluster-ic"):
        print(__doc__)
        sys.exit(2)
    m = sys.argv[1]
    R, v = (analyze_unit if m.startswith("unit") else analyze_cluster)(sys.argv[2], m)
    for l in R.lines:
        print(l)
    print(v)
