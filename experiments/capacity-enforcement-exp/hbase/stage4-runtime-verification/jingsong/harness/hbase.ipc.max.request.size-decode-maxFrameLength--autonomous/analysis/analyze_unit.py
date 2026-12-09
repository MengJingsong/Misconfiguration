#!/usr/bin/env python3
"""Stage-4 o48 unit-tier analysis (B2f/B2g as amended A2; frozen with the case file).
Usage: analyze_unit.py <dir> [--instcheck]
<dir> holds lines.txt (the O48-* lines of the surefire output), warn.txt (the 'RPC data length of' lines of the same
output) and samples/case-<idx>.csv (ms,pinned,used every 20 ms). MiB = 1048576 B.
Per case: baseline = median pinned in [t_connect-1000, t_connect); accepted (F <= L): t_h = last 'holding' ms over the K
connections, plateau = median pinned in [t_h+1000, t_h+hold*1000-1000], d = plateau - baseline; rejected (F > L):
peak = max pinned in [t_connect, t_sender_done+1000], d = peak - baseline.
Frozen bands. Accepted: A-hold (every connection 'holding' and no response/close/failure before its hold-end),
A-warn (0 WARN lines with this F and L), A-rtb (server requestTooBig delta 0), A-mem (d in [K(F-1MiB), K(F+4MiB)]).
Rejected: R-warn (exactly K WARN lines with this F and L), R-rtb (delta == K), R-end (every connection ends with a
response, close, reset or write failure, none 'holding'), R-mem (d < K * 4 MiB). A missing sample (NA) fails its band.
Tier verdict (B2g): Refuted if a rejected case has d >= K*F/2 or a connection 'holding' (body buffered), or the boundary
differs (F = L rejected or F = L+1 accepted); else Not confirmed if any accepted case is flat (d < 16 MiB) or any band
fails or a case of the frozen set is missing (not with --instcheck); else Confirmed - caps.
Recorded only: client exception class, body bytes before a failure, used() deltas, dReceivedBytes, release after stop."""
import re, sys, statistics
MIB = 1048576
D = sys.argv[1]
IC = "--instcheck" in sys.argv
KV = re.compile(r"(\w+)=(\S+)")
SEND = re.compile(r"^O48-SEND (\d+) (.*)$")
WARN = re.compile(r"RPC data length of (\d+) received from \S+ is greater than max allowed (\d+)\.")

cases, order, cur = {}, [], None
for raw in open(D + "/lines.txt", errors="replace"):
    line = raw.rstrip("\n")
    if line.startswith("O48-CASE "):
        kv = dict(KV.findall(line))
        try:
            idx = int(kv["idx"])
            cur = dict(idx=idx, tag=kv["tag"], L=int(kv["L"]), F=int(kv["F"]), K=int(kv["K"]),
                       hold=int(kv["hold"]), t0=int(kv["t_connect"]), conns={}, end=None)
        except (KeyError, ValueError):
            print("MALFORMED", line[:200]); cur = None; continue
        cases[idx] = cur; order.append(idx)
    elif line.startswith("O48-SEND ") and cur is not None:
        m = SEND.match(line)
        if not m:
            print("MALFORMED", line[:200]); continue
        ms, rest = int(m.group(1)), m.group(2)
        mc = re.match(r"conn (\d+) (.*)$", rest)
        if not mc:
            continue
        c = cur["conns"].setdefault(int(mc.group(1)), {})
        ev = mc.group(2)
        if ev.startswith("header-written"): c["hdr"] = ms
        elif ev.startswith("sent ") and ev.endswith("holding"): c["holding"] = ms
        elif ev.startswith("hold-end"): c["holdend"] = ms
        elif ev.startswith("write failed"):
            c["fail"] = ms; mb = re.search(r"after (\d+) body bytes", ev); c["failbytes"] = int(mb.group(1)) if mb else None
        elif ev.startswith("response"):
            c.setdefault("resp", ms); me = re.search(r"exception=(\S+)", ev); c["exc"] = me.group(1) if me else "?"
        elif ev.startswith("closed:"): c.setdefault("closed", ms); c["closedwhy"] = ev[8:].strip()
        elif ev.startswith("ended:"): c.setdefault("ended", ms)
    elif line.startswith("O48-END ") and cur is not None:
        kv = dict(KV.findall(line))
        try:
            cur["end"] = dict(t1=int(kv["t_sender_done"]), drtb=int(kv["dRequestTooBig"]), drb=int(kv["dReceivedBytes"]))
        except (KeyError, ValueError):
            print("MALFORMED", line[:200])
        cur = None

warns = {}
try:
    for line in open(D + "/warn.txt", errors="replace"):
        m = WARN.search(line)
        if m:
            k = (int(m.group(1)), int(m.group(2))); warns[k] = warns.get(k, 0) + 1
except FileNotFoundError:
    pass

def samples(idx):
    out = []
    try:
        for l in open("%s/samples/case-%d.csv" % (D, idx)):
            p = l.strip().split(",")
            if len(p) == 3 and p[0].isdigit():
                out.append((int(p[0]), int(p[1]), int(p[2])))
    except FileNotFoundError:
        pass
    return out

def med(v): return statistics.median(v) if v else None
def mib(x): return "NA" if x is None else "%.2f" % (x / MIB)

results, refute, flat, fails = [], [], [], []
for idx in order:
    c = cases[idx]
    if c["tag"] == "W":
        print("CASE %d W (warm-up, discarded)" % idx); continue
    L, F, K, hold, t0, e = c["L"], c["F"], c["K"], c["hold"], c["t0"], c["end"]
    acc = F <= L
    S = samples(idx)
    base = med([p for (t, p, u) in S if t0 - 1000 <= t < t0])
    ubase = med([u for (t, p, u) in S if t0 - 1000 <= t < t0])
    conns = [c["conns"].get(i, {}) for i in range(K)]
    nw = warns.get((F, L), 0)
    drtb = e["drtb"] if e else None
    bands = {}
    if acc:
        hs = [x.get("holding") for x in conns]
        th = max(hs) if all(hs) else None
        win = [p for (t, p, u) in S if th is not None and th + 1000 <= t <= th + hold * 1000 - 1000]
        plat = med(win)
        d = None if plat is None or base is None else plat - base
        uplat = med([u for (t, p, u) in S if th is not None and th + 1000 <= t <= th + hold * 1000 - 1000])
        ok_hold = all(x.get("holding") and x.get("holdend") and
                      all(x.get(k) is None or x[k] >= x["holdend"] for k in ("resp", "fail", "ended", "closed"))
                      for x in conns)
        bands["A-hold"] = ok_hold
        bands["A-warn"] = nw == 0
        bands["A-rtb"] = drtb == 0
        lo, hi = K * (F - MIB), K * (F + 4 * MIB)
        bands["A-mem"] = d is not None and lo <= d <= hi
        band_txt = "[%s, %s]" % (mib(lo), mib(hi))
        if d is not None and d < 16 * MIB: flat.append(idx)
        if F == L and (nw > 0 or not all(x.get("holding") for x in conns)):
            refute.append("case %d F=L rejected (boundary differs from the traced '>')" % idx)
        ud = None if uplat is None or ubase is None else uplat - ubase
        meas = "plateau d=%s MiB (used d=%s MiB, recorded)" % (mib(d), mib(ud))
    else:
        t1 = e["t1"] if e else None
        win = [p for (t, p, u) in S if t1 is not None and t0 <= t <= t1 + 1000]
        peak = max(win) if win else None
        d = None if peak is None or base is None else peak - base
        upk = max([u for (t, p, u) in S if t1 is not None and t0 <= t <= t1 + 1000], default=None)
        ended = all(any(x.get(k) for k in ("resp", "fail", "ended", "closed")) and not x.get("holding") for x in conns)
        bands["R-warn"] = nw == K
        bands["R-rtb"] = drtb == K
        bands["R-end"] = ended
        bands["R-mem"] = d is not None and d < K * 4 * MIB
        band_txt = "< %s" % mib(K * 4 * MIB)
        if d is not None and d >= K * F / 2: refute.append("case %d rejected F=%d d=%s MiB >= K*F/2" % (idx, F, mib(d)))
        if any(x.get("holding") for x in conns): refute.append("case %d rejected F=%d but a connection reached 'holding'" % (idx, F))
        ud = None if upk is None or ubase is None else upk - ubase
        meas = "peak d=%s MiB (used d=%s MiB, recorded)" % (mib(d), mib(ud))
    rec = []
    for i, x in enumerate(conns):
        rec.append("c%d:%s%s%s%s" % (i, "hold" if x.get("holding") else "-",
                                     (",resp=" + x.get("exc", "")) if x.get("resp") else "",
                                     (",fail@%sMiB" % mib(x.get("failbytes"))) if x.get("fail") else "",
                                     (",closed+%dms" % (x["closed"] - x["hdr"])) if x.get("closed") and x.get("hdr") and not acc else ""))
    fl = [k for k, v in bands.items() if not v]
    fails += ["case %d %s" % (idx, k) for k in fl]
    print("CASE %d %s L=%s F=%s K=%d %s base=%s MiB %s band %s | warn=%d dRTB=%s dRecvBytes=%s | %s | %s" % (
        idx, c["tag"], mib(L), F if F % MIB else mib(F), K, "ACCEPT" if acc else "REJECT", mib(base), meas, band_txt,
        nw, drtb, e["drb"] if e else "NA", " ".join(rec),
        "PASS" if not fl else "FAIL(" + ",".join(fl) + ")"))
    results.append((idx, c, acc, bands))

expected = set()
if not IC:
    for L in (32, 128, 1024):
        for F in (24, 48, 96, 160):
            expected.add((L * MIB, F * MIB, 4))
    expected |= {(32 * MIB, 33554432, 1), (32 * MIB, 33554433, 1)}
have = set((c["L"], c["F"], c["K"]) for (_, c, _, _) in results)
missing = expected - have
print("BANDS: %d cases, %d band failures%s" % (len(results), len(fails), (": " + "; ".join(fails)) if fails else ""))
if missing: print("MISSING cases:", sorted(missing))
if refute:
    v = "Refuted — " + "; ".join(refute)
elif flat or fails or missing or not results:
    why = []
    if flat: why.append("accepted case(s) flat (d < 16 MiB): %s" % flat)
    if fails: why.append("band failures: %s" % "; ".join(fails))
    if missing: why.append("missing cases")
    if not results: why.append("no cases")
    v = "Not confirmed — " + "; ".join(why)
else:
    v = "Confirmed — caps (all bands met%s)" % ("; instcheck subset" if IC else "; lifted-limit row and boundary included")
print("VERDICT unit:", v)
