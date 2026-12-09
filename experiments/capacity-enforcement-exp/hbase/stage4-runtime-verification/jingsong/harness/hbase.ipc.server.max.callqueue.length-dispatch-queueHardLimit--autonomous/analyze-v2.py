#!/usr/bin/env python3
"""Stage-4 o43 (v2, post-reading amendment: NA samples skipped; see results §3 D1): apply the frozen bands (case amendments A3 unit, A6 cluster) to run-1 readings.
Usage: analyze.py unit <dir with lines-TestCallQueueHardLimit.txt and the surefire *.txt reports>
       analyze.py cluster <dir holding one sub-dir per cluster: L10 L100 L250 L400 PC SC>
Prints one line per check (PASS/FAIL, kind) and a final 'VERDICT <tier>: <row>' line.
Kinds: validity (a miss -> Not confirmed, invalid setup), refute (a miss -> Refuted), harness (heap flat while calls are
held -> Not confirmed, B2g row 6), count / memory / control (a miss -> Partial, does not settle)."""
import glob, os, re, sys

MIB = 1 << 20
B1M = 1048592          # one byte[1048576] in a histogram
S = 262144             # cluster value bytes (B3b)
S_SC = 1024            # size-control value bytes
LS = (10, 100, 250, 400)


def kv(line):
    return dict(re.findall(r'(\S+?)=(\S+)', line))


def toint(d, k):
    try:
        return int(d[k])
    except Exception:
        return None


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
    elif c.failed("harness"):
        v = "Not confirmed (payload not retained by the harness, B2g row 6)"
    elif c.failed("count") or c.failed("memory") or c.failed("control"):
        v = "Partial - caps (does not settle)"
    else:
        v = "Confirmed - caps"
    print("VERDICT %s: %s  (fails: %s)" % (tier, v, ", ".join(r[0] for r in c.rows if not r[1]) or "none"))
    return v


# ------------------------------------------------------------------ unit
def cap(L):
    return max(L, 250)


def dOf(L):
    return 550 if L == 400 else 400


def unit_desc_ok(d, L, hard_only):
    return (d.get("name") == "default.BQ.Fifo" and toint(d, "numQueues") == 1 and d.get("queueClass") == "LinkedBlockingQueue"
            and toint(d, "queueHardLimit") == cap(L) and toint(d, "capacity") == cap(L)
            and toint(d, "currentQueueLimit") == (2147483647 if hard_only else L))


def surefire(c, root):
    for cls, need in (("TestCallQueueHardLimit", 1), ("TestSimpleRpcScheduler", 1)):
        fs = glob.glob(os.path.join(root, "org.apache.hadoop.hbase.ipc.%s.txt" % cls))
        txt = open(fs[0]).read() if fs else ""
        m = re.search(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)", txt)
        ok = bool(m) and int(m.group(1)) >= need and m.group(2) == "0" and m.group(3) == "0"
        c.add("surefire %s" % cls, ok, "validity", m.group(0) if m else "no report")


def unit(root):
    c = Checks()
    p = os.path.join(root, "lines-TestCallQueueHardLimit.txt")
    L_ = [l.strip() for l in open(p)] if os.path.exists(p) else []
    L_ = [l for l in L_ if re.match(r"O43-[A-Z0-9]+ ", l)]
    surefire(c, root)
    c.add("probe ran to END", any(l.startswith("O43-END ") for l in L_), "validity", "")

    def arms(tag):
        return [kv(l) for l in L_ if l.startswith("O43-%s " % tag)]
    for tag, hard in (("N", False), ("H", True)):
        got = {toint(d, "L"): d for d in arms(tag)}
        for L in LS:
            d = got.get(L)
            if not d:
                c.add("%s L=%d present" % (tag, L), False, "validity", "missing")
                continue
            c.add("%s L=%d setup" % (tag, L), unit_desc_ok(d, L, hard), "validity",
                  "limit=%s hard=%s cap=%s" % (d.get("currentQueueLimit"), d.get("queueHardLimit"), d.get("capacity")))
            exp = cap(L) if hard else L
            a, r, q = toint(d, "accepted"), toint(d, "rejected"), toint(d, "queueLen")
            ok = (a == exp and r == dOf(L) - exp and q == exp and toint(d, "firstFalseAt") == exp + 1
                  and toint(d, "acceptAfterRefusal") == 0 and toint(d, "summaryBytes") == 0)
            over = (a or 0) > exp or (q or 0) > exp or (toint(d, "acceptAfterRefusal") or 0) > 0
            c.add("%s L=%d counts (exp %d)" % (tag, L, exp), ok, "refute" if over else "count",
                  "accepted=%s rejected=%s queueLen=%s firstFalseAt=%s" % (a, r, q, d.get("firstFalseAt")))
    rs = arms("R")
    for L in LS:
        reps = [d for d in rs if toint(d, "L") == L]
        D = 560 if L == 400 else 400
        if len(reps) != 20:
            c.add("R L=%d 20 repeats" % L, False, "validity", "n=%d" % len(reps))
            continue
        acc = [toint(d, "accepted") for d in reps]
        lo, hi = (L, L + 15) if L < 250 else (L, L)
        ok = all(lo <= a <= hi for a in acc) and all(toint(d, "queueLen") == toint(d, "accepted") and
                                                     toint(d, "accepted") + toint(d, "rejected") == D for d in reps)
        over = any(a > cap(L) for a in acc) or (L >= 250 and any(a > L for a in acc))
        c.add("R L=%d accepted in [%d,%d] x20" % (L, lo, hi), ok, "refute" if over else "count",
              "min=%d max=%d" % (min(acc), max(acc)))
    mem_exp = [("M", L, False, L) for L in LS] + [("MH", 10, True, 250)]
    for tag, L, hard, exp in mem_exp:
        d = [x for x in arms(tag) if toint(x, "L") == L]
        if not d:
            c.add("%s L=%d present" % (tag, L), False, "validity", "missing")
            continue
        d = d[0]
        c.add("%s L=%d setup" % (tag, L), unit_desc_ok(d, L, hard) and toint(d, "S") == MIB, "validity", "")
        a, sb, h = toint(d, "accepted"), toint(d, "summaryBytes"), toint(d, "heapDeltaB")
        over = (a or 0) > exp
        c.add("%s L=%d counts (exp %d)" % (tag, L, exp), a == exp and toint(d, "rejected") == dOf(L) - exp and
              toint(d, "queueLen") == exp and toint(d, "queueLenAfterHisto") == exp, "refute" if over else "count",
              "accepted=%s rejected=%s" % (a, d.get("rejected")))
        c.add("%s L=%d summaryBytes" % (tag, L), sb == exp * MIB, "count", "summaryBytes=%s exp=%d" % (sb, exp * MIB))
        lo, hi = exp * B1M - 2 * MIB, exp * B1M + 4 * MIB
        if h is not None and h < 0.1 * exp * MIB:
            c.add("%s L=%d heap (flat?)" % (tag, L), False, "harness", "heapDelta=%s" % h)
        else:
            c.add("%s L=%d heap" % (tag, L), h is not None and lo <= h <= hi, "memory",
                  "heapDelta=%s band=[%d,%d] (%.4f MiB/call)" % (h, lo, hi, (h or 0) / max(exp, 1) / MIB))
    d = [x for x in arms("P0") if toint(x, "L") == 400]
    if d:
        d = d[0]
        h = toint(d, "heapDeltaB")
        ok = (toint(d, "accepted") == 400 and toint(d, "summaryBytes") == 0 and toint(d, "S") == 0 and
              h is not None and -2 * MIB <= h <= 4 * MIB)
        c.add("P0 payload control", ok, "control", "accepted=%s summaryBytes=%s heapDelta=%s band=[%d,%d]" %
              (d.get("accepted"), d.get("summaryBytes"), h, -2 * MIB, 4 * MIB))
    else:
        c.add("P0 present", False, "validity", "missing")
    d = arms("DR")
    if d:
        d = d[0]
        ok = (toint(d, "accepted") == 400 and toint(d, "rejected") == 0 and toint(d, "ran") == 400 and
              toint(d, "queueLenAfterSettle") == 0 and toint(d, "paceTimeouts") == 0)
        c.add("DR drain control", ok, "control", "accepted=%s rejected=%s ran=%s queueAfter=%s" %
              (d.get("accepted"), d.get("rejected"), d.get("ran"), d.get("queueLenAfterSettle")))
    else:
        c.add("DR present", False, "validity", "missing")
    return verdict("unit", c)


# ------------------------------------------------------------------ cluster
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
        x = re.match(r"MEM (\S+) epoch=", l)
        if x:
            k = kv(l)
            try:
                out[x.group(1)] = {"total": int(k["histTotal"]), "internalKB": int(k["nmtInternalKB"])}
            except Exception:
                pass
    return out


def dM(m, a, b):
    """Delta of (heap histogram Total + NMT Internal) from a to b, bytes."""
    return (m[b]["total"] - m[a]["total"]) + (m[b]["internalKB"] - m[a]["internalKB"]) * 1024


def samples(d):
    # v2 (2026-12-08, after the first reading): a sample whose JMX read failed (all fields NA, jmxread.py timeout) is
    # dropped as missing instead of crashing the comparison (frozen v1 crashed on one such sample in L400/on50).
    return [kv(l) for l in readlines(os.path.join(d, "samples.txt"))
            if re.match(r"JMX epoch=[\d.]+ ", l) and "numCallsInGeneralQueue=NA" not in l]


def num(x):
    try:
        return float(x)
    except Exception:
        return None


def window(ss, t0, t1):
    return [s for s in ss if t0 <= float(s["epoch"]) < t1]


def cqlines(d, name):
    return [kv(l) for l in readlines(os.path.join(d, "cq-%s.out" % name)) if re.match(r"CQ (HOLD|SENT|FINAL) epoch=", l)]


def validity(c, d, arm, L):
    inst = " ".join(readlines(os.path.join(d, "rs-instantiated.txt")))
    alloc = " ".join(readlines(os.path.join(d, "rs-allocator.txt")))
    cmd = " ".join(readlines(os.path.join(d, "rs-cmdline.txt")))
    keys = " ".join(readlines(os.path.join(d, "rs-conf-keys.txt")))
    ok = (("default.FPBQ.Fifo with queueClass=class java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, "
           "maxQueueLength=%d, handlerCount=1" % L) in inst and "HeapByteBufAllocator" in alloc and "-Xmx2g" in cmd
          and "-Xms2g" in cmd and "UseG1GC" in cmd and "NativeMemoryTracking=summary" in cmd
          and "<name>hbase.netty.worker.count</name><value>8</value>" in keys)
    c.add("%s validity" % arm, ok, "validity", "instantiated/allocator/cmdline/worker.count")
    w1 = [x for x in cqlines(d, "warm1") if "FINAL" in str(x)] or cqlines(d, "warm1")
    w2 = cqlines(d, "warm2")
    ok = bool(w1) and bool(w2) and toint(w1[-1], "done_ok") == 20 and toint(w2[-1], "done_ok") == 2
    c.add("%s warm-up" % arm, ok, "validity", "")


def tb_base(ss, t):
    b = [s for s in ss if float(s["epoch"]) < t]
    return num(b[-1]["callQueueTooBig"]) if b else None


def plateau(c, d, arm, sub, mk, ss, t_a, t_b, q_lo, q_hi, q_refute, rej_bytes=False, kind=None):
    """Count checks of one gated sub-run. q_lo..q_hi: allowed constant plateau of numCallsInGeneralQueue in the window;
    q_refute: a maximum above this refutes. Client and server rejections = 700 - (plateau + 1)."""
    t0 = mk.get("FLOOD_START_" + sub)
    w = window(ss, t0 + t_a, t0 + t_b)
    allw = window(ss, t0, t0 + t_b)
    act = [num(s["numActiveGeneralHandler"]) for s in w]
    c.add("%s/%s gate holds handler" % (arm, sub), bool(w) and all(a == 1 for a in act), "validity",
          "n=%d active=%s" % (len(w), sorted(set(act))))
    cnt = [num(s["numCallsInGeneralQueue"]) for s in w]
    cmax = max([num(s["numCallsInGeneralQueue"]) or 0 for s in allw] or [0])
    vals = sorted(set(cnt))
    q = vals[0] if len(vals) == 1 else None
    ok = q is not None and q_lo <= q <= q_hi and cmax <= q_hi
    c.add("%s/%s plateau in [%d,%d]" % (arm, sub, q_lo, q_hi), ok, kind or ("refute" if cmax > q_refute else "count"),
          "window values=%s max(all)=%s" % (vals, cmax))
    if q is None:
        q = vals[-1] if vals else -1
    acc = int(q) + 1
    rej = 700 - acc
    cq0 = tb_base(ss, mk.get("GATE_CLOSE_" + sub, t0))
    cqs = sorted(set(num(s["callQueueTooBig"]) - cq0 for s in w)) if cq0 is not None else []
    c.add("%s/%s server tooBig=%d" % (arm, sub, rej), cqs == [rej], kind or "count", "deltas=%s" % cqs)
    ql = [x for x in cqlines(d, sub) if x.get("t") and t0 + t_a <= float(x["epoch"]) < t0 + t_b]
    ok = bool(ql) and all(toint(x, "rejected_tooBig") == rej and toint(x, "pending") == acc and toint(x, "done_ok") == 0
                          and toint(x, "other") == 0 and toint(x, "dropped") == 0 and
                          toint(x, "tooBig_bytes") == (rej if rej_bytes else 0) for x in ql)
    c.add("%s/%s client tooBig=%d pending=%d" % (arm, sub, rej, acc), ok, kind or "count",
          "lines=%d last=%s" % (len(ql), {k: ql[-1].get(k) for k in ("t", "done_ok", "rejected_tooBig", "tooBig_bytes",
                                                                       "other", "pending")} if ql else None))
    return w, acc


def main_sub(c, root, arm, L, vb, admitted, r_lo, r_hi, kind=None):
    d = os.path.join(root, arm)
    if not os.path.isdir(d):
        c.add("%s present" % arm, False, "validity", "missing")
        return None
    validity(c, d, arm, L)
    m, mk, ss = mems(d), marks(d), samples(d)
    if not ("FLOOD_START_main" in mk and "main.B0" in m and "main.P" in m):
        c.add("%s readings present" % arm, False, "validity", "marks/mem missing")
        return None
    q = admitted - 1
    w, acc = plateau(c, d, arm, "main", mk, ss, 30, 179, q, q, q, rej_bytes=(arm == "PC"), kind=kind)
    qs = [num(s["queueSize"]) for s in w]
    lo_q, hi_q = admitted * vb, admitted * (vb + 1024)
    c.add("%s/main queueSize" % arm, bool(qs) and all(lo_q <= x <= hi_q for x in qs), kind or "count",
          "values=%s band=[%d,%d]" % (sorted(set(qs)), lo_q, hi_q))
    dm = dM(m, "main.B0", "main.P")
    lo, hi = admitted * vb * r_lo - 16 * MIB, admitted * vb * r_hi + 32 * MIB
    c.add("%s/main dM" % arm, lo <= dm <= hi, kind or "memory",
          "dM=%d (%.1f MiB; heap %.1f + Internal %.1f) band=[%.1f,%.1f] MiB; %.4f MiB/slot" % (
              dm, dm / MIB, (m["main.P"]["total"] - m["main.B0"]["total"]) / MIB,
              (m["main.P"]["internalKB"] - m["main.B0"]["internalKB"]) / 1024, lo / MIB, hi / MIB, dm / admitted / MIB))
    return dm


def race(c, root, arm, L):
    d = os.path.join(root, arm)
    mk, ss = marks(d), samples(d)
    if "FLOOD_START_race" not in mk:
        c.add("%s/race present" % arm, False, "validity", "missing")
        return
    hi = L + 7 if L < 250 else L
    plateau(c, d, arm, "race", mk, ss, 20, 59, L, hi, 250 if L < 250 else L)


def online(c, root):
    d = os.path.join(root, "L400")
    mk, ss = marks(d), samples(d)
    for ph in ("on50", "on1000"):
        if "FLOOD_START_" + ph not in mk:
            c.add("L400/%s present" % ph, False, "validity", "missing")
            return
    plateau(c, d, "L400", "on50", mk, ss, 30, 89, 50, 50, 50)
    plateau(c, d, "L400", "on1000", mk, ss, 30, 89, 50, 50, 400)
    n = len(readlines(os.path.join(d, "reload-lines.txt")))
    c.add("L400 update_config applied twice", n == 2, "validity", "reload lines=%d" % n)
    warns = readlines(os.path.join(d, "warn-lines.txt"))
    w = [x for x in warns if "Requested soft limit 1000 exceeds queue hard limit/capacity 400" in x]
    c.add("L400 WARN 1000>400 once, none else", len(w) == 1 and len(warns) == 1, "count",
          "n=%d total=%d" % (len(w), len(warns)))


def drain(c, root):
    d = os.path.join(root, "L10")
    mk, ss = marks(d), samples(d)
    if "FLOOD_START_drain" not in mk or "FLOOD_EXIT_drain" not in mk:
        c.add("L10/drain present", False, "validity", "missing")
        return
    f = [x for x in cqlines(d, "drain") if "t" in x]
    last = f[-1] if f else {}
    w = window(ss, mk["FLOOD_START_drain"], mk["FLOOD_EXIT_drain"] + 1)
    cmax = max([num(s["numCallsInGeneralQueue"]) or 0 for s in w] or [0])
    ok = (toint(last, "done_ok") == 700 and toint(last, "rejected_tooBig") == 0 and toint(last, "other") == 0
          and cmax <= 9)
    c.add("L10/drain control", ok, "control", "final=%s maxQueue=%s samples=%d" % (
        {k: last.get(k) for k in ("done_ok", "rejected_tooBig", "other", "pending")}, cmax, len(w)))


def cluster(root):
    c = Checks()
    xs, ys = [], []
    for L in LS:
        dm = main_sub(c, root, "L%d" % L, L, S, L + 1, 1.0, 2.2)
        if dm is not None:
            xs.append(L + 1)
            ys.append(dm / MIB)
    if len(xs) == 4:
        n = 4.0
        mx, my = sum(xs) / n, sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs)
        sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        slope = sxy / sxx
        icpt = my - slope * mx
        ssr = sum((y - (icpt + slope * x)) ** 2 for x, y in zip(xs, ys))
        sst = sum((y - my) ** 2 for y in ys)
        r2 = 1 - ssr / sst if sst > 0 else 0
        c.add("C5 slope/R2", 0.25 <= slope <= 0.55 and r2 >= 0.95, "memory",
              "slope=%.4f MiB/slot (band [0.25,0.55]) intercept=%.1f MiB R2=%.5f" % (slope, icpt, r2))
    else:
        c.add("C5 slope/R2", False, "validity", "only %d arms" % len(xs))
    race(c, root, "L10", 10)
    race(c, root, "L250", 250)
    online(c, root)
    drain(c, root)
    main_sub(c, root, "PC", 400, S, 127, 1.0, 2.2, kind="control")
    main_sub(c, root, "SC", 400, S_SC, 401, 0.0, 2.2, kind="control")
    return verdict("cluster", c)


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("unit", "cluster"):
        print(__doc__)
        sys.exit(2)
    unit(sys.argv[2]) if sys.argv[1] == "unit" else cluster(sys.argv[2])
