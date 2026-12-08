#!/usr/bin/env python3
"""Builds synthetic known-answer inputs for analyze.py (o35): unit/{pass,refute,notconf,invalid} and
cluster/{pass,refute,notconf,partial,invalid}. Values are the predicted points of A3/A5, then one field
is broken per variant. Usage: make.py <outdir>"""
import os, sys
MIB = 1048576; BC = 2101248
o = sys.argv[1]

def unit(name, mut):
    d = os.path.join(o, "unit", name); os.makedirs(d, exist_ok=True)
    L = ['O35U WARMUP discarded d0=1 d1=2 d2=3',
         'O35U U3 K=64 d0=100 d1=%d d2=%d deltaConstruct=%d deltaAfterBlocks=0' % (100 + 64 * MIB, 100 + 64 * MIB, 64 * MIB),
         'O35U U3 K=128 d0=100 d1=%d d2=%d deltaConstruct=%d deltaAfterBlocks=0' % (100 + 128 * MIB, 100 + 128 * MIB, 128 * MIB),
         'O35U U1 K=28 constructorThrows=BucketAllocatorException message="Bucket allocator size too small (13); must have room for at least 14 buckets"']
    for k, n, tot, a, u in ((32, 15, 31518720, 62, 4126720), (64, 31, 65138688, 558, 37140480), (128, 63, 132378624, 1550, 103168000)):
        L.append('O35U U1 K=%d N=%d totalSize=%d allocs=%d usedSize=%d maxEnd=%d class7Buckets=%d class7NoFreeSpace=%d allNoFreeSpace=%d class7FreeCountMin=0 class7FreeCountMax=0 exception="CacheFullException:x"' % (k, n, tot, a, u, (n - 1) * BC, n - 13, n - 13, n - 13))
        L.append('O35U U1c K=%d freed=10 class7NoFreeSpaceAfterFree=0 realloc=10 eleventh=CacheFullException maxEndBefore=5 maxEndAfter=5 usedSize=%d' % (k, u))
    for k, a, t in ((32, 504, 33546240), (64, 1008, 67092480), (128, 2016, 134184960)):
        L.append('O35U U1b K=%d N1=%d totalSize=%d allocs=%d usedSize=%d maxEnd=%d exception=CacheFullException' % (k, a // 4, t, a, t, t))
    for k, n, phys, b, fill, used in ((32, 15, 4128768, 186, 62, 4126720), (64, 31, 37158912, 1674, 558, 37140480),
                                      (128, 63, 103219200, 4650, 1550, 103168000), (512, 255, 111476736, 1674, 7502, 111421440)):
        tot = n * BC
        L.append('O35U U2T0 K=%d N=%d totalSize=%d physical=0 apparent=%d B=%d fillAt=%d' % (k, n, tot, k * MIB, b, fill))
        cum = 0; bt = 0
        while cum < b:
            cum = min(b, cum + 100); bt += 1
            p = phys if (cum >= fill or k == 512 and cum == b) else int(phys * cum / max(fill, b))
            L.append('O35U U2S K=%d batch=%d cum=%d physical=%d apparent=%d usedSize=%d maxEnd=%d evictions=%d failedInserts=0' % (k, bt, cum, p, k * MIB, used, tot - BC, 0 if k == 512 else 3))
        L.append('O35U U2 K=%d N=%d totalSize=%d B=%d t0Physical=0 finalPhysical=%d apparent=%d maxPhysical=%d maxUsedSize=%d maxEnd=%d evictions=%d evictedBlocks=1 failedInserts=0 allocationFailCount=0' % (k, n, tot, b, phys, k * MIB, phys, used, tot - BC, 0 if k == 512 else 3))
    L = mut(L)
    open(os.path.join(d, "lines-TestBucketCacheSizeBound.txt"), "w").write("\n".join(L) + "\n")
    open(os.path.join(d, "org.apache.hadoop.hbase.io.hfile.bucket.TestBucketCacheSizeBound.txt"), "w").write(
        "Tests run: 6, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 60 s\n")

ident = lambda L: L
unit("pass", ident)
unit("refute", lambda L: [l.replace("finalPhysical=103219200", "finalPhysical=140000000") for l in L])
unit("notconf", lambda L: [l.replace("evictions=0 evictedBlocks", "evictions=2 evictedBlocks") for l in L])
unit("invalid", lambda L: [l.replace("U2T0 K=64 N=31 totalSize=65138688 physical=0", "U2T0 K=64 N=31 totalSize=65138688 physical=67108864") for l in L])
unit("partial", lambda L: [l.replace("deltaConstruct=%d" % (64 * MIB), "deltaConstruct=%d" % (60 * MIB)) for l in L])

def cluster(name, over):
    base = os.path.join(o, "cluster", name, "out")
    def arm(a, k, phys, l2, ev, full, used=0, direct0=None, directmax=None, cache=True):
        d = os.path.join(base, a); os.makedirs(d, exist_ok=True)
        if k:
            n = k * MIB // BC
            open(os.path.join(d, "cache-init-lines.txt"), "w").write("INFO Cache totalSize=%d, buckets=%d, bucket capacity=2101248\n" % (n * BC, n))
        open(os.path.join(d, "marks.txt"), "w").write("MARK p1-start epoch=1000.0 rsline=1\nSCAN p1 start=1000.0 end=1060.0\nMARK p1-end epoch=1060.0 rsline=2\nSCAN p2 start=1060.0 end=1120.0\nSCAN p3 start=1120.0 end=1180.0\n")
        for i in (1, 2, 3):
            open(os.path.join(d, "pe-p%d.out" % i), "w").write("Finished class org.apache.hadoop.hbase.PerformanceEvaluation$ScanTest in 60000ms\n")
        if cache:
            for f, p in (("stat-t0.txt", 8192), ("stat-end.txt", phys), ("stat-final.txt", phys)):
                open(os.path.join(d, f), "w").write("STAT %d 512 %d /x\n" % (p // 512, k * MIB))
        hdr = "epoch\tphysical\tapparent\tl2CacheSize\tl2CacheEvictionCount\tdirectMemoryUsed\n"
        rows = [(990, 8192 if cache else "NA", l2 if False else 0, 0, direct0), (1100, phys if cache else "NA", l2, ev, directmax), (1150, phys if cache else "NA", l2 // 2, ev, directmax)]
        open(os.path.join(d, "samples.tsv"), "w").write(hdr + "".join("%s\t%s\t%s\t%s\t%s\t%s\n" % (e, p, "NA", x, v, dd if dd is not None else "NA") for e, p, x, v, dd in rows))
        for f, dd in (("reading-t0.txt", direct0), ("reading-end.txt", directmax), ("reading-final.txt", directmax)):
            open(os.path.join(d, f), "w").write("READING x epoch=1 l2CacheSize=%d l2CacheEvictionCount=%d directMemoryUsed=%s\n" % (l2 if f != "reading-t0.txt" else 0, ev if f != "reading-t0.txt" else 0, dd if dd is not None else "NA"))
        open(os.path.join(d, "rs-all-counts.txt"), "w").write("lines=1 freeStartedFull=%d freeStartedUsed=%d freeCompleted=0 caching=1 queueFull=0 logStats=1\n" % (full, used))
    p = {"F64": 37085184, "F128": 103014400, "F256": 234872832, "F1024": 563000000}
    l2 = {"F64": 37000000, "F128": 103000000, "F256": 235000000, "F1024": 564000000}
    p.update(over.get("phys", {})); l2.update(over.get("l2", {}))
    for a, k in (("F64", 64), ("F128", 128), ("F256", 256)):
        arm(a, k, p[a], l2[a], 500, over.get("full", {}).get(a, 20))
    arm("F1024", 1024, p["F1024"], l2["F1024"], over.get("ctrlev", 0), 0)
    arm("BASE", 0, 0, 0, 0, 0, direct0=1000000, directmax=over.get("basemax", 3000000), cache=False)
    for a, k in (("O64", 64), ("O128", 128), ("O256", 256)):
        d0 = 1000000 + k * MIB + over.get("d0off", {}).get(a, 0)
        arm(a, k, 0, 0, 0, 0, direct0=d0, directmax=d0 + 5000000 + over.get("grow", {}).get(a, 0), cache=False)

cluster("pass", {})
cluster("refute", {"phys": {"F128": 140000000}})
cluster("notconf", {"phys": {"F1024": 200000000}})
cluster("partial", {"d0off": {"O128": 20 * MIB}})
cluster("refute2", {"grow": {"O256": 100 * MIB}})
