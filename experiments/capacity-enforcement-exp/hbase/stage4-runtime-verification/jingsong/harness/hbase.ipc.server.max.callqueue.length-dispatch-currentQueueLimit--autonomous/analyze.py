#!/usr/bin/env python3
"""Stage-4 o52: apply the frozen bands (case amendments A3 unit, A6 cluster) to run-1 readings.
Usage: analyze.py unit <dir with lines-TestCallQueueLengthCap.txt, warn-lines.txt and the surefire *.txt reports> [--instcheck]
       analyze.py cluster <dir holding one sub-dir per start: L10 L50 U100 L200 PC SC (or IC ICP with --instcheck)> [--instcheck]
Prints one line per check (PASS/FAIL, kind) and a final 'VERDICT <tier>: <row>' line.
Kinds and verdict mapping (A3/A6): validity or limit (a miss -> Not confirmed), instrument (byte-cap positive control
missed -> Not confirmed, B3g row 6), refute (a miss -> Refuted), harness (unit heap flat while payloads are held ->
Not confirmed), count / memory / control (a miss -> Partial, does not settle)."""
import glob, os, re, sys

MIB = 1 << 20
LINE = re.compile(r"O52-[A-Z0-9]+ ")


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
        print("%s %-44s kind=%-10s %s" % ("PASS" if ok else "FAIL", name, kind, detail))

    def failed(self, *kinds):
        return [r for r in self.rows if not r[1] and r[2] in kinds]


def verdict(tier, c):
    if c.failed("validity", "limit"):
        v = "Not confirmed (invalid setup or limit not reached)"
    elif c.failed("refute"):
        v = "Refuted"
    elif c.failed("harness"):
        v = "Not confirmed (payload not retained by the harness)"
    elif c.failed("instrument"):
        v = "Not confirmed (byte-cap positive control missed: instrument or setup broken)"
    elif c.failed("count", "memory", "control"):
        v = "Partial - caps (does not settle)"
    else:
        v = "Confirmed - caps"
    print("VERDICT %s: %s  (fails: %s)" % (tier, v, ", ".join(r[0] for r in c.rows if not r[1]) or "none"))
    return v


def readlines(p):
    return [l.rstrip("\n") for l in open(p, errors="replace")] if os.path.exists(p) else []


# ------------------------------------------------------------------ unit
def unit(root, ic):
    c = Checks()
    S = (1 << 16) if ic else MIB
    D = 60 if ic else 400
    LS = ["0", "3", "unset", "20"] if ic else ["0", "5", "unset", "50", "100", "200", "300"]
    CL, CREPS, CD = (5, 3, 80) if ic else (50, 20, 800)
    DCL = 20 if ic else 100
    PHL = 20 if ic else 100
    L_ = [l.strip() for l in readlines(os.path.join(root, "lines-TestCallQueueLengthCap.txt"))]
    L_ = [l for l in L_ if LINE.match(l)]
    need = [("TestCallQueueLengthCap", 1)] + ([] if ic else [("TestSimpleRpcScheduler", 1)])
    for cls, n in need:
        fs = glob.glob(os.path.join(root, "org.apache.hadoop.hbase.ipc.%s.txt" % cls))
        txt = open(fs[0]).read() if fs else ""
        m = re.search(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)", txt)
        ok = bool(m) and int(m.group(1)) >= n and m.group(2) == "0" and m.group(3) == "0"
        c.add("surefire %s" % cls, ok, "validity", m.group(0) if m else "no report")
    jvm = [kv(l) for l in L_ if l.startswith("O52-JVM ")]
    c.add("probe mode %s" % ("instcheck" if ic else "run"), bool(jvm) and jvm[0].get("mode") == ("instcheck" if ic else "run"),
          "validity", "mode=%s" % (jvm[0].get("mode") if jvm else None))
    c.add("probe ran to END", any(l.startswith("O52-END ") for l in L_), "validity", "")

    REQ = {"U": ("L", "accepted", "rejected", "queueLen", "heapDeltaB", "D"), "PH": ("L", "accepted", "heapDeltaB", "D"),
           "C": ("L", "rep", "accepted", "rejected", "queueLen", "D"), "DC": ("L", "paced", "accepted", "heapDeltaB"),
           "O1": ("accepted", "queueLen"), "O2": ("accepted", "queueLen"), "O3": ("accepted", "queueLen"),
           "O4": ("accepted", "queueLen")}

    def arms(tag):
        # a line counts only if it starts with the tag and carries every field the checks read (malformed lines dropped)
        ds = [kv(l) for l in L_ if l.startswith("O52-%s " % tag)]
        return [d for d in ds if all(k in d for k in REQ.get(tag, ()))]

    def setup_ok(d, s):
        return (d.get("name") == "default.FPBQ.Fifo" and toint(d, "numQueues") == 1 and toint(d, "handlerCount") == 1
                and d.get("queueClass") == "LinkedBlockingQueue" and toint(d, "S") == s and toint(d, "D") == D)

    def leff(Ls):
        return 10 if Ls == "unset" else int(Ls)

    def memarm(tag, d, Ls, s, kind_mem):
        Le = leff(Ls)
        acc_exp = 0 if Le == 0 else Le + 1
        c.add("%s L=%s setup" % (tag, Ls), setup_ok(d, s), "validity",
              "name=%s queues=%s handlers=%s S=%s" % (d.get("name"), d.get("numQueues"), d.get("handlerCount"), d.get("S")))
        lim_ok = toint(d, "currentQueueLimit") == Le and toint(d, "queueHardLimit") == max(Le, 250) and \
            toint(d, "capacity") == max(Le, 250)
        c.add("%s L=%s limit=%d hard=cap=%d" % (tag, Ls, Le, max(Le, 250)), lim_ok, "count",
              "currentQueueLimit=%s queueHardLimit=%s capacity=%s" % (d.get("currentQueueLimit"), d.get("queueHardLimit"),
                                                                     d.get("capacity")))
        a, r, q = toint(d, "accepted"), toint(d, "rejected"), toint(d, "queueLen")
        ok = (a == acc_exp and r == D - acc_exp and q == Le and toint(d, "queueLenAfterHisto") == Le and
              toint(d, "firstFalseAt") == (1 if Le == 0 else Le + 2) and toint(d, "acceptAfterRefusal") == 0 and
              toint(d, "started") == (0 if Le == 0 else 1))
        # refuted only if the queue passes the limit the executor itself reports (a wrong derived default is a count miss)
        Lr = toint(d, "currentQueueLimit")
        Lr = Le if Lr is None else Lr
        over = (a or 0) > (0 if Lr == 0 else Lr + 1) or (q or 0) > Lr or (toint(d, "acceptAfterRefusal") or 0) > 0
        c.add("%s L=%s counts (accepted %d, queue %d)" % (tag, Ls, acc_exp, Le), ok, "refute" if over else "count",
              "accepted=%s rejected=%s queueLen=%s firstFalseAt=%s started=%s" % (a, r, q, d.get("firstFalseAt"),
                                                                                  d.get("started")))
        qb = toint(d, "queuedBytes")
        c.add("%s L=%s queuedBytes" % (tag, Ls), qb == Le * s, "count", "queuedBytes=%s exp=%d" % (qb, Le * s))
        h = toint(d, "heapDeltaB")
        exp = acc_exp * (s + 16)
        lo, hi = exp - 2 * MIB, exp + 4 * MIB
        if acc_exp > 0 and h is not None and h < 0.5 * acc_exp * s:
            c.add("%s L=%s heap (flat?)" % (tag, Ls), False, "harness", "heapDelta=%s exp=%d" % (h, exp))
        else:
            c.add("%s L=%s heap" % (tag, Ls), h is not None and lo <= h <= hi, kind_mem,
                  "heapDelta=%s band=[%d,%d] (%.4f x payload per accepted)" % (h, lo, hi, (h or 0) / max(acc_exp * s, 1)))
        return h

    got = {}
    for d in arms("U"):
        got[d.get("L")] = d
    hU = {}
    for Ls in LS:
        d = got.get(Ls)
        if not d:
            c.add("U L=%s present" % Ls, False, "validity", "missing")
            continue
        hU[Ls] = memarm("U", d, Ls, S, "memory")
    # C: concurrent variant
    cs = [d for d in arms("C") if toint(d, "L") == CL]
    if len(cs) != CREPS:
        c.add("C L=%d %d repeats" % (CL, CREPS), False, "validity", "n=%d" % len(cs))
    else:
        c.add("C setup", all(d.get("first") == "true" and toint(d, "started") == 1 and toint(d, "currentQueueLimit") == CL
                             and toint(d, "D") == CD for d in cs), "validity", "")
        qs = [toint(d, "queueLen") for d in cs]
        ok = all(CL <= q <= CL + 7 for q in qs) and all(toint(d, "accepted") == toint(d, "queueLen") and
                                                       toint(d, "accepted") + toint(d, "rejected") == CD for d in cs)
        c.add("C L=%d queueLen in [%d,%d] x%d" % (CL, CL, CL + 7, CREPS), ok,
              "refute" if any(q > CL + 7 for q in qs) else "count", "min=%d max=%d" % (min(qs), max(qs)))
    # O: online sub-case
    o = {t: (arms(t) or [None])[0] for t in ("O1", "O2", "O3", "O4")}
    if None in o.values():
        c.add("O present", False, "validity", "missing %s" % [k for k, v in o.items() if v is None])
    else:
        c.add("O1 fill at 100", toint(o["O1"], "accepted") == 101 and toint(o["O1"], "queueLen") == 100 and
              toint(o["O1"], "currentQueueLimit") == 100, "count", "accepted=%s queueLen=%s" % (o["O1"].get("accepted"),
                                                                                             o["O1"].get("queueLen")))
        a2 = toint(o["O2"], "accepted")
        c.add("O2 lowered to 20: none admitted, none evicted", a2 == 0 and toint(o["O2"], "queueLen") == 100 and
              toint(o["O2"], "currentQueueLimit") == 20, "refute" if (a2 or 0) > 0 else "count",
              "accepted=%s queueLen=%s limit=%s" % (a2, o["O2"].get("queueLen"), o["O2"].get("currentQueueLimit")))
        q4 = toint(o["O3"], "queueLen")
        c.add("O3 drained, refill stops at 20", toint(o["O3"], "queueLenAfterDrain") == 0 and
              toint(o["O3"], "accepted") == 21 and q4 == 20, "refute" if (q4 or 0) > 20 else "count",
              "afterDrain=%s accepted=%s queueLen=%s" % (o["O3"].get("queueLenAfterDrain"), o["O3"].get("accepted"), q4))
        c.add("O4 400 refused (> hard 250): limit stays 20", toint(o["O4"], "accepted") == 0 and
              toint(o["O4"], "queueLen") == 20 and toint(o["O4"], "currentQueueLimit") == 20, "count",
              "accepted=%s queueLen=%s limit=%s" % (o["O4"].get("accepted"), o["O4"].get("queueLen"),
                                                   o["O4"].get("currentQueueLimit")))
    warns = [l for l in readlines(os.path.join(root, "warn-lines.txt")) if "Requested soft limit" in l]
    w4 = [l for l in warns if "Requested soft limit 400 exceeds queue hard limit/capacity 250" in l]
    c.add("WARN 400 > 250 exactly once", len(w4) == 1 and len(warns) == 1, "count", "n400=%d total=%d" % (len(w4), len(warns)))
    # DC: no blocked handler (paced)
    d = [x for x in arms("DC") if x.get("paced") == "true"]
    if not d:
        c.add("DC present", False, "validity", "missing")
    else:
        d = d[0]
        h = toint(d, "heapDeltaB")
        ok = (toint(d, "L") == DCL and toint(d, "accepted") == D and toint(d, "rejected") == 0 and toint(d, "ran") == D and
              toint(d, "queueLen") == 0 and toint(d, "paceTimeouts") == 0 and h is not None and -2 * MIB <= h <= 4 * MIB)
        c.add("DC control (no blocked handler)", ok, "control", "accepted=%s rejected=%s ran=%s queueLen=%s heapDelta=%s" % (
            d.get("accepted"), d.get("rejected"), d.get("ran"), d.get("queueLen"), h))
    # PH: payload halved
    d = [x for x in arms("PH") if toint(x, "L") == PHL]
    if not d:
        c.add("PH present", False, "validity", "missing")
    else:
        h = memarm("PH", d[0], str(PHL), S // 2, "control")
        hu = hU.get(str(PHL))
        if h is not None and hu:
            c.add("PH/U heap ratio in [0.45,0.55]", 0.45 <= h / hu <= 0.55, "control", "ratio=%.4f" % (h / hu))
        else:
            c.add("PH/U heap ratio", False, "validity", "missing U L=%d" % PHL)
    return verdict("unit", c)


# ------------------------------------------------------------------ cluster
HANDLERS = 10
SPEC_RUN = {
    "L10": dict(L=10, main=(400, MIB, 30, 119), race=(400, MIB, 20, 59), drain=(400, 10)),
    "L50": dict(L=50, main=(400, MIB, 30, 119)),
    "U100": dict(L=100, main=(400, MIB, 30, 119), online=(20, 400, 400, MIB, 20, 59)),
    "L200": dict(L=200, main=(400, MIB, 30, 119)),
    "PC": dict(L=200, admitted=49, main=(400, MIB, 30, 119), pc=True),
    "SC": dict(L=100, main=(400, 524288, 30, 119), sc=True),
}
SPEC_IC = {
    "IC": dict(L=5, main=(40, 65536, 15, 39), race=(40, 65536, 10, 29), online=(3, 400, 40, 65536, 10, 29), drain=(40, 5)),
    "ICP": dict(L=200, admitted=16, main=(40, 65536, 15, 39), pc=True),
}
DOSE_RUN = ["L10", "L50", "U100", "L200"]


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
                out[x.group(1)] = {"B": int(k["bytesB"]), "internalKB": int(k["nmtInternalKB"]), "total": int(k["histTotal"])}
            except Exception:
                pass
    return out


def dM(m, a, b):
    """Delta of (live-histogram [B bytes + NMT Internal committed) from a to b, bytes."""
    return (m[b]["B"] - m[a]["B"]) + (m[b]["internalKB"] - m[a]["internalKB"]) * 1024


def samples(d):
    # a failed JMX read (every field NA, jmxread.py 5-s timeout) is dropped as missing (lesson of order 43)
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
    rpcs = " ".join(readlines(os.path.join(d, "rs-rpcserver.txt")))
    cmd = " ".join(readlines(os.path.join(d, "rs-cmdline.txt")))
    keys = " ".join(readlines(os.path.join(d, "rs-conf-keys.txt")))
    ok = (("default.FPBQ.Fifo with queueClass=class java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, "
           "maxQueueLength=%d, handlerCount=%d" % (L, HANDLERS)) in inst and "SimpleRpcServer" in rpcs
          and "-Xmx3g" in cmd and "-Xms3g" in cmd and "UseG1GC" in cmd and "NativeMemoryTracking=summary" in cmd
          and "<name>hbase.server.allocator.pool.enabled</name><value>false</value>" in keys)
    c.add("%s validity" % arm, ok, "validity", "instantiated/rpcserver/cmdline/pool-off")
    w1 = cqlines(d, "warm1")
    w2 = cqlines(d, "warm2")
    ok = bool(w1) and bool(w2) and toint(w1[-1], "done_ok") == 20 and toint(w2[-1], "done_ok") == 2
    c.add("%s warm-up" % arm, ok, "validity", "")


def tb_base(ss, t):
    b = [s for s in ss if float(s["epoch"]) < t]
    return num(b[-1]["callQueueTooBig"]) if b else None


def plateau(c, d, arm, sub, mk, ss, N, t_a, t_b, q_lo, q_hi, q_refute, rej_bytes=False, kind=None, under_kind="limit"):
    """Count checks of one gated sub-run: a constant plateau q of numCallsInGeneralQueue in [t0+t_a, t0+t_b), all
    HANDLERS handlers held; server and client rejections = N - (q + HANDLERS)."""
    t0 = mk.get("FLOOD_START_" + sub)
    w = window(ss, t0 + t_a, t0 + t_b)
    allw = window(ss, t0, t0 + t_b)
    act = [num(s["numActiveGeneralHandler"]) for s in w]
    c.add("%s/%s gate holds %d handlers" % (arm, sub, HANDLERS), bool(w) and all(a == HANDLERS for a in act), "validity",
          "n=%d active=%s" % (len(w), sorted(set(act))))
    cnt = [num(s["numCallsInGeneralQueue"]) for s in w]
    cmax = max([num(s["numCallsInGeneralQueue"]) or 0 for s in allw] or [0])
    vals = sorted(set(cnt))
    q = vals[0] if len(vals) == 1 else None
    ok = q is not None and q_lo <= q <= q_hi and cmax <= q_hi
    if kind:
        k = kind
    elif cmax > q_refute:
        k = "refute"
    elif vals and max(vals) < q_lo:
        k = under_kind
    else:
        k = "count"
    c.add("%s/%s plateau in [%d,%d]" % (arm, sub, q_lo, q_hi), ok, k, "window values=%s max(all)=%s" % (vals, cmax))
    if q is None:
        q = vals[-1] if vals else -1
    acc = int(q) + HANDLERS
    rej = N - acc
    cq0 = tb_base(ss, mk.get("GATE_CLOSE_" + sub, t0))
    cqs = sorted(set(num(s["callQueueTooBig"]) - cq0 for s in w)) if cq0 is not None else []
    c.add("%s/%s server tooBig=%d" % (arm, sub, rej), cqs == [rej], kind or "count", "deltas=%s" % cqs)
    ql = [x for x in cqlines(d, sub) if x.get("t") and t0 + t_a <= float(x["epoch"]) < t0 + t_b]
    ok = bool(ql) and all(toint(x, "rejected_tooBig") == rej and toint(x, "pending") == acc and toint(x, "done_ok") == 0
                          and toint(x, "other") == 0 and toint(x, "dropped") == 0 and
                          toint(x, "tooBig_bytes") == (rej if rej_bytes else 0) for x in ql)
    c.add("%s/%s client tooBig=%d pending=%d%s" % (arm, sub, rej, acc, " (bytes)" if rej_bytes else ""), ok,
          kind or "count", "lines=%d last=%s" % (len(ql), {k2: ql[-1].get(k2) for k2 in (
              "t", "done_ok", "rejected_tooBig", "tooBig_bytes", "other", "pending")} if ql else None))
    return w, acc


def main_sub(c, root, arm, sp):
    d = os.path.join(root, arm)
    if not os.path.isdir(d):
        c.add("%s present" % arm, False, "validity", "missing")
        return None
    L = sp["L"]
    N, vb, t_a, t_b = sp["main"]
    validity(c, d, arm, L)
    m, mk, ss = mems(d), marks(d), samples(d)
    if not ("FLOOD_START_main" in mk and "main.B0" in m and "main.P" in m):
        c.add("%s readings present" % arm, False, "validity", "marks/mem missing")
        return None
    kind = "instrument" if sp.get("pc") else ("control" if sp.get("sc") else None)
    admitted = sp.get("admitted", L + HANDLERS)
    q = admitted - HANDLERS
    w, acc = plateau(c, d, arm, "main", mk, ss, N, t_a, t_b, q, q, q + 9, rej_bytes=bool(sp.get("pc")), kind=kind)
    qs = [num(s["queueSize"]) for s in w]
    lo_q, hi_q = admitted * vb, admitted * (vb + 1024)
    c.add("%s/main queueSize" % arm, bool(qs) and all(x is not None and lo_q <= x <= hi_q for x in qs), kind or "count",
          "values=%s band=[%d,%d]" % (sorted(set(qs)), lo_q, hi_q))
    dm = dM(m, "main.B0", "main.P")
    pred = (admitted + HANDLERS) * vb
    lo, hi = pred - 8 * MIB, pred + 16 * MIB
    c.add("%s/main dM" % arm, lo <= dm <= hi, kind or "memory",
          "dM=%d (%.2f MiB; [B %.2f + Internal %.2f) pred=%.2f band=[%.2f,%.2f] MiB" % (
              dm, dm / MIB, (m["main.P"]["B"] - m["main.B0"]["B"]) / MIB,
              (m["main.P"]["internalKB"] - m["main.B0"]["internalKB"]) / 1024, pred / MIB, lo / MIB, hi / MIB))
    return dm


def race(c, root, arm, sp):
    d = os.path.join(root, arm)
    mk, ss = marks(d), samples(d)
    if "FLOOD_START_race" not in mk:
        c.add("%s/race present" % arm, False, "validity", "missing")
        return
    L = sp["L"]
    N, vb, t_a, t_b = sp["race"]
    plateau(c, d, arm, "race", mk, ss, N, t_a, t_b, L, L + 7, L + 9, under_kind="count")


def online(c, root, arm, sp):
    d = os.path.join(root, arm)
    mk, ss = marks(d), samples(d)
    lo_v, hi_v, N, vb, t_a, t_b = sp["online"]
    for ph in ("on%d" % lo_v, "on%d" % hi_v):
        if "FLOOD_START_" + ph not in mk:
            c.add("%s/%s present" % (arm, ph), False, "validity", "missing")
            return
    plateau(c, d, arm, "on%d" % lo_v, mk, ss, N, t_a, t_b, lo_v, lo_v, lo_v, under_kind="count")
    plateau(c, d, arm, "on%d" % hi_v, mk, ss, N, t_a, t_b, lo_v, lo_v, 250 + 9, under_kind="count")
    n = len(readlines(os.path.join(d, "reload-lines.txt")))
    c.add("%s update_config applied twice" % arm, n == 2, "validity", "reload lines=%d" % n)
    warns = [x for x in readlines(os.path.join(d, "warn-lines.txt")) if "Requested soft limit" in x]
    w = [x for x in warns if "Requested soft limit %d exceeds queue hard limit/capacity 250" % hi_v in x]
    c.add("%s WARN %d>250 once, none else" % (arm, hi_v), len(w) == 1 and len(warns) == 1, "count",
          "n=%d total=%d" % (len(w), len(warns)))


def drain(c, root, arm, sp):
    d = os.path.join(root, arm)
    mk, ss = marks(d), samples(d)
    N, mx = sp["drain"]
    if "FLOOD_START_drain" not in mk or "FLOOD_EXIT_drain" not in mk:
        c.add("%s/drain present" % arm, False, "validity", "missing")
        return
    f = [x for x in cqlines(d, "drain") if "t" in x]
    last = f[-1] if f else {}
    w = window(ss, mk["FLOOD_START_drain"], mk["FLOOD_EXIT_drain"] + 1)
    cmax = max([num(s["numCallsInGeneralQueue"]) or 0 for s in w] or [0])
    ok = (toint(last, "done_ok") == N and toint(last, "rejected_tooBig") == 0 and toint(last, "other") == 0 and cmax <= mx)
    c.add("%s/drain control (<= %d in flight)" % (arm, mx), ok, "control", "final=%s maxQueue=%s samples=%d" % (
        {k: last.get(k) for k in ("done_ok", "rejected_tooBig", "other", "pending")}, cmax, len(w)))


def fit(xs, ys):
    n = float(len(xs))
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    icpt = my - slope * mx
    ssr = sum((y - (icpt + slope * x)) ** 2 for x, y in zip(xs, ys))
    sst = sum((y - my) ** 2 for y in ys)
    return slope, icpt, (1 - ssr / sst if sst > 0 else 0)


def cluster(root, ic):
    c = Checks()
    spec = SPEC_IC if ic else SPEC_RUN
    dms = {}
    for arm, sp in spec.items():
        dms[arm] = main_sub(c, root, arm, sp)
    if not ic:
        xs = [SPEC_RUN[a]["L"] for a in DOSE_RUN if dms.get(a) is not None]
        ys = [dms[a] / MIB for a in DOSE_RUN if dms.get(a) is not None]
        if len(xs) == 4:
            slope, icpt, r2 = fit(xs, ys)
            k = "refute" if slope < 0.4 else "memory"
            c.add("C5 slope/R2 (dM vs L)", 0.8 <= slope <= 2.2 and r2 >= 0.95, k,
                  "slope=%.4f MiB per unit L (band [0.8,2.2]) intercept=%.2f MiB R2=%.5f" % (slope, icpt, r2))
        else:
            c.add("C5 slope/R2", False, "validity", "only %d arms" % len(xs))
        if dms.get("SC") is not None and dms.get("U100"):
            r = dms["SC"] / dms["U100"]
            c.add("SC/U100 dM ratio in [0.4,0.6]", 0.4 <= r <= 0.6, "control", "ratio=%.4f" % r)
        else:
            c.add("SC/U100 ratio", False, "validity", "missing")
    for arm, sp in spec.items():
        if "race" in sp:
            race(c, root, arm, sp)
        if "online" in sp:
            online(c, root, arm, sp)
        if "drain" in sp:
            drain(c, root, arm, sp)
    return verdict("cluster", c)


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("unit", "cluster"):
        print(__doc__)
        sys.exit(2)
    ic = "--instcheck" in sys.argv[3:]
    unit(sys.argv[2], ic) if sys.argv[1] == "unit" else cluster(sys.argv[2], ic)
