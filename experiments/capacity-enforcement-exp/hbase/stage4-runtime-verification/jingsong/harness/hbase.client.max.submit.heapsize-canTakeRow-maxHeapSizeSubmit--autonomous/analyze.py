#!/usr/bin/env python3
"""Stage-4 o10 readings check. Implements the frozen bands of A3 (unit) and A6 (cluster) of case-amended.md.
Usage: analyze.py predict <h>            -> print the frozen predictions for a Put heap h
       analyze.py unit <unit-lines.txt>  -> check the unit readings
       analyze.py cluster <out-dir>      -> check the cluster readings
Every band is tagged V (verdict condition), C (validity / control) or T (trace check, recorded, not a verdict condition)."""
import math, re, sys, glob, os

MiB, GiB = 1 << 20, 1 << 30
N, N9 = 26000, 8160
CELL = 10031  # KeyValueCodec bytes per cell: 4-byte length + KeyValue (8 + 19-byte key + 10000 value), no tags
ceil = lambda a, b: -(-a // b)
results = []

def chk(tag, name, ok, detail):
    results.append((tag, name, ok))
    print("%s %-4s %-60s %s" % ("PASS" if ok else "MISS", tag, name, detail))

def unit_pred(h):
    p = {}
    for i, c in zip((1, 2, 3, 4), (MiB, 4 * MiB, 16 * MiB, 64 * MiB)):
        r = ceil(c, h); k = ceil(N, r)
        p["U%d" % i] = dict(C=c, r=r, k=k, last=N - (k - 1) * r, heap=r * h, end=1)
    r6 = ceil(8 * MiB, h); k6 = ceil(N, r6)
    p["U6"] = dict(C=8 * MiB, r=r6, k=k6, last=N - (k6 - 1) * r6, heap=r6 * h, end=1, servers=4)
    ps = (4 * MiB) // h; r7 = 4 * ps; k7 = ceil(N, r7)
    p["U7"] = dict(C=64 * MiB, r=r7, k=k7, last=N - (k7 - 1) * r7, heap=r7 * h, end=0, servers=4, perServer=ps)
    r8 = (4 * MiB) // h; k8 = ceil(N, r8)
    p["U8"] = dict(C=4 * MiB, r=r8, k=k8, last=N - (k8 - 1) * r8, heap=r8 * h, end=0)
    for nm, w in (("U9a", 2 * MiB), ("U9b", 8 * MiB)):
        r = w // h + 1; k = ceil(N9, r)
        p[nm] = dict(W=w, r=r, k=k, last=N9 - (k - 1) * r, heap=r * h, end=0)
    return p

def cluster_pred(h):
    p = {}
    for i, c in zip((1, 2, 3, 4), (MiB, 4 * MiB, 16 * MiB, 64 * MiB)):
        r = ceil(c, h); M = ceil(N, r)
        p["k%d" % i] = dict(n=N, C=c, r=r, calls=(M, M + 2), fullMin=M - 3, req=(0.95 * c, 1.01 * (c + h)))
    r5 = (4 * MiB) // h; M5 = ceil(N, r5)
    p["k5"] = dict(n=N, r=r5, calls=(M5, M5 + 2), reqHi=1.01 * 4 * MiB)
    for nm, w in (("k6a", 4 * MiB), ("k6b", 16 * MiB)):
        r = w // h + 1; M = ceil(N9, r)
        p[nm] = dict(n=N9, W=w, r=r, calls=(M, M + 1), req=(0.95 * w, 1.01 * (w + h)))
    p["k7"] = dict(n=2000, calls=(1, 1), r=2000, req=(2000 * CELL, 1.01 * 2000 * h))
    for nm, c in (("k8a", 4 * MiB), ("k8c", MiB)):
        r = ceil(c, h); M = ceil(N, r)
        p[nm] = dict(n=N, C=c, r=r, calls=(2 * M, 2 * M + 4), med=(r / 2 - 2, r / 2 + 2), reqHi=1.01 * r * h)
    rb = (4 * MiB) // h; Mb = ceil(N // 2, rb)
    p["k8b"] = dict(n=N, r=rb, calls=(2 * Mb, 2 * Mb + 4), reqHi=1.01 * 4 * MiB)
    return p

def predict(h):
    print("h = %d" % h)
    for k, v in unit_pred(h).items(): print("UNIT", k, v)
    for k, v in cluster_pred(h).items(): print("CLUSTER", k, {a: (round(b) if isinstance(b, float) else b) for a, b in v.items()})

def unit(path):
    L = open(path).read().splitlines()
    env = [l for l in L if l.startswith("ENV ")]
    print("ENV:", env[0] if env else "none")
    u0 = [l for l in L if l.startswith("U0 ")]
    h = int(re.search(r"h=(\d+)", u0[0]).group(1)) if u0 else None
    subs = {}
    for l in L:
        if l.startswith("SUBMIT "):
            d = dict(kv.split("=") for kv in l.split()[1:])
            subs.setdefault(d["run"], []).append({k: (int(v) if k != "run" else v) for k, v in d.items()})
    conf = {}
    for l in L:
        if l.startswith("CONF "):
            d = dict(kv.split("=") for kv in l.split()[1:]); conf[d["run"]] = d
    hs = {d["h"] for d in conf.values()}
    print("h from CONF lines:", hs, "U0 h:", h)
    h = int(next(iter(hs))) if len(hs) == 1 else h
    P = unit_pred(h)
    # U0
    m = re.search(r"r=(\d+) firstEnd=(-?\d+) codes=(.*)$", u0[0]) if u0 else None
    r0 = ceil(MiB, h)
    chk("V", "U0 INCLUDE x r then END to the end", bool(m) and m.group(3).strip() == "INCLUDEx%d ENDx%d" % (r0, 200 - r0),
        (m.group(3) if m else "missing") + " (pred INCLUDEx%d ENDx%d)" % (r0, 200 - r0))
    for nm in ("U1", "U2", "U3", "U4", "U6", "U7", "U8", "U9a", "U9b"):
        s = subs.get(nm, []); p = P[nm]
        tag = "T" if nm in ("U7", "U8") else ("C" if nm.startswith("U9") else "V")
        c = conf.get(nm, {})
        if nm in ("U1", "U2", "U3", "U4", "U6", "U7"):
            cok = int(c.get("maxHeapSizeSubmit", -1)) == p["C"]
        elif nm == "U8":
            cok = int(c.get("maxHeapSizeSubmit", -1)) == 4 * MiB and int(c.get("maxHeapSizePerRequest", -1)) == 4 * MiB
        else:
            cok = int(c.get("W", -1)) == p["W"]
        chk("C", "%s configured value reached the controller/mutator" % nm, cok, str({k: c.get(k) for k in ("maxHeapSizeSubmit", "maxHeapSizePerRequest", "maxRowsPerRequest", "W", "servers")}))
        full, last = s[:-1], s[-1:]
        chk(tag, "%s submit count" % nm, len(s) == p["k"], "%d (pred %d)" % (len(s), p["k"]))
        chk(tag, "%s every full submit rows = %d" % (nm, p["r"]), bool(full) and all(x["rows"] == p["r"] for x in full),
            "rows of full submits: %s" % sorted({x["rows"] for x in full}))
        if nm in ("U1", "U2", "U3", "U4", "U6"):
            lo, hi = p["C"], p["C"] + h
            chk(tag, "%s every full submit heap in [C, C+h) = [%d, %d)" % (nm, lo, hi), all(lo <= x["heap"] < hi for x in full),
                "heaps: %s" % sorted({x["heap"] for x in full}))
            chk(tag, "%s max heap over run < C + h" % nm, max(x["heap"] for x in s) < hi, "max %d" % max(x["heap"] for x in s))
            chk(tag, "%s END fired once in every full submit, 0 in the last" % nm,
                all(x["end"] == 1 for x in full) and all(x["end"] == 0 for x in last), "END counts %s / last %s" % (sorted({x["end"] for x in full}), [x["end"] for x in last]))
        elif nm in ("U7", "U8"):
            chk(tag, "%s every full submit heap = %d (< C) and no END anywhere" % (nm, p["heap"]),
                all(x["heap"] == p["heap"] for x in full) and all(x["end"] == 0 for x in s), "heaps %s END %s" % (sorted({x["heap"] for x in full}), sorted({x["end"] for x in s})))
        else:
            lo, hi = p["W"], p["W"] + h
            chk(tag, "%s every full submit heap in (W, W+h] = (%d, %d]" % (nm, lo, hi), all(lo < x["heap"] <= hi for x in full),
                "heaps: %s" % sorted({x["heap"] for x in full}))
        chk(tag, "%s last submit rows = %d" % (nm, p["last"]), bool(last) and last[0]["rows"] == p["last"], "%s" % [x["rows"] for x in last])
        if nm in ("U6", "U7"):
            chk(tag, "%s full submits on 4 servers, maxServerHeap <= 4 MiB" % nm,
                all(x["servers"] == 4 and x["maxServerHeap"] <= 4 * MiB for x in full), "maxServerHeap %s" % sorted({x["maxServerHeap"] for x in full}))
        if nm == "U6":
            chk("T", "U6 maxServerHeap = r/4 * h = %d" % (p["r"] // 4 * h), all(x["maxServerHeap"] == p["r"] // 4 * h for x in full), "")
    # U5
    s = subs.get("U5", [])
    u5 = [l for l in L if l.startswith("U5 ")]
    big = int(re.search(r"bigHeap=(\d+)", u5[0]).group(1)) if u5 else -1
    r1 = ceil(MiB, h)
    chk("V", "U5 submits: [1 row = big Put, END] [%d, END] [%d]" % (r1, 200 - r1),
        [(x["rows"], x["end"]) for x in s] == [(1, 1), (r1, 1), (200 - r1, 0)] and s[0]["heap"] == big,
        "%s, first heap %s (big %d)" % ([(x["rows"], x["end"]) for x in s], s[0]["heap"] if s else None, big))
    # scaling summary
    mx = [max(x["heap"] for x in subs.get(n, [{"heap": 0}])) for n in ("U1", "U2", "U3", "U4")]
    print("U1-U4 max heap:", mx, "ratios:", [round(b / a, 3) for a, b in zip(mx, mx[1:]) if a])

def parse_out(f):
    t = open(f, errors="replace").read()
    d = {"raw": t}
    m = re.search(r"multiCalls=(\d+) reqMax=(\d+) reqMin=(\d+) reqMedian=(\d+) actionsMax=(\d+) actionsMedian=(\d+) ms=(\d+)", t)
    if m:
        d.update(dict(zip(("calls", "reqMax", "reqMin", "reqMed", "actMax", "actMed", "ms"), map(int, m.groups()))))
    for key, tag in (("req", "REQVALUES"), ("act", "ACTVALUES")):
        m = re.search(tag + r" count=(\d+) sampled=(\d+) \[(.*)\]", t)
        if m:
            d[key + "Vals"] = [int(x) for x in m.group(3).split(",") if x.strip()]
            d[key + "Sampled"] = int(m.group(2))
    m = re.search(r"^h=(\d+)", t, re.M); d["h"] = int(m.group(1)) if m else None
    d["conf"] = (re.search(r"^CONF .*$", t, re.M) or [None])[0] if re.search(r"^CONF .*$", t, re.M) else None
    d["mutator"] = (re.search(r"^MUTATOR (\S+)", t, re.M).group(1) if re.search(r"^MUTATOR (\S+)", t, re.M) else None)
    d["retries"] = len(re.findall(r"attempt=\d+/\d+ failed|Exception", t))
    return d

def jmxdelta(f):
    out = {}
    for l in open(f):
        m = re.match(r"(BEFORE|AFTER) \S+ (\d+) (.*)", l.strip())
        if not m: continue
        kv = dict(x.split("=") for x in m.group(3).split())
        kv = {k.lower(): v for k, v in kv.items()}
        out.setdefault(m.group(2), {})[m.group(1)] = kv
    res = {}
    for port, d in out.items():
        try:
            res[port] = {k: int(float(d["AFTER"][k])) - int(float(d["BEFORE"][k])) for k in ("receivedbytes", "requestsize_num_ops")}
        except Exception as e:
            res[port] = {"error": repr(e)}
    return res

def polledmax(f):
    v = {}
    for l in open(f):
        m = re.match(r"\S+ (\d+) .*RequestSize_max=(\d+)", l, re.I)
        if m: v[m.group(1)] = max(v.get(m.group(1), 0), int(m.group(2)))
    return v

def cluster(d):
    outs = {os.path.basename(f)[:-4]: parse_out(f) for f in glob.glob(os.path.join(d, "k*.out"))}
    hs = {o["h"] for o in outs.values()}
    print("h printed by the probes:", hs)
    h = next(iter(hs))
    P = cluster_pred(h)
    idle = open(os.path.join(d, "idle-16030.txt")).read()
    print("idle:", " | ".join(l.strip() for l in idle.splitlines()))
    for nm in ("k1", "k2", "k3", "k4", "k5", "k6a", "k6b", "k7", "k8a", "k8b", "k8c"):
        o = outs.get(nm); p = P[nm]
        if not o or "calls" not in o:
            chk("C", "%s probe output complete" % nm, False, "missing"); continue
        print("--- %s: %s | mutator %s | calls %d reqMax %d actMax %d actMed %d ms %d" % (nm, o["conf"], o["mutator"], o["calls"], o["reqMax"], o["actMax"], o["actMed"], o["ms"]))
        tag = {"k5": "T", "k8b": "T", "k7": "T", "k6a": "C", "k6b": "C"}.get(nm, "V")
        chk("C", "%s no client retries/exceptions; mutator %s" % (nm, "BufferedMutatorImpl" if nm != "k7" else "-"),
            o["retries"] == 0 and (nm == "k7" or (o["mutator"] or "").endswith("BufferedMutatorImpl")), "retry/exception lines %d" % o["retries"])
        av = o.get("actVals", [])
        chk("C", "%s every call sampled; sum of actions = n = %d" % (nm, p["n"]), o.get("actSampled") == o["calls"] and sum(av) == p["n"],
            "sampled %s of %d, sum %d" % (o.get("actSampled"), o["calls"], sum(av)))
        lo, hi = p["calls"]
        chk(tag, "%s multiCalls in [%d, %d]" % (nm, lo, hi), lo <= o["calls"] <= hi, str(o["calls"]))
        if nm in ("k1", "k2", "k3", "k4", "k6a", "k6b", "k5", "k8b", "k7"):
            chk(tag, "%s actionsMax = %d" % (nm, p["r"]), o["actMax"] == p["r"], str(o["actMax"]))
        if nm in ("k1", "k2", "k3", "k4"):
            nfull = sum(1 for x in av if x == p["r"])
            chk(tag, "%s calls with exactly r = %d actions >= %d" % (nm, p["r"], p["fullMin"]), nfull >= p["fullMin"], "%d; values other than r: %s" % (nfull, sorted(x for x in av if x != p["r"])))
        if "req" in p:
            a, b = p["req"]
            chk(tag, "%s reqMax in [%d, %d]" % (nm, a, b), a <= o["reqMax"] <= b, "%d (= %.4f C)" % (o["reqMax"], o["reqMax"] / p.get("C", p.get("W", 1))))
        if "reqHi" in p:
            chk(tag, "%s reqMax <= %d" % (nm, p["reqHi"]), o["reqMax"] <= p["reqHi"], str(o["reqMax"]))
        if nm in ("k8a", "k8c"):
            a, b = p["med"]
            chk(tag, "%s per-call actions median in [%.0f, %.0f], max <= r = %d, max < 405 (per-request cap not reached)" % (nm, a, b, p["r"]),
                a <= o["actMed"] <= b and o["actMax"] <= p["r"] and o["actMax"] < 405, "median %d max %d; distinct %s" % (o["actMed"], o["actMax"], sorted(set(av))[:12]))
        if nm == "k8b":
            chk(tag, "k8b median actions = 405", o["actMed"] == 405, str(o["actMed"]))
        if o["actMax"]:
            print("     bytes per action at the max call: %.1f (cell block alone %d, h %d)" % (o["reqMax"] / o["actMax"], CELL, h))
        jd = jmxdelta(os.path.join(d, nm + ".jmx")); pm = polledmax(os.path.join(d, nm + ".poll"))
        rb = sum(v.get("receivedbytes", 0) for v in jd.values())
        chk("C", "%s RS delta receivedBytes in [n*%d, 1.01*n*h + 2MB]" % (nm, CELL), p["n"] * CELL <= rb <= 1.01 * p["n"] * h + 2 * MiB,
            "%d (%s)" % (rb, jd))
        if nm.startswith("k8"):
            shares = [v.get("receivedbytes", 0) / rb for v in jd.values()] if rb else []
            chk("C", "%s both RegionServers received 40-60%% of the bytes" % nm, len(shares) == 2 and all(0.4 <= s <= 0.6 for s in shares), str([round(s, 3) for s in shares]))
        bound = 1.01 * (p["C"] + h) if "C" in p and nm in ("k1", "k2", "k3", "k4") else None
        if bound:
            chk("V", "%s polled RS RequestSize_max <= 1.01(C+h) = %d" % (nm, bound), all(v <= bound for v in pm.values()) and pm, str(pm))
        else:
            print("     polled RS RequestSize_max: %s" % pm)
    m1 = [outs[k]["reqMax"] for k in ("k1", "k2", "k3", "k4") if k in outs and "reqMax" in outs[k]]
    print("K1-K4 reqMax:", m1, "ratios:", [round(b / a, 3) for a, b in zip(m1, m1[1:])])

def summary():
    for tag in "VCT":
        r = [x for x in results if x[0] == tag]
        print("SUMMARY %s: %d checks, %d pass, %d miss %s" % (tag, len(r), sum(1 for x in r if x[2]), sum(1 for x in r if not x[2]),
              [x[1] for x in r if not x[2]]))

if __name__ == "__main__":
    if sys.argv[1] == "predict": predict(int(sys.argv[2]))
    elif sys.argv[1] == "unit": unit(sys.argv[2]); summary()
    elif sys.argv[1] == "cluster": cluster(sys.argv[2]); summary()
