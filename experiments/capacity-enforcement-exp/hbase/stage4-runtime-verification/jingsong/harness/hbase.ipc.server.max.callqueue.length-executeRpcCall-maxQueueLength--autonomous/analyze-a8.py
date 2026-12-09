#!/usr/bin/env python3
"""Stage-4 o44, amendment A8 (2026-12-08, after cluster attempt 1): the same frozen bands as analyze.py (A3 unit, A6
cluster), with ONE change: the cluster memory reading is the live-histogram `[B` bytes (bytesB, the filed B3d
instrument) instead of the histogram Total (Total printed beside it, recorded only). The unit part is unchanged.
Usage: analyze.py unit <lines-TestFifoQueueLengthHeap.txt>
       analyze.py cluster <dir holding one sub-dir per arm: A D B C C1 C2>
Prints one line per check (PASS/FAIL, kind) and a final 'VERDICT <tier>: <row>' line.
Kinds: validity (setup not as designed) / refute (an over-limit reading) / memflat (memory does not follow L) /
count, memory (a prediction band of the claim) / control (a control band) / instrument (the control arm's memory
band, B2g row 5). Lines that are not result lines (no 'O44-<TAG> ' prefix / no 'QFILL (HOLD|SENT|FINAL) ' prefix /
no 'MEM ' / 'JMX ' prefix) are ignored; a result line with a missing or non-numeric field is a validity failure."""
import os, re, sys

MIB = 1 << 20
HB1 = 1048592           # byte[1048576] in a histogram (16-byte header)
N_U = 400               # unit offered
H_U = 2                 # unit handlers
S = 4194304             # cluster value bytes
N_C = 128               # cluster offered
H_C = 4                 # cluster handlers
EPS_LO, EPS_HI = 64, 512        # frame bytes beyond the value (header, param, cell-block framing), from source
OBJ_HI = 4096                   # per-call objects (ServerCall, param, CallRunner, FifoCallRunner, Put on a handler)
SV = S + 16                     # byte[S] value copy made on a handler by ProtobufUtil.toPut (qv.getValue().toByteArray())


def band(held):
    """A6: frame per held call (queued or running) + one value copy per running call (min(held, H) handlers)."""
    run = min(held, H_C)
    return held * (S + 16 + EPS_LO) + run * SV - 8 * MIB, held * (S + 16 + EPS_HI + OBJ_HI) + run * SV + 16 * MIB


def kv(line):
    return dict(re.findall(r'(\S+?)=(\S+)', line))


def ival(d, k):
    try:
        return int(d[k])
    except Exception:
        return None


class Checks:
    def __init__(self):
        self.rows = []

    def add(self, name, ok, kind, detail):
        self.rows.append((name, bool(ok), kind, detail))
        print("%s %-40s kind=%-10s %s" % ("PASS" if ok else "FAIL", name, kind, detail))

    def failed(self, kind):
        return [r for r in self.rows if not r[1] and r[2] == kind]


def verdict(tier, c):
    if c.failed("validity"):
        v = "Not confirmed (invalid setup)"
    elif c.failed("refute"):
        v = "Refuted (the cap overshoots)"
    elif c.failed("memflat"):
        v = "Refuted for memory (held memory does not follow L)"
    elif c.failed("instrument"):
        v = "Not confirmed (instrument or positive control failed)"
    elif c.failed("count") or c.failed("memory") or c.failed("control"):
        v = "Partial — caps (does not settle)"
    else:
        v = "Confirmed — caps"
    print("VERDICT %s: %s  (fails: %s)" % (tier, v, ", ".join(r[0] for r in c.rows if not r[1]) or "none"))
    return v


def ols(xs, ys):
    n = float(len(xs)); mx = sum(xs) / n; my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs); sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx; icpt = my - slope * mx
    ssr = sum((y - (icpt + slope * x)) ** 2 for x, y in zip(xs, ys)); sst = sum((y - my) ** 2 for y in ys)
    return slope, icpt, (1 - ssr / sst if sst > 0 else 0.0)


# ---------------------------------------------------------------- unit (A3)
def unit(path):
    c = Checks()
    L = [l.strip() for l in open(path)] if os.path.exists(path) else []
    us = {}
    for l in L:
        if l.startswith("O44-U "):
            d = kv(l)
            us[d.get("L")] = d
    xs, ys = [], []
    for name, lm in (("1", 1), ("10", 10), ("default", 20), ("50", 50), ("200", 200), ("1000", 1000)):
        d = us.get(name)
        keys = ("maxQueueLength", "accepted", "rejected", "queueSize", "execQueue", "active", "heldB",
                "queueSizeAfterRelease", "releasedB")
        if not d or any(ival(d, k) is None for k in keys):
            c.add("U L=%s present" % name, False, "validity", "missing or malformed: %s" % d)
            continue
        c.add("U L=%s maxQueueLength=%d" % (name, lm), ival(d, "maxQueueLength") == lm, "validity", "maxQueueLength=%s" % d["maxQueueLength"])
        a = min(lm, N_U)
        acc, rej, qs, eq, act = (ival(d, k) for k in ("accepted", "rejected", "queueSize", "execQueue", "active"))
        ok = acc == a and rej == N_U - a and qs == a and eq == max(a - H_U, 0) and act == min(a, H_U) \
            and ival(d, "queueSizeAfterRelease") == 0
        over = acc > lm or qs > lm
        c.add("U L=%s counts" % name, ok, "refute" if over else ("control" if lm == 1000 else "count"),
              "accepted=%d rejected=%d queueSize=%d execQueue=%d active=%d afterRelease=%s (exp %d/%d/%d/%d/%d/0)" % (
                  acc, rej, qs, eq, act, d["queueSizeAfterRelease"], a, N_U - a, a, max(a - H_U, 0), min(a, H_U)))
        h = ival(d, "heldB")
        lo, hi = acc * HB1 - 2 * MIB, acc * (HB1 + 256) + 4 * MIB
        if lm == 1000:
            kind = "instrument"
        elif h >= N_U * HB1 - 8 * MIB:
            kind = "memflat"
        else:
            kind = "memory"
        c.add("U L=%s held heap" % name, lo <= h <= hi, kind,
              "held=%d (%.2f MiB) band=[%.2f,%.2f] MiB; %.4f MiB/call" % (h, h / MIB, lo / MIB, hi / MIB, h / max(acc, 1) / MIB))
        r = ival(d, "releasedB")
        c.add("U L=%s release" % name, -3 * MIB <= r <= 3 * MIB, "memory", "released=%d (%.2f MiB) band=[-3,3] MiB" % (r, r / MIB))
        xs.append(acc); ys.append(h / MIB)
    if len(xs) == 6:
        slope, icpt, r2 = ols(xs, ys)
        c.add("U slope held vs accepted", 0.95 <= slope <= 1.05, "memory",
              "slope=%.4f MiB/call intercept=%.2f MiB R2=%.6f band=[0.95,1.05]" % (slope, icpt, r2))
    uc = [kv(l) for l in L if l.startswith("O44-UC ")]
    if not uc or any(ival(uc[0], k) is None for k in ("accepted", "rejected", "queueSize", "execQueue", "active")):
        c.add("UC present", False, "validity", "missing or malformed")
    else:
        d = uc[0]
        ok = ival(d, "accepted") == 50 and ival(d, "rejected") == 350 and ival(d, "queueSize") == 50 and \
            ival(d, "execQueue") == 48 and ival(d, "active") == 2
        over = ival(d, "accepted") > 50 or ival(d, "queueSize") > 50
        c.add("UC L=50 16 threads", ok, "refute" if over else "count",
              "accepted=%s rejected=%s queueSize=%s execQueue=%s active=%s; maxTransientQueueSize=%s (recorded only)" % (
                  d["accepted"], d["rejected"], d["queueSize"], d["execQueue"], d["active"], d.get("maxTransientQueueSize")))
    u0 = [l for l in L if l.startswith("O44-U0 ")]
    print("RECORDED U0: %s" % (u0[0] if u0 else "missing"))
    w = [l for l in L if l.startswith("O44-W ")]
    print("RECORDED W: %s" % (w[0][:300] if w else "missing"))
    return verdict("unit", c)


# ---------------------------------------------------------------- cluster (A6)
def readlines(p):
    return [l.rstrip("\n") for l in open(p)] if os.path.exists(p) else []


def marks(d):
    m = {}
    for l in readlines(os.path.join(d, "marks.txt")):
        x = re.match(r"MARK (\S+) epoch=([\d.]+)$", l)
        if x:
            m[x.group(1)] = float(x.group(2))
    return m


TOT = {}
id_dir = [None]


def mems(d):
    id_dir[0] = d
    out = {}
    for l in readlines(os.path.join(d, "mem.txt")):
        if l.startswith("MEM "):
            k = kv(l)
            if ival(k, "bytesB") is not None:
                out[l.split()[1]] = int(k["bytesB"])     # A8: [B bytes
                TOT[(id_dir[0], l.split()[1])] = ival(k, "histTotal")
    return out


def num(x):
    try:
        return float(x)
    except Exception:
        return None


def samples(d):
    out = []
    for l in readlines(os.path.join(d, "samples.txt")) + readlines(os.path.join(d, "jmx-points.txt")):
        if l.startswith("JMX "):
            k = kv(l)
            if num(k.get("numCallsInGeneralQueue")) is not None and num(k.get("numActiveHandler")) is not None:
                out.append(k)
    out.sort(key=lambda s: float(s["epoch"]))
    return out


def jpoint(d, label):
    for l in readlines(os.path.join(d, "jmx-points.txt")):
        if l.startswith("JMX ") and l.rstrip().endswith("label=%s" % label):
            return kv(l)
    return None


def qlines(d, name):
    return [kv(l) for l in readlines(os.path.join(d, "qfill-%s.out" % name)) if re.match(r"QFILL (HOLD|SENT|FINAL) ", l)]


def arm(c, root, a, leff, held, xsys):
    d = os.path.join(root, a)
    if not os.path.isdir(d):
        c.add("%s present" % a, False, "validity", "missing")
        return
    ctl = a in ("C1", "C2")
    sch = " ".join(readlines(os.path.join(d, "rs-scheduler.txt")))
    rps = " ".join(readlines(os.path.join(d, "rs-rpcserver.txt")))
    keys = " ".join(readlines(os.path.join(d, "rs-conf-keys.txt")))
    cmd = " ".join(readlines(os.path.join(d, "rs-cmdline.txt")))
    marksd = " ".join(readlines(os.path.join(d, "marks.txt")))
    ok = sch.rstrip().endswith("handlerCount=4; maxQueueLength=%d" % leff) and "SimpleRpcServer" in rps and \
        "<name>hbase.server.allocator.pool.enabled</name><value>false</value>" in keys and "-Xmx3g" in cmd and \
        "UseParallelGC" in cmd and "QFILLRUN warm1 rc=0" in marksd and "QFILLRUN warm2 rc=0" in marksd
    c.add("%s validity (L=%d, Simple, pool off, 3g Parallel)" % (a, leff), ok, "validity", "scheduler=[%s]" % sch[-60:])
    m, mk, ss = mems(d), marks(d), samples(d)
    if not all(k in mk for k in ("B0", "QFILL_START", "WIN_BEGIN", "WIN_END")) or not all(k in m for k in ("B0", "P", "P2", "DRAIN")):
        c.add("%s readings present" % a, False, "validity", "marks/mem missing: %s %s" % (sorted(mk), sorted(m)))
        return
    w = [s for s in ss if mk["WIN_BEGIN"] <= float(s["epoch"]) < mk["WIN_END"]]
    pool = [num(s.get("bbaPoolAlloc")) for s in ss]
    c.add("%s allocator pool unused" % a, pool and all(p == 0 for p in pool), "validity", "bbaPoolAlloc=%s" % sorted(set(pool)))
    act = [num(s["numActiveHandler"]) for s in w]
    c.add("%s handlers held (numActiveHandler=4)" % a, len(w) >= 3 and max(act) == H_C, "validity", "n=%d values=%s" % (len(w), sorted(set(act))))
    hs = [num(s["numCallsInGeneralQueue"]) + num(s["numActiveHandler"]) for s in w]
    hall = [num(s["numCallsInGeneralQueue"]) + num(s["numActiveHandler"]) for s in ss if float(s["epoch"]) >= mk["QFILL_START"]]
    ok = len(hs) >= 3 and max(hs) == held and all(x <= held for x in hs)
    over = (not ctl and hall and max(hall) > leff)
    c.add("%s K2 JMX held calls max=%d" % (a, held), ok, "refute" if over else ("control" if ctl else "count"),
          "window n=%d values=%s; max over the arm=%s" % (len(hs), sorted(set(hs)), max(hall) if hall else None))
    ql = [q for q in qlines(d, "main") if "t" in q and q.get("epoch") and float(q["epoch"]) < mk["WIN_END"]]
    fin = [q for q in qlines(d, "main") if q.get("pending") is not None and ival(q, "done_ok") is not None]
    last = ql[-1] if ql else None
    rej = N_C - held
    ok = last is not None and ival(last, "rejected_tooBig") == rej and ival(last, "pending") == held and \
        ival(last, "done_ok") == 0 and ival(last, "other") == 0 and ival(last, "dropped") == 0
    over = last is not None and ival(last, "pending") is not None and not ctl and ival(last, "pending") > leff
    c.add("%s K1 client tooBig=%d pending=%d (gate on)" % (a, rej, held), ok, "refute" if over else ("control" if ctl else "count"),
          "last hold line=%s" % ({k: last.get(k) for k in ("t", "done_ok", "rejected_tooBig", "dropped", "other", "pending")} if last else None))
    f = fin[-1] if fin else None
    ok = f is not None and ival(f, "done_ok") == held and ival(f, "rejected_tooBig") == rej and ival(f, "pending") == 0
    c.add("%s K1 client final ok=%d" % (a, held), ok, "control" if ctl else "count",
          "final=%s" % ({k: f.get(k) for k in ("done_ok", "rejected_tooBig", "other", "pending")} if f else None))
    p0, pd = jpoint(d, "B0"), jpoint(d, "DRAIN")
    dcq = (num(pd["callQueueTooBig"]) - num(p0["callQueueTooBig"])) if (p0 and pd and num(p0.get("callQueueTooBig")) is not None
                                                                     and num(pd.get("callQueueTooBig")) is not None) else None
    c.add("%s K3 server callQueueTooBig >= %d" % (a, rej), dcq is not None and dcq >= rej, "control" if ctl else "count",
          "increase B0->DRAIN=%s" % dcq)
    if a == "C2":
        ft = " ".join(l for l in readlines(os.path.join(d, "qfill-main.out")) if l.startswith("QFILL firstTooBig="))
        c.add("C2 byte-cap message", "max.callqueue.size too small" in ft, "control", ft[:200])
    lo, hi = band(held)
    for lab in ("P", "P2"):
        dm = m[lab] - m["B0"]
        if a == "C1":
            kind = "instrument"
        elif a == "C2":
            kind = "instrument"
        else:
            kind = "memory"
        t0_, t1_ = TOT.get((d, "B0")), TOT.get((d, lab))
        c.add("%s M1 d[B(%s)" % (a, lab), lo <= dm <= hi, kind,
              "d[B=%d (%.2f MiB) band=[%.2f,%.2f] MiB; %.4f MiB/held call; dTotal=%s (recorded only)" % (
                  dm, dm / MIB, lo / MIB, hi / MIB, dm / held / MIB, "%.2f MiB" % ((t1_ - t0_) / MIB) if t0_ and t1_ else "?"))
    dr = m["DRAIN"] - m["B0"]
    c.add("%s M2 release d[B(DRAIN)" % a, -16 * MIB <= dr <= 16 * MIB, "control" if ctl else "memory",
          "dM=%d (%.2f MiB) band=[-16,16] MiB" % (dr, dr / MIB))
    if a != "C2":
        xsys.append((a, held, (m["P"] - m["B0"]) / MIB))


def cluster(root):
    c = Checks()
    xsys = []
    for a, leff, held in (("A", 16, 16), ("D", 40, 40), ("B", 48, 48), ("C", 96, 96), ("C1", 1000, 128), ("C2", 1000, 31)):
        arm(c, root, a, leff, held, xsys)
    if len(xsys) == 5:
        slope, icpt, r2 = ols([x[1] for x in xsys], [x[2] for x in xsys])
        smib = S / MIB
        c.add("M3 slope d[B(P) vs held (A,D,B,C,C1)", 0.95 * smib <= slope <= 1.05 * smib, "memory",
              "slope=%.4f MiB/call intercept=%.2f MiB R2=%.6f band=[%.3f,%.3f]" % (slope, icpt, r2, 0.95 * smib, 1.05 * smib))
        caps = [x[2] for x in xsys if x[0] in ("A", "B", "C")]
        c1 = [x[2] for x in xsys if x[0] == "C1"][0]
        lo1 = band(N_C)[0] / MIB
        c.add("M4 capped arms not at the C1 level", all(v < lo1 for v in caps), "memflat",
              "A,B,C=%s C1=%.1f C1 band low=%.1f MiB" % (["%.1f" % v for v in caps], c1, lo1))
    else:
        c.add("M3 slope", False, "validity", "only %d arms" % len(xsys))
    return verdict("cluster", c)


if __name__ == "__main__":
    if sys.argv[1] == "unit":
        unit(sys.argv[2])
    else:
        cluster(sys.argv[2])
