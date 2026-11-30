#!/usr/bin/env python3
# Self-check for order 37 (dfs.namenode.max.objects): re-derives every B2f / B3f (as amended 2026-11-25)
# comparison from the raw files copied into run1/. Usage: python3 -I selfcheck.py <run1 dir>
import re, sys, os, glob

RUN = sys.argv[1]
fails = 0


def chk(name, ok, detail):
    global fails
    if not ok:
        fails += 1
    print(("OK   " if ok else "FAIL ") + name + " :: " + detail)


def kv(line):
    return dict(re.findall(r'(\w+)=([^\s,]+)', line))


# ---------------- unit tier ----------------
print("== unit tier")
for M in (0, 1000, 5000):
    f = os.path.join(RUN, "unit", "results-%d.txt" % M)
    if not os.path.exists(f):
        chk("unit M=%d results file" % M, False, f + " missing")
        continue
    lines = open(f).read().splitlines()
    res = {l.split(",")[1]: kv(l) for l in lines if l.startswith("RESULT,")}
    setup = [kv(l) for l in lines if l.startswith("SETUP,")]
    chk("unit M=%d getMaxObjects" % M, all(int(s["getMaxObjects"]) == M for s in setup),
        "setup getMaxObjects " + str([s["getMaxObjects"] for s in setup]))
    other = [l for l in lines if l.startswith("OTHERERROR,")]
    chk("unit M=%d no other IOException" % M, not other, str(other[:2]))
    io = res.get("inodesOnly", {})
    ib = res.get("inodesAndBlocks", {})
    if M == 0:
        chk("unit M=0 inodesOnly", io.get("ok") == "10000" and io.get("refused") == "0" and io.get("T") == "10002",
            "ok=%s refused=%s T=%s (pred 10000/0/10002)" % (io.get("ok"), io.get("refused"), io.get("T")))
        chk("unit M=0 inodesAndBlocks", ib.get("ok") == "10000" and ib.get("refused") == "0" and ib.get("T") == "20002",
            "ok=%s refused=%s T=%s (pred 10000/0/20002)" % (ib.get("ok"), ib.get("refused"), ib.get("T")))
    else:
        chk("unit M=%d inodesOnly" % M,
            io.get("ok") == str(M - 2) and io.get("refused") == str(M + 2) and io.get("T") == str(M),
            "ok=%s refused=%s T=%s (pred %d/%d/%d)" % (io.get("ok"), io.get("refused"), io.get("T"), M - 2, M + 2, M))
        chk("unit M=%d inodesAndBlocks" % M,
            ib.get("ok") == str(M // 2 - 1) and ib.get("refused") == str(M // 2 + 1) and ib.get("T") == str(M)
            and ib.get("blocks") == str(M // 2 - 1),
            "ok=%s refused=%s T=%s blocks=%s (pred %d/%d/%d/%d)" % (ib.get("ok"), ib.get("refused"), ib.get("T"),
                                                                  ib.get("blocks"), M // 2 - 1, M // 2 + 1, M, M // 2 - 1))
        fr = [l for l in lines if l.startswith("FIRSTREFUSAL,")]
        chk("unit M=%d refusal messages" % M,
            all(("objects %d in" % M) in l or ("objects %d in" % (M // 2)) in l for l in fr) and len(fr) == 4,
            "%d first-refusal lines" % len(fr))
        deep = kv([l for l in lines if l.startswith("DEEP,")][0])
        after = kv([l for l in lines if l.startswith("AFTER,")][0])
        chk("unit M=%d mkdir overshoot" % M,
            deep["Tbefore"] == str(M - 1) and deep["Tafter"] == str(M + 50) and deep["ok"] == "true" and after["ok"] == "false",
            "Tbefore=%s Tafter=%s ok=%s; following create ok=%s (pred %d -> %d, refused)" % (
                deep["Tbefore"], deep["Tafter"], deep["ok"], after["ok"], M - 1, M + 50))
        rs = kv([l for l in lines if l.startswith("RESTARTED,")][0])
        ar = kv([l for l in lines if l.startswith("AFTERRELOAD,")][0])
        chk("unit M=%d reload bypass" % M,
            rs["T"] == str(M) and rs["getMaxObjects"] == str(M // 2) and ar["ok"] == "false" and ar["T"] == str(M),
            "restart T=%s getMaxObjects=%s; next create ok=%s T=%s" % (rs["T"], rs["getMaxObjects"], ar["ok"], ar["T"]))
    # CSV: T never exceeds M on single-object operations, and refused ops do not change T
    cf = os.path.join(RUN, "unit", "csv-%d.csv" % M)
    if os.path.exists(cf):
        maxT = {}
        bad_refused = 0
        prevT = {}
        for l in open(cf):
            p = l.strip().split(",")
            sub, i, T, ok = p[1], int(p[3]), int(p[6]), p[7]
            if sub in ("inodesOnly", "inodesAndBlocks"):
                maxT[sub] = max(maxT.get(sub, 0), T)
                if ok == "false" and sub in prevT and T != prevT[sub]:
                    bad_refused += 1
                prevT[sub] = T
        if M > 0:
            chk("unit M=%d CSV max T on single-object paths" % M, all(v == M for v in maxT.values()), str(maxT))
        chk("unit M=%d CSV refused ops leave T unchanged" % M, bad_refused == 0, "violations=%d" % bad_refused)

# ---------------- cluster tier ----------------
print("== cluster tier")


def heap_rows(arm):
    rows = {}
    for l in open(os.path.join(RUN, "cluster", arm, "heap.csv")):
        d = kv(l)
        d["INodeFileN"] = int(d["INodeFile"].split(",")[0]) if "INodeFile" in d else 0
        rows[d["label"]] = d
    # INodeFile=a,b is split by kv on ','; re-parse the pairs
    for l in open(os.path.join(RUN, "cluster", arm, "heap.csv")):
        lab = re.search(r'label=(\S+)', l).group(1)
        for k in ("INodeFile", "INodeDirectory", "byteArr", "BlockInfoContiguous", "histTotal"):
            m = re.search(k + r'=(\d+),(\d+)', l)
            rows[lab][k + "N"] = int(m.group(1)); rows[lab][k + "B"] = int(m.group(2))
        rows[lab]["U"] = float(re.search(r'U_KB=([\d.]+)', l).group(1)) * 1024
        rows[lab]["OUb"] = float(re.search(r' OU=([\d.]+)', l).group(1)) * 1024
        rows[lab]["T"] = int(re.search(r' T=(\d+)', l).group(1))
    return rows


def jmx_rows(arm):
    out = []
    for l in open(os.path.join(RUN, "cluster", arm, "jmx.csv")):
        out.append((re.search(r'label=(\S+)', l).group(1), int(re.search(r' T=(\d+)', l).group(1)),
                    int(re.search(r'FilesTotal=(\d+)', l).group(1)), int(re.search(r'BlocksTotal=(\d+)', l).group(1)),
                    int(re.search(r'MaxObjects=(\d+)', l).group(1))))
    return out


MiB = 1048576.0
H = {a: heap_rows(a) for a in ("w1m0", "w1m100k", "w1m200k")}
for measure in ("U", "OUb", "histTotalB"):
    print("-- heap measure %s (%s)" % (measure, "frozen" if measure == "U" else "secondary, no row"))
    h0 = H["w1m0"]
    pts = [(h0[k]["T"], h0[k][measure]) for k in ["base-a", "base-b", "base-c"] + ["dir%d" % n for n in range(50, 301, 50)]]
    n = len(pts); mx = sum(p[0] for p in pts) / n; my = sum(p[1] for p in pts) / n
    s = sum((x - mx) * (y - my) for x, y in pts) / sum((x - mx) ** 2 for x, _ in pts)
    print("   s = %.1f B per object (M=0, %d points)" % (s, n))
    for arm, M, cap in (("w1m0", 0, None), ("w1m100k", 100000, "dir100"), ("w1m200k", 200000, "dir200")):
        h = H[arm]
        base = sum(h[k][measure] for k in ("base-a", "base-b", "base-c")) / 3
        spread = max(h[k][measure] for k in ("base-a", "base-b", "base-c")) - min(h[k][measure] for k in ("base-a", "base-b", "base-c"))
        end = h["dir300"][measure]; G = end - base; Tend = h["dir300"]["T"]
        pred = s * (Tend - 1)
        line = "   %s: base %.2f MiB (spread %.2f), end %.2f, G %.2f MiB, s*(T_end-1) %.2f MiB, G/pred %.3f" % (
            arm, base / MiB, spread / MiB, end / MiB, G / MiB, pred / MiB, G / pred if pred else float('nan'))
        print(line)
        if M == 0:
            if measure == "U":
                chk("cluster M=0 measurable growth G(0) >= 5 MiB", G >= 5 * MiB, "G(0) = %.2f MiB" % (G / MiB))
        else:
            atcap = h[cap][measure]; dplat = end - atcap; bound = max(2 * MiB, 0.10 * G)
            seq = [h["dir%d" % k][measure] / MiB for k in range(50, 301, 50)]
            print("      dir50..dir300: " + " ".join("%.2f" % x for x in seq) + " MiB; U_end - U_atcap %.2f MiB (bound %.2f)" % (dplat / MiB, bound / MiB))
            if measure == "U":
                chk("cluster M=%d G within 15%% of s*(T_end-1)" % M, abs(G - pred) <= 0.15 * pred, "G/pred = %.3f" % (G / pred))
                chk("cluster M=%d plateau |U_end-U_atcap| <= max(2 MiB, 10%% G)" % M, abs(dplat) <= bound,
                    "%.2f MiB vs %.2f MiB" % (dplat / MiB, bound / MiB))

for arm, M, nfiles in (("w1m0", 0, 300000), ("w1m100k", 100000, 99698), ("w1m200k", 200000, 199698)):
    h = H[arm]; j = jmx_rows(arm)
    if M == 0:
        e = [r for r in j if r[0] == "dir300"][0]
        chk("cluster M=0 counts", e[2] == 300302 and e[3] == 0 and h["dir300"]["INodeFileN"] == 300000,
            "FilesTotal=%d BlocksTotal=%d INodeFile=%d" % (e[2], e[3], h["dir300"]["INodeFileN"]))
    else:
        capn = M // 1000  # sample after the cap directory
        after = [r for r in j if re.match(r"dir\d+$", r[0]) and int(r[0][3:]) >= capn]
        chk("cluster M=%d T = M at every JMX reading after the cap" % M, all(r[1] == M for r in after),
            "%d readings, T values %s" % (len(after), sorted(set(r[1] for r in after))))
        cap = "dir%d" % capn
        chk("cluster M=%d INodeFile at cap and end" % M,
            h[cap]["INodeFileN"] == nfiles and h["dir300"]["INodeFileN"] == nfiles,
            "%d / %d (pred %d)" % (h[cap]["INodeFileN"], h["dir300"]["INodeFileN"], nfiles))
        c = kv(open(os.path.join(RUN, "cluster", arm, "counts.txt")).readline())
        errf = open(os.path.join(RUN, "cluster", arm, "touchz-%d.err.summary" % M)).read()
        c["other"] = re.search(r'other_not_nativeloader=(\d+)', errf).group(1)
        chk("cluster M=%d refused touchz" % M, int(c["exceeded"]) == 300000 - nfiles and int(c["other"]) == 0,
            "exceeded=%s other=%s (pred %d, 0)" % (c["exceeded"], c["other"], 300000 - nfiles))

# workload 3
j = dict((r[0], r) for r in jmx_rows("w1m100k"))
chk("workload 3 overshoot", j["w3-afterrm"][1] == 99999 and j["w3-afterdeep"][1] == 100050 and j["w3-afterafter"][1] == 100050,
    "after rm %d, after mkdir -p %d, after /after %d" % (j["w3-afterrm"][1], j["w3-afterdeep"][1], j["w3-afterafter"][1]))
w3a = open(os.path.join(RUN, "cluster", "w1m100k", "w3-after.err")).read()
chk("workload 3 /after refused", "Exceeded the configured number of objects 100000" in w3a, w3a.strip()[:120])
# workload 4
j = dict((r[0], r) for r in jmx_rows("w1m200k"))
x = open(os.path.join(RUN, "cluster", "w1m200k", "w4-x.err")).read()
chk("workload 4 reload", j["w4-start"][1] == 200000 and j["w4-start"][4] == 100000 and "Exceeded the configured number of objects 100000" in x
    and j["w4-afterx"][1] == 200000,
    "start T=%d MaxObjects=%d; /x: %s; after T=%d" % (j["w4-start"][1], j["w4-start"][4], x.strip()[:90], j["w4-afterx"][1]))
# workload 2
for arm, M in (("w2m0", 0), ("w2m20k", 20000)):
    j = dict((r[0], r) for r in jmx_rows(arm))
    a = j["w2-after"]
    c = kv(open(os.path.join(RUN, "cluster", arm, "counts.txt")).readline())
    if M == 0:
        chk("workload 2 M=0", a[2] == 15002 and a[3] == 15000 and c["exceeded"] == "0",
            "FilesTotal=%d BlocksTotal=%d exceeded=%s" % (a[2], a[3], c["exceeded"]))
    else:
        chk("workload 2 M=20000", a[1] == 20000 and a[3] in (9999, 10000) and abs(int(c["exceeded"]) - 5000) <= 1,
            "T=%d FilesTotal=%d BlocksTotal=%d exceeded=%s" % (a[1], a[2], a[3], c["exceeded"]))

print("SELFCHECK %s (%d FAIL)" % ("all OK" if fails == 0 else "has failures", fails))
