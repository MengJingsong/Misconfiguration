#!/usr/bin/env python3
"""Stage-4 order 45 analysis script, VERSION 2 (written 2026-12-08 AFTER the cluster readings; the frozen analyze.py
is kept and its output reported beside this one; owner call). Only change: the cluster client reading is the last
"FLOOD HOLD" line printed BEFORE the GATE_OFF mark (epoch), as amendment A5 intends ("while the gate is closed");
the frozen script took the last HOLD line, which the client prints at its own t=90, about 2.6 s after the shell
removed the gate (the client's t0 starts after JVM start-up and Put building). Bands, counts and mapping unchanged.

Usage:  analyze.py unit <unit-dir>        (<unit-dir>/rep1/lines.txt, rep2/lines.txt, rep3/lines.txt)
        analyze.py cluster <cluster-out>  (<cluster-out>/<arm>/{marks.txt,samples.txt,mem.txt,flood-main.out,
                                           flood-warm1.out,flood-warm2.out,rs-scheduler.txt,rs-rpcserver.txt,rs-cmdline.txt})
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
    """int/float of d[k]; None if absent or malformed."""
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
        self.lines.append("%s %-46s kind=%-10s %s" % ("PASS" if ok else "FAIL", name, kind, detail))
        if not ok:
            self.fails.append((kind, name))
        return ok
    def rec(self, name, detail):
        self.lines.append("RECORDED %s: %s" % (name, detail))
    def has(self, *kinds):
        return any(k in kinds for k, _ in self.fails)

# --------------------------------------------------------------------------------------------------------------- unit
# arm key -> (tag, L name, effective L, admitted echoes a, expected tooBigLen, expected tooBigBytes, maxQueueSizeInBytes)
UNIT_ARMS = [
    ("U", "4", 4, 2, 148, 0, 2147483648),
    ("U", "default", 20, 18, 132, 0, 2147483648),
    ("U", "100", 100, 98, 52, 0, 2147483648),
    ("C1", "100000", 100000, 150, 0, 0, 2147483648),
    ("C2", "100000", 100000, 31, 0, 119, 33554432),
]
CAPPED = [("U", "4"), ("U", "default"), ("U", "100")]

def unit_band(a):
    """A3: held live heap (histogram Total, hold - base) in MiB for a admitted 1 MiB echoes."""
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

def analyze_unit(udir):
    R = Report()
    reps = []
    for r in (1, 2, 3):
        p = os.path.join(udir, "rep%d" % r, "lines.txt")
        if not os.path.exists(p):
            R.check(False, "validity", "rep%d lines.txt present" % r, p)
            continue
        reps.append((r, parse_unit_rep(p)))
    held = {}  # key -> list of MiB per rep
    for r, (arms, z) in reps:
        for tag, lname, L, a, eLen, eBytes, cap in UNIT_ARMS:
            key = (tag, lname)
            nm = "r%d %s L=%s" % (r, tag, lname)
            g = arms.get(key, {})
            c, pz, h, fi = g.get("CONF"), g.get("PAUSES"), g.get("HOLD"), g.get("FINAL")
            if not (c and pz and h and fi):
                R.check(False, "validity", nm + " lines present", "CONF/PAUSES/HOLD/FINAL=%s" % [bool(x) for x in (c, pz, h, fi)])
                continue
            vals = {k: num(h, k) for k in ("queueSize", "execQueue", "active", "ok", "tooBigLen", "tooBigBytes",
                                           "tooBigOther", "other", "pending", "queueSizeAfterHisto",
                                           "activeAfterHisto", "pausesDone", "heldTotalB")}
            fv = {k: num(fi, k) for k in ("ok", "tooBigLen", "tooBigBytes", "tooBigOther", "other", "pending",
                                          "pausesDone")}
            if any(v is None for v in list(vals.values()) + list(fv.values())) or num(c, "maxQueueLength") is None:
                R.check(False, "validity", nm + " readings parse", "malformed value in HOLD/FINAL/CONF")
                continue
            okv = (c.get("serverClass", "").endswith(".NettyRpcServer")
                   and c.get("allocator", "").endswith(".HeapByteBufAllocator")
                   and num(c, "maxQueueLength") == L and num(c, "maxQueueSizeInBytes") == cap
                   and num(pz, "active") == 2 and vals["activeAfterHisto"] == 2 and vals["pausesDone"] == 0
                   and vals["queueSizeAfterHisto"] == vals["queueSize"] and fv["pending"] == 0
                   and fv["pausesDone"] == 2)
            R.check(okv, "validity", nm + " setup", "server=%s alloc=%s maxQueueLength=%s cap=%s pauses=%s/%s "
                    "qsAfterHisto=%s pausesDone(hold/final)=%s/%s finalPending=%s" % (
                        c.get("serverClass", "?").split(".")[-1], c.get("allocator", "?").split(".")[-1],
                        c.get("maxQueueLength"), c.get("maxQueueSizeInBytes"), pz.get("active"),
                        vals["activeAfterHisto"], vals["queueSizeAfterHisto"], vals["pausesDone"], fv["pausesDone"],
                        fv["pending"]))
            control = tag in ("C1", "C2")
            kind = "control" if control else "count"
            # overshoot / bypass (capped arms only): more held than L, or an echo completed while both pauses run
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
            held.setdefault(key, []).append(vals["heldTotalB"] / MIB)
            R.rec(nm + " other readings", "callQueueBytes=%s serverTooBigDelta(hold/final)=%s/%s heldBytesB=%s "
                  "heldCharsC=%s poolChunkB=%s poolRunB=%s poolChunkSize=%s releasedTotalB=%s" % (
                      h.get("callQueueBytes"), h.get("serverTooBigDelta"), fi.get("serverTooBigDelta"),
                      h.get("heldBytesB"), h.get("heldCharsC"), h.get("poolChunkB"), h.get("poolRunB"),
                      h.get("poolChunkSize"), fi.get("releasedTotalB")))
        R.check(z is not None and "start=threw java.lang.IllegalArgumentException" in z, "line63",
                "r%d Z L=0 start() throws IllegalArgumentException" % r, (z or "missing")[:200])
    med = {}
    for tag, lname, L, a, eLen, eBytes, cap in UNIT_ARMS:
        key = (tag, lname)
        v = held.get(key, [])
        if len(v) != 3:
            R.check(False, "validity", "%s L=%s three reps" % key, "n=%d" % len(v))
            continue
        m = statistics.median(v)
        med[key] = m
        lo, hi = unit_band(a)
        kind = {"C1": "instrument", "C2": "control"}.get(tag, "memory")
        R.check(lo <= m <= hi, kind, "%s L=%s held live heap (median)" % key,
                "median=%.2f MiB reps=%s band=[%.2f,%.2f] MiB a=%d; %.3f MiB/admitted call" % (
                    m, ["%.2f" % x for x in v], lo, hi, a, m / a))
    if all(k in med for k in CAPPED + [("C1", "100000")]):
        seq = [med[k] for k in CAPPED + [("C1", "100000")]]
        R.check(all(seq[i] < seq[i + 1] for i in range(len(seq) - 1)), "memory", "held heap monotonic in L",
                "L=4,20,100,uncapped: %s MiB" % ["%.1f" % x for x in seq])
        flat = med[("U", "4")] >= 0.5 * med[("C1", "100000")]
        R.check(not flat, "memflat", "L=4 held heap below half of uncapped",
                "L=4 %.1f MiB vs uncapped %.1f MiB" % (med[("U", "4")], med[("C1", "100000")]))
    return R, verdict("unit", R)

# ------------------------------------------------------------------------------------------------------------ cluster
# arm -> (effective L, held n (lo, hi), expected tooBigLen, expected tooBigBytes, allocator)
CL_ARMS = [
    ("A", 16, (16, 16), 624, 0),
    ("D", 80, (80, 80), 560, 0),
    ("B", 320, (320, 320), 320, 0),
    ("C1", 100000, (640, 640), 0, 0),
    ("C2", 100000, (62, 63), 0, None),   # byte cap 64 MiB: tooBigBytes = 640 - held
]
CL_CAPPED = ["A", "D", "B"]
NPUT = 640

def cl_band(n):
    """A6: delta [B (live histogram) at P and P2 vs B0, MiB, for n held 1 MiB puts (8 running)."""
    return (1.0 * n - 4.0, 4.0 * n + 28.0)

def read_prefixed(path, prefix):
    out = []
    if not os.path.exists(path):
        return out
    with open(path, errors="replace") as f:
        for line in f:
            if line.startswith(prefix):
                out.append(line.rstrip("\n"))
    return out

def analyze_cluster(cdir):
    R = Report()
    dP = {}
    for arm, L, (nlo, nhi), eLen, eBytes in CL_ARMS:
        d = os.path.join(cdir, arm)
        control = arm in ("C1", "C2")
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
        valid = (("handlerCount=8; maxQueueLength=%d" % L) in sched and "NettyRpcServer" in rpcs
                 and "HeapByteBufAllocator for buffer allocation" in rpcs and "-Xmx6g" in cmd
                 and "UseParallelGC" in cmd and bool(w1) and " ok=20 " in w1[-1] and bool(w2) and " ok=3 " in w2[-1])
        R.check(valid, "validity", "%s config (L=%d, Netty heap, 8 handlers, 6g)" % (arm, L),
                "sched=[%s] warm=%s/%s" % (sched[-60:], bool(w1) and " ok=20 " in w1[-1], bool(w2) and " ok=3 " in w2[-1]))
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
        gated = [h for h in holds if num(kv(h), "epoch") is not None and num(kv(h), "epoch") < marks["GATE_OFF"]]
        if not gated:
            R.check(False, "validity", arm + " flood HOLD line before GATE_OFF", "none")
            continue
        hk, fk = kv(gated[-1]), kv(fins[-1])
        hv = {k: num(hk, k) for k in ("ok", "tooBigLen", "tooBigBytes", "tooBigOther", "other", "pending", "t")}
        fv = {k: num(fk, k) for k in ("ok", "tooBigLen", "tooBigBytes", "tooBigOther", "other", "pending")}
        if any(v is None for v in list(hv.values()) + list(fv.values())):
            R.check(False, "validity", arm + " flood lines parse", "malformed")
            continue
        if not control:
            R.check(hv["ok"] == 0 and hv["pending"] <= L, "overshoot", arm + " client: no put done/pending > L while gated",
                    "ok=%d pending=%d L=%d" % (hv["ok"], hv["pending"], L))
        eb = (NPUT - n) if eBytes is None else eBytes
        el = eLen
        exp = dict(ok=0, tooBigLen=el, tooBigBytes=eb, tooBigOther=0, other=0, pending=n)
        got = {k: hv[k] for k in exp}
        R.check(got == exp and hv["t"] >= 80, kind, "%s client at last HOLD line (t=%s)" % (arm, hv["t"]),
                "got=%s exp=%s" % (got, exp))
        fexp = dict(ok=n, tooBigLen=el, tooBigBytes=eb, tooBigOther=0, other=0, pending=0)
        fgot = {k: fv[k] for k in fexp}
        R.check(fgot == fexp, kind, arm + " client FINAL", "got=%s exp=%s" % (fgot, fexp))
        mem = {}
        for m in read_prefixed(os.path.join(d, "mem.txt"), "MEM "):
            p = m.split()
            if len(p) >= 2:
                mem[p[1]] = kv(m)
        b0 = num(mem.get("B0", {}), "bytesB")
        lo, hi = cl_band(n)
        mk = {"C1": "instrument", "C2": "control"}.get(arm, "memory")
        for lab in ("P", "P2"):
            v = num(mem.get(lab, {}), "bytesB")
            if b0 is None or v is None:
                R.check(False, "validity", "%s MEM %s present" % (arm, lab), "B0=%s %s=%s" % (b0, lab, v))
                continue
            dm = (v - b0) / MIB
            if lab == "P":
                dP[arm] = dm
            R.check(lo <= dm <= hi, mk, "%s d[B(%s)" % (arm, lab),
                    "d=%.2f MiB band=[%.1f,%.1f] n=%d; %.3f MiB/held call" % (dm, lo, hi, n, dm / max(n, 1)))
        dr = num(mem.get("DRAIN", {}), "bytesB")
        R.rec(arm + " other readings", "d[B(DRAIN)=%s MiB histTotal(B0,P,P2,DRAIN)=%s nmtInternalKB=%s vmrssKB=%s" % (
            "%.2f" % ((dr - b0) / MIB) if (dr is not None and b0 is not None) else "NA",
            [mem.get(l, {}).get("histTotal") for l in ("B0", "P", "P2", "DRAIN")],
            [mem.get(l, {}).get("nmtInternalKB") for l in ("B0", "P", "P2", "DRAIN")],
            [mem.get(l, {}).get("vmrssKB") for l in ("B0", "P", "P2", "DRAIN")]))
    if all(k in dP for k in CL_CAPPED + ["C1"]):
        seq = [dP[k] for k in CL_CAPPED + ["C1"]]
        R.check(all(seq[i] < seq[i + 1] for i in range(len(seq) - 1)), "memory", "d[B(P) monotonic in L",
                "A,D,B,C1: %s MiB" % ["%.1f" % x for x in seq])
        R.check(not (dP["A"] >= 0.5 * dP["C1"]), "memflat", "A d[B below half of C1",
                "A %.1f vs C1 %.1f MiB" % (dP["A"], dP["C1"]))
    return R, verdict("cluster", R)

def verdict(tier, R):
    f = [n for _, n in R.fails]
    if R.has("validity"):
        v = "Not confirmed (invalid setup)"
    elif R.has("overshoot"):
        v = "Refuted (the cap overshoots: more calls held than L)"
    elif R.has("memflat") and not R.has("instrument"):
        # flat memory while the uncapped control C1 shows the workload pins memory (filed B2g/B3g row 3)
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
    if len(sys.argv) != 3 or sys.argv[1] not in ("unit", "cluster"):
        print(__doc__)
        sys.exit(2)
    R, v = (analyze_unit if sys.argv[1] == "unit" else analyze_cluster)(sys.argv[2])
    for l in R.lines:
        print(l)
    print(v)
