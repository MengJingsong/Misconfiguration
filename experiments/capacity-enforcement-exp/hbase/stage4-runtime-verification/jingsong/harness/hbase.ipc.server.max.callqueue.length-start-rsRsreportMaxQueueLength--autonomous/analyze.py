#!/usr/bin/env python3
"""Stage-4 o47 analysis (frozen with the design): turns raw outputs into band checks and a verdict per tier.

Usage: analyze.py unit <lines-file>            (O47U lines from TestMasterFifoRsReportQueueCap)
       analyze.py cluster <out-dir> [arms...]   (default arms C0 C1 C2 C3 P1 P2; dirs <out-dir>/<arm>/)
Prints "BAND ..." lines (PASS/FAIL/NA), then "VERDICT <tier>: <row> — <effect>".

Unit bands (B2f): accepted, rejected, counter, abq, inline, retained (exact); dB = [B(loaded) - [B(base) within
retained x 1,048,592 B +- 3 MiB (A2); retainedAfter = 0.
Cluster bands (B3f as amended A8), k = retained RSReport calls (1 held in the handler + queued):
  valid (VALID line + warm-up answered=3); pending in [k-1, k]; loaded rejected in [expRej, expRej+1] and all of the
  expected type (count / bytes); loaded answered in [expAns-1, expAns]; other = ok = 0; qmax = max numCallsInGeneralQueue
  between PLATEAU and RELEASE = k-1; dB = median(L1..L3) - median(B1..B3) [B bytes in [k*S - a, 2.2*k*S + a]
  (a = ALLOW_MIB); after release: FINAL pending 0, rejected + answered = N, other = 0; the last JMX sample (after A3)
  reads numCallsInGeneralQueue = 0 and queueSize = 0 (A10). Across C1 C2 C3 P1: slope of dB on k in [1.0, 2.2] MiB/call.
  Recorded only (no band): dA = median(A1..A3) - median(B1..B3) (A10), histogram Total, queueSize while held, R^2, hold lines.
"""
import os, re, statistics, sys

S = 1048576
MIB = 1048576.0
ARR = S + 16
UNIT_ALLOW = 3 * 1048576
ALLOW_MIB = 12.0   # A8: Delta-[B allowance per cluster arm (set from the pre-freeze instcheck, before any reading)
N_CLUSTER = 300

UNIT_PRED = {  # arm: (accepted, rejected, counter, abq, inline, retained)
    "U0": (100, 0, 11, 10, 89, 11), "U1": (20, 80, 20, 19, 0, 20), "U2": (50, 50, 50, 49, 0, 50),
    "U3": (80, 20, 80, 79, 0, 80), "U4": (100, 0, 100, 99, 0, 100), "U5": (10, 90, 10, 7, 0, 10)}
UNIT_IC = {"IU0": (14, 0, 11, 10, 3, 11), "IU1": (5, 5, 5, 4, 0, 5)}   # pre-freeze instcheck arms (O47_MODE=instcheck)
# arm: (k retained, expected answered while held, expected rejected, rejection type, N)
CL_PRED = {
    "C0": (11, 289, 0, "rejCount", 300), "C1": (20, 0, 280, "rejCount", 300), "C2": (80, 0, 220, "rejCount", 300),
    "C3": (160, 0, 140, "rejCount", 300), "P1": (300, 0, 0, "rejCount", 300), "P2": (63, 0, 237, "rejBytes", 300),
    # pre-freeze instcheck arms (instrument check only)
    "I1": (3, 0, 3, "rejCount", 6), "I2": (11, 3, 0, "rejCount", 14), "I3": (2, 0, 4, "rejBytes", 6)}

out = []
def band(tier, arm, name, ok, value, expected):
    s = "NA" if ok is None else ("PASS" if ok else "FAIL")
    out.append((tier, arm, name, s))
    print("BAND %s %s %s value=%s expected=%s %s" % (tier, arm, name, value, expected, s))
    return ok

def kv(line):
    return dict(re.findall(r"(\w+)=(\S+)", line))

def num(d, k):
    try:
        return float(d[k])
    except (KeyError, ValueError, TypeError):
        return None

# ---------------------------------------------------------------- unit
def unit(path):
    arms = {}
    with open(path) as f:
        for line in f:
            if not line.startswith("O47U arm="):
                continue          # markers: O47U-JVM, O47U-WARMUP-DONE, O47U-CHECK; anything else ignored
            d = kv(line)
            if d.get("arm") in UNIT_PRED or d.get("arm") in UNIT_IC:
                arms[d["arm"]] = d
    pred_set = UNIT_PRED
    if not any(a in arms for a in UNIT_PRED) and any(a in arms for a in UNIT_IC):
        pred_set = UNIT_IC
    names = ["accepted", "rejected", "counter", "abq", "inline", "retained"]
    countok, heapok, after = {}, {}, {}
    for arm, pred in pred_set.items():
        d = arms.get(arm)
        if d is None:
            band("unit", arm, "present", False, "missing", "line")
            countok[arm] = heapok[arm] = after[arm] = None
            continue
        ok = True
        for n, p in zip(names, pred):
            v = num(d, n)
            ok &= bool(band("unit", arm, n, v == p, v, p))
        countok[arm] = ok
        dB, b0, b1 = num(d, "dB"), num(d, "bB0"), num(d, "bB1")
        exp = pred[5] * ARR
        if dB is None or b0 is None or b1 is None or b0 < 0 or b1 < 0:
            heapok[arm] = band("unit", arm, "dB", False, dB, "%d+-%d" % (exp, UNIT_ALLOW))
        else:
            heapok[arm] = band("unit", arm, "dB", abs(dB - exp) <= UNIT_ALLOW, int(dB), "%d+-%d" % (exp, UNIT_ALLOW))
        ra = num(d, "retainedAfter")
        after[arm] = band("unit", arm, "retainedAfter", ra == 0, ra, 0)
    if pred_set is UNIT_IC:
        print("VERDICT unit: (instrument check, arms %s: no verdict)" % " ".join(sorted(arms)))
        return
    r = {a: num(arms[a], "retained") if a in arms else None for a in UNIT_PRED}
    # verdict (B2g)
    if any(v is None for v in r.values()):
        return verdict("unit", "Not confirmed — missing arm", "undetermined")
    if r["U1"] >= 100 or r["U1"] > 20 or r["U2"] > 50 or r["U3"] > 80:
        return verdict("unit", "Refuted — retained > cap (no cap on retention)", "does not cap")
    if r["U1"] == r["U2"] == r["U3"]:
        return verdict("unit", "Refuted — retained equal across L (cap does not follow L)", "does not cap")
    if r["U4"] < 100:
        return verdict("unit", "Not confirmed — U4 control retained < 100", "undetermined")
    if all(countok.values()) and all(heapok.values()) and all(after.values()):
        return verdict("unit", "Confirmed — caps", "caps")
    return verdict("unit", "Partial — a band missed (see BAND FAIL lines)", "undetermined")

# ---------------------------------------------------------------- cluster
def read(p):
    try:
        with open(p) as f:
            return f.read().splitlines()
    except OSError:
        return []

def marks(lines):
    m = {}
    for l in lines:
        g = re.match(r"MARK (\S+) epoch=([0-9.]+)", l)
        if g:
            m[g.group(1)] = float(g.group(2))
    return m

def mem(lines, prefix):
    v = []
    for l in lines:
        g = re.match(r"MEM (%s\d) .*bytesB=(\S+)" % prefix, l)
        if g:
            try:
                v.append(float(g.group(2)))
            except ValueError:
                pass
    return statistics.median(v) if len(v) >= 2 else None   # median of 3; >= 2 valid readings required

def cluster_arm(base, arm):
    k, ans, rej, rtype, n = CL_PRED[arm]
    d = os.path.join(base, arm)
    mk = read(os.path.join(d, "marks.txt"))
    res = {"arm": arm, "k": k}
    band("cluster", arm, "valid", any(l.startswith("VALID ") for l in mk), "VALID line" if any(l.startswith("VALID ") for l in mk) else "absent", "VALID")
    wf = [l for l in read(os.path.join(d, "flood-warm.out")) if l.startswith("FLOOD FINAL")]
    band("cluster", arm, "warmup", bool(wf) and num(kv(wf[-1]), "answered") == 3, (wf[-1][12:] if wf else "absent"), "answered=3")
    ll = [l for l in mk if l.startswith("LOADEDLINE ")]
    L = kv(ll[-1]) if ll else {}
    pend, lrej, lans = num(L, "pending"), num(L, "rejected"), num(L, "answered")
    res["pending"] = pend
    band("cluster", arm, "pending", None if pend is None else (k - 1 <= pend <= k), pend, "[%d,%d]" % (k - 1, k))
    band("cluster", arm, "rejected", None if lrej is None else (rej <= lrej <= rej + 1), lrej, "[%d,%d]" % (rej, rej + 1))
    tv = num(L, rtype)
    band("cluster", arm, "rejType", None if lrej is None or tv is None else (tv == lrej), "%s=%s" % (rtype, tv), "= rejected")
    band("cluster", arm, "answeredHeld", None if lans is None else (ans - 1 <= lans <= ans), lans, "[%d,%d]" % (max(0, ans - 1), ans))
    oth = (num(L, "other") or 0) + (num(L, "ok") or 0) if L else None
    band("cluster", arm, "otherHeld", None if oth is None else oth == 0, oth, 0)
    m = marks(mk)
    q = []
    if "PLATEAU" in m and "RELEASE" in m:
        for l in read(os.path.join(d, "samples.txt")):
            s = kv(l)
            e, v = num(s, "epoch"), num(s, "numCallsInGeneralQueue")
            if e is not None and v is not None and m["PLATEAU"] <= e <= m["RELEASE"]:
                q.append(v)
    qmax = max(q) if q else None
    band("cluster", arm, "qmax", None if qmax is None else qmax == k - 1, qmax, k - 1)
    ml = read(os.path.join(d, "mem.txt"))
    b, lo, a = mem(ml, "B"), mem(ml, "L"), mem(ml, "A")
    dB = None if b is None or lo is None else (lo - b) / MIB
    res["dB"] = dB
    lo_b, hi_b = k * 1.0 - ALLOW_MIB, k * 2.2 + ALLOW_MIB
    band("cluster", arm, "dB_MiB", None if dB is None else lo_b <= dB <= hi_b, None if dB is None else round(dB, 2), "[%.1f,%.1f]" % (lo_b, hi_b))
    fl = [l for l in read(os.path.join(d, "flood-main.out")) if l.startswith("FLOOD FINAL")]
    F = kv(fl[-1]) if fl else {}
    fp, fr, fa, fo = num(F, "pending"), num(F, "rejected"), num(F, "answered"), (num(F, "other") or 0) + (num(F, "ok") or 0)
    band("cluster", arm, "final", None if fp is None else (fp == 0 and fr + fa == n and fo == 0),
         None if fp is None else "pending=%d rej+ans=%d other+ok=%d" % (fp, fr + fa, fo), "pending=0 rej+ans=%d other+ok=0" % n)
    dA = None if b is None or a is None else (a - b) / MIB
    print("RECORD cluster %s dA_MiB=%s (after release - baseline; recorded only, A10: the heap pool keeps freed chunks)" % (arm, None if dA is None else round(dA, 2)))
    last = None
    for l in read(os.path.join(d, "samples.txt")):
        s = kv(l)
        if num(s, "numCallsInGeneralQueue") is not None and num(s, "queueSize") is not None:
            last = s
    band("cluster", arm, "queueAfter", None if last is None else (num(last, "numCallsInGeneralQueue") == 0 and num(last, "queueSize") == 0),
         None if last is None else "numCallsInGeneralQueue=%s queueSize=%s" % (last["numCallsInGeneralQueue"], last["queueSize"]), "0 and 0 (last JMX sample)")
    # recorded only
    hl = read(os.path.join(d, "hold-lines.txt"))
    print("RECORD cluster %s holdBegin=%d holdEnd=%d qsamples=%d" % (arm, sum("HOLD begin" in l for l in hl), sum("HOLD end" in l for l in hl), len(q)))
    return res

def cluster(base, arms):
    res = {a: cluster_arm(base, a) for a in arms}
    main = [a for a in ("C1", "C2", "C3", "P1") if a in res]
    pts = [(res[a]["k"], res[a]["dB"]) for a in main if res[a]["dB"] is not None]
    slope_ok = None
    if len(main) == 4:
        if len(pts) == 4:
            mx = sum(p[0] for p in pts) / 4.0; my = sum(p[1] for p in pts) / 4.0
            sxx = sum((p[0] - mx) ** 2 for p in pts); sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
            syy = sum((p[1] - my) ** 2 for p in pts)
            sl = sxy / sxx; r2 = (sxy * sxy / (sxx * syy)) if syy > 0 else 0.0
            slope_ok = band("cluster", "C1-P1", "slope_MiB_per_call", 1.0 <= sl <= 2.2, round(sl, 4), "[1.0,2.2]")
            print("RECORD cluster slope=%.4f intercept=%.2f R2=%.5f" % (sl, my - sl * mx, r2))
        else:
            slope_ok = band("cluster", "C1-P1", "slope_MiB_per_call", None, "NA", "[1.0,2.2]")
    if set(arms) >= {"C0", "C1", "C2", "C3", "P1", "P2"}:
        p = {a: res[a]["pending"] for a in arms}
        if any(v is None for v in p.values()):
            return verdict("cluster", "Not confirmed — missing reading", "undetermined")
        if any(p[a] >= 270 for a in ("C1", "C2", "C3")):
            return verdict("cluster", "Refuted — C1-C3 retained close to P1 (the key does not cap retention)", "does not cap")
        if p["C1"] == p["C2"] == p["C3"]:
            return verdict("cluster", "Refuted — retained equal for C1, C2, C3 (cap does not follow L)", "does not cap")
        if p["P1"] < 299 or res["P1"]["dB"] is None or res["P1"]["dB"] < 300 - ALLOW_MIB:
            return verdict("cluster", "Not confirmed — positive control P1 failed", "undetermined")
        held = [t for t in out if t[0] == "cluster" and t[1] in ("C1", "C2", "C3") and t[2] == "answeredHeld" and t[3] != "PASS"]
        if held:
            return verdict("cluster", "Not confirmed — answered > 0 in C1-C3 while held (handler not held)", "undetermined")
    else:
        print("VERDICT cluster: (instrument check, arms %s: no verdict)" % " ".join(arms))
        return
    fails = [t for t in out if t[0] == "cluster" and t[3] != "PASS"]
    if not fails:
        return verdict("cluster", "Confirmed — caps", "caps")
    return verdict("cluster", "Partial — %d band(s) missed or NA (see BAND lines)" % len(fails), "undetermined")

def verdict(tier, row, effect):
    print("VERDICT %s: %s | effect=%s" % (tier, row, effect))

if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "unit":
        unit(sys.argv[2])
    elif len(sys.argv) >= 3 and sys.argv[1] == "cluster":
        cluster(sys.argv[2], sys.argv[3:] or ["C0", "C1", "C2", "C3", "P1", "P2"])
    else:
        print(__doc__); sys.exit(2)
