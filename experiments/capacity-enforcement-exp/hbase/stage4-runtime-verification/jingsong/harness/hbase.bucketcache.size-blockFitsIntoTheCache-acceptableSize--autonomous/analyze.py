#!/usr/bin/env python3
"""Stage-4 o40 band checks: the frozen bands of amendments A3 (unit) and A5 (cluster) of
hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous. Written and known-answer-tested before the freeze.
Usage: analyze.py unit <unit-dir>        (reads lines-TestPrefetchCapacityBound.txt, warn-interrupting.txt)
       analyze.py cluster <cluster-out>  (reads load/*, <ARM>/reading-final.txt, stat-final.txt, warn-interrupting.txt,
                                          cache-init-lines.txt for ARM in R1 R2 R3 C1 C2)
Prints one CHECK line per band (MET / MISSED), RECORDED lines (not banded) and a final VERDICT line."""
import math, os, re, sys

I = 73728          # the only bucket size (item size)
PAGE = 4096
P = 17 * PAGE      # physical bytes of one slot holding a full data block (serialized 66,414 / ~66,6xx B -> 17 pages)
EXT_U = 65536      # unit allowance: ext4 extent-tree blocks (one leaf per 340 extents, one extent per written slot)
EXT_C = 1 << 20    # cluster allowance: extent tree for up to ~24k slots (~70 leaves) plus hbase:meta/namespace slots
B0 = 20            # cluster allowance in items for blocks of other tables (hbase:meta, hbase:namespace) in L2
LAG_C = 384        # cluster lag bound from source: 3 writers x (64 queued + 64 in the batch being drained)

UNIT = {  # name: (mb, T, A, n_stop)
    "u1": (64, 66945024, 63597772, 862),
    "u2": (64, 66945024, 33472512, 454),
    "u3": (32, 33325056, 31658802, 429),
    "cfit": (256, 268369920, 254951424, None),
    "cinmem": (64, 66945024, 63597772, None),
}
UNIT_D = 2032
CLUSTER = {  # arm: (K MiB, T, A, k = A/I = n_stop)
    "R1": (512, 536739840, 509902848, 6916),
    "R2": (1024, 1073479680, 1019805696, 13832),
    "R3": (1024, 1073479680, 536739840, 7280),
    "C1": (2048, 2147254272, 2039891584, None),
    "C2": (512, 536739840, 509902848, None),
}

checks = []


def check(tag, ok, note):
    checks.append((tag, bool(ok)))
    print("CHECK %-28s %s  %s" % (tag, "MET" if ok else "MISSED", note))
    return bool(ok)


def rec(tag, note):
    print("RECORDED %-25s %s" % (tag, note))


def kv(line):
    return dict(m.groups() for m in re.finditer(r"(\w+)=(\S+)", line))


def unit(d):
    lines = open(os.path.join(d, "lines-TestPrefetchCapacityBound.txt")).read().splitlines()
    warns = open(os.path.join(d, "warn-interrupting.txt")).read().splitlines()
    res = {}
    for ln in lines:
        if ln.startswith("O40U RESULT "):   # only the probe's own stdout lines (a log line may echo the text)
            name = ln.split(" RESULT ", 1)[1].split()[0]
            res[name] = kv(ln)
    def nwarn(name):
        return sum(1 for w in warns if "/%s/hfile " % name in w)
    valid = True
    for name, (mb, T, A, n) in UNIT.items():
        r = res.get(name)
        if r is None:
            valid &= check("V-%s-present" % name, False, "no RESULT line")
            continue
        valid &= check("V-%s-T-A" % name, int(r["T"]) == T and int(r["A"]) == A, "T=%s A=%s (expect %d, %d)" % (r["T"], r["A"], T, A))
        valid &= check("V-%s-dataBlocks" % name, int(r["dataBlocks"]) == UNIT_D, "dataBlocks=%s otherBlocks=%s" % (r["dataBlocks"], r["otherBlocks"]))
        valid &= check("V-%s-fits-item" % name, 0 < int(r["serFirst"]) <= I and int(r["serFirst"]) > 16 * PAGE,
                       "bFirst=%s serFirst=%s (17 pages per slot needs 65,536 < ser <= 73,728)" % (r["bFirst"], r["serFirst"]))
        valid &= check("V-%s-noDrop" % name, int(r["failedInserts"]) == 0 and int(r["allocFail"]) == 0 and r["timedOut"] == "false",
                       "failedInserts=%s allocFail=%s timedOut=%s" % (r["failedInserts"], r["allocFail"], r["timedOut"]))
        p0 = r["phys0"].split("/")[0]
        valid &= check("V-%s-sparse-t0" % name, p0.isdigit() and int(p0) <= PAGE, "phys0=%s (physical/apparent)" % r["phys0"])
    capped_ok = True
    stop_ok = True   # WARN present, prefetch stopped short of the file in every capped arm
    ins = {}
    for name in ("u1", "u2", "u3"):
        if name not in res:
            capped_ok = stop_ok = False
            continue
        mb, T, A, n = UNIT[name]
        r = res[name]
        i = int(r["inserted"]); h = int(r["hwm"]); pe = int(r["physEnd"].split("/")[0]) if r["physEnd"].split("/")[0].isdigit() else -1
        ins[name] = i
        w = nwarn(name)
        capped_ok &= check("U-%s-inserted" % name, n <= i <= n + 2, "inserted=%d band [%d, %d]" % (i, n, n + 2))
        capped_ok &= check("U-%s-hwm" % name, (n - 1) * I <= h <= (n + 2) * I and h < T, "hwm=%d (%.2f items) band [%d, %d], T=%d" % (h, h / I, (n - 1) * I, (n + 2) * I, T))
        capped_ok &= check("U-%s-warn" % name, w == 1, "WARN 'Interrupting prefetch' lines for %s = %d" % (name, w))
        capped_ok &= check("U-%s-notFullyCached" % name, r["fullyCached"] == "0", "fullyCached=%s" % r["fullyCached"])
        capped_ok &= check("U-%s-physical" % name, (n - 1) * P <= pe <= (n + 2) * P + EXT_U, "physEnd=%d band [%d, %d]" % (pe, (n - 1) * P, (n + 2) * P + EXT_U))
        stop_ok &= (w >= 1 and i < UNIT_D - 2)
        rec("U-%s" % name, "final=%s (%s items) evictedBlocks=%s freeSpaceRuns=%s blockCount=%s prefetchMs=%s" % (r["final"], r["finalItems"], r["evictedBlocks"], r["freeSpaceRuns"], r["blockCount"], r["prefetchMs"]))
    ctrl_ok = True
    r = res.get("cfit")
    if r:
        pl = math.ceil(int(r["serLast"]) / PAGE) * PAGE
        pt = (UNIT_D - 1) * P + pl
        pe = int(r["physEnd"].split("/")[0]) if r["physEnd"].split("/")[0].isdigit() else -1
        ctrl_ok &= check("C-cfit-inserted", int(r["inserted"]) == UNIT_D, "inserted=%s" % r["inserted"])
        ctrl_ok &= check("C-cfit-warn", nwarn("cfit") == 0, "WARN=%d" % nwarn("cfit"))
        ctrl_ok &= check("C-cfit-fullyCached", r["fullyCached"] == "1", "fullyCached=%s" % r["fullyCached"])
        ctrl_ok &= check("C-cfit-noEvict", r["evictedBlocks"] == "0", "evictedBlocks=%s" % r["evictedBlocks"])
        ctrl_ok &= check("C-cfit-physical", pt <= pe <= pt + EXT_U, "physEnd=%d band [%d, %d] (serLast=%s)" % (pe, pt, pt + EXT_U, r["serLast"]))
    else:
        ctrl_ok = False
    r = res.get("cinmem")
    if r:
        ctrl_ok &= check("C-cinmem-inserted", int(r["inserted"]) == UNIT_D, "inserted=%s" % r["inserted"])
        ctrl_ok &= check("C-cinmem-warn", nwarn("cinmem") == 0, "WARN=%d" % nwarn("cinmem"))
        ctrl_ok &= check("C-cinmem-evicted", int(r["evictedBlocks"]) >= UNIT_D - 908, "evictedBlocks=%s (>= %d)" % (r["evictedBlocks"], UNIT_D - 908))
        rec("C-cinmem", "hwm=%s (%s items) final=%s physEnd=%s freeSpaceRuns=%s" % (r["hwm"], r["hwmItems"], r["final"], r["physEnd"], r["freeSpaceRuns"]))
    else:
        ctrl_ok = False
    # verdict (A3)
    knobs_follow = len(ins) == 3 and ins["u2"] < ins["u1"] and ins["u3"] < ins["u1"]
    refuted = any(nwarn(n) == 0 and n in ins and ins[n] >= UNIT_D - 2 for n in ("u1", "u2", "u3")) or \
        (len(ins) == 3 and (UNIT["u1"][3] <= ins["u2"] <= UNIT["u1"][3] + 2 or UNIT["u1"][3] <= ins["u3"] <= UNIT["u1"][3] + 2))
    if not valid or not ctrl_ok:
        v = "Not confirmed (validity or control failed)"
    elif refuted:
        v = "Refuted — does not cap"
    elif capped_ok:
        v = "Confirmed — caps"
    elif stop_ok and knobs_follow:
        v = "Partial — caps"
    else:
        v = "Not confirmed"
    print("SUMMARY %d checks, %d met, %d missed" % (len(checks), sum(c[1] for c in checks), sum(not c[1] for c in checks)))
    print("VERDICT unit: %s" % v)


def readfile(p):
    return open(p).read() if os.path.exists(p) else ""


def cluster(d):
    valid = True
    counts = dict(re.findall(r"BLOCKS (\S+) (\d+)", readfile(os.path.join(d, "load", "hfile-block-counts.txt"))))
    D = int(counts.get("DATA", 0))
    sf = re.search(r"TOTAL (\d+) (\d+)", readfile(os.path.join(d, "load", "store-files.txt")))
    valid &= check("V-load-one-hfile", sf is not None and sf.group(1) == "1", "store files: %s" % (sf.group(0) if sf else "none"))
    valid &= check("V-load-D", 14300 < D < 27600, "D (DATA blocks, hfile -h) = %d; other block types %s" % (D, {k: v for k, v in counts.items() if k != "DATA"}))
    arms = {}
    for a, (K, T, A, k) in CLUSTER.items():
        o = os.path.join(d, a)
        rd = kv(readfile(os.path.join(o, "reading-final.txt")))
        st = re.search(r"STAT (\d+) (\d+) (\d+)", readfile(os.path.join(o, "stat-final.txt")))
        warns = [w for w in readfile(os.path.join(o, "warn-interrupting.txt")).splitlines() if "TestTable" in w]
        tl = re.search(r"Cache totalSize=(\d+)", readfile(os.path.join(o, "cache-init-lines.txt")))
        try:
            c, e = int(rd["l2CacheCount"]), int(rd["l2CacheEvictionCount"])
            ins = c + e
        except Exception:
            c = e = ins = -1
        phys = int(st.group(1)) * int(st.group(2)) if st else -1
        app = int(st.group(3)) if st else -1
        arms[a] = dict(ins=ins, c=c, e=e, phys=phys, warn=len(warns))
        valid &= check("V-%s-totalSize" % a, tl is not None and int(tl.group(1)) == T, "Cache totalSize=%s (expect %d)" % (tl.group(1) if tl else "none", T))
        valid &= check("V-%s-apparent" % a, app == K << 20, "apparent=%d (expect %d)" % (app, K << 20))
        valid &= check("V-%s-reading" % a, ins >= 0, "l2CacheCount=%s l2CacheEvictionCount=%s" % (c, e))
        rec("%s" % a, "l2CacheSize=%s l2CacheFreeSize=%s failedInsertions=%s phys=%d warnLines=%d" % (rd.get("l2CacheSize"), rd.get("l2CacheFreeSize"), rd.get("blockCacheFailedInsertionCount"), phys, len(warns)))
        for w in warns:
            m = re.search(r"block (\S+)_(\d+) of size (\d+)", w)
            if m:
                rec("%s-warn-offset" % a, "offset=%s size=%s" % (m.group(2), m.group(3)))
    capped_ok, stop_ok = True, True
    for a in ("R1", "R2", "R3"):
        K, T, A, k = CLUSTER[a]
        x = arms[a]
        capped_ok &= check("R-%s-warn" % a, x["warn"] == 1, "WARN lines (TestTable) = %d" % x["warn"])
        capped_ok &= check("R-%s-inserted" % a, k <= x["ins"] <= k + LAG_C + B0, "inserted=%d band [%d, %d]" % (x["ins"], k, k + LAG_C + B0))
        capped_ok &= check("R-%s-physical" % a, (k - B0) * P <= x["phys"] <= (k + LAG_C + B0) * P + EXT_C,
                           "physical=%d band [%d, %d]" % (x["phys"], (k - B0) * P, (k + LAG_C + B0) * P + EXT_C))
        stop_ok &= x["warn"] >= 1 and 0 <= x["ins"] < D
    ctrl_ok = True
    x = arms["C1"]
    ctrl_ok &= check("C-C1-warn", x["warn"] == 0, "WARN=%d" % x["warn"])
    ctrl_ok &= check("C-C1-inserted", D <= x["ins"] <= D + B0, "inserted=%d band [%d, %d]" % (x["ins"], D, D + B0))
    ctrl_ok &= check("C-C1-noEvict", x["e"] == 0, "l2CacheEvictionCount=%d" % x["e"])
    ctrl_ok &= check("C-C1-physical", (D - 1) * P <= x["phys"] <= (D + B0) * P + EXT_C, "physical=%d band [%d, %d]" % (x["phys"], (D - 1) * P, (D + B0) * P + EXT_C))
    x = arms["C2"]
    ctrl_ok &= check("C-C2-warn", x["warn"] == 0, "WARN=%d" % x["warn"])
    ctrl_ok &= check("C-C2-inserted", x["ins"] >= D, "inserted=%d (>= D=%d)" % (x["ins"], D))
    ctrl_ok &= check("C-C2-evicted", x["e"] >= D - 7280, "evicted=%d (>= %d)" % (x["e"], D - 7280))
    r1, r2, r3 = arms["R1"]["ins"], arms["R2"]["ins"], arms["R3"]["ins"]
    knobs_follow = r1 < r2 and r3 < r2
    lo2, hi2 = CLUSTER["R2"][3], CLUSTER["R2"][3] + LAG_C + B0
    lo1, hi1 = CLUSTER["R1"][3], CLUSTER["R1"][3] + LAG_C + B0
    refuted = any(arms[a]["warn"] == 0 and arms[a]["ins"] >= D for a in ("R1", "R2", "R3")) or \
        lo2 <= r3 <= hi2 or lo1 <= r2 <= hi1
    if not valid or not ctrl_ok:
        v = "Not confirmed (validity or control failed)"
    elif refuted:
        v = "Refuted — does not cap"
    elif capped_ok:
        v = "Confirmed — caps"
    elif stop_ok and knobs_follow:
        v = "Partial — caps"
    else:
        v = "Not confirmed"
    print("SUMMARY %d checks, %d met, %d missed" % (len(checks), sum(c[1] for c in checks), sum(not c[1] for c in checks)))
    print("VERDICT cluster: %s" % v)


if __name__ == "__main__":
    {"unit": unit, "cluster": cluster}[sys.argv[1]](sys.argv[2])
