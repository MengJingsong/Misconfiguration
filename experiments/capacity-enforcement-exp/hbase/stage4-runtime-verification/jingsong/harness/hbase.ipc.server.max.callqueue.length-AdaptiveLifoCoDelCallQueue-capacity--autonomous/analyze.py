#!/usr/bin/env python3
"""Stage-4 o41: apply the frozen bands (case amendments A3 unit, A6/A7 cluster) to run-1 readings.
Usage: analyze.py unit <lines-TestCodelQueueCapacityBound.txt> <warn-lines.txt>
       analyze.py cluster <dir holding one sub-dir per arm: L10 L50 L100 L200 L400 ONLINE PC SC>
Prints one line per check (PASS/FAIL, kind) and a final 'VERDICT <tier>: <row>' line."""
import os, re, sys

MIB = 1 << 20
B1M = 1048592  # byte[1048576] in a histogram


def kv(line):
    return dict(re.findall(r'(\S+?)=(\S+)', line))


class Checks:
    def __init__(self):
        self.rows = []

    def add(self, name, ok, kind, detail):
        self.rows.append((name, bool(ok), kind, detail))
        print("%s %-34s kind=%-9s %s" % ("PASS" if ok else "FAIL", name, kind, detail))

    def failed(self, kind):
        return [r for r in self.rows if not r[1] and r[2] == kind]


# ---------------------------------------------------------------- unit
def unit(path, warnpath):
    c = Checks()
    L = [l.strip() for l in open(path) if l.startswith("O41-")]
    warns = [l.strip() for l in open(warnpath)] if os.path.exists(warnpath) else []
    holds = [kv(l) for l in L if l.startswith("O41-HOLD ")]
    c.add("held handler entered (all arms)", holds and all(h.get("handlerEntered") == "true" for h in holds),
          "validity", "%d held arms" % len(holds))
    u1 = {int(kv(l)["cap"]): kv(l) for l in L if l.startswith("O41-U1 ")}
    for cap in (1, 10, 250, 1000):
        d = u1.get(cap)
        ok = d and int(d["accepted"]) == cap and int(d["rejected"]) == 50 and int(d["firstFalseAt"]) == cap + 1 \
            and int(d["size"]) == cap
        over = d and int(d["accepted"]) > cap
        c.add("U1 C=%d" % cap, ok, "refute" if over else "count", str(d))
    c.add("U1 no accept after refusal", not any(l.startswith("O41-U1-ANOMALY") for l in L), "refute", "")
    for tag, typ in (("U2", "codel"), ("F", "fifo")):
        arms = {int(kv(l)["L"]): kv(l) for l in L if l.startswith("O41-%s " % tag)}
        for l_ in (10, 50, 100, 200, 400):
            d = arms.get(l_)
            if not d:
                c.add("%s L=%d present" % (tag, l_), False, "validity", "missing")
                continue
            a, r, q = int(d["accepted"]), int(d["rejected"]), int(d["queueLen"])
            ok = a == l_ + 1 and r == 599 - l_ and q == l_
            over = q > l_ or a > l_ + 1
            c.add("%s L=%d counts" % (tag, l_), ok, "refute" if over else ("count" if tag == "U2" else "control"),
                  "accepted=%d rejected=%d queueLen=%d" % (a, r, q))
            if tag == "U2":
                h = int(d["heapDeltaB"])
                lo, hi = (l_ + 1) * B1M - 2 * MIB, (l_ + 1) * B1M + 4 * MIB
                c.add("U2 L=%d heap" % l_, lo <= h <= hi, "memory",
                      "heapDelta=%d band=[%d,%d] (%.3f MiB/slot)" % (h, lo, hi, h / (l_ + 1) / MIB))
    ub = [kv(l) for l in L if l.startswith("O41-UB ")]
    ok = ub and int(ub[0]["queueLenAfterSettle"]) == 0 and \
        int(ub[0]["ran"]) + int(ub[0]["dropped"]) == int(ub[0]["accepted"])
    c.add("UB control", ok, "control", str(ub[0] if ub else None))
    u3 = {int(kv(l)["L"]): kv(l) for l in L if l.startswith("O41-U3 ")}
    for l_ in (100, 250, 400):
        d = u3.get(l_)
        if not d:
            c.add("U3 L=%d present" % l_, False, "validity", "missing")
            continue
        f, m, cap = int(d["finalSize"]), int(d["maxSeen"]), int(d["cap"])
        over = int(d["samplesOverCap"]) > 0 or m > cap or f > cap
        if l_ == 100:
            ok = 100 <= f <= 115 and m <= 115
        else:
            ok = f == l_ and m == l_
        ok = ok and int(d["acceptedQueued"]) + int(d["rejected"]) == 1600 and not over
        c.add("U3 L=%d" % l_, ok, "refute" if over else "count", "final=%d maxSeen=%d cap=%d overCap=%s" %
              (f, m, cap, d["samplesOverCap"]))
    u4 = [kv(l) for l in L if l.startswith("O41-U4 ")]
    exp = {("100", "initial"): (100, 250, None, None, 100), ("100", "resize200"): (200, 250, 100, 200, 200),
           ("100", "resize400"): (200, 250, 0, 300, 200), ("300", "initial"): (300, 300, None, None, 300),
           ("300", "resize400"): (300, 300, 0, 300, 300)}
    for (st, step), (lim, hard, acc, rej, q) in exp.items():
        d = [x for x in u4 if x["start"] == st and x["step"] == step]
        if not d:
            c.add("U4 %s %s present" % (st, step), False, "validity", "missing")
            continue
        d = d[0]
        ok = int(d["limit"]) == lim and int(d["hardLimit"]) == hard and int(d["queueLen"]) == q and \
            (acc is None or (int(d["accepted"]) == acc and int(d["rejected"]) == rej))
        over = int(d["queueLen"]) > hard or int(d["limit"]) > hard
        c.add("U4 from %s %s" % (st, step), ok, "refute" if over else "count", str(d))
    w250 = [w for w in warns if "Requested soft limit 400 exceeds queue hard limit/capacity 250" in w]
    w300 = [w for w in warns if "Requested soft limit 400 exceeds queue hard limit/capacity 300" in w]
    c.add("U4 WARN 400>250 once", len(w250) == 1, "count", "n=%d" % len(w250))
    c.add("U4 WARN 400>300 once", len(w300) == 1, "count", "n=%d" % len(w300))
    return verdict("unit", c)


def verdict(tier, c):
    if c.failed("validity"):
        v = "Not confirmed (invalid setup)"
    elif c.failed("refute"):
        v = "Refuted"
    elif c.failed("memhigh"):
        v = "Refuted for memory (counts hold; memory above the frozen upper bound)"
    elif c.failed("count") or c.failed("memory") or c.failed("control"):
        v = "Partial — caps (does not settle)"
    else:
        v = "Confirmed — caps"
    print("VERDICT %s: %s  (fails: %s)" % (tier, v, ", ".join(r[0] for r in c.rows if not r[1]) or "none"))
    return v


# ---------------------------------------------------------------- cluster
def readlines(p):
    return [l.rstrip("\n") for l in open(p)] if os.path.exists(p) else []


def marks(d):
    m = {}
    for l in readlines(os.path.join(d, "marks.txt")):
        x = re.match(r"MARK (\S+) epoch=([\d.]+)", l)
        if x:
            m[x.group(1)] = float(x.group(2))
    return m


def mems(d):
    out = {}
    for l in readlines(os.path.join(d, "mem.txt")):
        if l.startswith("MEM "):
            k = kv(l)
            lab = l.split()[1]
            out[lab] = {"total": int(k["histTotal"]), "internalKB": int(k["nmtInternalKB"]), "B": int(k["bytesB"])}
    return out


def dM(m, a, b):
    """Delta of (heap histogram Total + NMT Internal) from a to b, bytes."""
    return (m[b]["total"] - m[a]["total"]) + (m[b]["internalKB"] - m[a]["internalKB"]) * 1024


def samples(d):
    out = []
    for l in readlines(os.path.join(d, "samples.txt")):
        if l.startswith("JMX "):
            k = kv(l)
            out.append(k)
    return out


def num(x):
    try:
        return float(x)
    except Exception:
        return None


def window(ss, t0, t1):
    return [s for s in ss if t0 <= float(s["epoch"]) < t1]


def qlines(d, name):
    out = []
    for l in readlines(os.path.join(d, "qfill-%s.out" % name)):
        if re.match(r"QFILL (HOLD|SENT|FINAL) ", l):   # D2: not 'QFILL HOLD_END
            out.append(kv(l))
    return out


def validity(c, d, arm, L):
    inst = " ".join(readlines(os.path.join(d, "rs-instantiated.txt")))
    alloc = " ".join(readlines(os.path.join(d, "rs-allocator.txt")))
    cmd = " ".join(readlines(os.path.join(d, "rs-cmdline.txt")))
    ok = ("AdaptiveLifoCoDelCallQueue; numCallQueues=1, maxQueueLength=%d, handlerCount=1" % L) in inst and \
        "HeapByteBufAllocator" in alloc and "-Xmx2g" in cmd and "-Xms2g" in cmd and "UseG1GC" in cmd and \
        "NativeMemoryTracking=summary" in cmd
    c.add("%s validity" % arm, ok, "validity", "inst/alloc/cmdline")


def std_arm(c, root, arm, L, S_lo, S_hi, r_lo, r_hi, admitted=None):
    d = os.path.join(root, arm)
    if not os.path.isdir(d):
        c.add("%s present" % arm, False, "validity", "missing")
        return None
    validity(c, d, arm, L)
    m, mk, ss = mems(d), marks(d), samples(d)
    t0 = mk.get("QFILL_START"); toff = mk.get("GATE_OFF")
    if not (t0 and toff and "B0" in m and "P" in m):
        c.add("%s readings present" % arm, False, "validity", "marks/mem missing")
        return None
    acc = admitted if admitted is not None else L + 1   # calls admitted (1 running + queued)
    q_exp = acc - 1
    rej = 600 - acc
    w = window(ss, t0 + 30, toff - 1)
    allw = window(ss, t0, toff - 1)
    act = [num(s["numActiveGeneralHandler"]) for s in w]
    c.add("%s gate holds handler" % arm, w and all(a == 1 for a in act), "validity", "n=%d active=%s" % (len(w), sorted(set(act))))
    cnt = [num(s["numCallsInGeneralQueue"]) for s in w]
    cmax = max([num(s["numCallsInGeneralQueue"]) or 0 for s in allw] or [0])
    ok = w and all(x == q_exp for x in cnt) and cmax <= q_exp
    c.add("%s C1 count=%d" % (arm, q_exp), ok, "refute" if cmax > q_exp else "count",
          "window values=%s max(all)=%s" % (sorted(set(cnt)), cmax))
    b0 = [s for s in ss if float(s["epoch"]) <= mk.get("B0", t0)]
    cq0 = num(b0[-1]["callQueueTooBig"]) if b0 else None
    cqs = [num(s["callQueueTooBig"]) for s in w]
    ok = cq0 is not None and cqs and all(x - cq0 == rej for x in cqs)
    c.add("%s C2 server tooBig=%d" % (arm, rej), ok, "refute" if (cqs and cq0 is not None and min(cqs) - cq0 < rej) else "count",
          "B0=%s window=%s" % (cq0, sorted(set(cqs))))
    ql = [q for q in qlines(d, "main") if q.get("epoch") and t0 + 30 <= float(q["epoch"]) < toff - 1 and "t" in q]
    ok = ql and all(int(q["rejected_tooBig"]) == rej and int(q["pending"]) == acc and int(q["done_ok"]) == 0 and
                    int(q["other"]) == 0 for q in ql)
    fewer = any(int(q["rejected_tooBig"]) < rej for q in ql)
    c.add("%s C2 client tooBig=%d pending=%d" % (arm, rej, acc), ok, "refute" if fewer else "count",
          "lines=%d last=%s" % (len(ql), {k: ql[-1][k] for k in ("t", "done_ok", "rejected_tooBig", "dropped", "other", "pending")} if ql else None))
    qs = [num(s["queueSize"]) for s in w]
    ok = qs and all(acc * S_lo <= x <= acc * S_hi for x in qs)
    c.add("%s C3 queueSize" % arm, ok, "count", "values=%s band=[%d,%d]" % (sorted(set(qs)), acc * S_lo, acc * S_hi))
    ms = [num(s["memStoreSize"]) for s in w]
    m0 = num(b0[-1]["memStoreSize"]) if b0 else None
    c.add("%s C6 memstore flat" % arm, ms and all(x == m0 for x in ms), "control", "B0=%s window=%s" % (m0, sorted(set(ms))))
    dm = dM(m, "B0", "P")
    lo, hi = acc * r_lo - 16 * MIB, acc * r_hi + 32 * MIB
    kind = "memhigh" if dm > hi else "memory"
    c.add("%s C4 dM" % arm, lo <= dm <= hi, kind, "dM=%d (%.1f MiB; heap %.1f + Internal %.1f) band=[%.1f,%.1f] MiB; %.3f MiB/slot" % (
        dm, dm / MIB, (m["P"]["total"] - m["B0"]["total"]) / MIB, (m["P"]["internalKB"] - m["B0"]["internalKB"]) / 1024,
        lo / MIB, hi / MIB, dm / acc / MIB))
    return dm


def online(c, root):
    """A8: three fills of 600 (A at L=100; B after update_config to 200; C after update_config to 400), the update sent
    with the handler free. Bands: count 100/200/200, never > 250; client per phase 499/399/399 rejected with 101/201/201
    pending; server cumulative tooBig 499/898/1297; reload lines 2; one WARN 400>250 and only after update 400;
    O3 dM(PC) - dM(PB) <= 24 MiB."""
    d = os.path.join(root, "ONLINE")
    if not os.path.isdir(d):
        c.add("ONLINE present", False, "validity", "missing")
        return
    validity(c, d, "ONLINE", 100)
    m, mk, ss = mems(d), marks(d), samples(d)
    need = ["B0"] + ["QFILL_%s_START" % p for p in "ABC"] + ["GATE_OFF_%s" % p for p in "ABC"] + ["UPDATE400"]
    if not all(k in mk for k in need) or not all(k in m for k in ("B0", "PB", "PC")):
        c.add("ONLINE readings present", False, "validity", "marks/mem missing")
        return
    b0 = [s for s in ss if float(s["epoch"]) <= mk["B0"]]
    cq0 = num(b0[-1]["callQueueTooBig"])
    exp = {"A": (100, 499, 101, 499), "B": (200, 399, 201, 898), "C": (200, 399, 201, 1297)}
    for ph, (q, rej, pend, cum) in exp.items():
        a, b = mk["QFILL_%s_START" % ph] + 30, mk["GATE_OFF_%s" % ph] - 1
        w = window(ss, a, b)
        allw = window(ss, mk["QFILL_%s_START" % ph], b)
        cnt = [num(s["numCallsInGeneralQueue"]) for s in w]
        act = [num(s["numActiveGeneralHandler"]) for s in w]
        cmax = max([num(s["numCallsInGeneralQueue"]) or 0 for s in allw] or [0])
        c.add("ONLINE gate holds (%s)" % ph, w and all(x == 1 for x in act), "validity", "n=%d" % len(w))
        c.add("ONLINE O1 count %s=%d" % (ph, q), w and all(x == q for x in cnt) and cmax <= q,
              "refute" if cmax > 250 else "count", "values=%s max=%s" % (sorted(set(cnt)), cmax))
        cqs = sorted(set(num(s["callQueueTooBig"]) - cq0 for s in w))
        c.add("ONLINE O2 server tooBig cum %s=%d" % (ph, cum), w and cqs == [cum], "count", "values=%s" % cqs)
        ql = [x for x in qlines(d, ph) if "t" in x and a <= float(x["epoch"]) < b]
        ok = ql and all(int(x["rejected_tooBig"]) == rej and int(x["pending"]) == pend and int(x["done_ok"]) == 0 and
                        int(x["other"]) == 0 for x in ql)
        c.add("ONLINE O2 client %s tooBig=%d pending=%d" % (ph, rej, pend), ok, "count",
              "lines=%d last=%s" % (len(ql), {k: ql[-1][k] for k in ("t", "rejected_tooBig", "pending", "done_ok", "other")} if ql else None))
    reload_n = len(readlines(os.path.join(d, "reload-lines.txt")))
    c.add("ONLINE update_config applied twice", reload_n == 2, "validity", "reload lines=%d" % reload_n)
    warns = readlines(os.path.join(d, "warn-lines.txt"))
    w250 = [x for x in warns if "Requested soft limit 400 exceeds queue hard limit/capacity 250" in x]
    c.add("ONLINE WARN 400>250 once, none else", len(w250) == 1 and len(warns) == 1, "count", "n=%d total=%d" % (len(w250), len(warns)))
    dd = dM(m, "B0", "PC") - dM(m, "B0", "PB")
    c.add("ONLINE O3 dM(PC)-dM(PB) <= 24 MiB", dd <= 24 * MIB, "memhigh",
          "dM(PA)=%.1f dM(PB)=%.1f dM(PC)=%.1f diff=%.1f MiB" % (dM(m, "B0", "PA") / MIB if "PA" in m else -1,
                                                              dM(m, "B0", "PB") / MIB, dM(m, "B0", "PC") / MIB, dd / MIB))


def cluster(root):
    c = Checks()
    S1 = (1048576, 1049600)
    S2 = (2097152, 2098176)
    xs, ys = [], []
    for L in (10, 50, 100, 200, 400):
        dm = std_arm(c, root, "L%d" % L, L, S1[0], S1[1], 1.0 * MIB, 2.2 * MIB)
        if dm is not None:
            xs.append(L + 1); ys.append(dm / MIB)
    if len(xs) == 5:
        n = 5.0; mx = sum(xs) / n; my = sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs); sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        slope = sxy / sxx; icpt = my - slope * mx
        ssr = sum((y - (icpt + slope * x)) ** 2 for x, y in zip(xs, ys)); sst = sum((y - my) ** 2 for y in ys)
        r2 = 1 - ssr / sst if sst > 0 else 0
        kind = "memhigh" if slope > 2.2 else "memory"
        c.add("C5 slope/R2", 1.0 <= slope <= 2.2 and r2 >= 0.95, kind, "slope=%.4f MiB/slot intercept=%.1f MiB R2=%.5f" % (slope, icpt, r2))
    else:
        c.add("C5 slope/R2", False, "validity", "only %d arms" % len(xs))
    online(c, root)
    std_arm(c, root, "PC", 400, S1[0], S1[1], 1.0 * MIB, 2.2 * MIB, admitted=99)
    std_arm(c, root, "SC", 100, S2[0], S2[1], 2.0 * MIB, 4.4 * MIB)
    # rename PC/SC count misses to control kind (a control miss does not refute the claim)
    for i, r in enumerate(c.rows):
        if (r[0].startswith("PC ") or r[0].startswith("SC ")) and r[2] in ("count", "refute"):
            c.rows[i] = (r[0], r[1], "control", r[3])
    return verdict("cluster", c)


if __name__ == "__main__":
    if sys.argv[1] == "unit":
        unit(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
    else:
        cluster(sys.argv[2])
