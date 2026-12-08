#!/usr/bin/env python3
"""Stage-4 o39 analysis: applies the frozen bands of amendments A3 (unit) and A5 (cluster) of
hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous to a run folder; prints one line per check,
the recorded-only values, and a verdict per tier.

Usage: analyze.py unit <dir>      <dir> holds U01..U11/ (each with the surefire *TestAcceptFactorProbe.txt and
                                  *-output.txt) or a probe-lines.txt plus per-arm surefire .txt reports
       analyze.py cluster <dir>   <dir> holds out/<arm>/ for A95 A30 A60 A100 S256 O30 O95 A100r A60r A30r A95r
Verdict mapping (A3 / A5): Invalid > Refuted > Not confirmed > Partial > Confirmed (the first that applies)."""
import glob, math, os, re, struct, sys

MIB = 1024 * 1024
SLOT = 66560
BCAP = 4 * SLOT          # bucket capacity with the single size {66560}
EXT = 65536              # unit: extent-tree / metadata allowance on the physical reading
EXT_C = MIB              # cluster: same allowance, plus hbase:meta/namespace slots written at startup


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def total_size(cap_mib):
    return (cap_mib * MIB // BCAP) * BCAP


def acceptable(total, af):
    # BucketCache.acceptableSize(): (long) Math.floor(totalSize * acceptableFactor), long*float in float precision
    return int(math.floor(f32(f32(float(total)) * f32(af))))


def bands(cap_mib, af, writers_q):
    """writers_q = W*(Q+1): the most slots one check interval can add (A3/A5)."""
    t = total_size(cap_mib)
    a = acceptable(t, af)
    k = a // SLOT
    lo = (k + 1) * SLOT
    hi = (k + writers_q) * SLOT
    return t, a, lo, hi


def phys_band(lo, hi, ext):
    hi_buckets = -(-(hi // SLOT) // 4)
    return int(0.97 * lo), int(1.03 * hi_buckets * BCAP) + ext


def kv(line):
    d = {}
    for m in re.finditer(r'(\w+)=(\S+)', line):
        d[m.group(1)] = m.group(2)
    return d


def I(d, k, default=None):
    try:
        return int(float(d[k]))
    except Exception:
        return default


class Judge:
    def __init__(self, tier):
        self.tier = tier
        self.flags = {"Invalid": [], "Refuted": [], "Not confirmed": [], "Partial": []}
        self.n = 0

    def check(self, ok, cls, name, detail):
        self.n += 1
        print("%s %-4s %-16s %s :: %s" % (self.tier, "OK" if ok else "MISS", "" if ok else "[" + cls + "]", name, detail))
        if not ok:
            self.flags[cls].append(name)

    def rec(self, name, detail):
        print("%s REC  %-16s %s :: %s" % (self.tier, "", name, detail))

    def verdict(self):
        for cls in ("Invalid", "Refuted", "Not confirmed", "Partial"):
            if self.flags[cls]:
                v = {"Refuted": "Refuted — does not cap", "Partial": "Partial — caps"}.get(cls, cls)
                print("%s VERDICT: %s (%s)" % (self.tier, v, "; ".join(self.flags[cls])))
                return v
        print("%s VERDICT: Confirmed — caps (%d checks met)" % (self.tier, self.n))
        return "Confirmed — caps"


UNIT_ARMS = [("U01", 0.95, 256, "file"), ("U02", 0.30, 256, "file"), ("U03", 0.60, 256, "file"),
             ("U04", 1.00, 256, "file"), ("U05", 0.95, 128, "file"), ("U06", 0.95, 128, "file"),
             ("U07", 1.00, 256, "file"), ("U08", 0.60, 256, "file"), ("U09", 0.30, 256, "file"),
             ("U10", 0.95, 256, "file"), ("U11", 0.30, 256, "offheap")]


def surefire_counts(paths):
    c = None
    for r in paths:
        for l in open(r, errors="replace"):
            m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)', l)
            if m:
                c = tuple(int(x) for x in m.groups())
    return c


def unit(d):
    J = Judge("UNIT")
    for (L, af, cap, eng) in UNIT_ARMS:
        ad = os.path.join(d, L)
        rep = [p for p in glob.glob(os.path.join(ad, "*TestAcceptFactorProbe.txt"))]
        out = glob.glob(os.path.join(ad, "*TestAcceptFactorProbe-output.txt"))
        line = None
        for o in out:
            for l in open(o, errors="replace"):
                if l.startswith("PROBE ") and ("label=%s " % L) in l:
                    line = l.strip()
        c = surefire_counts(rep)
        J.check(c == (1, 0, 0, 0) and line is not None, "Invalid", "%s surefire 1/0/0/0 and PROBE line" % L,
                "%s %s" % (c, "line" if line else "no line"))
        if line is None:
            continue
        r = kv(line)
        t, a, lo, hi = bands(cap, af, 1 * 65)
        J.check(r.get("engine") == eng and abs(float(r.get("af", -1)) - af) < 1e-6 and I(r, "capMiB") == cap
                and abs(float(r.get("mf", -1)) - 0.25) < 1e-6, "Invalid", "%s arm settings" % L,
                "engine=%s af=%s mf=%s capMiB=%s" % (r.get("engine"), r.get("af"), r.get("mf"), r.get("capMiB")))
        J.check(I(r, "total") == t and I(r, "acceptable") == a, "Invalid", "%s totalSize and acceptableSize()" % L,
                "total=%s (exp %d) acceptable=%s (exp %d)" % (r.get("total"), t, r.get("acceptable"), a))
        J.check(I(r, "blocksOffered") == 3 * (t // SLOT) and 0 < I(r, "serializedLength", 0) <= SLOT, "Invalid",
                "%s workload (3x slots, one slot per block)" % L,
                "blocksOffered=%s (exp %d) serializedLength=%s" % (r.get("blocksOffered"), 3 * (t // SLOT), r.get("serializedLength")))
        J.check(I(r, "failedInserts") == 0 and I(r, "allocFail") == 0, "Invalid", "%s failedInserts = allocFail = 0" % L,
                "failedInserts=%s allocFail=%s" % (r.get("failedInserts"), r.get("allocFail")))
        if eng == "file":
            J.check(0 <= I(r, "fileAllocatedT0", -1) <= EXT and I(r, "fileApparent") == cap * MIB, "Invalid",
                    "%s sparse cache file at construction" % L,
                    "fileAllocatedT0=%s fileApparent=%s" % (r.get("fileAllocatedT0"), r.get("fileApparent")))
        mu, ms, uc, ev = I(r, "maxUsedAtCheck"), I(r, "maxSampled"), I(r, "usedChecks"), I(r, "evictedBlocks")
        fa = I(r, "fileAllocatedBytes")
        if af < 1.0:
            if uc == 0:
                J.check(False, "Refuted" if ms is not None and ms > hi else "Not confirmed",
                        "%s check fired (usedChecks > 0)" % L, "usedChecks=0 maxSampled=%s hi=%d" % (ms, hi))
            else:
                J.check(True, "Not confirmed", "%s check fired (usedChecks > 0)" % L, "usedChecks=%d" % uc)
            J.check(ev is not None and ev > 0, "Not confirmed", "%s evictedBlocks > 0" % L, "evictedBlocks=%s" % ev)
            if mu is not None and mu > hi:
                J.check(False, "Refuted", "%s maxUsedAtCheck in [lo, hi]" % L, "%d > hi %d" % (mu, hi))
            else:
                J.check(mu is not None and mu >= lo, "Partial", "%s maxUsedAtCheck in [lo, hi]" % L,
                        "%s in [%d, %d] (acceptable %d; ratio %.4f)" % (mu, lo, hi, a, (mu or 0) / a))
            J.check(ms is not None and ms <= hi, "Refuted", "%s maxSampled <= hi" % L, "%s <= %d" % (ms, hi))
            if eng == "file":
                plo, phi = phys_band(lo, hi, EXT)
                if fa is not None and fa > phi:
                    J.check(False, "Refuted" if fa >= 0.9 * t else "Partial", "%s fileAllocatedBytes in band" % L,
                            "%d > %d (total %d)" % (fa, phi, t))
                else:
                    J.check(fa is not None and fa >= plo, "Partial", "%s fileAllocatedBytes in band" % L,
                            "%s in [%d, %d]" % (fa, plo, phi))
        else:
            J.check(uc == 0 and mu == 0, "Partial", "%s AF 1.00: the check never fires" % L, "usedChecks=%s maxUsedAtCheck=%s" % (uc, mu))
            J.check(I(r, "fullCalls", 0) > 0, "Not confirmed", "%s AF 1.00: Full! path reached (cache filled)" % L,
                    "fullCalls=%s" % r.get("fullCalls"))
            J.check(ev is not None and ev > 0, "Not confirmed", "%s AF 1.00: evictedBlocks > 0" % L, "evictedBlocks=%s" % ev)
            J.check(fa is not None and 0.97 * t <= fa <= cap * MIB + EXT, "Not confirmed",
                    "%s AF 1.00: fileAllocatedBytes ~ totalSize" % L, "%s in [%d, %d]" % (fa, int(0.97 * t), cap * MIB + EXT))
        J.rec("%s recorded" % L, "minUsedAtCheck=%s usedChecks=%s fullCalls=%s finalUsed=%s evictions=%s maxSampled=%s "
              "physical/maxUsedAtCheck=%s millis=%s" % (r.get("minUsedAtCheck"), uc, r.get("fullCalls"), r.get("finalUsed"),
                                                     r.get("evictions"), ms,
                                                     ("%.4f" % (fa / mu)) if (fa and mu and fa > 0) else "NA", r.get("millis")))
    return J.verdict()


CL_ARMS = [("A95", "file", 512, 0.95), ("A30", "file", 512, 0.30), ("A60", "file", 512, 0.60),
           ("A100", "file", 512, 1.00), ("S256", "file", 256, 0.95), ("O30", "offheap", 512, 0.30),
           ("O95", "offheap", 512, 0.95), ("A100r", "file", 512, 1.00), ("A60r", "file", 512, 0.60),
           ("A30r", "file", 512, 0.30), ("A95r", "file", 512, 0.95)]


def readf(p):
    try:
        return open(p, errors="replace").read()
    except Exception:
        return ""


def stat_line(p):
    m = re.search(r'STAT (\d+) (\d+) (\d+)', readf(p))
    return (int(m.group(1)) * int(m.group(2)), int(m.group(3))) if m else (None, None)


def cluster(d):
    J = Judge("CLUSTER")
    out = os.path.join(d, "out")
    J.rec("load store files", readf(os.path.join(out, "load", "store-files.txt")).strip().splitlines()[-1:] or "NA")
    for (L, eng, cap, af) in CL_ARMS:
        ad = os.path.join(out, L)
        t, a, lo, hi = bands(cap, af, 3 * 65)
        init = readf(os.path.join(ad, "cache-init-lines.txt"))
        afs = {0.95: "0.95", 0.30: "0.3", 0.60: "0.6", 1.00: "1.0"}[af]
        ok_init = (("acceptableFactor: %s," % afs) in init and "minFactor: 0.25," in init
                   and ("Cache totalSize=%d, buckets=%d" % (t, t // BCAP)) in init)
        J.check(ok_init, "Invalid", "%s startup lines (AF, minFactor, totalSize)" % L,
                "expect acceptableFactor: %s, totalSize=%d; found=%s" % (afs, t, "yes" if ok_init else repr(init[:300])))
        if eng == "file":
            p0, ap0 = stat_line(os.path.join(ad, "stat-t0.txt"))
            J.check(p0 is not None and p0 <= MIB and ap0 == cap * MIB, "Invalid", "%s sparse cache file at time 0" % L,
                    "physical=%s apparent=%s" % (p0, ap0))
        fin = all("Finished" in readf(os.path.join(ad, "pe-%s.finished.txt" % p)) and
                  "Exception" not in readf(os.path.join(ad, "pe-%s.finished.txt" % p)) for p in ("p1", "p2"))
        J.check(fin, "Invalid", "%s both scan passes finished" % L, "p1/p2 finished=%s" % fin)
        pc = [kv(readf(os.path.join(ad, "rs-%s-counts.txt" % p))) for p in ("p1", "p2")]
        J.check(all(I(x, "caching", 0) > 0 for x in pc), "Not confirmed", "%s blocks cached in each pass" % L,
                "caching p1=%s p2=%s" % (pc[0].get("caching"), pc[1].get("caching")))
        ca = kv(readf(os.path.join(ad, "rs-all-counts.txt")))
        fu, ff = I(ca, "freeStartedUsed", 0), I(ca, "freeStartedFull", 0)
        mu = I(ca, "maxUsedLogged")
        # samples: max l2CacheSize over the 1-s sampler and the t0/final readings
        l2 = []
        sp = os.path.join(ad, "samples.tsv")
        hdr = None
        for l in readf(sp).splitlines():
            f = l.split("\t")
            if hdr is None and "l2CacheSize" in f:
                hdr = f
                continue
            if hdr and len(f) == len(hdr):
                try:
                    l2.append(int(float(f[hdr.index("l2CacheSize")])))
                except Exception:
                    pass
        rf = kv(readf(os.path.join(ad, "reading-final.txt")))
        for x in (kv(readf(os.path.join(ad, "reading-t0.txt"))), rf):
            if I(x, "l2CacheSize") is not None:
                l2.append(I(x, "l2CacheSize"))
        ml2 = max(l2) if l2 else None
        evc = I(rf, "l2CacheEvictionCount")
        pf, apf = stat_line(os.path.join(ad, "stat-final.txt")) if eng == "file" else (None, None)
        if af < 1.0:
            if fu == 0:
                J.check(False, "Refuted" if (ff > 0 or (ml2 or 0) > hi) else "Not confirmed",
                        "%s check fired (Used= lines > 0)" % L, "freeStartedUsed=0 Full!=%d maxL2=%s" % (ff, ml2))
            else:
                J.check(True, "Not confirmed", "%s check fired (Used= lines > 0)" % L, "freeStartedUsed=%d" % fu)
            J.check(evc is not None and evc > 0, "Not confirmed", "%s l2CacheEvictionCount > 0" % L, "evictionCount=%s" % evc)
            if mu is not None and mu > hi:
                J.check(False, "Refuted", "%s max Used= in [lo, hi]" % L, "%d > hi %d" % (mu, hi))
            else:
                J.check(mu is not None and mu >= lo, "Partial", "%s max Used= in [lo, hi]" % L,
                        "%s in [%d, %d] (acceptable %d; ratio %.4f)" % (mu, lo, hi, a, (mu or 0) / a))
            J.check(ml2 is not None and ml2 <= hi, "Refuted", "%s max sampled l2CacheSize <= hi" % L,
                    "%s <= %d (%d samples)" % (ml2, hi, len(l2)))
            if eng == "file":
                plo, phi = phys_band(lo, hi, EXT_C)
                if pf is not None and pf > phi:
                    J.check(False, "Refuted" if pf >= 0.9 * t else "Partial", "%s final physical in band" % L,
                            "%d > %d (total %d)" % (pf, phi, t))
                else:
                    J.check(pf is not None and pf >= plo, "Partial", "%s final physical in band" % L,
                            "%s in [%d, %d]" % (pf, plo, phi))
        else:
            J.check(fu == 0, "Partial", "%s AF 1.00: no Used= line" % L, "freeStartedUsed=%d" % fu)
            J.check(ff > 0, "Not confirmed", "%s AF 1.00: Full! frees (cache filled to totalSize)" % L, "freeStartedFull=%d" % ff)
            J.check(evc is not None and evc > 0, "Not confirmed", "%s AF 1.00: l2CacheEvictionCount > 0" % L, "evictionCount=%s" % evc)
            J.check(pf is not None and 0.97 * t <= pf <= cap * MIB + EXT_C, "Not confirmed",
                    "%s AF 1.00: final physical ~ totalSize" % L, "%s in [%d, %d]" % (pf, int(0.97 * t), cap * MIB + EXT_C))
        r0 = kv(readf(os.path.join(ad, "reading-t0.txt")))
        J.rec("%s recorded" % L, "Used=lines=%d Full!=%d maxUsedLogged=%s maxL2=%s evictions=%s physical=%s "
              "physical/maxUsed=%s queueFull=%s allocFailWarn=%s caching=%s/%s direct t0/final=%s/%s rss t0/final=%s/%s" % (
                  fu, ff, mu, ml2, evc, pf, ("%.4f" % (pf / mu)) if (pf and mu) else "NA", ca.get("queueFull"),
                  ca.get("allocFailWarn"), pc[0].get("caching"), pc[1].get("caching"), r0.get("directMemoryUsed"),
                  rf.get("directMemoryUsed"), r0.get("rssBytes"), rf.get("rssBytes")))
    return J.verdict()


if __name__ == "__main__":
    tier, d = sys.argv[1], sys.argv[2]
    print("# bands: unit W*(Q+1)=65 slots, cluster 3*65=195 slots; slot %d B, bucket %d B" % (SLOT, BCAP))
    for (cap, af) in ((256, 0.30), (256, 0.60), (256, 0.95), (128, 0.95), (512, 0.30), (512, 0.60), (512, 0.95)):
        for wq in ((65,) if cap != 512 else ()) + ((195,) if cap in (512, 256) else ()):
            t, a, lo, hi = bands(cap, af, wq)
            print("# band cap=%d af=%.2f W(Q+1)=%d total=%d acceptable=%d lo=%d hi=%d physical=%s" % (
                cap, af, wq, t, a, lo, hi, phys_band(lo, hi, EXT if wq == 65 else EXT_C)))
    (unit if tier == "unit" else cluster)(d)
