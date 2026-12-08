#!/usr/bin/env python3
"""Order 26 (hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous): applies the FROZEN bands of the
case file's B2f/B3f as amended (A3, A7) to the run-1 readings, and prints PASS/FAIL per check and the B2g/B3g row.

  analyze.py unit    <unit-MAXBLK.txt> [<unit-warn.txt>]
  analyze.py cluster <cluster out dir: load/ R16/ R4p/ R4/ R1/>

Every check is labelled CLAIM (bears on B1), VALID (run validity / positive control) or SEC (secondary, never
decides a row). Nothing here is tuned to readings: the constants are the frozen allowances of A3/A7.
"""
import json, os, re, sys

MB = 1_000_000
MiB = 1 << 20
res = []  # (kind, name, ok, detail)


def chk(kind, name, ok, detail=""):
    res.append((kind, name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'} {kind:5s} {name}: {detail}")


def kv(line):
    return dict(re.findall(r'(\w+)=(\S+)', line))


# ------------------------------------------------------------------------------------------------ unit
def unit(path, warnpath=None):
    L = [l.rstrip('\n') for l in open(path) if l.startswith('MAXBLK')]
    env = [l for l in L if l.startswith('MAXBLK ENV')]
    print("ENV:", env[0] if env else "(missing)")
    # ---- part 1
    for label, knob in (("M1MiB", 1048576), ("control", 2**63 - 1)):
        items = {kv(l)['item']: kv(l) for l in L if l.startswith(f'MAXBLK P1 {label} ') and 'item=' in l}
        a4 = kv(next(l for l in L if l.startswith(f'MAXBLK P1 {label} ') and ' after4 ' in l))
        a204 = kv(next(l for l in L if l.startswith(f'MAXBLK P1 {label} ') and ' after204 ' in l))
        if label == "M1MiB":
            exp = {"Mminus8": "true", "M": "true", "Mplus8": "false", "2M": "false"}
            for it, e in exp.items():
                chk("CLAIM", f"P1 {label} {it} cached={e}", items[it]['cached'] == e, f"read cached={items[it]['cached']}")
            chk("CLAIM", "P1 M1MiB failed after 4 == 2", int(a4['failed']) == 2, a4['failed'])
            chk("CLAIM", "P1 M1MiB failed after 204 == 202", int(a204['failed']) == 202, a204['failed'])
            chk("CLAIM", "P1 M1MiB blockCount == 2", int(a204['blockCount']) == 2, a204['blockCount'])
            chk("CLAIM", "P1 M1MiB size-overhead == sum of 2 admitted entries (exact)",
                int(a4['sizeMinusOverhead']) == int(a4['predAdmittedEntries']),
                f"{a4['sizeMinusOverhead']} vs {a4['predAdmittedEntries']}")
            chk("CLAIM", "P1 M1MiB size flat over 200 rejected (delta == 0)", int(a204['deltaSizeOver200']) == 0,
                a204['deltaSizeOver200'])
            chk("CLAIM", "P1 M1MiB none of 200 extra cached", int(a204['extraCached']) == 0, a204['extraCached'])
        else:
            for it in ("Mminus8", "M", "Mplus8", "2M"):
                chk("VALID", f"P1 control {it} cached", items[it]['cached'] == "true", items[it]['cached'])
            chk("VALID", "P1 control failed == 0", int(a204['failed']) == 0, a204['failed'])
            chk("VALID", "P1 control blockCount == 204", int(a204['blockCount']) == 204, a204['blockCount'])
            chk("VALID", "P1 control extra cached == 200", int(a204['extraCached']) == 200, a204['extraCached'])
            chk("VALID", "P1 control size-overhead == all 204 entries (exact)",
                int(a204['sizeMinusOverhead']) == int(a4['predAdmittedEntries']) + int(a204['extraEntriesIfAll']),
                f"{a204['sizeMinusOverhead']} vs {int(a4['predAdmittedEntries']) + int(a204['extraEntriesIfAll'])}")
        chk("VALID", f"P1 {label} evictions == 0 and cacheDataBlockPercent == 100",
            a204['evictions'] == '0' and a204['cacheDataBlockPercent'] == '100',
            f"{a204['evictions']} / {a204['cacheDataBlockPercent']}")
    # ---- part 2 reference
    blocks = [kv(l) for l in L if l.startswith('MAXBLK P2BLOCK reference ')]
    H = [int(b['heapSize']) for b in blocks]
    E = [int(b['entrySize']) for b in blocks]
    print(f"reference blocks: n={len(H)} H={H} E={E}")
    full = [h for h in H if h > MiB]
    chk("VALID", "P2 reference: 5 data blocks cached (4 full + tail)", len(H) == 5, f"n={len(H)}")
    chk("VALID", "P2 reference: full-block H in (4194304, 4259840), tail H < 1 MiB",
        len(full) == 4 and all(4194304 < h < 4259840 for h in full) and all(h < MiB for h in H if h not in full),
        f"full={full}")
    sumH = sum(H)
    arms = {}
    for l in L:
        m = re.match(r'MAXBLK P2 (\S+) knob=(\S+) (.*)', l)
        if m:
            arms.setdefault(m.group(1), []).append(kv(l))
    knobs = {"default": 16777216, "K4259840": 4259840, "K4194304": 4194304, "K1048576": 1048576}
    dheap = {}
    for arm, M in knobs.items():
        rows = arms[arm]
        p1 = next(r for r in rows if r.get('pass') == '1')
        p2 = next(r for r in rows if r.get('pass') == '2')
        cd = next(r for r in rows if 'cachedData' in r)
        hp = next(r for r in rows if 'dHeapB' in r)
        adm = [i for i, h in enumerate(H) if h <= M]
        nrej = len(H) - len(adm)
        sumE_adm = sum(E[i] for i in adm)
        sumH_adm = sum(H[i] for i in adm)
        chk("VALID", f"P2 {arm} cells per pass == 16384", p1['cells'] == '16384' and p2['cells'] == '16384',
            f"{p1['cells']}/{p2['cells']}")
        chk("CLAIM", f"P2 {arm} data blocks cached == {len(adm)} (H <= M)",
            int(p1['dataBlockCount']) == len(adm) and int(p2['dataBlockCount']) == len(adm),
            f"pass1 {p1['dataBlockCount']} pass2 {p2['dataBlockCount']}")
        chk("CLAIM", f"P2 {arm} currentDataSize == sum of admitted entries ({sumE_adm}) after both passes",
            int(p1['currentDataSize']) == sumE_adm and int(p2['currentDataSize']) == sumE_adm,
            f"{p1['currentDataSize']} / {p2['currentDataSize']}")
        chk("CLAIM", f"P2 {arm} failed pass1/pass2 == {nrej}/{2 * nrej}",
            int(p1['failed']) == nrej and int(p2['failed']) == 2 * nrej, f"{p1['failed']}/{p2['failed']}")
        chk("CLAIM", f"P2 {arm} no cached block with heapSize > M",
            int(cd['maxCachedHeapSize']) <= M, f"max cached heapSize {cd['maxCachedHeapSize']} vs M {M}")
        d = int(hp['dHeapB']); dheap[arm] = d
        chk("CLAIM", f"P2 {arm} dHeap in [sumH_adm - 4 MB, sumH_adm + 4 MB] (sumH_adm={sumH_adm})",
            sumH_adm - 4 * MB <= d <= sumH_adm + 4 * MB, f"dHeap {d} B ({d / MB:.3f} MB)")
        chk("VALID", f"P2 {arm} evictions == 0, cacheDataBlockPercent == 100",
            hp['evictions'] == '0' and hp['cacheDataBlockPercent'] == '100', f"{hp['evictions']}/{hp['cacheDataBlockPercent']}")
        print(f"SEC  P2 {arm}: misses {p1['misses']}/{p2['misses']} hits {p1['hits']}/{p2['hits']} "
              f"allocB {p1['allocB']}/{p2['allocB']} blockCount {p1['blockCount']}/{p2['blockCount']}")
    # refute-memory rule (A3): a rejecting arm whose heap grows >= sumH_adm + 8 MB
    refute_mem = any(dheap[a] >= sum(h for h in H if h <= knobs[a]) + 8 * MB for a in ("K4194304", "K1048576"))
    if warnpath and os.path.exists(warnpath):
        w = [l for l in open(warnpath) if l.strip()]
        print(f"SEC  WARN lines in unit output: {len(w)} (part 1 M1MiB predicts 4: failures 50,100,150,200)")
    return refute_mem


def unit_verdict(refute_mem):
    claim = [r for r in res if r[0] == "CLAIM"]
    valid = [r for r in res if r[0] == "VALID"]
    bad_claim = [r[1] for r in claim if not r[2]]
    bad_valid = [r[1] for r in valid if not r[2]]
    refuted_admission = any(("Mplus8" in n or "2M " in n or "none of 200" in n or "no cached block" in n
                             or "data blocks cached" in n and ("K4194304" in n or "K1048576" in n))
                            for n in bad_claim)
    if bad_valid:
        row = "row 6 (Invalid / Not confirmed: the workload or a control failed): " + "; ".join(bad_valid)
    elif refuted_admission:
        row = "row 3 (Refuted: a block over the limit was admitted): " + "; ".join(bad_claim)
    elif refute_mem:
        row = "row 7 (Refuted - memory: counters capped but rejecting-arm heap >= admitted + 8 MB)"
    elif bad_claim == ["P1 M1MiB M cached=true"] or (bad_claim and all(" M cached" in n for n in bad_claim)):
        row = "row 2 (boundary is >=, claim direction holds)"
    elif bad_claim:
        row = "row 8 (Partial: claim direction holds, a frozen band missed): " + "; ".join(bad_claim)
    else:
        row = "row 1 + row 4 (Confirmed - caps: part 1 exact, part 2 real blocks follow the knob)"
    print("VERDICT unit B2g", row)


# ------------------------------------------------------------------------------------------------ cluster
def jl(d, n):
    p = os.path.join(d, n + ".json")
    return json.load(open(p)) if os.path.exists(p) else None


def hist_B(d, n):
    p = os.path.join(d, n + "-hist.txt")
    tot = b = None
    for l in open(p):
        m = re.match(r'\s*\d+:\s+\d+\s+(\d+)\s+\[B\s*$', l)
        if m:
            b = int(m.group(1))
        m = re.match(r'Total\s+\d+\s+(\d+)', l)
        if m:
            tot = int(m.group(1))
    return b, tot


def blocks(path):
    out = []
    for l in open(path):
        d = kv(l)
        if 'uncompressedSizeWithoutHeader' in d:
            out.append((int(d['fileOffset']), int(d['uncompressedSizeWithoutHeader'])))
    return out


def cluster(base):
    ld = os.path.join(base, "load")
    du = {l.split()[1].rstrip('/').split('/')[-1]: int(l.split()[0]) for l in open(os.path.join(ld, "du.txt"))}
    B4 = blocks(os.path.join(ld, "blocks-T4M.txt"))
    B64 = blocks(os.path.join(ld, "blocks-T64K.txt"))
    meta = open(os.path.join(ld, "hfile-meta.txt")).read()
    dic = {t: int(re.search(t + r' \d+ .*?dataIndexCount=(\d+)', meta).group(1)) for t in ("T4M", "T64K")}
    D, D64 = du["T4M"], du["T64K"]
    P = [p for _, p in B4]
    print(f"LOAD D(T4M)={D} D(T64K)={D64} T4M blocks={len(B4)} (dataIndexCount {dic['T4M']}) "
          f"payloads: full {sorted(set(P[:-1]))[:3]}..., tail {P[-1] if P else None}; T64K blocks={len(B64)} (dataIndexCount {dic['T64K']})")
    chk("VALID", "load: T4M header count == dataIndexCount", len(B4) == dic["T4M"], f"{len(B4)} vs {dic['T4M']}")
    # D2 (2026-12-08, after the load, before any run reading): dataIndexCount is the ROOT index entry count; with a
    # multi-level index (T64K: numDataIndexLevels=2) it is not the block count, so compare only for a 1-level index.
    lv64 = int(re.search(r'T64K \d+ .*?numDataIndexLevels=(\d+)', meta).group(1))
    chk("VALID", f"load: T64K header count == dataIndexCount (only if 1 index level; levels={lv64})",
        lv64 != 1 or len(B64) == dic["T64K"], f"{len(B64)} vs {dic['T64K']}")
    runs = {"R16": 16777216, "R4p": 4259840, "R4": 4194304, "R1": 1048576}
    refute_mem = False
    for X, M in runs.items():
        d = os.path.join(base, X)
        if not os.path.isdir(d):
            chk("VALID", f"{X} run present", False, "missing"); continue
        adm = [p for p in P if p <= M - 2048]
        rej = [p for p in P if p >= M]
        amb = [p for p in P if M - 2048 < p < M]
        Na, Nr = len(adm), len(rej)
        sum_adm = sum(adm)
        print(f"--- {X} M={M}: predicted admitted {Na} (sum payload {sum_adm}), rejected {Nr}, ambiguous {len(amb)}")
        chk("VALID", f"{X} no ambiguous T4M block (payload within 2 KiB below M)", not amb, str(amb))
        S = {n: jl(d, n) for n in ("M0", "M1", "M2", "M3", "Mlast")}
        Hb = {n: hist_B(d, n) for n in S if S[n] is not None}
        # validity
        txt = open(os.path.join(d, "..", "..", f"cluster-run-run-{X}.log")).read() if os.path.exists(
            os.path.join(d, "..", "..", f"cluster-run-run-{X}.log")) else ""
        ce = open(os.path.join(d, "conf-effective.txt")).read()
        exp_knob = "(absent)" if X == "R16" else str(M)
        chk("VALID", f"{X} policy AdaptiveLRU and knob {exp_knob} in effect",
            "hfile.block.cache.policy = AdaptiveLRU" in ce and f"hbase.lru.max.block.size = {exp_knob}" in ce,
            " | ".join(l for l in ce.splitlines() if 'policy' in l or 'max.block' in l))
        m = re.search(r'POLICY StatsExecutor \(grep -c LruAdaptiveBlockCacheStatsExecutor\): (\d+)', txt)
        m2 = re.search(r'POLICY thread headers: adaptive-eviction (\d+) lru-eviction (\d+)', txt)
        chk("VALID", f"{X} StatsExecutor >= 1, adaptive eviction thread 1, LruBlockCache eviction thread 0",
            m and int(m.group(1)) >= 1 and m2 and m2.group(1) == '1' and m2.group(2) == '0',
            f"{m.group(0) if m else '-'}; {m2.group(0) if m2 else '-'}")
        scans = re.findall(r'(pe-scan-\S+\.txt): Finished .* for (\d+) rows', txt)
        nscan = 3 if X in ("R16", "R1") else 2
        chk("VALID", f"{X} {nscan} PE scans finished 300000 rows", len(scans) == nscan and all(r == '300000' for _, r in scans), str(scans))
        last = "Mlast"
        chk("VALID", f"{X} evictions == 0 (M0..Mlast)", all(S[n]['blockCacheEvictionCount'] == 0 for n in S if S[n]),
            str([S[n]['blockCacheEvictionCount'] for n in S if S[n]]))

        def dlt(a, b, k):
            return S[b][k] - S[a][k]
        # scan 1
        dd, ds, df = dlt("M0", "M1", 'blockCacheDataBlockCount'), dlt("M0", "M1", 'blockCacheSize'), dlt("M0", "M1", 'blockCacheFailedInsertionCount')
        dB = Hb["M1"][0] - Hb["M0"][0]
        chk("CLAIM", f"{X} T4M scan1 dDataBlocks == {Na}", dd == Na, str(dd))
        if Nr == 0:
            chk("CLAIM", f"{X} T4M scan1 dSize in [0.95 D, 1.05 D] = [{int(.95 * D)}, {int(1.05 * D)}]", .95 * D <= ds <= 1.05 * D, str(ds))
            chk("CLAIM", f"{X} T4M scan1 dFailed == 0", df == 0, str(df))
            chk("CLAIM", f"{X} T4M scan1 d live [B in [0.85 D, 1.15 D]", .85 * D <= dB <= 1.15 * D, f"{dB} ({dB / MiB:.2f} MiB)")
        else:
            chk("CLAIM", f"{X} T4M scan1 dSize <= 1.01*sum_adm + 1 MiB = {int(1.01 * sum_adm + MiB)}", ds <= 1.01 * sum_adm + MiB, str(ds))
            chk("CLAIM", f"{X} T4M scan1 dFailed in [{Nr}, {Nr + 2}]", Nr <= df <= Nr + 2, str(df))
            chk("CLAIM", f"{X} T4M scan1 d live [B <= sum_adm + 8 MiB = {sum_adm + 8 * MiB}", dB <= sum_adm + 8 * MiB, f"{dB} ({dB / MiB:.2f} MiB)")
            if dB >= sum_adm + 32 * MB:
                refute_mem = True
        # scan 2
        dd2, ds2, df2 = dlt("M1", "M2", 'blockCacheDataBlockCount'), dlt("M1", "M2", 'blockCacheSize'), dlt("M1", "M2", 'blockCacheFailedInsertionCount')
        dB2 = Hb["M2"][0] - Hb["M0"][0]
        chk("CLAIM", f"{X} T4M scan2 dDataBlocks == 0 and |dSize| <= 1 MiB", dd2 == 0 and abs(ds2) <= MiB, f"{dd2} / {ds2}")
        if Nr == 0:
            chk("CLAIM", f"{X} T4M scan2 dFailed == 0", df2 == 0, str(df2))
        else:
            chk("CLAIM", f"{X} T4M scan2 dFailed in [{Nr}, {Nr + 2}]", Nr <= df2 <= Nr + 2, str(df2))
            chk("CLAIM", f"{X} after scan2 live [B (M2-M0) <= sum_adm + 8 MiB", dB2 <= sum_adm + 8 * MiB, f"{dB2} ({dB2 / MiB:.2f} MiB)")
            if dB2 >= sum_adm + 32 * MB:
                refute_mem = True
        print(f"SEC  {X} scan2 hits {dlt('M1', 'M2', 'blockCacheHitCount')} misses {dlt('M1', 'M2', 'blockCacheMissCount')}; "
              f"scan1 hits {dlt('M0', 'M1', 'blockCacheHitCount')} misses {dlt('M0', 'M1', 'blockCacheMissCount')}")
        # T64K control
        if X in ("R16", "R1"):
            dd3, ds3, df3 = dlt("M2", "M3", 'blockCacheDataBlockCount'), dlt("M2", "M3", 'blockCacheSize'), dlt("M2", "M3", 'blockCacheFailedInsertionCount')
            chk("VALID", f"{X} T64K control dDataBlocks == {len(B64)}", dd3 == len(B64), str(dd3))
            chk("VALID", f"{X} T64K control dSize in [0.95 D64, 1.05 D64]", .95 * D64 <= ds3 <= 1.05 * D64, str(ds3))
            chk("VALID", f"{X} T64K control dFailed == 0", df3 == 0, str(df3))
            print(f"SEC  {X} T64K d live [B {Hb['M3'][0] - Hb['M2'][0]}")
        # warn lines (cumulative failures since start)
        F = S[last]['blockCacheFailedInsertionCount']
        w = sum(1 for l in open(os.path.join(d, "warn-lines.txt")) if l.strip())
        chk("CLAIM", f"{X} WARN lines == floor(F/50) with F={F}", w == F // 50, str(w))
        bl = Hb[last][0] - Hb[[n for n in ("M3", "M2") if n in Hb][0]][0]
        print(f"SEC  {X} noise: Mlast - last post-scan sample: dSize {S[last]['blockCacheSize'] - S[[n for n in ('M3', 'M2') if S[n]][0]]['blockCacheSize']}, d[B {bl}; "
              f"hist Total M0 {Hb['M0'][1]} last {Hb[last][1]}")
    return refute_mem


def cluster_verdict(refute_mem):
    claim = [r for r in res if r[0] == "CLAIM"]
    valid = [r for r in res if r[0] == "VALID"]
    bad_claim = [r[1] for r in claim if not r[2]]
    bad_valid = [r[1] for r in valid if not r[2]]
    refuted = any(("R4 " in n or "R1 " in n) and "dDataBlocks ==" in n for n in bad_claim)
    pos_fail = any(("R16 " in n or "R4p " in n) and "scan1" in n for n in bad_claim)
    if any("evictions" in n for n in bad_valid):
        row = "row 6 (Invalid: evictions > 0, capacity interfered)"
    elif any("T64K control" in n for n in bad_valid):
        row = "row 5 not met (T64K control failed): Not confirmed"
    elif bad_valid:
        row = "Invalid / Not confirmed (validity failed): " + "; ".join(bad_valid)
    elif refuted or refute_mem:
        row = "row 2 (Refuted: blocks over the limit retained, or heap grows >= 32 MB above the admitted blocks)"
    elif pos_fail:
        row = "row 4 (positive control failed): Not confirmed"
    elif bad_claim:
        row = "row 7 (Partial: claim direction holds, a frozen band missed): " + "; ".join(bad_claim)
    else:
        row = "row 1 + row 5 (Confirmed - caps: R1/R4 retain no T4M block over the limit, R16/R4+ retain all; T64K control cached in R1)"
    print("VERDICT cluster B3g", row)


if __name__ == "__main__":
    if sys.argv[1] == "unit":
        unit_verdict(unit(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))
    else:
        cluster_verdict(cluster(sys.argv[2]))
