#!/usr/bin/env python3
"""Source-only model of BackupStore.MemoryCache/BackupRamManager (BackupStore.java:405-450, 488-516, 600-628).
Used in the audit to check B2f/B3f arithmetic; never fed with readings.
sim(maxSize, records) -> dict(mem_records, disk_records, accounted, arrays, spill_bytes)"""
import sys
EOF_MARK = 18
def sim(maxSize, recs):
    avail = maxSize
    dbs = min(1 << 20, maxSize)
    arrays = []
    def reserve(req, mn):
        nonlocal avail
        if avail < mn: return 0
        if avail == 0: return 0
        r = min(req, avail); avail -= r; return r
    bs = reserve(dbs, dbs); used = 0
    if bs: arrays.append(bs)
    mem = 0; disk = 0; spill = 0; filemode = False; segs_used = []
    for L in recs:
        if filemode:
            disk += 1; spill += L; continue
        if bs - used >= L + EOF_MARK:
            used += L; mem += 1; continue
        # close block
        if used == 0:
            avail += bs
            if bs: arrays.pop()
        else:
            used += EOF_MARK; avail += bs - used; segs_used.append(used)
        tmp = max(L + EOF_MARK, dbs)
        bs = reserve(tmp, L + EOF_MARK); used = 0
        if bs == 0:
            filemode = True; disk += 1; spill += L
        else:
            arrays.append(bs); used = L; mem += 1
    if not filemode and used:  # reset() closes the open block
        used += EOF_MARK; avail += bs - used; segs_used.append(used)
    return dict(maxSize=maxSize, mem=mem, disk=disk, accounted=maxSize - avail, arrays=sum(arrays),
                spill=spill + (6 if filemode else 0), ratio=sum(arrays) / maxSize if maxSize else 0)
if __name__ == "__main__":
    w1 = [1008] * 50000
    for m in [0, 65536, 1 << 20, 4 << 20, 8 << 20, 16 << 20, 64 << 20]:
        print("W1", sim(m, w1))
    print("W2", sim(8 << 20, [16, 1048569] * 40))
    for mm in [0.85 * (1 << 30), 954728448, 1 << 30]:
        for p in [0.05, 0.10, 0.20]:
            M = int(mm * p); r = sim(M, [1012] * 400000)
            print("A p=%.2f maxMem=%d" % (p, mm), r, "file-(404800006-M)=", r["spill"] - (404800006 - M))
        M = int(mm * 0.10); r = sim(M, [24, 1048557] * 300)
        print("C maxMem=%d" % mm, r, "dH/M(minus 1MiB P0)=", (r["arrays"] - (1 << 20)) / M)
