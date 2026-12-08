#!/usr/bin/env python3
"""Builds synthetic known-answer inputs for analyze.py (o39): unit/{pass,refute,refutedisk,notconf,invalid,partial}
and cluster/{pass,refute,refutedisk,notconf,invalid,partial}. Values sit inside the A3/A5 bands, then one field is
broken per variant. The source-line trap of order 15 is included: every synthetic output also carries an echoed
log line that contains the words 'Used=' and 'Full!' but is not a probe or freeSpace line.
Usage: make.py <outdir>"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import analyze as A  # noqa: E402

MIB = 1048576
o = sys.argv[1]


def unit(name, mut):
    for (L, af, cap, eng) in A.UNIT_ARMS:
        d = os.path.join(o, "unit", name, L)
        os.makedirs(d, exist_ok=True)
        t, a, lo, hi = A.bands(cap, af, 65)
        if af < 1:
            mu = lo + 30 * A.SLOT
            fa = -(-(mu // A.SLOT) // 4) * A.BCAP + 4096
            vals = dict(maxUsedAtCheck=mu, minUsedAtCheck=lo, usedChecks=20, fullCalls=0, maxSampled=mu - A.SLOT,
                        evictedBlocks=4000)
        else:
            fa = t + 4096
            vals = dict(maxUsedAtCheck=0, minUsedAtCheck=0, usedChecks=0, fullCalls=5, maxSampled=t, evictedBlocks=6000)
        if eng != "file":
            fa = -1
        r = dict(label=L, engine=eng, af=af, mf=0.25, capMiB=cap, total=t, acceptable=a, blocksOffered=3 * (t // A.SLOT),
                 serializedLength=65549, finalUsed=lo, evictions=10, failedInserts=0, allocFail=0,
                 fileAllocatedT0=0 if eng == "file" else -1, fileAllocatedBytes=fa, fileApparent=cap * MIB, millis=9000)
        r.update(vals)
        r = mut(L, r)
        line = "PROBE " + " ".join("%s=%s" % kv for kv in r.items())
        open(os.path.join(d, "org.apache.hadoop.hbase.io.hfile.bucket.TestAcceptFactorProbe-output.txt"), "w").write(
            "2026-12-08 INFO echo: freeSpace(\"Used=\" + used) Full! maxUsedAtCheck=999999999999\n" + line + "\n")
        open(os.path.join(d, "org.apache.hadoop.hbase.io.hfile.bucket.TestAcceptFactorProbe.txt"), "w").write(
            "Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 9 s\n")


def setk(arm, **kw):
    def m(L, r):
        if L == arm:
            r.update(kw)
        return r
    return m


unit("pass", lambda L, r: r)
unit("refute", setk("U02", maxUsedAtCheck=2 * 80510976))
unit("refutedisk", setk("U09", fileAllocatedBytes=268369920))
unit("notconf", setk("U04", fullCalls=0))
unit("invalid", setk("U03", fileAllocatedT0=161021952))
unit("partial", setk("U08", fileAllocatedBytes=100000000))


def cluster(name, mut):
    base = os.path.join(o, "cluster", name, "out")
    os.makedirs(os.path.join(base, "load"), exist_ok=True)
    open(os.path.join(base, "load", "store-files.txt"), "w").write("1500000000 x\nTOTAL 1 1500000000\n")
    for (L, eng, cap, af) in A.CL_ARMS:
        d = os.path.join(base, L)
        os.makedirs(d, exist_ok=True)
        t, a, lo, hi = A.bands(cap, af, 195)
        afs = {0.95: "0.95", 0.30: "0.3", 0.60: "0.6", 1.00: "1.0"}[af]
        f = dict(init="INFO Instantiating BucketCache with acceptableFactor: %s, minFactor: 0.25, extraFreeFactor: 0.1\n"
                      "INFO Cache totalSize=%d, buckets=%d, bucket capacity=266240\n" % (afs, t, t // A.BCAP),
                 t0="STAT 160 512 %d x\n" % (cap * MIB), p1="Finished class x in 50000ms\n", p2="Finished class x in 50000ms\n",
                 cnt1="lines=10 freeStartedUsed=5 freeStartedFull=0 maxUsedLogged=%d caching=23000 queueFull=0 allocFailWarn=0\n" % (lo + A.SLOT),
                 cnt2="lines=10 freeStartedUsed=5 freeStartedFull=0 maxUsedLogged=%d caching=23000 queueFull=0 allocFailWarn=0\n" % (lo + A.SLOT),
                 call="lines=20 freeStartedUsed=10 freeStartedFull=0 maxUsedLogged=%d caching=46000 queueFull=0 allocFailWarn=0\n" % (lo + 2 * A.SLOT),
                 l2=lo, evc=10, phys=-(-((lo + 2 * A.SLOT) // A.SLOT) // 4) * A.BCAP + 8192)
        if af == 1.0:
            for k in ("cnt1", "cnt2", "call"):
                f[k] = "lines=20 freeStartedUsed=0 freeStartedFull=4 maxUsedLogged=NA caching=46000 queueFull=0 allocFailWarn=0\n"
            f["phys"], f["l2"] = t + 8192, t - 5 * A.SLOT
        f = mut(L, f)
        w = lambda n, s: open(os.path.join(d, n), "w").write(s)
        w("cache-init-lines.txt", f["init"])
        if eng == "file":
            w("stat-t0.txt", f["t0"])
            w("stat-final.txt", "STAT %d 1 %d x\n" % (f["phys"], cap * MIB))
        w("pe-p1.finished.txt", f["p1"]); w("pe-p2.finished.txt", f["p2"])
        w("rs-p1-counts.txt", f["cnt1"]); w("rs-p2-counts.txt", f["cnt2"]); w("rs-all-counts.txt", f["call"])
        w("samples.tsv", "epoch\tphysical\tl2CacheSize\n1\t0\t0\n2\t0\t%d\n3\t0\t%d\n" % (f["l2"], f["l2"] - 100 * A.SLOT))
        w("reading-t0.txt", "READING t0 epoch=1 l2CacheSize=66560 l2CacheEvictionCount=0\n")
        w("reading-final.txt", "READING final epoch=2 l2CacheSize=%d l2CacheEvictionCount=%d\n" % (f["l2"] - 200 * A.SLOT, f["evc"]))


def cset(arm, **kw):
    def m(L, f):
        if L == arm:
            f.update(kw)
        return f
    return m


cluster("pass", lambda L, f: f)
cluster("refute", cset("A30", call="lines=20 freeStartedUsed=10 freeStartedFull=0 maxUsedLogged=200000000 caching=46000\n"))
cluster("refutedisk", cset("A30r", phys=530000000))
cluster("notconf", cset("A100", call="lines=20 freeStartedUsed=0 freeStartedFull=0 maxUsedLogged=NA caching=46000\n"))
cluster("invalid", cset("A60", init="INFO Instantiating BucketCache with acceptableFactor: 0.95, minFactor: 0.25,\n"))
cluster("partial", cset("A60r", phys=100000000))
