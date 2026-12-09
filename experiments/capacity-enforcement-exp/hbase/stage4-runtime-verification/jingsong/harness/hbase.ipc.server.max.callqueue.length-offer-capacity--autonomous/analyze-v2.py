#!/usr/bin/env python3
"""Stage-4 o42 (analyze-v2, written AFTER the run-1 readings; the frozen analyze.py is kept and its output reported):
identical to analyze.py except check PC2, which reads the byte-cap message from the client exception (qfill-main.out)
instead of the RS log. Apply the frozen bands (case amendments A3 unit, A6 cluster) to run-1 readings.
Usage: analyze.py unit <lines-TestCallQueueLengthCap.txt>
       analyze.py cluster <dir holding one sub-dir per arm: L10 L50 L300 L600 R300 R50 ONLINE PC NH FIFO>
Prints one line per check (PASS/FAIL, kind) and a final 'VERDICT <tier>: <row>' line.
Kinds: validity (fail -> Not confirmed, invalid), refute (count above the cap -> Refuted), memhigh (memory above the upper
band or growing with rejections -> Refuted for memory), count/memory/control (fail -> Partial, does not settle)."""
import os, re, sys

MIB = 1 << 20
B1M = 1048592  # byte[1048576] in a histogram
S = 1048576


def kv(line):
    return dict(re.findall(r'(\S+?)=(\S+)', line))


class Checks:
    def __init__(self):
        self.rows = []

    def add(self, name, ok, kind, detail):
        self.rows.append((name, bool(ok), kind, detail))
        print("%s %-40s kind=%-8s %s" % ("PASS" if ok else "FAIL", name, kind, detail))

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


def heap_band(n):
    """A3: n x 1,048,592 B x [0.9, 1.1], widened to at least +-4 MiB."""
    base = n * B1M
    d = max(0.1 * base, 4 * MIB)
    return base - d, base + d


# ---------------------------------------------------------------- unit
def unit(path):
    c = Checks()
    L = [l.strip() for l in open(path) if re.match(r"O42-[A-Z]+(-AFTER)? ", l) or l.startswith("O42-JVM")]
    # D: direct queue
    d_ = {int(kv(l)["C"]): kv(l) for l in L if l.startswith("O42-D ")}
    for cap in (250, 300, 600):
        d = d_.get(cap)
        if not d:
            c.add("D C=%d present" % cap, False, "validity", "missing")
            continue
        a, r, sz = int(d["accepted"]), int(d["rejected"]), int(d["size"])
        over = a > cap or sz > cap or int(d["acceptAfterRefusal"]) > 0
        ok = a == cap and r == 800 - cap and sz == cap and int(d["firstFalseAt"]) == cap + 1 and not over
        c.add("D C=%d counts" % cap, ok, "refute" if over else "count",
              "accepted=%d rejected=%d size=%d firstFalseAt=%s acceptAfterRefusal=%s" % (a, r, sz, d["firstFalseAt"], d["acceptAfterRefusal"]))
        h = int(d["heapDeltaB"]); lo, hi = heap_band(cap)
        kind = "validity" if h < 0.5 * cap * S else ("memhigh" if h > hi else "memory")
        c.add("D C=%d heap" % cap, lo <= h <= hi, kind, "heapDelta=%d band=[%d,%d] (%.4f MiB/call)" % (h, lo, hi, h / cap / MIB))
    # S (codel) and SF (fifo)
    heaps = {}
    for tag, typ, qcls in (("S", "codel", "AdaptiveLifoCoDelCallQueue"), ("SF", "fifo", "LinkedBlockingQueue")):
        arms = {int(kv(l)["L"]): kv(l) for l in L if l.startswith("O42-%s " % tag)}
        for l_ in (50, 250, 300, 600):
            d = arms.get(l_)
            if not d:
                c.add("%s L=%d present" % (tag, l_), False, "validity", "missing")
                continue
            valid = d["firstDispatch"] == "true" and d["handlerEntered"] == "true" and d["queueClass"] == qcls and \
                d["numQueues"] == "1" and int(d["currentQueueLimit"]) == l_ and int(d["hardLimit"]) == max(l_, 250) and \
                int(d["callsDropped"]) == 0 and int(d["droppedDuringHold"]) == 0 and int(d["ranDuringHold"]) == 0
            c.add("%s L=%d validity" % (tag, l_), valid, "validity",
                  "class=%s queues=%s limit=%s hard=%s entered=%s dropped=%s" % (d["queueClass"], d["numQueues"], d["currentQueueLimit"],
                                                                         d["hardLimit"], d["handlerEntered"], d["callsDropped"]))
            a, r, q = int(d["accepted"]), int(d["rejected"]), int(d["queueLen"])
            over = q > l_ or a > l_
            ok = a == l_ and r == 799 - l_ and q == l_ and int(d["queueLenAfterHisto"]) == l_
            c.add("%s L=%d counts" % (tag, l_), ok, "refute" if (over and tag == "S") else ("count" if tag == "S" else "control"),
                  "accepted=%d rejected=%d queueLen=%d" % (a, r, q))
            h = int(d["heapDeltaB"]); lo, hi = heap_band(l_ + 1)
            if tag == "S":
                heaps[l_] = h
                kind = "validity" if h < 0.5 * (l_ + 1) * S else ("memhigh" if h > hi else "memory")
            else:
                kind = "validity" if h < 0.5 * (l_ + 1) * S else "control"
            c.add("%s L=%d heap" % (tag, l_), lo <= h <= hi, kind,
                  "heapDelta=%d band=[%d,%d] (%.4f MiB/held call)" % (h, lo, hi, h / (l_ + 1) / MIB))
    if 300 in heaps and 600 in heaps and heaps[300] > 0:
        ratio = heaps[600] / heaps[300]
        c.add("S ratio heap(600)/heap(300)", 1.8 <= ratio <= 2.2, "memory", "ratio=%.4f band=[1.8,2.2]" % ratio)
    else:
        c.add("S ratio heap(600)/heap(300)", False, "validity", "missing")
    # R: race
    rs = [kv(l) for l in L if l.startswith("O42-R ")]
    for l_ in (50, 300, 600):
        tr = [x for x in rs if int(x["L"]) == l_]
        if len(tr) != 20:
            c.add("R L=%d 20 trials" % l_, False, "validity", "trials=%d" % len(tr))
            continue
        valid = all(x["handlerEntered"] == "true" and x["firstDispatch"] == "true" and int(x["callsDropped"]) == 0 and
                    int(x["ranDuringHold"]) == 0 for x in tr)
        c.add("R L=%d validity" % l_, valid, "validity", "20 trials")
        fins = [int(x["queueLen"]) for x in tr]; mxs = [int(x["maxSeen"]) for x in tr]
        sums = all(int(x["accepted"]) + int(x["rejected"]) == 800 and int(x["accepted"]) == int(x["queueLen"]) for x in tr)
        if l_ == 50:
            ok = all(50 <= f <= 57 for f in fins) and max(mxs) <= 57 and sums
            over = max(fins + mxs) > 250
        else:
            ok = all(f == l_ for f in fins) and max(mxs) <= l_ and sums
            over = max(fins + mxs) > l_
        c.add("R L=%d race" % l_, ok, "refute" if over else "count",
              "final=%s max(final)=%d max(seen)=%d sums_ok=%s" % (sorted(set(fins)), max(fins), max(mxs), sums))
    return verdict("unit", c)


# ---------------------------------------------------------------- cluster
def readlines(p):
    return [l.rstrip("\n") for l in open(p)] if os.path.exists(p) else []


def marks(d):
    m = {}
    for l in readlines(os.path.join(d, "marks.txt")):
        x = re.match(r"MARK (\S+) epoch=([\d.]+)$", l)
        if x:
            m[x.group(1)] = float(x.group(2))
    return m


def mems(d):
    out = {}
    for l in readlines(os.path.join(d, "mem.txt")):
        if re.match(r"MEM \S+ epoch=", l):
            k = kv(l)
            out[l.split()[1]] = {"total": int(k["histTotal"]), "internalKB": int(k["nmtInternalKB"])}
    return out


def dM(m, a, b):
    """Delta of (heap histogram Total + NMT Internal committed) from a to b, bytes (A5)."""
    return (m[b]["total"] - m[a]["total"]) + (m[b]["internalKB"] - m[a]["internalKB"]) * 1024


def samples(d):
    return [kv(l) for l in readlines(os.path.join(d, "samples.txt")) if l.startswith("JMX epoch=")]


def num(x):
    try:
        return float(x)
    except Exception:
        return None


def window(ss, t0, t1):
    return [s for s in ss if t0 <= float(s["epoch"]) < t1]


def qlines(d, name):
    """Counter lines only: 'QFILL SENT|HOLD|FINAL ' (not 'QFILL HOLD_END', 'QFILL START', 'QFILL location')."""
    return [kv(l) for l in readlines(os.path.join(d, "qfill-%s.out" % name)) if re.match(r"QFILL (HOLD|SENT|FINAL) epoch=", l)]


def validity(c, d, arm, L, typ="codel"):
    inst = " ".join(readlines(os.path.join(d, "rs-instantiated.txt")))
    alloc = " ".join(readlines(os.path.join(d, "rs-allocator.txt")))
    cmd = " ".join(readlines(os.path.join(d, "rs-cmdline.txt")))
    cls = "java.util.concurrent.LinkedBlockingQueue" if typ == "fifo" else "org.apache.hadoop.hbase.ipc.AdaptiveLifoCoDelCallQueue"
    ok = ("queueClass=class %s; numCallQueues=1, maxQueueLength=%d, handlerCount=1" % (cls, L)) in inst and \
        "UnpooledByteBufAllocator" in alloc and "-Xmx2g" in cmd.replace("G", "g") and "-Xms2g" in cmd and \
        "NativeMemoryTracking=summary" in cmd
    c.add("%s validity (config)" % arm, ok, "validity", "inst/alloc/cmdline")
    mk = readlines(os.path.join(d, "marks.txt"))
    warm = [l for l in readlines(os.path.join(d, "qfill-warm1.out")) + readlines(os.path.join(d, "qfill-warm2.out")) if l.startswith("QFILL FINAL")]
    c.add("%s warm-up ok" % arm, len(warm) == 2 and "done_ok=20 " in warm[0] and "done_ok=2 " in warm[1], "validity", "")


def held_checks(c, arm, ss, t_a, t_b, allw, q_exp, act_name="gate holds handler"):
    w = window(ss, t_a, t_b)
    act = [num(s["numActiveGeneralHandler"]) for s in w]
    c.add("%s %s" % (arm, act_name), w and all(a == 1 for a in act), "validity", "n=%d active=%s" % (len(w), sorted(set(act))))
    drp = [num(s["numGeneralCallsDropped"]) for s in allw]
    c.add("%s no CoDel drops" % arm, drp and max(drp) == 0, "validity", "max=%s" % (max(drp) if drp else None))
    return w


def std_arm(c, root, arm, L, typ="codel", qs_cap=False):
    """Main series / FIFO / PC. Returns dM(P) bytes and the admitted count."""
    d = os.path.join(root, arm)
    if not os.path.isdir(d):
        c.add("%s present" % arm, False, "validity", "missing")
        return None, None
    validity(c, d, arm, L, typ)
    m, mk, ss = mems(d), marks(d), samples(d)
    need = ("B0", "QFILL_START", "BURST2_START", "GATE_OFF")
    if not all(k in mk for k in need) or not all(k in m for k in ("B0", "P", "P2")):
        c.add("%s readings present" % arm, False, "validity", "marks/mem missing")
        return None, None
    t0, tb, toff = mk["QFILL_START"], mk["BURST2_START"], mk["GATE_OFF"]
    allw = window(ss, t0, toff - 1)
    w = held_checks(c, arm, ss, t0 + 30, toff - 1, allw, None)
    w1 = window(ss, t0 + 30, t0 + 65)
    w2 = window(ss, t0 + 80, toff - 1)
    cnt1 = [num(s["numCallsInGeneralQueue"]) for s in w1]
    cmax = max([num(s["numCallsInGeneralQueue"]) or 0 for s in allw] or [0])
    if qs_cap:   # PC: the byte cap binds; q read from the window, banded to [195, 200]
        q = int(cnt1[-1]) if cnt1 else -1
        ok = w1 and len(set(cnt1)) == 1 and 195 <= q <= 200 and cmax <= q
        c.add("%s PC1 count in [195,200]" % arm, ok, "control", "window values=%s max(all)=%s" % (sorted(set(cnt1)), cmax))
    else:
        q = L
        ok = w1 and all(x == q for x in cnt1) and cmax <= q
        kind = "refute" if cmax > q else "count"
        c.add("%s C1 count=%d" % (arm, q), ok, kind, "window values=%s max(all)=%s" % (sorted(set(cnt1)), cmax))
    acc = q + 1
    rej = 799 - q
    b0 = [s for s in ss if float(s["epoch"]) <= mk["B0"]]
    cq0 = num(b0[-1]["callQueueTooBig"]) if b0 else None
    cqs = [num(s["callQueueTooBig"]) for s in w1]
    ok = cq0 is not None and cqs and all(x - cq0 == rej for x in cqs)
    fewer = cq0 is not None and cqs and min(cqs) - cq0 < rej and not qs_cap
    c.add("%s C2 server tooBig=%d" % (arm, rej), ok, "refute" if fewer else "count", "B0=%s window=%s" % (cq0, sorted(set(cqs))))
    ql = [x for x in qlines(d, "main") if t0 + 30 <= float(x["epoch"]) < t0 + 65 and "t" in x]
    ok = ql and all(int(x["rejected_tooBig"]) == rej and int(x["pending"]) == acc and int(x["done_ok"]) == 0 and
                    int(x["other"]) == 0 for x in ql)
    c.add("%s C2 client tooBig=%d pending=%d" % (arm, rej, acc), ok, "count",
          "lines=%d last=%s" % (len(ql), {k: ql[-1][k] for k in ("t", "done_ok", "rejected_tooBig", "dropped", "other", "pending")} if ql else None))
    qs = [num(s["queueSize"]) for s in w1]
    ok = qs and all(acc * S <= x <= acc * (S + 1024) for x in qs)
    c.add("%s C3 queueSize" % arm, ok, "count", "values=%s band=[%d,%d]" % (sorted(set(qs)), acc * S, acc * (S + 1024)))
    ms = [num(s["memStoreSize"]) for s in w]
    m0 = num(b0[-1]["memStoreSize"]) if b0 else None
    c.add("%s C7 memstore flat" % arm, ms and all(x == m0 for x in ms), "control", "B0=%s window=%s" % (m0, sorted(set(ms))))
    dm = dM(m, "B0", "P")
    lo, hi = acc * 1.0 * MIB - 16 * MIB, acc * 2.2 * MIB + 32 * MIB
    c.add("%s C4 dM(P)" % arm, lo <= dm <= hi, "memhigh" if dm > hi else "memory",
          "dM=%.1f MiB (heap %.1f + Internal %.1f) band=[%.1f,%.1f] MiB; %.3f MiB/slot" % (
              dm / MIB, (m["P"]["total"] - m["B0"]["total"]) / MIB, (m["P"]["internalKB"] - m["B0"]["internalKB"]) / 1024,
              lo / MIB, hi / MIB, dm / acc / MIB))
    # C6: second burst of 200 at t0+70, all refused; count unchanged; memory flat
    cnt2 = [num(s["numCallsInGeneralQueue"]) for s in w2]
    c.add("%s C6 count after burst2=%d" % (arm, q), w2 and all(x == q for x in cnt2), "refute" if (cnt2 and max(cnt2) > q and not qs_cap) else "count",
          "values=%s" % sorted(set(cnt2)))
    cqs2 = [num(s["callQueueTooBig"]) for s in w2]
    c.add("%s C6 server tooBig after burst2=%d" % (arm, rej + 200), cq0 is not None and cqs2 and all(x - cq0 == rej + 200 for x in cqs2),
          "count", "values=%s" % sorted(set(x - cq0 for x in cqs2)) if cq0 is not None else "")
    fb = [x for x in qlines(d, "burst2") if x.get("t") is not None]
    fin = [x for x in readlines(os.path.join(d, "qfill-burst2.out")) if x.startswith("QFILL FINAL ")]
    fk = kv(fin[-1]) if fin else {}
    c.add("%s C6 burst2 client 200 refused" % arm, fk.get("rejected_tooBig") == "200" and fk.get("other") == "0", "count", str(fk))
    gr = dM(m, "B0", "P2") - dm
    c.add("%s C6 dM(P2)-dM(P) in [-16,16] MiB" % arm, -16 * MIB <= gr <= 16 * MIB, "memhigh" if gr > 16 * MIB else "memory",
          "diff=%.2f MiB" % (gr / MIB))
    if qs_cap:   # v2 (2026-12-08, after the readings): the server sends this message to the client, it does not log it
        bl = [l for l in readlines(os.path.join(d, "qfill-main.out")) if l.startswith("QFILL firstTooBig=") and
              "is hbase.ipc.server.max.callqueue.size too small?" in l]
        c.add("%s PC2 byte-cap message in client exception" % arm, len(bl) >= 1, "control", "lines=%d" % len(bl))
    return dm, acc


def race(c, root, arm, L):
    d = os.path.join(root, arm)
    if not os.path.isdir(d):
        c.add("%s present" % arm, False, "validity", "missing")
        return
    validity(c, d, arm, L)
    mk, ss = marks(d), samples(d)
    b0 = [s for s in ss if float(s["epoch"]) <= mk.get("B0", 0)]
    for k in range(1, 6):
        t0, toff = mk.get("TRIAL_T%d_START" % k), mk.get("GATE_OFF_T%d" % k)
        if t0 is None or toff is None:
            c.add("%s T%d present" % (arm, k), False, "validity", "marks missing")
            continue
        allw = window(ss, t0, toff)
        w = window(ss, t0 + 25, toff - 0.5)
        held_checks(c, "%s T%d" % (arm, k), ss, t0 + 25, toff - 0.5, allw, None)
        pre = [s for s in ss if float(s["epoch"]) <= t0]
        cq0 = num(pre[-1]["callQueueTooBig"]) if pre else None
        cnt = [num(s["numCallsInGeneralQueue"]) for s in w]
        cmax = max([num(s["numCallsInGeneralQueue"]) or 0 for s in allw] or [0])
        pend = tb = oth = 0; nl = 0
        for i in range(1, 9):
            ql = [x for x in qlines(d, "T%d-p%d" % (k, i)) if "t" in x and float(x["epoch"]) < toff]
            if ql:
                nl += 1; pend += int(ql[-1]["pending"]); tb += int(ql[-1]["rejected_tooBig"]); oth += int(ql[-1]["other"])
        q = int(cnt[-1]) if cnt else -1
        if L == 50:
            ok = w and len(set(cnt)) == 1 and 50 <= q <= 57 and cmax <= 57
            kind = "refute" if cmax > 250 else "count"
        else:
            ok = w and all(x == L for x in cnt) and cmax <= L
            kind = "refute" if cmax > L else "count"
        c.add("%s T%d count" % (arm, k), ok, kind, "window=%s max(all)=%s" % (sorted(set(cnt)), cmax))
        cqs = sorted(set(num(s["callQueueTooBig"]) - cq0 for s in w)) if cq0 is not None else []
        c.add("%s T%d server tooBig=%d" % (arm, k, 799 - q), cqs == [799 - q], "count", "values=%s" % cqs)
        c.add("%s T%d clients pending=%d tooBig=%d" % (arm, k, q + 1, 799 - q), nl == 8 and pend == q + 1 and tb == 799 - q and oth == 0,
              "count", "clients=%d pending=%d tooBig=%d other=%d" % (nl, pend, tb, oth))


def online(c, root):
    d = os.path.join(root, "ONLINE")
    if not os.path.isdir(d):
        c.add("ONLINE present", False, "validity", "missing")
        return
    validity(c, d, "ONLINE", 600)
    m, mk, ss = mems(d), marks(d), samples(d)
    need = ["B0", "UPDATE300", "UPDATE900"] + ["QFILL_%s_START" % p for p in "AB"] + ["GATE_OFF_%s" % p for p in "AB"]
    if not all(k in mk for k in need) or not all(k in m for k in ("B0", "PA", "PB")):
        c.add("ONLINE readings present", False, "validity", "marks/mem missing")
        return
    b0 = [s for s in ss if float(s["epoch"]) <= mk["B0"]]
    cq0 = num(b0[-1]["callQueueTooBig"])
    for ph, cum in (("A", 499), ("B", 998)):
        a, b = mk["QFILL_%s_START" % ph] + 30, mk["GATE_OFF_%s" % ph] - 1
        allw = window(ss, mk["QFILL_%s_START" % ph], b)
        w = held_checks(c, "ONLINE %s" % ph, ss, a, b, allw, None)
        cnt = [num(s["numCallsInGeneralQueue"]) for s in w]
        cmax = max([num(s["numCallsInGeneralQueue"]) or 0 for s in allw] or [0])
        c.add("ONLINE %s count=300" % ph, w and all(x == 300 for x in cnt) and cmax <= 300,
              "refute" if cmax > 600 else "count", "values=%s max=%s" % (sorted(set(cnt)), cmax))
        cqs = sorted(set(num(s["callQueueTooBig"]) - cq0 for s in w))
        c.add("ONLINE %s server tooBig cum=%d" % (ph, cum), cqs == [cum], "count", "values=%s" % cqs)
        ql = [x for x in qlines(d, ph) if "t" in x and a <= float(x["epoch"]) < b]
        ok = ql and all(int(x["rejected_tooBig"]) == 499 and int(x["pending"]) == 301 and int(x["done_ok"]) == 0 and
                        int(x["other"]) == 0 for x in ql)
        c.add("ONLINE %s client tooBig=499 pending=301" % ph, ok, "count",
              "lines=%d last=%s" % (len(ql), {k: ql[-1][k] for k in ("t", "rejected_tooBig", "pending", "done_ok", "other")} if ql else None))
        dm = dM(m, "B0", "P" + ph)
        qa = (int(cnt[-1]) if cnt else 300) + 1   # band on the observed count (memory follows the count)
        lo, hi = qa * MIB - 16 * MIB, qa * 2.2 * MIB + 32 * MIB
        c.add("ONLINE %s dM" % ph, lo <= dm <= hi, "memhigh" if dm > hi else "memory", "dM=%.1f MiB band=[%.1f,%.1f]" % (dm / MIB, lo / MIB, hi / MIB))
    rl = readlines(os.path.join(d, "reload-lines.txt"))
    c.add("ONLINE update_config applied twice", len(rl) == 2, "validity", "reload lines=%d" % len(rl))
    warns = readlines(os.path.join(d, "warn-lines.txt"))
    w9 = [x for x in warns if "Requested soft limit 900 exceeds queue hard limit/capacity 600" in x]
    c.add("ONLINE WARN 900>600 once, none else", len(w9) == 1 and len(warns) == 1, "count", "n=%d total=%d" % (len(w9), len(warns)))


def nh(c, root, dm600):
    d = os.path.join(root, "NH")
    if not os.path.isdir(d):
        c.add("NH present", False, "validity", "missing")
        return
    validity(c, d, "NH", 600)
    m, mk = mems(d), marks(d)
    if not all(k in m for k in ("B0", "DRAIN")):
        c.add("NH readings present", False, "validity", "mem missing")
        return
    jp = [kv(l) for l in readlines(os.path.join(d, "jmx-points.txt")) if l.startswith("JMX ") and l.endswith("label=DRAIN")]
    ok = jp and num(jp[-1]["numCallsInGeneralQueue"]) == 0 and num(jp[-1]["queueSize"]) == 0
    c.add("NH queue empty at rest", ok, "control", str({k: jp[-1][k] for k in ("numCallsInGeneralQueue", "queueSize")}) if jp else "none")
    di = (m["DRAIN"]["internalKB"] - m["B0"]["internalKB"]) / 1024.0
    c.add("NH Internal(DRAIN)-Internal(B0) <= 64 MiB", di <= 64, "control", "diff=%.1f MiB (L600 dM(P)=%s MiB)" % (
        di, "%.1f" % (dm600 / MIB) if dm600 else "NA"))


def cluster(root):
    c = Checks()
    dms = {}
    for L in (10, 50, 300, 600):
        dm, acc = std_arm(c, root, "L%d" % L, L)
        if dm is not None:
            dms[L] = dm
    if 300 in dms and 600 in dms and dms[300] > 0:
        r = dms[600] / dms[300]
        c.add("C5 dM(600)/dM(300)", 1.7 <= r <= 2.3, "memory", "ratio=%.4f band=[1.7,2.3]" % r)
    else:
        c.add("C5 dM(600)/dM(300)", False, "validity", "missing")
    if len(dms) == 4:   # recorded: least-squares slope of dM against L+1
        xs = [L + 1 for L in sorted(dms)]; ys = [dms[L] / MIB for L in sorted(dms)]
        n = 4.0; mx = sum(xs) / n; my = sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs); sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        sl = sxy / sxx; ic = my - sl * mx
        sst = sum((y - my) ** 2 for y in ys); ssr = sum((y - ic - sl * x) ** 2 for x, y in zip(xs, ys))
        print("RECORDED fit dM = %.4f MiB x (L+1) + %.2f MiB, R2=%.5f" % (sl, ic, 1 - ssr / sst if sst else 0))
    race(c, root, "R300", 300)
    race(c, root, "R50", 50)
    online(c, root)
    dpc, _ = std_arm(c, root, "PC", 600, qs_cap=True)
    if dpc is not None and 600 in dms:
        c.add("PC3 dM(PC) < dM(L600)/2", dpc < dms[600] / 2, "control", "%.1f vs %.1f MiB" % (dpc / MIB, dms[600] / MIB))
    nh(c, root, dms.get(600))
    std_arm(c, root, "FIFO", 300, typ="fifo")
    # every check of the controls PC / NH / FIFO is a control (a control miss does not refute the claim), except validity
    for i, r in enumerate(c.rows):
        if r[0].split()[0] in ("PC", "PC3", "NH", "FIFO") and r[2] in ("count", "refute", "memory", "memhigh"):
            c.rows[i] = (r[0], r[1], "control", r[3])
    return verdict("cluster", c)


if __name__ == "__main__":
    if sys.argv[1] == "unit":
        unit(sys.argv[2])
    else:
        cluster(sys.argv[2])
