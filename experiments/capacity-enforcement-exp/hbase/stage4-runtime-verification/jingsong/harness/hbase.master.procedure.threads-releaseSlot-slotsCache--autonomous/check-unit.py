#!/usr/bin/env python3
"""Applies the frozen unit-tier bands (case o23, B2f as amended A4/A5) to slot-readings.txt.
Prints PASS/MISS per frozen item and INFO for unbanded readings. Usage: check-unit.py <slot-readings.txt>"""
import re, sys
MiB = 1 << 20
S = MiB
BMAX = 2 * (S + 8192)          # largest buffer one 1 MiB insert can leave (A3)
SMALL = 4096                   # a delete-only slot keeps <= 4 KiB (expected 128 B)
B_EXPECT = 1048832             # source-derived b(1 MiB) (harness/bsize.py), INFO only
def allow(ret): return 0.10 * ret + 8 * MiB
rows = {}
env = None
for line in open(sys.argv[1]):
    if not line.startswith("SLOTREADING "): continue
    p = line.split()
    if len(p) > 1 and p[1] == "ENV": env = line.strip(); continue
    if "phase=" not in line: continue
    label = p[1]
    kv = dict(re.findall(r"(\w+)=(\S+)", line))
    rows.setdefault(label, {})[kv["phase"]] = kv
res = {"PASS": 0, "MISS": 0}
def chk(name, ok, detail):
    t = "PASS" if ok else "MISS"; res[t] += 1
    print(f"{t} {name}: {detail}")
def I(kv, k): return int(kv[k])
print("ENV", env)
grid = [(n, m) for n in (4, 16, 64) for m in (1, 4, 16, 64, 128)]
for arm in ("g", "n"):
    for n, m in grid:
        lab = f"{arm}-n{n}-m{m}"
        if lab not in rows or "afterWorkload" not in rows[lab]:
            chk(f"{lab} present", False, "missing"); continue
        a, w = rows[lab]["afterStart"], rows[lab]["afterWorkload"]
        cs, ret = I(w, "cacheSize"), I(w, "retained")
        hd, hw, hs = I(w, "heapDelta"), I(w, "heapWith"), I(w, "heapStopped")
        tag = "G" if arm == "g" else "N"
        chk(f"{tag}1 {lab} afterStart", I(a, "cacheSize") == n and I(a, "retained") == 0,
            f"cacheSize={a['cacheSize']} (={n}) retained={a['retained']} (=0)")
        chk(f"{tag}0 {lab} no writer errors, sumSynced=2MR", I(w, "errors") == 0 and I(w, "sumSynced") == 2 * m * 3,
            f"errors={w['errors']} sumSynced={w['sumSynced']} (={2*m*3})")
        if arm == "g":
            first_gate = int(w["cacheAtGate"].split(",")[0])
            chk(f"G2 {lab} gate", I(w, "gateQueuedMin") == m and first_gate == max(0, n - m),
                f"gateQueuedMin={w['gateQueuedMin']} (={m}) cacheAtGate={w['cacheAtGate']} (round 1 ={max(0,n-m)})")
            chk(f"G3 {lab} cacheSize", cs == max(n, m) and I(w, "cacheSizeAfterStop") == cs,
                f"cacheSize={cs} (=max(N,M)={max(n,m)}) afterStop={w['cacheSizeAfterStop']}")
            hi = (m * BMAX if m > n else min(n, 3 * m) * BMAX) + n * SMALL
            chk(f"G4 {lab} retained", m * S <= ret <= hi and I(w, "bigSlots") >= m,
                f"retained={ret} in [{m*S}, {hi}] bigSlots={w['bigSlots']} (>={m})")
            chk(f"G6 {lab} heap", abs(hd - ret) <= allow(ret) and abs(hw - hs) <= allow(ret),
                f"heapDelta={hd} |d-ret|={abs(hd-ret)} heapWith-heapStopped={hw-hs} allowance={int(allow(ret))}")
            chk(f"G7 {lab} batch", I(w, "maxSyncBatch") == min(m, n) and I(w, "batchesOverN") == 0,
                f"maxSyncBatch={w['maxSyncBatch']} (=min(M,N)={min(m,n)}) batchesOverN={w['batchesOverN']} nBatches={w['nBatches']}")
            print(f"INFO {lab} bufLens={w['bufLens']} expected b={B_EXPECT} retained/(M*b)={ret/(m*B_EXPECT):.4f}")
        else:
            chk(f"N2 {lab} cacheSize range", n <= cs <= max(n, m), f"cacheSize={cs} in [{n}, {max(n,m)}]")
            if m >= 2 * n:
                chk(f"N3 {lab} grows past numSlots", cs > n, f"cacheSize={cs} (>{n})")
            chk(f"N4 {lab} batch", I(w, "maxSyncBatch") <= n and I(w, "batchesOverN") == 0,
                f"maxSyncBatch={w['maxSyncBatch']} (<= {n}) batchesOverN={w['batchesOverN']}")
            print(f"INFO {lab} retained={ret} heapDelta={hd} heapWith-heapStopped={hw-hs} as-filed band cacheSize>=max(N,0.9M): {cs >= max(n, 0.9*m)} bufLens={w['bufLens']}")
# G5 flatness at M = 128
g128 = [rows.get(f"g-n{n}-m128", {}).get("afterWorkload") for n in (4, 16, 64)]
if all(g128):
    rets = [int(x["retained"]) for x in g128]; css = [int(x["cacheSize"]) for x in g128]
    chk("G5 flat in numSlots at M=128", max(rets) - min(rets) <= BMAX and css == [128, 128, 128],
        f"retained={rets} spread={max(rets)-min(rets)} (<= {BMAX}) cacheSize={css}")
else:
    chk("G5 flat in numSlots at M=128", False, "missing rows")
for lab, lo, hi, nul in (("reset60", 60 * MiB, 61 * MiB + SMALL, 2), ("reset80", 0, SMALL, 3)):
    w = rows.get(lab, {}).get("afterWorkload")
    if not w: chk(f"R {lab}", False, "missing"); continue
    ret, hd = I(w, "retained"), I(w, "heapDelta")
    chk(f"R {lab}", I(w, "cacheSize") == 4 and lo <= ret <= hi and I(w, "nullSlots") == nul
        and I(w, "errors") == 0 and I(w, "sumSynced") == 2 and abs(hd - ret) <= allow(ret),
        f"cacheSize={w['cacheSize']} (=4) retained={ret} in [{lo},{hi}] nullSlots={w['nullSlots']} (={nul}) "
        f"maxBuf={w['maxBuf']} heapDelta={hd} allowance={int(allow(ret))} sumSynced={w['sumSynced']}")
for lab in ("warmup-g", "warmup-n"):
    w = rows.get(lab, {}).get("afterWorkload")
    print(f"INFO {lab} (discarded) " + (f"cacheSize={w['cacheSize']} retained={w['retained']} heapDelta={w['heapDelta']}" if w else "missing"))
print(f"SUMMARY PASS={res['PASS']} MISS={res['MISS']}")
