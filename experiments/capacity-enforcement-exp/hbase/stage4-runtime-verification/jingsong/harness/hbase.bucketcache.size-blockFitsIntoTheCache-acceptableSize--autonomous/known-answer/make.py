#!/usr/bin/env python3
"""Known-answer inputs for analyze.py (o40). Usage: make.py <outdir>. Writes unit-<case>/ and cluster-<case>/ dirs:
unit: pass (-> Confirmed), refute (u1 never stops, no WARN -> Refuted), overshoot (u2 inserted n+40 with WARN -> Partial),
      ctrlfail (cfit WARN and 1500 inserted -> Not confirmed), echo (a WARN line for another path + an O40U line echoed
      in a log message -> must still be Confirmed).
cluster: pass (-> Confirmed), refute (R2 no WARN, inserted D+5 -> Refuted), late (R1 WARN, inserted k+1500 -> Partial),
      ctrlfail (C1 WARN, inserted 15000 -> Not confirmed)."""
import os, sys
I, P = 73728, 69632
U = {"warmup": (64, 66945024, 63597772, None), "u1": (64, 66945024, 63597772, 862), "u2": (64, 66945024, 33472512, 454),
     "u3": (32, 33325056, 31658802, 429), "cfit": (256, 268369920, 254951424, None), "cinmem": (64, 66945024, 63597772, None)}


def uline(name, ins, hwm, phys, fully=0, ev=0, data=2032):
    mb, T, A, n = U[name]
    return ("O40U RESULT %s mb=%d accept=0.95 min=0.85 inMem=false T=%d A=%d hwm=%d hwmItems=%d final=%d finalItems=%d "
            "inserted=%d blockCount=%d dataBlocks=%d otherBlocks=0 evictedBlocks=%d freeSpaceRuns=1 fullyCached=%d "
            "failedInserts=0 allocFail=0 phys0=0/%d physEnd=%d/%d bFirst=66421 serFirst=66414 bLast=16645 serLast=16638 "
            "prefetchMs=9000 timedOut=false epoch=1") % (name, mb, T, A, hwm, hwm // I, hwm, hwm // I, ins, ins - ev, data,
                                                         ev, fully, mb << 20, phys, mb << 20)


def warn(name):
    return "2026-12-08 WARN [hfile-prefetch-1] hfile.HFilePreadReader(110): Interrupting prefetch for file file:/x/test-data/abc/%s/hfile because block hfile_123 of size 66421 doesn't fit" % name


def unit_case(out, case):
    d = os.path.join(out, "unit-" + case); os.makedirs(d, exist_ok=True)
    L, W = [], []
    for name in ("u1", "u2", "u3"):
        n = U[name][3]
        ins, hwm, ph, w = n + 1, (n + 1) * I, (n + 1) * P + 8192, True
        if case == "refute" and name == "u1":
            ins, hwm, ph, w = 2032, 63 * 10**6, 908 * P, False
        if case == "overshoot" and name == "u2":
            ins, hwm, ph = n + 40, (n + 1) * I, (n + 40) * P
        L.append(uline(name, ins, hwm, ph, ev=0 if ins < 900 else ins - 860))
        if w:
            W.append(warn(name))
    if case == "ctrlfail":
        L.append(uline("cfit", 1500, 1500 * I, 1500 * P)); W.append(warn("cfit"))
    else:
        L.append(uline("cfit", 2032, 2032 * I, 2031 * P + 20480 + 4096, fully=1))
    L.append(uline("cinmem", 2032, 863 * I, 900 * P, ev=1170))
    if case == "echo":
        W.append(warn("other"))
        L.append("2026 DEBUG something logged O40U RESULT u1 inserted=5")
    open(os.path.join(d, "lines-TestPrefetchCapacityBound.txt"), "w").write("\n".join(L) + "\n")
    open(os.path.join(d, "warn-interrupting.txt"), "w").write("\n".join(W) + "\n")


C = {"R1": (512, 536739840, 6916), "R2": (1024, 1073479680, 13832), "R3": (1024, 1073479680, 7280),
     "C1": (2048, 2147254272, None), "C2": (512, 536739840, None)}


def cluster_case(out, case):
    d = os.path.join(out, "cluster-" + case); D = 23810
    os.makedirs(os.path.join(d, "load"), exist_ok=True)
    open(os.path.join(d, "load", "hfile-block-counts.txt"), "w").write("BLOCKS DATA %d\nBLOCKS LEAF_INDEX 10\nBLOCKS BLOOM_CHUNK 14\n" % D)
    open(os.path.join(d, "load", "store-files.txt"), "w").write("1650000000 /x/info0/abc\nTOTAL 1 1650000000\n")
    for a, (K, T, k) in C.items():
        o = os.path.join(d, a); os.makedirs(o, exist_ok=True)
        if k:
            ins, ev, w = k + 250, 1300, 1
            if case == "refute" and a == "R2":
                ins, ev, w = D + 5, D + 5 - 13000, 0
            if case == "late" and a == "R1":
                ins, ev = k + 1500, 2500
            phys = min(ins, T // I) * P + 200000
        elif a == "C1":
            ins, ev, w, phys = D + 4, 0, 0, (D + 4) * P + 300000
            if case == "ctrlfail":
                ins, w, phys = 15000, 1, 15000 * P
        else:
            ins, ev, w, phys = D + 4, D + 4 - 6000, 0, 7280 * P
        c = ins - ev
        open(os.path.join(o, "reading-final.txt"), "w").write("READING final epoch=1 physical=%d apparent=%d l2CacheSize=1 l2CacheFreeSize=1 l2CacheCount=%d l2CacheEvictionCount=%d blockCacheFailedInsertionCount=0\n" % (phys, K << 20, c, ev))
        open(os.path.join(o, "stat-final.txt"), "w").write("STAT %d 512 %d /x/bucket.cache\n" % (phys // 512, K << 20))
        open(os.path.join(o, "cache-init-lines.txt"), "w").write("INFO bucket.BucketAllocator: Cache totalSize=%d, buckets=1\n" % T)
        open(os.path.join(o, "warn-interrupting.txt"), "w").write(
            ("WARN Interrupting prefetch for file file:/x/data/default/TestTable/r/info0/abc because block abc_457000000 of size 66644 doesn't fit\n" if w else ""))


if __name__ == "__main__":
    out = sys.argv[1]
    for c in ("pass", "refute", "overshoot", "ctrlfail", "echo"):
        unit_case(out, c)
    for c in ("pass", "refute", "late", "ctrlfail"):
        cluster_case(out, c)
