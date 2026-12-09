#!/usr/bin/env python3
"""Stage-4 o42 ATTEMPT 2 — the frozen cluster analysis (attempt-2-design.md section 4, B3f/B3g bands = attempt 1's A6
with the attempt-2 changes). Written before any attempt-2 reading.

Differences from attempt 1's analyze.py (sha256 a8b8ff68...), each tied to a design change:
  C1  PC2 reads the byte-cap message where HBase writes it: the client's CallQueueTooBigException text
      (ServerRpcConnection.java:586-589 sends it in the error response; the server never logs it). PC2 passes when the
      PC main fill's 'QFILL firstTooBig=' line holds "is hbase.ipc.server.max.callqueue.size too small?" AND its FINAL
      line has tooBig_bytecap = rejected_tooBig >= 1 (every PC rejection came from the byte cap, none from the count cap).
  C2  A JMX sample with NA in a field a check needs is dropped from that check's window (and counted); each window must
      keep a stated minimum of valid samples, else the arm is invalid (Not confirmed). A missing/unparsable MEM reading is
      a validity failure, never a crash. NH's queue-at-rest check reads the valid samples in [DRAIN-3 s, DRAIN+5 s).
  C3  ONLINE fill B's memory band is on dM(B0B -> PB), B0B taken after fill A drained and 'cq' was flushed.
  C5  One parameterised script for two profiles: 'main' (the frozen run; every number equals attempt 1's A6) and 'ic'
      (the small pre-freeze instcheck, same formulas at smaller N), so the script is tested end to end on real output.

Usage: analyze-a2.py cluster <dir holding one sub-dir per arm> [main|ic]
Prints one line per check (PASS/FAIL, kind), RECORDED lines (no band), and a final 'VERDICT cluster: <row>' line.
Kinds: validity (fail -> Not confirmed, invalid), refute (count above the cap -> Refuted), memhigh (memory above the upper
band or growing with rejections -> Refuted for memory), count/memory/control (fail -> Partial, does not settle)."""
import os, re, sys

MIB = 1 << 20
S = 1048576
BYTECAP = "is hbase.ipc.server.max.callqueue.size too small?"

PROFILES = {
    "main": dict(std=[("L10", 10), ("L50", 50), ("L300", 300), ("L600", 600)], N=800, N2=200, pair=("L300", "L600"),
                 race=[("R300", 300, 5, 100), ("R50", 50, 5, 100)],
                 online=dict(arm="ONLINE", L0=600, soft=300, raise_=900, hard=600, N=800),
                 pc=dict(arm="PC", L=600, cap=209715200), nh=dict(arm="NH", L=600), fifo=dict(arm="FIFO", L=300)),
    "ic": dict(std=[("IC20", 20), ("IC40", 40)], N=80, N2=20, pair=("IC20", "IC40"),
               race=[("ICR260", 260, 1, 40), ("ICR20", 20, 1, 10)],
               online=dict(arm="ICONLINE", L0=40, soft=20, raise_=300, hard=250, N=80),
               pc=dict(arm="ICPC", L=600, cap=10485760), nh=dict(arm="ICNH", L=600), fifo=dict(arm="ICFIFO", L=20)),
}
# minimum valid JMX samples per window (1-s sampler; nominal sizes in brackets) — design change C2
MIN_W1, MIN_W2, MIN_HELD, MIN_RACE, MIN_ONLINE, MIN_DRAIN = 20, 20, 50, 8, 15, 3   # [35, 39, 89, 16, 29, 8]


def kv(line):
    return dict(re.findall(r'(\S+?)=(\S+)', line))


class Checks:
    def __init__(self):
        self.rows = []

    def add(self, name, ok, kind, detail):
        ok = bool(ok)
        self.rows.append((name, ok, kind, detail))
        print("%s %-46s kind=%-8s %s" % ("PASS" if ok else "FAIL", name, kind, detail))

    def failed(self, kind):
        return [r for r in self.rows if not r[1] and r[2] == kind]


def verdict(tier, c):
    if c.failed("validity"):
        v = "Not confirmed (invalid setup)"
    elif c.failed("refute"):
        v = "Refuted"
    elif c.failed("memhigh"):
        v = "Refuted for memory (counts hold; memory above the frozen upper bound or growing with rejections)"
    elif c.failed("count") or c.failed("memory") or c.failed("control"):
        v = "Partial — caps (does not settle)"
    else:
        v = "Confirmed — caps"
    print("VERDICT %s: %s  (fails: %s)" % (tier, v, ", ".join(r[0] for r in c.rows if not r[1]) or "none"))
    return v


def readlines(p):
    try:
        return [l.rstrip("\n") for l in open(p, errors="replace")] if os.path.exists(p) else []
    except Exception:
        return []


def num(x):
    try:
        v = float(x)
        return v if v == v else None   # NaN -> None
    except Exception:
        return None


def marks(d):
    m = {}
    for l in readlines(os.path.join(d, "marks.txt")):
        x = re.match(r"MARK (\S+) epoch=([\d.]+)$", l)
        if x:
            m[x.group(1)] = float(x.group(2))
    return m


def mems(d):
    """MEM <label> ... histTotal=<int> ... nmtInternalKB=<int>; a label with a missing/non-integer field is left out (C2)."""
    out = {}
    for l in readlines(os.path.join(d, "mem.txt")):
        if re.match(r"MEM \S+ epoch=", l):
            k = kv(l)
            try:
                out[l.split()[1]] = {"total": int(k["histTotal"]), "internalKB": int(k["nmtInternalKB"])}
            except Exception:
                pass
    return out


def dM(m, a, b):
    """Delta of (heap histogram Total + NMT Internal committed) from a to b, bytes (A5)."""
    return (m[b]["total"] - m[a]["total"]) + (m[b]["internalKB"] - m[a]["internalKB"]) * 1024


def samples(d):
    out = []
    for l in readlines(os.path.join(d, "samples.txt")):
        if l.startswith("JMX epoch="):
            k = kv(l)
            if num(k.get("epoch")) is not None:
                out.append(k)
    return out


def window(ss, t0, t1, keys):
    """(valid samples, total samples) in [t0, t1); valid = every key in keys is numeric (C2)."""
    w = [s for s in ss if t0 <= float(s["epoch"]) < t1]
    v = [s for s in w if all(num(s.get(k)) is not None for k in keys)]
    return v, len(w)


def nsamples(c, name, v, n, minn):
    c.add("%s samples valid>=%d" % (name, minn), len(v) >= minn, "validity", "valid=%d of %d (NA dropped=%d)" % (len(v), n, n - len(v)))
    return len(v) >= minn


def last_before(ss, t, key):
    p = [s for s in ss if float(s["epoch"]) <= t and num(s.get(key)) is not None]
    return num(p[-1][key]) if p else None


def qlines(d, name):
    """Counter lines only: 'QFILL SENT|HOLD|FINAL epoch=' (not 'QFILL HOLD_END', 'QFILL START', 'QFILL location', firstTooBig)."""
    return [kv(l) for l in readlines(os.path.join(d, "qfill-%s.out" % name)) if re.match(r"QFILL (HOLD|SENT|FINAL) epoch=", l)]


def final(d, name):
    f = [l for l in readlines(os.path.join(d, "qfill-%s.out" % name)) if l.startswith("QFILL FINAL ")]
    return kv(f[-1]) if f else {}


def validity(c, d, arm, L, typ="codel"):
    inst = " ".join(readlines(os.path.join(d, "rs-instantiated.txt")))
    alloc = " ".join(readlines(os.path.join(d, "rs-allocator.txt")))
    cmd = " ".join(readlines(os.path.join(d, "rs-cmdline.txt")))
    cls = "java.util.concurrent.LinkedBlockingQueue" if typ == "fifo" else "org.apache.hadoop.hbase.ipc.AdaptiveLifoCoDelCallQueue"
    ok = ("queueClass=class %s; numCallQueues=1, maxQueueLength=%d, handlerCount=1" % (cls, L)) in inst and \
        "UnpooledByteBufAllocator" in alloc and "-Xmx2g" in cmd.replace("G", "g") and "-Xms2g" in cmd and \
        "NativeMemoryTracking=summary" in cmd
    c.add("%s validity (config)" % arm, ok, "validity", "inst/alloc/cmdline")
    w1, w2 = final(d, "warm1"), final(d, "warm2")
    c.add("%s warm-up ok" % arm, w1.get("done_ok") == "20" and w2.get("done_ok") == "2", "validity",
          "warm1=%s warm2=%s" % (w1.get("done_ok"), w2.get("done_ok")))


def held(c, arm, ss, t_a, t_b, minn):
    """numActiveGeneralHandler = 1 in every valid sample of [t_a, t_b) and no CoDel drop over [t_a, t_b)."""
    v, n = window(ss, t_a, t_b, ["numActiveGeneralHandler", "numGeneralCallsDropped"])
    nsamples(c, "%s held window" % arm, v, n, minn)
    act = [num(s["numActiveGeneralHandler"]) for s in v]
    c.add("%s gate holds handler" % arm, v and all(a == 1 for a in act), "validity", "n=%d active=%s" % (len(v), sorted(set(act))))
    drp = [num(s["numGeneralCallsDropped"]) for s in v]
    c.add("%s no CoDel drops" % arm, drp and max(drp) == 0, "validity", "max=%s" % (max(drp) if drp else None))


def recorded_client(d, arm, names):
    for nm in names:
        f = final(d, nm)
        if f:
            print("RECORDED %s %s FINAL done_ok=%s rejected_tooBig=%s tooBig_countcap=%s tooBig_bytecap=%s dropped=%s other=%s" % (
                arm, nm, f.get("done_ok"), f.get("rejected_tooBig"), f.get("tooBig_countcap"), f.get("tooBig_bytecap"),
                f.get("dropped"), f.get("other")))


def std_arm(c, root, arm, L, N, N2, typ="codel", pc_cap=None):
    """Main series / FIFO / PC. Returns dM(P) bytes, or None."""
    d = os.path.join(root, arm)
    if not os.path.isdir(d):
        c.add("%s present" % arm, False, "validity", "missing")
        return None
    validity(c, d, arm, L, typ)
    m, mk, ss = mems(d), marks(d), samples(d)
    need = ("B0", "QFILL_START", "BURST2_START", "GATE_OFF")
    if not all(k in mk for k in need) or not all(k in m for k in ("B0", "P", "P2")):
        c.add("%s readings present" % arm, False, "validity", "marks=%s mem=%s" % (sorted(mk), sorted(m)))
        return None
    t0, toff = mk["QFILL_START"], mk["GATE_OFF"]
    held(c, arm, ss, t0 + 30, toff - 1, MIN_HELD)
    allv, _ = window(ss, t0, toff - 1, ["numCallsInGeneralQueue"])
    keys1 = ["numCallsInGeneralQueue", "callQueueTooBig", "queueSize", "memStoreSize"]
    w1, n1 = window(ss, t0 + 30, t0 + 65, keys1)
    w2, n2 = window(ss, t0 + 80, toff - 1, keys1)
    nsamples(c, "%s W1" % arm, w1, n1, MIN_W1)
    nsamples(c, "%s W2" % arm, w2, n2, MIN_W2)
    cnt1 = [num(s["numCallsInGeneralQueue"]) for s in w1]
    cmax = max([num(s["numCallsInGeneralQueue"]) for s in allv] or [0])
    if pc_cap:   # PC: the byte cap binds; q read from the window, banded to [floor(cap/S) - 5, floor(cap/S)]
        hi = pc_cap // S; lo = hi - 5
        q = int(cnt1[-1]) if cnt1 else -1
        ok = w1 and len(set(cnt1)) == 1 and lo <= q <= hi and cmax <= q
        c.add("%s PC1 count in [%d,%d]" % (arm, lo, hi), ok, "control", "window values=%s max(all)=%s" % (sorted(set(cnt1)), cmax))
    else:
        q = L
        ok = w1 and all(x == q for x in cnt1) and cmax <= q
        c.add("%s C1 count=%d" % (arm, q), ok, "refute" if cmax > q else "count", "window values=%s max(all)=%s" % (sorted(set(cnt1)), cmax))
    acc, rej = q + 1, N - 1 - q
    cq0 = last_before(ss, mk["B0"], "callQueueTooBig")
    c.add("%s B0 reference sample" % arm, cq0 is not None, "validity", "callQueueTooBig(B0)=%s" % cq0)
    cqs = [num(s["callQueueTooBig"]) for s in w1]
    ok = cq0 is not None and cqs and all(x - cq0 == rej for x in cqs)
    fewer = cq0 is not None and cqs and min(cqs) - cq0 < rej and not pc_cap
    c.add("%s C2 server tooBig=%d" % (arm, rej), ok, "refute" if fewer else "count", "B0=%s window=%s" % (cq0, sorted(set(cqs))))
    ql = [x for x in qlines(d, "main") if "t" in x and num(x.get("epoch")) is not None and t0 + 30 <= float(x["epoch"]) < t0 + 65]
    try:
        ok = ql and all(int(x["rejected_tooBig"]) == rej and int(x["pending"]) == acc and int(x["done_ok"]) == 0 and
                        int(x["other"]) == 0 for x in ql)
    except Exception:
        ok = False
    c.add("%s C2 client tooBig=%d pending=%d" % (arm, rej, acc), ok, "count",
          "lines=%d last=%s" % (len(ql), {k: ql[-1].get(k) for k in ("t", "done_ok", "rejected_tooBig", "dropped", "other", "pending")} if ql else None))
    qs = [num(s["queueSize"]) for s in w1]
    ok = qs and all(acc * S <= x <= acc * (S + 1024) for x in qs)
    c.add("%s C3 queueSize" % arm, ok, "count", "values=%s band=[%d,%d]" % (sorted(set(qs)), acc * S, acc * (S + 1024)))
    m0 = last_before(ss, mk["B0"], "memStoreSize")
    hv, _ = window(ss, t0 + 30, toff - 1, ["memStoreSize"])
    ms = [num(s["memStoreSize"]) for s in hv]
    c.add("%s C7 memstore flat" % arm, m0 is not None and ms and all(x == m0 for x in ms), "control", "B0=%s window=%s" % (m0, sorted(set(ms))))
    dm = dM(m, "B0", "P")
    lo, hi = acc * 1.0 * MIB - 16 * MIB, acc * 2.2 * MIB + 32 * MIB
    c.add("%s C4 dM(P)" % arm, lo <= dm <= hi, "memhigh" if dm > hi else "memory",
          "dM=%.1f MiB (heap %.1f + Internal %.1f) band=[%.1f,%.1f] MiB; %.3f MiB/slot" % (
              dm / MIB, (m["P"]["total"] - m["B0"]["total"]) / MIB, (m["P"]["internalKB"] - m["B0"]["internalKB"]) / 1024,
              lo / MIB, hi / MIB, dm / acc / MIB))
    # C6: second burst of N2 at t0+70, all refused; count unchanged; memory flat
    cnt2 = [num(s["numCallsInGeneralQueue"]) for s in w2]
    c.add("%s C6 count after burst2=%d" % (arm, q), w2 and all(x == q for x in cnt2),
          "refute" if (cnt2 and max(cnt2) > q and not pc_cap) else "count", "values=%s" % sorted(set(cnt2)))
    cqs2 = [num(s["callQueueTooBig"]) for s in w2]
    c.add("%s C6 server tooBig after burst2=%d" % (arm, rej + N2), cq0 is not None and cqs2 and all(x - cq0 == rej + N2 for x in cqs2),
          "count", "values=%s" % (sorted(set(x - cq0 for x in cqs2)) if cq0 is not None else None))
    fk = final(d, "burst2")
    c.add("%s C6 burst2 client %d refused" % (arm, N2), fk.get("rejected_tooBig") == str(N2) and fk.get("other") == "0", "count",
          "rejected_tooBig=%s other=%s" % (fk.get("rejected_tooBig"), fk.get("other")))
    gr = dM(m, "B0", "P2") - dm
    c.add("%s C6 dM(P2)-dM(P) in [-16,16] MiB" % arm, -16 * MIB <= gr <= 16 * MIB, "memhigh" if gr > 16 * MIB else "memory",
          "diff=%.2f MiB" % (gr / MIB))
    if pc_cap:   # C1: the byte-cap message is in the client's CallQueueTooBigException (ServerRpcConnection.java:586-589)
        bl = [l for l in readlines(os.path.join(d, "qfill-main.out")) if l.startswith("QFILL firstTooBig=") and BYTECAP in l]
        fm = final(d, "main")
        rt, bc = num(fm.get("rejected_tooBig")), num(fm.get("tooBig_bytecap"))
        ok = len(bl) >= 1 and rt is not None and bc is not None and rt >= 1 and bc == rt
        c.add("%s PC2 byte-cap text in client exception" % arm, ok, "control",
              "firstTooBig lines with byte-cap text=%d; FINAL rejected_tooBig=%s tooBig_bytecap=%s" % (len(bl), fm.get("rejected_tooBig"), fm.get("tooBig_bytecap")))
    if "DRAIN" in m:
        print("RECORDED %s dM(DRAIN)=%.1f MiB (heap %.1f + Internal %.1f)" % (arm, dM(m, "B0", "DRAIN") / MIB,
              (m["DRAIN"]["total"] - m["B0"]["total"]) / MIB, (m["DRAIN"]["internalKB"] - m["B0"]["internalKB"]) / 1024))
    recorded_client(d, arm, ("main", "burst2"))
    return dm


def race(c, root, arm, L, NT, NP):
    d = os.path.join(root, arm)
    if not os.path.isdir(d):
        c.add("%s present" % arm, False, "validity", "missing")
        return
    validity(c, d, arm, L)
    mk, ss = marks(d), samples(d)
    tot = 8 * NP
    for k in range(1, NT + 1):
        t0, toff = mk.get("TRIAL_T%d_START" % k), mk.get("GATE_OFF_T%d" % k)
        if t0 is None or toff is None:
            c.add("%s T%d present" % (arm, k), False, "validity", "marks missing")
            continue
        nm = "%s T%d" % (arm, k)
        held(c, nm, ss, t0 + 25, toff - 0.5, MIN_RACE)
        allv, _ = window(ss, t0, toff, ["numCallsInGeneralQueue"])
        w, n = window(ss, t0 + 25, toff - 0.5, ["numCallsInGeneralQueue", "callQueueTooBig"])
        nsamples(c, "%s window" % nm, w, n, MIN_RACE)
        cq0 = last_before(ss, t0, "callQueueTooBig")
        c.add("%s reference sample" % nm, cq0 is not None, "validity", "callQueueTooBig(start)=%s" % cq0)
        cnt = [num(s["numCallsInGeneralQueue"]) for s in w]
        cmax = max([num(s["numCallsInGeneralQueue"]) for s in allv] or [0])
        pend = tb = oth = 0; nl = 0
        for i in range(1, 9):
            ql = [x for x in qlines(d, "T%d-p%d" % (k, i)) if "t" in x and num(x.get("epoch")) is not None and float(x["epoch"]) < toff]
            if ql:
                nl += 1; pend += int(ql[-1]["pending"]); tb += int(ql[-1]["rejected_tooBig"]); oth += int(ql[-1]["other"])
        q = int(cnt[-1]) if cnt else -1
        if L < 250:
            ok = w and len(set(cnt)) == 1 and L <= q <= L + 7 and cmax <= L + 7
            kind = "refute" if cmax > 250 else "count"
            c.add("%s count in [%d,%d]" % (nm, L, L + 7), ok, kind, "window=%s max(all)=%s" % (sorted(set(cnt)), cmax))
        else:
            ok = w and all(x == L for x in cnt) and cmax <= L
            kind = "refute" if cmax > L else "count"
            c.add("%s count=%d" % (nm, L), ok, kind, "window=%s max(all)=%s" % (sorted(set(cnt)), cmax))
        cqs = sorted(set(num(s["callQueueTooBig"]) - cq0 for s in w)) if cq0 is not None else []
        c.add("%s server tooBig=%d" % (nm, tot - 1 - q), cqs == [tot - 1 - q], "count", "values=%s" % cqs)
        c.add("%s clients pending=%d tooBig=%d" % (nm, q + 1, tot - 1 - q), nl == 8 and pend == q + 1 and tb == tot - 1 - q and oth == 0,
              "count", "clients=%d pending=%d tooBig=%d other=%d" % (nl, pend, tb, oth))


def online(c, root, P):
    o = P["online"]; arm = o["arm"]; soft, N = o["soft"], o["N"]; rej = N - 1 - soft
    d = os.path.join(root, arm)
    if not os.path.isdir(d):
        c.add("%s present" % arm, False, "validity", "missing")
        return
    validity(c, d, arm, o["L0"])
    m, mk, ss = mems(d), marks(d), samples(d)
    need = ["B0", "B0B", "UPDATE_A", "UPDATE_B", "FLUSH_B"] + ["QFILL_%s_START" % p for p in "AB"] + ["GATE_OFF_%s" % p for p in "AB"]
    if not all(k in mk for k in need) or not all(k in m for k in ("B0", "PA", "B0B", "PB")):
        c.add("%s readings present" % arm, False, "validity", "marks=%s mem=%s" % (sorted(mk), sorted(m)))
        return
    cq0 = last_before(ss, mk["B0"], "callQueueTooBig")
    c.add("%s B0 reference sample" % arm, cq0 is not None, "validity", "callQueueTooBig(B0)=%s" % cq0)
    for ph, cum, base in (("A", rej, "B0"), ("B", 2 * rej, "B0B")):
        nm = "%s %s" % (arm, ph)
        a, b = mk["QFILL_%s_START" % ph] + 30, mk["GATE_OFF_%s" % ph] - 1
        held(c, nm, ss, a, b, MIN_ONLINE)
        allv, _ = window(ss, mk["QFILL_%s_START" % ph], b, ["numCallsInGeneralQueue"])
        w, n = window(ss, a, b, ["numCallsInGeneralQueue", "callQueueTooBig"])
        nsamples(c, "%s window" % nm, w, n, MIN_ONLINE)
        cnt = [num(s["numCallsInGeneralQueue"]) for s in w]
        cmax = max([num(s["numCallsInGeneralQueue"]) for s in allv] or [0])
        c.add("%s count=%d" % (nm, soft), w and all(x == soft for x in cnt) and cmax <= soft,
              "refute" if cmax > o["hard"] else "count", "values=%s max=%s" % (sorted(set(cnt)), cmax))
        cqs = sorted(set(num(s["callQueueTooBig"]) - cq0 for s in w)) if cq0 is not None else []
        c.add("%s server tooBig cum=%d" % (nm, cum), cqs == [cum], "count", "values=%s" % cqs)
        ql = [x for x in qlines(d, ph) if "t" in x and num(x.get("epoch")) is not None and a <= float(x["epoch"]) < b]
        try:
            ok = ql and all(int(x["rejected_tooBig"]) == rej and int(x["pending"]) == soft + 1 and int(x["done_ok"]) == 0 and
                            int(x["other"]) == 0 for x in ql)
        except Exception:
            ok = False
        c.add("%s client tooBig=%d pending=%d" % (nm, rej, soft + 1), ok, "count",
              "lines=%d last=%s" % (len(ql), {k: ql[-1].get(k) for k in ("t", "rejected_tooBig", "pending", "done_ok", "other")} if ql else None))
        dm = dM(m, base, "P" + ph)
        qa = (int(cnt[-1]) if cnt else soft) + 1   # band on the observed count (memory follows the count)
        lo, hi = qa * MIB - 16 * MIB, qa * 2.2 * MIB + 32 * MIB
        c.add("%s dM(%s->P%s)" % (nm, base, ph), lo <= dm <= hi, "memhigh" if dm > hi else "memory",
              "dM=%.1f MiB (heap %.1f + Internal %.1f) band=[%.1f,%.1f]" % (dm / MIB, (m["P" + ph]["total"] - m[base]["total"]) / MIB,
                                                                       (m["P" + ph]["internalKB"] - m[base]["internalKB"]) / 1024, lo / MIB, hi / MIB))
        recorded_client(d, nm, (ph,))
    print("RECORDED %s dM(B0->B0B)=%.1f MiB (after fill A, flush)" % (arm, dM(m, "B0", "B0B") / MIB))
    rl = readlines(os.path.join(d, "reload-lines.txt"))
    c.add("%s update_config applied twice" % arm, len(rl) == 2, "validity", "reload lines=%d" % len(rl))
    warns = readlines(os.path.join(d, "warn-lines.txt"))
    wt = "Requested soft limit %d exceeds queue hard limit/capacity %d" % (o["raise_"], o["hard"])
    w9 = [x for x in warns if wt in x]
    c.add("%s WARN %d>%d once, none else" % (arm, o["raise_"], o["hard"]), len(w9) == 1 and len(warns) == 1, "count",
          "n=%d total=%d" % (len(w9), len(warns)))


def nh(c, root, P, dmref):
    arm = P["nh"]["arm"]
    d = os.path.join(root, arm)
    if not os.path.isdir(d):
        c.add("%s present" % arm, False, "validity", "missing")
        return
    validity(c, d, arm, P["nh"]["L"])
    m, mk, ss = mems(d), marks(d), samples(d)
    if not all(k in m for k in ("B0", "DRAIN")) or "DRAIN" not in mk:
        c.add("%s readings present" % arm, False, "validity", "marks=%s mem=%s" % (sorted(mk), sorted(m)))
        return
    w, n = window(ss, mk["DRAIN"] - 3, mk["DRAIN"] + 5, ["numCallsInGeneralQueue", "queueSize"])
    nsamples(c, "%s DRAIN window" % arm, w, n, MIN_DRAIN)
    vals = sorted(set((num(s["numCallsInGeneralQueue"]), num(s["queueSize"])) for s in w))
    c.add("%s queue empty at rest" % arm, w and vals == [(0.0, 0.0)], "control", "(count, queueSize) values=%s" % vals)
    di = (m["DRAIN"]["internalKB"] - m["B0"]["internalKB"]) / 1024.0
    c.add("%s Internal(DRAIN)-Internal(B0) <= 64 MiB" % arm, di <= 64, "control", "diff=%.1f MiB (ref dM(P)=%s MiB)" % (
        di, "%.1f" % (dmref / MIB) if dmref else "NA"))
    recorded_client(d, arm, ("main",))


def cluster(root, prof):
    P = PROFILES[prof]
    print("PROFILE %s root=%s" % (prof, root))
    c = Checks()
    dms = {}
    for arm, L in P["std"]:
        dm = std_arm(c, root, arm, L, P["N"], P["N2"])
        if dm is not None:
            dms[arm] = (L, dm)
    lo_a, hi_a = P["pair"]
    if lo_a in dms and hi_a in dms and dms[lo_a][1] > 0:
        r = dms[hi_a][1] / dms[lo_a][1]
        c.add("C5 dM(%s)/dM(%s)" % (hi_a, lo_a), 1.7 <= r <= 2.3, "memory", "ratio=%.4f band=[1.7,2.3]" % r)
    else:
        c.add("C5 dM(%s)/dM(%s)" % (hi_a, lo_a), False, "validity", "missing")
    if len(dms) == len(P["std"]) and len(dms) >= 2:   # recorded: least-squares slope of dM against L+1
        xs = [L + 1 for L, _ in dms.values()]; ys = [dm / MIB for _, dm in dms.values()]
        n = float(len(xs)); mx = sum(xs) / n; my = sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs); sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        sl = sxy / sxx; ic = my - sl * mx
        sst = sum((y - my) ** 2 for y in ys); ssr = sum((y - ic - sl * x) ** 2 for x, y in zip(xs, ys))
        print("RECORDED fit dM = %.4f MiB x (L+1) + %.2f MiB, R2=%.5f" % (sl, ic, 1 - ssr / sst if sst else 0))
    for arm, L, NT, NP in P["race"]:
        race(c, root, arm, L, NT, NP)
    online(c, root, P)
    pc = P["pc"]
    dpc = std_arm(c, root, pc["arm"], pc["L"], P["N"], P["N2"], pc_cap=pc["cap"])
    ref = dms.get(hi_a, (None, None))[1]
    if dpc is not None and ref:
        c.add("PC3 dM(%s) < dM(%s)/2" % (pc["arm"], hi_a), dpc < ref / 2, "control", "%.1f vs %.1f MiB" % (dpc / MIB, ref / MIB))
    elif dpc is not None:
        c.add("PC3 dM(%s) < dM(%s)/2" % (pc["arm"], hi_a), False, "validity", "reference missing")
    nh(c, root, P, ref)
    std_arm(c, root, P["fifo"]["arm"], P["fifo"]["L"], P["N"], P["N2"], typ="fifo")
    # every check of the controls PC / NH / FIFO is a control (a control miss does not refute the claim), except validity
    ctl = (pc["arm"], "PC3", P["nh"]["arm"], P["fifo"]["arm"])
    for i, r in enumerate(c.rows):
        if r[0].split()[0] in ctl and r[2] in ("count", "refute", "memory", "memhigh"):
            c.rows[i] = (r[0], r[1], "control", r[3])
    return verdict("cluster", c)


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "cluster":
        sys.exit("usage: analyze-a2.py cluster <root> [main|ic]")
    cluster(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "main")
