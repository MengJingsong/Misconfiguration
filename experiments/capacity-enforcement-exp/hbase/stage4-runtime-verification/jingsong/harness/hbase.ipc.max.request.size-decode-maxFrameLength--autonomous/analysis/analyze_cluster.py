#!/usr/bin/env python3
"""Stage-4 o48 cluster-tier analysis (B3f/B3g as amended A3; frozen with the case file).
Usage: analyze_cluster.py <cluster out dir> [--instcheck]
Each session dir (hbase-site.xml with or without hbase.ipc.max.request.size; absent = 268435456) holds sampler.txt and
one dir per run: W2 runs (sender.out, times.txt, nmt-diff.txt, jmx-before/after.txt, warn.txt), W1 runs (put.out, ...).
MiB = 1048576 B. NMT figures are KB (1024 B), exact.
Frozen bands. W2 accepted (F <= L): C-hold (every connection 'holding', nothing ends it before its hold-end, and the NMT
diff time lies inside every connection's hold), C-warn (0 WARN lines), C-rtb (JMX exceptions.requestTooBig delta 0),
C-mem (NMT Internal committed delta at t_diff in [K(F-1MiB), K*F + 32 MiB]).
W2 rejected (F > L): C-warn (exactly K WARN lines, each naming this F and the configured L), C-rtb (delta == K),
C-end (every connection ends with a response/close/reset/write failure, none 'holding'), C-mem (max sampler Internal in
[t_start, t_diff] minus the last sampler Internal before t_start < K x 16 MiB = 64 MiB at K = 4; NA fails).
W1 below L: P-ok (put OK), P-warn (0 WARN lines). W1 above L: P-fail (put not OK), P-warn (>= 1 WARN lines, each naming
the configured L and an F > L), P-rtb (requestTooBig delta == number of WARN lines).
Tier verdict (B3g): Refuted if a rejected W2 run has Internal peak delta >= K*F/2 or a connection 'holding', or an
above-L W1 put succeeds; else Not confirmed if an accepted W2 run is flat (< K x 16 MiB = 64 MiB at K = 4) or any band fails or a run of the
frozen set is missing (not with --instcheck); else Confirmed - caps.
Recorded only: client exception classes and body bytes, receivedBytes, RSS, BufferPool direct MemoryUsed, rejected-run
NMT diff, W1 elapsed time."""
import os, re, sys
MIB = 1048576
D = sys.argv[1]
IC = "--instcheck" in sys.argv
WARN = re.compile(r"RPC data length of (\d+) received from \S+ is greater than max allowed (\d+)\.")
def mib(x): return "NA" if x is None else "%.2f" % (x / MIB)
def kv(path):
    d = {}
    try:
        for l in open(path, errors="replace"):
            for k, v in re.findall(r"(\w[\w.]*)=(\S+)", l):
                d[k] = v
    except FileNotFoundError:
        pass
    return d
def num(d, k):
    try: return int(d[k])
    except (KeyError, ValueError): return None
def warns(path):
    out = []
    try:
        for l in open(path, errors="replace"):
            m = WARN.search(l)
            if m: out.append((int(m.group(1)), int(m.group(2))))
    except FileNotFoundError:
        pass
    return out
def sender(path):
    hdr, conns = {}, {}
    try:
        for l in open(path, errors="replace"):
            m = re.match(r"^O48-SEND (\d+) (.*)$", l.rstrip("\n"))
            if not m: continue
            ms, rest = int(m.group(1)), m.group(2)
            if rest.startswith("runAll start"):
                hdr = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", rest)}; continue
            mc = re.match(r"conn (\d+) (.*)$", rest)
            if not mc: continue
            c = conns.setdefault(int(mc.group(1)), {}); ev = mc.group(2)
            if ev.startswith("header-written"): c["hdr"] = ms
            elif ev.startswith("sent ") and ev.endswith("holding"): c["holding"] = ms
            elif ev.startswith("hold-end"): c["holdend"] = ms
            elif ev.startswith("write failed"):
                c["fail"] = ms; mb = re.search(r"after (\d+) body bytes", ev); c["failbytes"] = int(mb.group(1)) if mb else None
            elif ev.startswith("response"):
                c.setdefault("resp", ms); me = re.search(r"exception=(\S+)", ev); c["exc"] = me.group(1) if me else "?"
            elif ev.startswith("closed:"): c.setdefault("closed", ms)
            elif ev.startswith("ended:"): c.setdefault("ended", ms)
    except FileNotFoundError:
        pass
    return hdr, conns
def nmt_internal_delta_kb(path):
    try:
        for l in open(path, errors="replace"):
            m = re.search(r"-\s+Internal \(reserved=\d+KB(?: [+-]\d+KB)?, committed=\d+KB(?: ([+-]\d+)KB)?\)", l)
            if m: return int(m.group(1)) if m.group(1) else 0
    except FileNotFoundError:
        pass
    return None
def sampler(path):
    s = []
    try:
        for l in open(path, errors="replace"):
            m = re.match(r"S ms=(\d+) rss_kb=(\S+) internal_kb=(\S+)", l)
            if m and m.group(3).isdigit(): s.append((int(m.group(1)), int(m.group(3)), m.group(2)))
            elif m: s.append((int(m.group(1)), None, m.group(2)))
    except FileNotFoundError:
        pass
    return s

refute, flat, fails, seen = [], [], [], set()
for sess in sorted(os.listdir(D)):
    S = os.path.join(D, sess)
    if not os.path.isfile(os.path.join(S, "hbase-site.xml")): continue
    site = open(os.path.join(S, "hbase-site.xml")).read()
    m = re.search(r"<name>hbase.ipc.max.request.size</name><value>(\d+)</value>", site)
    L = int(m.group(1)) if m else 268435456
    smp = sampler(os.path.join(S, "sampler.txt"))
    print("SESSION %s L=%d (%s MiB, %s) sampler readings=%d" % (sess, L, mib(L), "set" if m else "key absent = default", len(smp)))
    for run in sorted(os.listdir(S)):
        O = os.path.join(S, run)
        if not os.path.isdir(O): continue
        t = kv(os.path.join(O, "times.txt"))
        jb, ja = kv(os.path.join(O, "jmx-before.txt")), kv(os.path.join(O, "jmx-after.txt"))
        rb, ra = num(jb, "requestTooBig"), num(ja, "requestTooBig")
        drtb = None if rb is None or ra is None else ra - rb
        b0, b1 = num(jb, "receivedBytes"), num(ja, "receivedBytes")
        drecv = None if b0 is None or b1 is None else b1 - b0
        W = warns(os.path.join(O, "warn.txt"))
        bands = {}
        if os.path.exists(os.path.join(O, "sender.out")):
            hdr, conns = sender(os.path.join(O, "sender.out"))
            F, K, hold = hdr.get("F"), hdr.get("K"), hdr.get("hold")
            if F is None:
                print("  RUN %s MALFORMED sender.out" % run); fails.append("%s/%s malformed" % (sess, run)); continue
            cl = [conns.get(i, {}) for i in range(K)]
            acc = F <= L
            seen.add((sess, "W2", F, acc))
            ts, tdiff = num(t, "t_start"), num(t, "t_diff")
            ndk = nmt_internal_delta_kb(os.path.join(O, "nmt-diff.txt"))
            nd = None if ndk is None else ndk * 1024
            base = [v for (ms, v, r) in smp if ts is not None and ms < ts and v is not None]
            base = base[-1] if base else None
            win = [v for (ms, v, r) in smp if ts is not None and tdiff is not None and ts <= ms <= tdiff]
            pk = None if (base is None or not win or any(v is None for v in win)) else (max(win) - base) * 1024
            if acc:
                bands["C-hold"] = all(x.get("holding") and x.get("holdend") and tdiff is not None and
                                      x["holding"] <= tdiff <= x["holdend"] and
                                      all(x.get(k) is None or x[k] >= x["holdend"] for k in ("resp", "fail", "ended", "closed"))
                                      for x in cl)
                bands["C-warn"] = len(W) == 0
                bands["C-rtb"] = drtb == 0
                lo, hi = K * (F - MIB), K * F + 32 * MIB
                bands["C-mem"] = nd is not None and lo <= nd <= hi
                if nd is not None and nd < K * 16 * MIB: flat.append("%s/%s" % (sess, run))
                meas = "NMT Internal diff=%s MiB band [%s, %s] (peak-poll d=%s, recorded)" % (mib(nd), mib(lo), mib(hi), mib(pk))
            else:
                bands["C-warn"] = len(W) == K and all(w == (F, L) for w in W)
                bands["C-rtb"] = drtb == K
                bands["C-end"] = all(any(x.get(k) for k in ("resp", "fail", "ended", "closed")) and not x.get("holding") for x in cl)
                bands["C-mem"] = pk is not None and pk < K * 16 * MIB
                if pk is not None and pk >= K * F / 2: refute.append("%s/%s rejected F=%d Internal peak d=%s MiB >= K*F/2" % (sess, run, F, mib(pk)))
                if any(x.get("holding") for x in cl): refute.append("%s/%s rejected F=%d but a connection reached 'holding'" % (sess, run, F))
                meas = "Internal peak-poll d=%s MiB band < %s (NMT diff at t_diff=%s, recorded)" % (mib(pk), mib(K * 16 * MIB), mib(nd))
            rec = " ".join("c%d:%s%s%s" % (i, "hold" if x.get("holding") else "-",
                                          (",resp=" + x.get("exc", "").split(".")[-1]) if x.get("resp") else "",
                                          (",fail@%sMiB" % mib(x.get("failbytes"))) if x.get("fail") else "") for i, x in enumerate(cl))
            fl = [k for k, v in bands.items() if not v]
            fails += ["%s/%s %s" % (sess, run, k) for k in fl]
            print("  RUN %s W2 F=%s MiB K=%d %s | %s | warn=%d dRTB=%s dRecv=%s | %s | %s" % (
                run, mib(F), K, "ACCEPT" if acc else "REJECT", meas, len(W), drtb, drecv, rec,
                "PASS" if not fl else "FAIL(" + ",".join(fl) + ")"))
        elif os.path.exists(os.path.join(O, "put.out")):
            pk = kv(os.path.join(O, "put.out"))
            txt = open(os.path.join(O, "put.out"), errors="replace").read()
            ms_ = re.search(r"start n=(\d+)", txt)
            mr = re.search(r"RESULT (OK|FAIL)", txt)
            if not ms_:
                print("  RUN %s MALFORMED put.out" % run); fails.append("%s/%s malformed" % (sess, run)); continue
            n = int(ms_.group(1)); res = mr.group(1) if mr else "NONE"
            est = n * (MIB + 40) + 200
            below = est < L
            seen.add((sess, "W1", n, below))
            if below:
                bands["P-ok"] = res == "OK"
                bands["P-warn"] = len(W) == 0
            else:
                bands["P-fail"] = res == "FAIL"
                bands["P-warn"] = len(W) >= 1 and all(l2 == L and f > L for (f, l2) in W)
                bands["P-rtb"] = drtb is not None and drtb == len(W)
                if res == "OK": refute.append("%s/%s above-L put n=%d succeeded" % (sess, run, n))
            mc = re.search(r"RESULT FAIL .*? class=(\S+)", txt)
            me = re.search(r"elapsedMs=(\d+)", txt)
            fl = [k for k, v in bands.items() if not v]
            fails += ["%s/%s %s" % (sess, run, k) for k in fl]
            print("  RUN %s W1 n=%d (~%s MiB) %s | result=%s%s elapsedMs=%s | warn=%d F=%s dRTB=%s dRecv=%s MiB | %s" % (
                run, n, mib(est), "BELOW-L" if below else "ABOVE-L", res, (" class=" + mc.group(1)) if mc else "",
                me.group(1) if me else "NA", len(W), sorted(set(f for f, _ in W)), drtb, mib(drecv),
                "PASS" if not fl else "FAIL(" + ",".join(fl) + ")"))
expected = set()
if not IC:
    for sess, L in (("L64", 64), ("Ldef", 256), ("L1G", 1024)):
        for F in (48, 128, 384):
            expected.add((sess, "W2", F * MIB, F <= L))
    expected |= {("L64", "W1", 62, True), ("L64", "W1", 66, False), ("Ldef", "W1", 254, True),
                 ("Ldef", "W1", 258, False), ("L1G", "W1", 258, True)}
missing = expected - seen
print("BANDS: %d band failures%s" % (len(fails), (": " + "; ".join(fails)) if fails else ""))
if missing: print("MISSING runs:", sorted(missing))
if refute:
    v = "Refuted — " + "; ".join(refute)
elif flat or fails or missing or not seen:
    why = []
    if flat: why.append("accepted W2 run(s) flat (< K x 16 MiB): %s" % flat)
    if fails: why.append("band failures: %s" % "; ".join(fails))
    if missing: why.append("missing runs")
    if not seen: why.append("no runs")
    v = "Not confirmed — " + "; ".join(why)
else:
    v = "Confirmed — caps (all bands met%s)" % ("; instcheck subset" if IC else "; same F flips with L, lifted-limit session included")
print("VERDICT cluster:", v)
