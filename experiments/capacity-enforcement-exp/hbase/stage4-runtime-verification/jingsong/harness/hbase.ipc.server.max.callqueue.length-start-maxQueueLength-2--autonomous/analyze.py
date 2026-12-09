#!/usr/bin/env python3
"""Stage-4 o46: apply the frozen bands (amendments A3 unit, A8 cluster) of
hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous to the raw readings.
Usage: analyze.py unit <dir holding lines-unit.txt (and lines-u3-config.txt)>
       analyze.py cluster <dir holding one sub-dir per arm: A D B C C1 C2>
Prints one line per check (PASS/FAIL, kind) and a final 'VERDICT <tier>: <row>' line.
Kinds: validity (setup not as designed / reading missing or malformed) / refute (an over-limit reading) / memflat (memory
does not follow L) / count, memory (a prediction band of the claim) / control (a control's count band) / instrument (a
control's memory band). Mapping (A3/A8): validity -> Not confirmed (invalid setup); refute -> Refuted (the cap
overshoots); memflat -> Refuted for memory; instrument -> Not confirmed (instrument or control failed); count, memory or
control -> Partial — caps (does not settle); none -> Confirmed — caps.
Only lines with the exact prefixes 'O46-<TAG> ' (unit), 'MEM ', 'JMX ', 'MARK ', 'QFILL HOLD ', 'SUMMARY ' (cluster) are
read; any other line is ignored. A JMX sample with a missing or NA field is skipped (counted); a MEM/SUMMARY/result line
with a missing or non-numeric field is a validity failure."""
import os, re, sys

MIB = 1 << 20
KIB = 1024
# unit (A3)
HB1 = 1048592            # byte[1048576] in a histogram (16-byte header)
N_U = 100                # U1 offered
OBJ_U = 256              # task objects per accepted task (CallRunner subclass, FifoCallRunner, queue slot)
U3_N = 40
U3_S = 4 * MIB
# cluster (A8)
S = 8388608              # PAD value bytes
N_C = 80
EPS = 4096               # frame bytes beyond the value (header, table schema, family defaults), upper bound
BG = 65536               # one background call (filed allowance)
SV = S + 16              # byte[S] copy made on the running call by ProtobufUtil.toTableDescriptor
ARMS = [("A", 5, 5, None), ("D", 10, 10, None), ("B", 20, 20, None), ("C", 60, 60, None),
        ("C1", 200, 80, None), ("C2", 200, 24, "size")]   # name, effective L, admitted a, cap kind


def kv(line):
    return dict(re.findall(r'(\S+?)=(\S+)', line))


def num(d, k, cast=int):
    try:
        return cast(d[k])
    except Exception:
        return None


class Checks:
    def __init__(self):
        self.rows = []

    def add(self, name, ok, kind, detail):
        self.rows.append((name, bool(ok), kind, detail))
        print("%s %-44s kind=%-10s %s" % ("PASS" if ok else "FAIL", name, kind, detail))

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
        v = "Not confirmed (instrument or control failed)"
    elif c.failed("count") or c.failed("memory") or c.failed("control"):
        v = "Partial — caps (does not settle)"
    else:
        v = "Confirmed — caps"
    print("VERDICT %s: %s  (fails: %s)" % (tier, v, ", ".join(r[0] for r in c.rows if not r[1]) or "none"))
    return v


def ols(xs, ys):
    n = float(len(xs)); mx = sum(xs) / n; my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs); sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxx == 0:
        return 0.0, my, 0.0
    slope = sxy / sxx; icpt = my - slope * mx
    ssr = sum((y - (icpt + slope * x)) ** 2 for x, y in zip(xs, ys)); sst = sum((y - my) ** 2 for y in ys)
    return slope, icpt, (1 - ssr / sst if sst > 0 else 0.0)


def lines(path, prefix):
    if not os.path.exists(path):
        return []
    return [l.rstrip("\n") for l in open(path, errors="replace") if l.startswith(prefix)]


# ---------------------------------------------------------------- unit (A3)
def unit(d):
    c = Checks()
    L = lines(os.path.join(d, "lines-unit.txt"), "O46-")
    u1 = {}
    for l in L:
        if l.startswith("O46-U1 "):
            k = kv(l); u1[k.get("L")] = k
    xs, ys = [], []
    for name, le in (("default", 10), ("1", 1), ("5", 5), ("20", 20), ("60", 60), ("200", 200)):
        k = u1.get(name)
        keys = ("maxQueueLength", "accepted", "rejected", "queueSize", "execQueue", "active", "heldB",
                "queueSizeAfterRelease", "releasedB")
        if not k or any(num(k, x) is None for x in keys):
            c.add("U1 L=%s present" % name, False, "validity", "missing or malformed: %s" % k)
            continue
        c.add("U1 L=%s maxQueueLength=%d" % (name, le), num(k, "maxQueueLength") == le, "validity",
              "maxQueueLength=%s" % k["maxQueueLength"])
        a = min(le, N_U)
        acc, rej, qs, eq, act, qr = (num(k, x) for x in ("accepted", "rejected", "queueSize", "execQueue", "active",
                                                          "queueSizeAfterRelease"))
        ok = acc == a and rej == N_U - a and qs == a and eq == a - 1 and act == 1 and qr == 0
        over = acc > le or qs > le
        c.add("U1 L=%s counts" % name, ok, "refute" if over else ("control" if le == 200 else "count"),
              "accepted=%d rejected=%d queueSize=%d execQueue=%d active=%d afterRelease=%d (exp %d/%d/%d/%d/1/0)" % (
                  acc, rej, qs, eq, act, qr, a, N_U - a, a, a - 1))
        h = num(k, "heldB")
        lo, hi = acc * HB1 - 2 * MIB, acc * (HB1 + OBJ_U) + 4 * MIB
        kind = "instrument" if le == 200 else ("memflat" if h >= N_U * HB1 - 8 * MIB else "memory")
        c.add("U1 L=%s held heap" % name, lo <= h <= hi, kind,
              "held=%d (%.3f MiB) band=[%.3f,%.3f] MiB; %.4f MiB/call" % (h, h / MIB, lo / MIB, hi / MIB,
                                                                      h / max(acc, 1) / MIB))
        r = num(k, "releasedB")
        c.add("U1 L=%s release" % name, -3 * MIB <= r <= 3 * MIB, "memory",
              "released=%d (%.3f MiB) band=[-3,3] MiB" % (r, r / MIB))
        xs.append(acc); ys.append(h / MIB)
    if len(xs) == 6:
        slope, icpt, r2 = ols(xs, ys)
        c.add("U1 slope held vs accepted", 0.8 <= slope <= 1.2 and r2 >= 0.99, "memory",
              "slope=%.4f MiB/call intercept=%.3f MiB R2=%.6f (band 0.8-1.2, R2>=0.99)" % (slope, icpt, r2))
    else:
        c.add("U1 slope held vs accepted", False, "validity", "only %d arms" % len(xs))
    # U2
    u2 = {}
    for l in L:
        if l.startswith("O46-U2 "):
            k = kv(l); u2[k.get("L")] = k
    exp = {"default": dict(maxQueueLength="40", rsReportMaxQueueLength="10", sampledReturned="11", dispatcherState="WAITING",
                           callerRunsInStack="true", rsReportQueueSize="12", rsReportQueue="10", finalReturned="30",
                           finalAccepted="30", finalRejected="0"),
           "5": dict(maxQueueLength="5", rsReportMaxQueueLength="5", sampledReturned="30", sampledAccepted="5",
                     sampledRejected="25", dispatcherState="TERMINATED", callerRunsInStack="false",
                     rsReportQueueSize="5", rsReportQueue="4", finalReturned="30", finalAccepted="5", finalRejected="25")}
    for name, e in exp.items():
        k = u2.get(name)
        if not k:
            c.add("U2 L=%s present" % name, False, "validity", "missing")
            continue
        cfg_ok = k.get("maxQueueLength") == e["maxQueueLength"] and k.get("rsReportMaxQueueLength") == e["rsReportMaxQueueLength"]
        c.add("U2 L=%s config" % name, cfg_ok, "validity", "maxQueueLength=%s rsReportMaxQueueLength=%s" % (
            k.get("maxQueueLength"), k.get("rsReportMaxQueueLength")))
        bad = ["%s=%s(exp %s)" % (x, k.get(x), v) for x, v in e.items() if x not in ("maxQueueLength", "rsReportMaxQueueLength") and k.get(x) != v]
        c.add("U2 L=%s report path" % name, not bad, "count", "mismatch: %s" % (", ".join(bad) or "none"))
    # U0 recorded only
    for l in L:
        if l.startswith("O46-U0 "):
            print("INFO U0 (recorded only): %s" % l)
    # U3
    cfgtxt = ""
    p = os.path.join(d, "lines-u3-config.txt")
    if os.path.exists(p):
        cfgtxt = open(p, errors="replace").read()
    for le in (5, 20):
        cfg = [kv(l) for l in L if l.startswith("O46-U3CFG ") and kv(l).get("L") == str(le)]
        ok = bool(cfg) and cfg[0].get("scheduler") == "MasterFifoRpcScheduler" and cfg[0].get("handlerCount") == "1" \
            and cfg[0].get("maxQueueLength") == str(le) \
            and ("maxQueueLength=%d;" % le) in cfgtxt and "HeapByteBufAllocator for buffer allocation" in cfgtxt
        c.add("U3 L=%d config" % le, ok, "validity", "cfg=%s heapAllocatorLine=%s" % (
            cfg[0] if cfg else None, "HeapByteBufAllocator for buffer allocation" in cfgtxt))
        ss = [kv(l) for l in L if l.startswith("O46-U3S ") and kv(l).get("L") == str(le)]
        keys = ("queueSize", "callQueueSizeInBytes", "clientPending", "clientTooBig", "clientHeld", "clientOther")
        if len(ss) != 3 or any(num(s, x) is None for s in ss for x in keys):
            c.add("U3 L=%d samples" % le, False, "validity", "need 3 well-formed samples, got %d" % len(ss))
            continue
        q_last = None
        for s in ss:
            q, b, pend = num(s, "queueSize"), num(s, "callQueueSizeInBytes"), num(s, "clientPending")
            over = q > le or b > le * (U3_S + EPS) + BG
            okq = q in (le - 1, le) and q * U3_S <= b <= q * (U3_S + EPS) + BG and pend == q
            c.add("U3 L=%d sample %s" % (le, s.get("sample")), okq, "refute" if over else "count",
                  "queueSize=%d bytes=%d band=[%d,%d] pending=%d" % (q, b, q * U3_S, q * (U3_S + EPS) + BG, pend))
            q_last = q
        f = [kv(l) for l in L if l.startswith("O46-U3 ") and kv(l).get("L") == str(le)]
        if not f or any(num(f[0], x) is None for x in ("held", "tooBig", "other")):
            c.add("U3 L=%d outcomes" % le, False, "validity", "missing or malformed")
            continue
        h, tb, o = num(f[0], "held"), num(f[0], "tooBig"), num(f[0], "other")
        c.add("U3 L=%d outcomes" % le, h == q_last and tb == U3_N - q_last and o == 0, "refute" if h > le else "count",
              "held=%d tooBig=%d other=%d (exp %d/%d/0)" % (h, tb, o, q_last, U3_N - q_last))
        print("INFO U3 L=%d after release (recorded only): queueSize=%s callQueueSizeInBytes=%s tablesCreated=%s" % (
            le, f[0].get("afterReleaseQueueSize"), f[0].get("afterReleaseCallQueueSizeInBytes"), f[0].get("tablesCreated")))
    return verdict("unit", c)


# ---------------------------------------------------------------- cluster (A8)
def mband(a):
    return a * S + SV - 8 * MIB, a * 2 * (S + EPS) + SV + 16 * MIB


def arm(c, base, name, le, a, cap):
    d = os.path.join(base, name)
    if not os.path.isdir(d):
        c.add("%s present" % name, False, "validity", "no directory")
        return None
    v = open(os.path.join(d, "validity.txt")).read() if os.path.exists(os.path.join(d, "validity.txt")) else ""
    w = open(os.path.join(d, "warmup.txt")).read() if os.path.exists(os.path.join(d, "warmup.txt")) else ""
    c.add("%s config valid (L=%d)" % (name, le), v.startswith("VALID L=%d " % le), "validity", v.strip() or "missing")
    c.add("%s warm-up" % name, w.startswith("WARMUP OK"), "validity", w.strip() or "missing")
    mem = {}
    for l in lines(os.path.join(d, "mem.txt"), "MEM "):
        lab = l.split()[1]; mem[lab] = kv(l)
    marks = {}
    for l in lines(os.path.join(d, "marks.txt"), "MARK "):
        marks[l.split()[1]] = num(kv(l), "epoch", float)
    for lab in ("B0", "P", "P2", "DRAIN"):
        if lab not in mem or num(mem[lab], "bytesB") is None:
            c.add("%s MEM %s" % (name, lab), False, "validity", "missing or malformed: %s" % mem.get(lab))
            return None
    if marks.get("WIN_BEGIN") is None or marks.get("WIN_END") is None:
        c.add("%s window marks" % name, False, "validity", "missing")
        return None
    q = os.path.join(d, "qfill-main.out")
    summ = [kv(l) for l in lines(q, "SUMMARY ")]
    holds = [kv(l) for l in lines(q, "QFILL HOLD ")]
    if not summ or any(num(summ[0], x) is None for x in ("held", "tooBig", "other", "tooBigLen", "tooBigSize")):
        c.add("%s client SUMMARY" % name, False, "validity", "missing or malformed")
        return None
    s0 = summ[0]
    held, tb, oth, tbl, tbs = (num(s0, x) for x in ("held", "tooBig", "other", "tooBigLen", "tooBigSize"))
    ctl = name in ("C1", "C2")
    over = cap is None and le < N_C and held > le
    ok = held == a and tb == N_C - a and oth == 0 and (tbs == N_C - a and tbl == 0 if cap == "size" else tbs == 0)
    c.add("%s client outcomes" % name, ok, "refute" if over else ("control" if ctl else "count"),
          "held=%d tooBig=%d (len %d, size %d) other=%d (exp held %d, tooBig %d %s)" % (
              held, tb, tbl, tbs, oth, a, N_C - a, "size" if cap == "size" else "len"))
    for t in (40, 70):
        hs = [h for h in holds if num(h, "t") == t]
        if not hs or num(hs[0], "pending") is None:
            c.add("%s pending at t=%d" % (name, t), False, "validity", "no HOLD line")
            continue
        pend, hld = num(hs[0], "pending"), num(hs[0], "held")
        rej = num(hs[0], "tooBigLen") + num(hs[0], "tooBigSize")
        c.add("%s pending at t=%d" % (name, t), pend == a and hld == 0 and pend + rej == N_C,
              "refute" if (cap is None and le < N_C and pend > le) else ("control" if ctl else "count"),
              "pending=%d heldDone=%d rejected=%d (exp %d/0/%d)" % (pend, hld, rej, a, N_C - a))
    # JMX window
    sam, skipped = [], 0
    for l in lines(os.path.join(d, "samples.txt"), "JMX "):
        k = kv(l); e = num(k, "epoch", float)
        if e is None or not (marks["WIN_BEGIN"] <= e <= marks["WIN_END"]):
            continue
        g, qb = num(k, "numCallsInGeneralQueue"), num(k, "queueSize")
        if g is None or qb is None:
            skipped += 1; continue
        sam.append((g, qb))
    if len(sam) < 10:
        c.add("%s JMX window samples" % name, False, "validity", "%d numeric samples (%d NA skipped)" % (len(sam), skipped))
    else:
        gmax, qmax = max(x[0] for x in sam), max(x[1] for x in sam)
        c.add("%s JMX max numCallsInGeneralQueue" % name, a - 1 <= gmax <= a,
              "refute" if (cap is None and le < N_C and gmax > le) else ("control" if ctl else "count"),
              "max=%d over %d samples (%d NA skipped) band=[%d,%d]" % (gmax, len(sam), skipped, a - 1, a))
        lo, hi = a * S, a * (S + EPS) + BG
        c.add("%s JMX max queueSize bytes" % name, lo <= qmax <= hi,
              "refute" if (cap is None and le < N_C and qmax > le * (S + EPS) + BG) else ("control" if ctl else "count"),
              "max=%d band=[%d,%d]" % (qmax, lo, hi))
    # server counter
    jp = {}
    for l in lines(os.path.join(d, "jmx-points.txt"), "JMX "):
        k = kv(l); jp[k.get("label")] = k
    cb, cd = num(jp.get("B0", {}), "callQueueTooBig"), num(jp.get("DRAIN", {}), "callQueueTooBig")
    if cb is None or cd is None:
        c.add("%s server callQueueTooBig" % name, False, "validity", "B0/DRAIN counter missing")
    else:
        c.add("%s server callQueueTooBig delta" % name, cd - cb == N_C - a, "control" if ctl else "count",
              "delta=%d (exp %d)" % (cd - cb, N_C - a))
    b0 = num(mem["B0"], "bytesB")
    dP, dP2, dD = (num(mem[x], "bytesB") - b0 for x in ("P", "P2", "DRAIN"))
    lo, hi = mband(a)
    for lab, dv in (("P", dP), ("P2", dP2)):
        c.add("%s d[B at %s" % (name, lab), lo <= dv <= hi, "instrument" if ctl else "memory",
              "d=%d (%.2f MiB) band=[%.2f,%.2f] MiB; %.3f MiB per held call" % (dv, dv / MIB, lo / MIB, hi / MIB,
                                                                                 dv / max(a, 1) / MIB))
    c.add("%s d[B at DRAIN (release)" % name, -8 * MIB <= dD <= 16 * MIB, "memory",
          "d=%d (%.2f MiB) band=[-8,16] MiB" % (dD, dD / MIB))
    print("INFO %s recorded only: Total d(P)=%s NMT Internal KB B0/P=%s/%s VmRSS KB B0/P=%s/%s jstat OU KB B0/P=%s/%s" % (
        name, (num(mem["P"], "histTotal") or 0) - (num(mem["B0"], "histTotal") or 0), mem["B0"].get("nmtInternalKB"),
        mem["P"].get("nmtInternalKB"), mem["B0"].get("vmrssKB"), mem["P"].get("vmrssKB"), mem["B0"].get("jstatOU_KB"),
        mem["P"].get("jstatOU_KB")))
    return dP


def cluster(base):
    c = Checks()
    dps = {}
    for name, le, a, cap in ARMS:
        dps[name] = arm(c, base, name, le, a, cap)
    if all(dps.get(n) is not None for n in ("A", "D", "B", "C", "C1")):
        xs = [5, 10, 20, 60, 80]; ys = [dps[n] / MIB for n in ("A", "D", "B", "C", "C1")]
        slope, icpt, r2 = ols(xs, ys)
        lo, hi = 0.95 * S / MIB, 2.05 * (S + EPS) / MIB
        c.add("slope d[B(P) vs held (A,D,B,C,C1)", lo <= slope <= hi and r2 >= 0.98, "memory",
              "slope=%.4f MiB/call intercept=%.2f MiB R2=%.6f (band %.2f-%.2f, R2>=0.98)" % (slope, icpt, r2, lo, hi))
        ratio = dps["C"] / dps["A"] if dps["A"] else float("inf")
        c.add("ratio d[B(P) C/A", 8 <= ratio <= 13, "memory", "ratio=%.3f (band 8-13)" % ratio)
        c.add("memory follows L (C >= 2A and C1 > C)", dps["C"] >= 2 * dps["A"] and dps["C1"] > dps["C"], "memflat",
              "A=%.2f C=%.2f C1=%.2f MiB" % (dps["A"] / MIB, dps["C"] / MIB, dps["C1"] / MIB))
    else:
        c.add("cross-arm relations", False, "validity", "an arm reading is missing")
    return verdict("cluster", c)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("unit", "cluster"):
        print(__doc__); sys.exit(2)
    (unit if sys.argv[1] == "unit" else cluster)(sys.argv[2])
