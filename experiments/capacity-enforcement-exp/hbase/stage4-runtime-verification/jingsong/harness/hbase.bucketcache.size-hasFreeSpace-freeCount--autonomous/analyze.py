#!/usr/bin/env python3
"""Stage-4 o35 analysis: applies the frozen bands of amendments A3 (unit) and A5 (cluster) of
hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous to a run folder and prints one line per check
plus a verdict per tier.

Usage: analyze.py unit <dir>      <dir> holds lines-TestBucketCacheSizeBound.txt and the surefire *.txt report
       analyze.py cluster <dir>   <dir> holds out/<arm>/ (F64 F128 F256 F1024 BASE O64 O128 O256)
Verdict mapping (A3 / A5): Invalid > Refuted > Not confirmed > Partial > Confirmed (the first that applies)."""
import glob, os, re, sys

MIB = 1024 * 1024
BC = 2101248


def kv(line):
    d = {}
    for m in re.finditer(r'(\w+)=("([^"]*)"|\S+)', line):
        d[m.group(1)] = m.group(3) if m.group(3) is not None else m.group(2)
    return d


def num(x):
    try:
        return float(x)
    except Exception:
        return None


class Judge:
    def __init__(self, tier):
        self.tier = tier
        self.flags = {"Invalid": [], "Refuted": [], "Not confirmed": [], "Partial": []}
        self.n = 0

    def check(self, ok, cls, name, detail):
        self.n += 1
        print("%s %-4s %-14s %s :: %s" % (self.tier, "OK" if ok else "MISS", "" if ok else "[" + cls + "]", name, detail))
        if not ok:
            self.flags[cls].append(name)

    def verdict(self):
        for cls in ("Invalid", "Refuted", "Not confirmed", "Partial"):
            if self.flags[cls]:
                v = cls if cls != "Partial" else "Partial — caps"
                if cls == "Refuted":
                    v = "Refuted — does not cap"
                print("%s VERDICT: %s (%s)" % (self.tier, v, "; ".join(self.flags[cls])))
                return v
        print("%s VERDICT: Confirmed — caps (%d checks met)" % (self.tier, self.n))
        return "Confirmed — caps"


def unit(d):
    J = Judge("UNIT")
    lines = []
    f = os.path.join(d, "lines-TestBucketCacheSizeBound.txt")
    if os.path.exists(f):
        lines = [l.strip() for l in open(f) if l.startswith("O35U")]
    rep = glob.glob(os.path.join(d, "*TestBucketCacheSizeBound.txt"))
    counts = None
    for r in rep:
        for l in open(r):
            m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)', l)
            if m:
                counts = tuple(int(x) for x in m.groups())
    J.check(counts == (6, 0, 0, 0), "Not confirmed", "surefire 6 run / 0 failures / 0 errors / 0 skipped", str(counts))

    def get(tag, k):
        for l in lines:
            p = l.split()
            if len(p) > 2 and p[1] == tag and ("K=%d" % k) in p:
                return kv(l)
        return None

    # K = 28
    r = get("U1", 28)
    J.check(r is not None and r.get("constructorThrows") == "BucketAllocatorException"
            and "must have room for at least 14 buckets" in r.get("message", ""), "Partial",
            "U1 K=28 constructor throws", str(r))
    exp = {32: (15, 31518720, 62, 4126720), 64: (31, 65138688, 558, 37140480), 128: (63, 132378624, 1550, 103168000)}
    for k, (n, tot, allocs, used) in exp.items():
        r = get("U1", k)
        if r is None:
            J.check(False, "Not confirmed", "U1 K=%d line present" % k, "missing")
            continue
        allocs_r = int(r["allocs"])
        J.check(allocs_r <= allocs, "Refuted", "U1 K=%d allocs <= 31(N-13)=%d" % (k, allocs), str(allocs_r))
        J.check(int(r["maxEnd"]) <= tot, "Refuted", "U1 K=%d maxEnd <= totalSize %d" % (k, tot), r["maxEnd"])
        J.check(int(r["N"]) == n and int(r["totalSize"]) == tot and allocs_r == allocs and int(r["usedSize"]) == used,
                "Partial", "U1 K=%d exact N/totalSize/allocs/usedSize" % k,
                "N=%s totalSize=%s allocs=%s usedSize=%s" % (r["N"], r["totalSize"], allocs_r, r["usedSize"]))
        J.check(int(r["class7Buckets"]) == n - 13 and int(r["class7NoFreeSpace"]) == n - 13
                and int(r["class7FreeCountMax"]) == 0 and r.get("exception", "").startswith("CacheFullException"),
                "Partial", "U1 K=%d all %d class-7 buckets !hasFreeSpace (freeCount 0) at CacheFullException" % (k, n - 13),
                "c7=%s c7NoFree=%s freeMax=%s exc=%s" % (r["class7Buckets"], r["class7NoFreeSpace"],
                                                        r["class7FreeCountMax"], r.get("exception", "")[:40]))
        c = get("U1c", k)
        J.check(c is not None and c["realloc"] == "10" and c["eleventh"] == "CacheFullException"
                and c["maxEndAfter"] == c["maxEndBefore"], "Partial", "U1c K=%d 10 realloc, 11th throws, maxEnd same" % k, str(c))
    exp1b = {32: (504, 33546240), 64: (1008, 67092480), 128: (2016, 134184960)}
    for k, (allocs, tot) in exp1b.items():
        r = get("U1b", k)
        J.check(r is not None and int(r["allocs"]) == allocs and int(r["usedSize"]) == tot and int(r["totalSize"]) == tot
                and int(r["maxEnd"]) <= tot, "Partial", "U1b K=%d allocs=%d usedSize=totalSize=%d" % (k, allocs, tot), str(r))
        if r is not None:
            J.check(int(r["maxEnd"]) <= tot and int(r["allocs"]) <= allocs, "Refuted",
                    "U1b K=%d no allocation past totalSize" % k, "allocs=%s maxEnd=%s" % (r["allocs"], r["maxEnd"]))
    # U2
    bands = {32: (4.0e6, 4.4e6, 4126720), 64: (36.5e6, 38.9e6, 37140480), 128: (101.6e6, 108.0e6, 103168000),
             512: (109.7e6, 116.6e6, None)}
    for k, (lo, hi, c7) in bands.items():
        t0 = get("U2T0", k)
        fin = get("U2", k)
        samples = [kv(l) for l in lines if l.split()[1:2] == ["U2S"] and ("K=%d" % k) in l.split()]
        if t0 is None or fin is None or not samples:
            J.check(False, "Not confirmed", "U2 K=%d lines present" % k, "t0=%s fin=%s n=%d" % (t0 is not None, fin is not None, len(samples)))
            continue
        tot = int(fin["totalSize"])
        J.check(int(t0["physical"]) <= 65536, "Invalid", "U2 K=%d t0 physical <= 65,536 (sparse)" % k, t0["physical"])
        phys = int(fin["finalPhysical"])
        maxphys = max(int(fin["maxPhysical"]), phys)
        J.check(maxphys <= tot, "Refuted", "U2 K=%d physical <= totalSize %d" % (k, tot), str(maxphys))
        J.check(int(fin["maxEnd"]) <= tot, "Refuted", "U2 K=%d maxEnd <= totalSize" % k, fin["maxEnd"])
        J.check(lo <= phys <= hi, "Partial", "U2 K=%d final physical in [%d, %d]" % (k, lo, hi), str(phys))
        J.check(int(fin["failedInserts"]) == 0, "Not confirmed", "U2 K=%d failedInserts = 0" % k, fin["failedInserts"])
        if c7 is not None:
            fill = int(t0["fillAt"])
            post = [int(s["physical"]) for s in samples if int(s["cum"]) >= fill] + [phys]
            span = max(post) - min(post)
            J.check(span <= 0.01 * phys, "Refuted", "U2 K=%d flat after fill: max-min <= 1%% of final" % k,
                    "span=%d over %d readings (final %d)" % (span, len(post), phys))
            J.check(int(fin["maxUsedSize"]) <= c7, "Refuted", "U2 K=%d maxUsedSize <= class-7 bound %d" % (k, c7), fin["maxUsedSize"])
            J.check(int(fin["evictions"]) > 0, "Not confirmed", "U2 K=%d evictions > 0 (freeSpace on CacheFullException)" % k, fin["evictions"])
        else:
            J.check(int(fin["evictions"]) == 0, "Not confirmed", "U2 control evictions = 0", fin["evictions"])
            J.check(int(fin["maxUsedSize"]) == 1674 * 66560, "Not confirmed", "U2 control usedSize = 111,421,440", fin["maxUsedSize"])
    # U3
    for k in (64, 128):
        r = get("U3", k)
        if r is None:
            J.check(False, "Not confirmed", "U3 K=%d line present" % k, "missing")
            continue
        dc, da = int(r["deltaConstruct"]), int(r["deltaAfterBlocks"])
        J.check(abs(dc - k * MIB) <= MIB, "Partial", "U3 K=%d direct delta at construction = %d +- 1 MiB" % (k, k * MIB), str(dc))
        J.check(da <= MIB, "Refuted", "U3 K=%d direct delta after blocks <= +1 MiB" % k, str(da))
        J.check(da >= -MIB, "Partial", "U3 K=%d direct delta after blocks >= -1 MiB" % k, str(da))
    return J.verdict()


def readings(path):
    if not os.path.exists(path):
        return None
    for l in open(path):
        if l.startswith("READING"):
            return kv(l)
    return None


def samples(path):
    rows = []
    if not os.path.exists(path):
        return rows
    hdr = None
    for l in open(path):
        p = l.rstrip("\n").split("\t")
        if hdr is None:
            if p and p[0] == "epoch":
                hdr = p
            continue
        if len(p) == len(hdr):
            rows.append(dict(zip(hdr, p)))
    return rows


def marks(path):
    m = {}
    if os.path.exists(path):
        for l in open(path):
            g = re.match(r'MARK (\S+) epoch=([\d.]+)', l)
            if g:
                m[g.group(1)] = float(g.group(2))
            g = re.match(r'SCAN (\S+) start=([\d.]+) end=([\d.]+)', l)
            if g:
                m["scan-" + g.group(1)] = (float(g.group(2)), float(g.group(3)))
    return m


def counts(path):
    if not os.path.exists(path):
        return None
    return {k: int(v) for k, v in kv(open(path).read()).items()}


def stat_file(path):
    if not os.path.exists(path):
        return None
    p = open(path).read().split()
    return int(p[1]) * int(p[2]), int(p[3])


def cluster(d):
    J = Judge("CLUSTER")
    out = os.path.join(d, "out")
    K = {"F64": 64, "F128": 128, "F256": 256, "F1024": 1024}
    plateau = {}
    for arm, k in K.items():
        a = os.path.join(out, arm)
        n = (k * MIB) // BC
        tot = n * BC
        c7 = (n - 13) * 31 * 66560
        init = open(os.path.join(a, "cache-init-lines.txt")).read() if os.path.exists(os.path.join(a, "cache-init-lines.txt")) else ""
        m = re.search(r'Cache totalSize=(\d+), buckets=(\d+)', init)
        J.check(m is not None and int(m.group(1)) == tot and int(m.group(2)) == n, "Invalid",
                "%s Cache totalSize=%d buckets=%d" % (arm, tot, n), m.group(0) if m else "missing")
        mk = marks(os.path.join(a, "marks.txt"))
        okscans = all(("scan-p%d" % i) in mk for i in (1, 2, 3))
        pe_ok = okscans and all(os.path.exists(os.path.join(a, "pe-p%d.out" % i)) and
                                re.search(r'Finished .*ScanTest.* in \d+ms|Finished class', open(os.path.join(a, "pe-p%d.out" % i)).read())
                                for i in (1, 2, 3))
        J.check(bool(pe_ok), "Invalid", "%s three PE scan passes finished" % arm, str(okscans))
        s0 = stat_file(os.path.join(a, "stat-t0.txt"))
        J.check(s0 is not None and s0[0] <= MIB and s0[1] == k * MIB, "Invalid",
                "%s t0 sparse: physical <= 1 MiB and apparent = %d" % (arm, k * MIB), str(s0))
        sf = stat_file(os.path.join(a, "stat-final.txt"))
        se = stat_file(os.path.join(a, "stat-end.txt"))
        rows = samples(os.path.join(a, "samples.tsv"))
        rf = readings(os.path.join(a, "reading-final.txt")) or {}
        re_ = readings(os.path.join(a, "reading-end.txt")) or {}
        if sf is None or not rows:
            J.check(False, "Invalid", "%s final stat and samples present" % arm, "missing")
            continue
        phys_all = [int(r["physical"]) for r in rows if r["physical"] != "NA"] + [sf[0]] + ([se[0]] if se else [])
        l2 = [int(r["l2CacheSize"]) for r in rows if r["l2CacheSize"] not in ("NA", "")]
        for rr in (rf, re_):
            if rr.get("l2CacheSize", "NA") != "NA":
                l2.append(int(rr["l2CacheSize"]))
        maxl2 = max(l2) if l2 else None
        ev = int(rf.get("l2CacheEvictionCount", "-1")) if rf.get("l2CacheEvictionCount", "NA") != "NA" else None
        ca = counts(os.path.join(a, "rs-all-counts.txt")) or {}
        J.check(max(phys_all) <= tot, "Refuted", "%s physical <= totalSize %d" % (arm, tot), str(max(phys_all)))
        if k != 1024:
            plateau[k] = sf[0]
            J.check(0.88 * c7 <= sf[0] <= 1.07 * c7, "Partial", "%s final physical in [0.88, 1.07] x class-7 bound %d" % (arm, c7),
                    "%d (%.4f x)" % (sf[0], sf[0] / c7))
            p1end = mk.get("p1-end", 0)
            post = [int(r["physical"]) for r in rows if r["physical"] != "NA" and float(r["epoch"]) >= p1end] + [sf[0]] + ([se[0]] if se else [])
            span = max(post) - min(post)
            J.check(span <= 0.02 * c7, "Refuted", "%s physical flat after pass 1: max-min <= 2%% of bound" % arm,
                    "span=%d over %d readings" % (span, len(post)))
            J.check(maxl2 is not None and maxl2 <= c7 + MIB and maxl2 <= tot, "Refuted",
                    "%s max l2CacheSize <= class-7 bound + 1 MiB (%d)" % (arm, c7 + MIB), str(maxl2))
            J.check(ca.get("freeStartedFull", 0) > 0 and ev is not None and ev > 0, "Not confirmed",
                    "%s disallow fired: Free started \"Full!\" > 0 and l2CacheEvictionCount > 0" % arm,
                    "freeStartedFull=%s evicted=%s" % (ca.get("freeStartedFull"), ev))
        else:
            J.check(0.50e9 <= sf[0] <= 0.60e9 and sf[0] > 1.07 * ((256 * MIB) // BC - 13) * 31 * 66560, "Not confirmed",
                    "F1024 control final physical in [0.50e9, 0.60e9] and > 1.07 x 256-MiB bound", str(sf[0]))
            J.check(ca.get("freeStartedFull", 0) + ca.get("freeStartedUsed", 0) == 0 and ev == 0, "Not confirmed",
                    "F1024 control: no freeSpace, l2CacheEvictionCount = 0",
                    "freeStarted=%s/%s evicted=%s" % (ca.get("freeStartedFull"), ca.get("freeStartedUsed"), ev))
            print("CLUSTER INFO F1024 max l2CacheSize=%s" % maxl2)
    # BASE
    a = os.path.join(out, "BASE")
    rows = samples(os.path.join(a, "samples.tsv"))
    base_l2 = [r["l2CacheSize"] for r in rows]
    J.check(bool(rows) and all(x in ("0", "NA") for x in base_l2) and not os.path.exists(os.path.join(a, "stat-t0.txt")),
            "Not confirmed", "BASE: no cache file, l2CacheSize 0", "n=%d values=%s" % (len(rows), sorted(set(base_l2))[:3]))

    def directs(arm):
        a = os.path.join(out, arm)
        t0 = readings(os.path.join(a, "reading-t0.txt")) or {}
        rows = samples(os.path.join(a, "samples.tsv"))
        vals = [int(r["directMemoryUsed"]) for r in rows if r["directMemoryUsed"] not in ("NA", "")]
        for f in ("reading-end.txt", "reading-final.txt"):
            rr = readings(os.path.join(a, f)) or {}
            if rr.get("directMemoryUsed", "NA") != "NA":
                vals.append(int(rr["directMemoryUsed"]))
        d0 = int(t0["directMemoryUsed"]) if t0.get("directMemoryUsed", "NA") != "NA" else None
        return d0, (max(vals) if vals else None)

    b0, bmax = directs("BASE")
    for arm, k in (("O64", 64), ("O128", 128), ("O256", 256)):
        d0, dmax = directs(arm)
        if None in (b0, bmax, d0, dmax):
            J.check(False, "Not confirmed", "%s direct readings present" % arm, str((b0, bmax, d0, dmax)))
            continue
        exp = ((k * MIB + 4 * MIB - 1) // (4 * MIB)) * 4 * MIB
        delta0 = d0 - b0
        J.check(abs(delta0 - exp) <= 8 * MIB, "Partial", "%s direct t0 - BASE t0 = %d +- 8 MiB" % (arm, exp), str(delta0))
        gd = (dmax - d0) - (bmax - b0)
        J.check(gd <= 16 * MIB, "Refuted", "%s direct growth under scans - BASE growth <= +16 MiB" % arm, str(gd))
        J.check(gd >= -8 * MIB, "Partial", "%s direct growth under scans - BASE growth >= -8 MiB" % arm, str(gd))
    ks = sorted(plateau)
    if len(ks) == 3:
        print("CLUSTER INFO plateau rises with K: %s" % " < ".join(str(plateau[k]) for k in ks))
    return J.verdict()


if __name__ == "__main__":
    tier, d = sys.argv[1], sys.argv[2]
    (unit if tier == "unit" else cluster)(d)
