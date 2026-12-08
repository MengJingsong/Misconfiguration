#!/usr/bin/env python3
"""Known-answer check of analyze.py before the freeze (order 26). Builds fake unit and cluster inputs whose answer is
known (a correct 'caps' run; a run where a rejecting arm/run caches a full block) and checks the VERDICT lines.
Also parses the real instcheck block-header dump with the same grep pipeline as cluster-run.sh load.
Usage: analyze-selftest.py <harness dir> <work dir> [<instcheck hfile-mh.txt>]"""
import json, os, subprocess, sys

H, W = sys.argv[1], sys.argv[2]
os.makedirs(W, exist_ok=True)
AN = os.path.join(H, "analyze.py")
MiB = 1 << 20


def unit_lines(bad=False):
    L = ["MAXBLK ENV maxHeap=2306867200 gc=PS Scavenge;PS MarkSweep; java=1.8.0_514 allocEnabled=true"]
    M = 1048576
    for label, knob in (("M1MiB", M), ("control", 2**63 - 1)):
        sizes = {"Mminus8": M - 8, "M": M, "Mplus8": M + 8, "2M": 2 * M}
        pred = 0
        for it, s in sizes.items():
            cached = s <= knob
            e = s + 200
            pred += e if cached else 0
            L.append(f"MAXBLK P1 {label} knob={knob} item={it} heapSize={s} cached={str(cached).lower()} entrySize={e}")
        f4 = 0 if knob > 2 * M else 2
        L.append(f"MAXBLK P1 {label} knob={knob} after4 failed={f4} blockCount={4 - f4} dataBlockCount={4 - f4} sizeMinusOverhead={pred} predAdmittedEntries={pred}")
        extra = 200 * (M + 8 + 200)
        allc = knob > 2 * M
        L.append(f"MAXBLK P1 {label} knob={knob} after204 failed={0 if allc else 202} blockCount={204 if allc else 2} dataBlockCount=0 "
                 f"sizeMinusOverhead={pred + (extra if allc else 0)} deltaSizeOver200={extra if allc else 0} extraCached={200 if allc else 0} "
                 f"extraEntriesIfAll={extra} evictions=0 cacheDataBlockPercent=100 maxSize=1 acceptable=1")
    H = [4196400, 4196400, 4196400, 4196400, 145100]
    E = [h + 150 for h in H]
    for i, (h, e) in enumerate(zip(H, E)):
        L.append(f"MAXBLK P2BLOCK reference offset={i * 4196000} heapSize={h} entrySize={e}")
    for arm, M in (("warmup", 16777216), ("default", 16777216), ("K4259840", 4259840), ("K4194304", 4194304), ("K1048576", 1048576)):
        adm = [i for i, h in enumerate(H) if h <= M]
        if bad and arm == "K1048576":
            adm = adm + [0]
        nrej = 5 - len([i for i, h in enumerate(H) if h <= M])
        sE = sum(E[i] for i in adm)
        sH = sum(H[i] for i in adm)
        for p in (1, 2):
            L.append(f"MAXBLK P2 {arm} knob={M} pass={p} cells=16384 failed={nrej * p} blockCount={len(adm)} dataBlockCount={len(adm)} "
                     f"currentDataSize={sE} sizeMinusOverhead={sE} misses=5 hits=0 allocB=1")
        mx = max(H[i] for i in adm)
        L.append(f"MAXBLK P2 {arm} knob={M} cachedData={len(adm)} maxCachedHeapSize={mx} blocks=[x]")
        L.append(f"MAXBLK P2 {arm} knob={M} heapBefore=1 heapAfter=1 dHeapB={sH + 20000} dHeapMB=0 evictions=0 cacheDataBlockPercent=100")
    return L


def mkcluster(base, bad=False):
    ld = os.path.join(base, "load"); os.makedirs(ld, exist_ok=True)
    P = [4195152] * 75 + [1263600]
    off = 0
    with open(os.path.join(ld, "blocks-T4M.txt"), "w") as f:
        for p in P:
            f.write(f"fileOffset={off} onDiskSizeWithoutHeader={p + 1028} uncompressedSizeWithoutHeader={p}\n"); off += p + 1061
    P64 = [66339] * 4762
    with open(os.path.join(ld, "blocks-T64K.txt"), "w") as f:
        for i, p in enumerate(P64):
            f.write(f"fileOffset={i * 66392} onDiskSizeWithoutHeader={p + 20} uncompressedSizeWithoutHeader={p}\n")
    D, D64 = sum(P) + 100000, sum(P64) + 400000
    open(os.path.join(ld, "du.txt"), "w").write(f"{D}\t/x/root/data/default/T4M\n{D64}\t/x/root/data/default/T64K\n")
    open(os.path.join(ld, "hfile-meta.txt"), "w").write(f"T4M {D} dataIndexCount=76 entryCount=300000 numDataIndexLevels=1 \nT64K {D64} dataIndexCount=2 entryCount=300000 numDataIndexLevels=2 \n")
    logs = []
    for X, M in (("R16", 16777216), ("R4p", 4259840), ("R4", 4194304), ("R1", 1048576)):
        d = os.path.join(base, X); os.makedirs(d, exist_ok=True)
        adm = [p for p in P if p <= M - 2048]; nr = 76 - len(adm)
        if bad and X == "R1":
            adm = adm + [P[0]]
        s0 = {"regionCount": 4, "blockCacheSize": 700000, "blockCacheCount": 5, "blockCacheDataBlockCount": 3,
              "blockCacheFailedInsertionCount": 0, "blockCacheHitCount": 0, "blockCacheMissCount": 0, "blockCacheEvictionCount": 0}
        seq = [("M0", 0, 0, 0, 0)]
        sa = int(sum(adm) * 1.001)
        r1 = nr + 1 if nr else 0
        seq.append(("M1", len(adm), sa, r1, sa))
        seq.append(("M2", len(adm), sa, 2 * r1, sa))
        if X in ("R16", "R1"):
            seq.append(("M3", len(adm) + 4762, sa + int(sum(P64) * 1.005), 2 * r1, sa))
        seq.append(("Mlast",) + seq[-1][1:])
        for n, dd, ds, df, dB in seq:
            s = dict(s0); s["blockCacheDataBlockCount"] += dd; s["blockCacheSize"] += ds; s["blockCacheFailedInsertionCount"] += df
            json.dump(s, open(os.path.join(d, n + ".json"), "w"))
            open(os.path.join(d, n + "-hist.txt"), "w").write(
                f" num     #instances         #bytes  class name\n   1:        10000       {100000000 + dB}  [B\nTotal       400000      {200000000 + dB}\n")
        F = s["blockCacheFailedInsertionCount"]
        open(os.path.join(d, "warn-lines.txt"), "w").write("w\n" * (F // 50))
        k = "(absent)" if X == "R16" else str(M)
        open(os.path.join(d, "conf-effective.txt"), "w").write(
            f"CONF hfile.block.cache.policy = AdaptiveLRU | source hbase-site.xml\nCONF hbase.lru.max.block.size = {k} | source hbase-site.xml\n")
        ns = 3 if X in ("R16", "R1") else 2
        log = "POLICY StatsExecutor (grep -c LruAdaptiveBlockCacheStatsExecutor): 1\nPOLICY thread headers: adaptive-eviction 1 lru-eviction 0\n"
        log += "".join(f"pe-scan-{i}.txt: Finished class x in 1ms at offset 0 for 300000 rows\n" for i in range(ns))
        open(os.path.join(base, "..", f"cluster-run-run-{X}.log"), "w").write(log)


def run(args):
    out = subprocess.run([sys.executable, AN] + args, capture_output=True, text=True)
    v = [l for l in out.stdout.splitlines() if l.startswith("VERDICT")]
    return (v[0] if v else "NO VERDICT: " + out.stderr[-500:]), out.stdout


ok = True
for bad, expect in ((False, "row 1 + row 4"), (True, "row 3")):
    p = os.path.join(W, f"unit-{'bad' if bad else 'good'}.txt")
    open(p, "w").write("\n".join(unit_lines(bad)) + "\n")
    v, _ = run(["unit", p])
    good = expect in v
    ok &= good
    print(f"{'OK ' if good else 'BAD'} unit {'refuting' if bad else 'caps'} input -> {v}")
for bad, expect in ((False, "row 1 + row 5"), (True, "row 2")):
    base = os.path.join(W, f"cl-{'bad' if bad else 'good'}", "out")
    mkcluster(base, bad)
    v, so = run(["cluster", base])
    good = expect in v
    ok &= good
    print(f"{'OK ' if good else 'BAD'} cluster {'refuting' if bad else 'caps'} input -> {v}")
    if not good:
        print(so)
if len(sys.argv) > 3:
    cmd = (f"grep 'blockType=DATA' '{sys.argv[3]}' | grep -oE 'fileOffset=[0-9]+|onDiskSizeWithoutHeader=[0-9]+|"
           f"uncompressedSizeWithoutHeader=[0-9]+' | paste -d' ' - - -")
    lines = subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.splitlines()
    sys.path.insert(0, H)
    import importlib.util
    spec = importlib.util.spec_from_file_location("an", AN); an = importlib.util.module_from_spec(spec); spec.loader.exec_module(an)
    tmp = os.path.join(W, "ic-blocks.txt"); open(tmp, "w").write("\n".join(lines) + "\n")
    b = an.blocks(tmp)
    good = len(b) == 48 and b[0] == (0, 66339) and b[1][0] == 66392
    ok &= good
    print(f"{'OK ' if good else 'BAD'} instcheck block-header parse: n={len(b)} first={b[:2]} (expected 48, (0, 66339), next offset 66392)")
print("SELFTEST", "PASS" if ok else "FAIL")
