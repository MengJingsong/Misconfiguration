#!/usr/bin/env python3
"""Order 29 (hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous): applies the frozen bands of
B2f/B2g (amended A2, A3) and B3f/B3g (amended A6) to the raw outputs.

  analyze.py unit    <unit-O29.txt> <unit-warn.txt> <unit-counts.txt>
  analyze.py cluster <out-dir>          (out-dir holds load/ and R1/ R2/ R3/ PC/)

Each band prints PASS/FAIL with its class: CLAIM (the claim needs it), VALID (validity), SEC (secondary, no band).
The last line is the VERDICT row of B2g / B3g as amended.
"""
import json, math, os, re, sys

MiB = 1 << 20
res = []


def band(cls, name, ok, detail):
    res.append((cls, name, bool(ok)))
    print(f"{cls:5s} {'PASS' if ok else 'FAIL'} {name}: {detail}")


def sec(name, detail):
    print(f"SEC   ---- {name}: {detail}")


# ----------------------------------------------------------------------------------------------- unit
def unit(fo, fw, fc):
    lines = open(fo).read().splitlines()
    warn = [l for l in open(fw).read().splitlines() if 'Trying to cache too large a block' in l]
    counts = open(fc).read()
    m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', counts)
    band('VALID', 'surefire counts', m and m.group(1) == '1' and m.group(2) == '0' and m.group(3) == '0',
         m.group(0) if m else 'no counts line')
    band('VALID', 'ENV line', any(l.startswith('O29-ENV') for l in lines), [l for l in lines if l.startswith('O29-ENV')][:1])
    ins = {}
    for l in lines:
        if l.startswith('O29-INS,'):
            f = l.split(',')
            arm = f[1]
            ins.setdefault(arm, []).append(dict(K=f[2], P=int(f[3]), h=int(f[4]), acc=f[5] == 'true', sb=int(f[6]),
                                                sa=int(f[7]), failed=int(f[8]), blocks=int(f[9]), evicted=int(f[10]),
                                                e=int(f[11])))
    arms = {}
    for l in lines:
        if l.startswith('O29-ARM '):
            p = l.split()
            d = {'arm': p[1]}
            for kv in p[2:]:
                k, v = kv.split('=')
                d[k] = v
            arms[p[1]] = d
    band('VALID', 'warm-up arm ran first', 'warmup' in arms and lines.index(
        next(l for l in lines if l.startswith('O29-ARM warmup'))) < lines.index(
        next(l for l in lines if l.startswith('O29-ARM unset'))), 'warmup before unset')
    KV = {'unset': 16 * MiB, '1MiB': 1 * MiB, '4MiB': 4 * MiB, '64MiB': 64 * MiB}
    EXP_ACC = {'1MiB': 2, '4MiB': 6, 'unset': 12, '64MiB': 16}
    dl = {}
    for arm, K in KV.items():
        L = ins.get(arm, [])
        a = arms.get(arm)
        band('VALID', f'{arm}: 16 inserts and summary', len(L) == 16 and a is not None, f'{len(L)} inserts')
        if not L or a is None:
            continue
        band('VALID', f'{arm}: h - P in [33,1024]', all(33 <= r['h'] - r['P'] <= 1024 for r in L),
             sorted(set(r['h'] - r['P'] for r in L)))
        bad1 = [(r['P'], r['h'], r['acc']) for r in L if r['acc'] != (r['h'] <= K)]
        band('CLAIM', f'{arm}: accepted == (h <= K) for every insert', not bad1, bad1 or 'all 16')
        bad2 = [(r['P'], r['sa'] - r['sb']) for r in L
                if not ((r['acc'] and 100 <= r['sa'] - r['sb'] - r['h'] <= 500 and r['sa'] - r['sb'] == r['e'])
                        or (not r['acc'] and r['sa'] == r['sb']))]
        band('CLAIM', f'{arm}: size delta = e (h+[100,500]) if accepted, 0 if rejected', not bad2, bad2 or 'all 16')
        nrej = sum(1 for r in L if r['h'] > K)
        failed = int(a['failed'])
        band('CLAIM', f'{arm}: failedInserts == #(h > K) == {16 - EXP_ACC[arm]}', failed == nrej == 16 - EXP_ACC[arm],
             f'failed={failed} #(h>K)={nrej}')
        acc = int(a['accepted'])
        band('CLAIM', f'{arm}: accepted blocks == {EXP_ACC[arm]} (= blockCount)', acc == EXP_ACC[arm] == int(a['blockCount']),
             f"accepted={acc} blockCount={a['blockCount']}")
        maxacc = max([r['h'] for r in L if r['acc']] or [0])
        band('CLAIM', f'{arm}: largest retained entry <= K and == max accepted h', int(a['maxEntry']) <= K and int(a['maxEntry']) == maxacc,
             f"maxEntry={a['maxEntry']} K={K} maxAcceptedH={maxacc}")
        band('CLAIM', f'{arm}: size - overhead == sum e of accepted', int(a['sizeMinusOverhead']) == int(a['sumE']),
             f"{a['sizeMinusOverhead']} vs {a['sumE']} ({int(a['sumE'])/MiB:.2f} MiB)")
        band('VALID', f'{arm}: evictedCount 0, no eviction run', a['evicted'] == '0' and a['evictions'] == '0',
             f"evicted={a['evicted']} evictions={a['evictions']}")
        sumE = int(a['sumE']); d = int(a['dLive'])
        dl[arm] = d
        band('CLAIM', f'{arm}: live heap delta in [sumE - 2 MiB, sumE + 6 MiB]',
             int(a['live0']) > 0 and int(a['live1']) > 0 and sumE - 2 * MiB <= d <= sumE + 6 * MiB,
             f"dLive={d} ({d/MiB:.2f} MiB) band [{(sumE-2*MiB)/MiB:.2f}, {(sumE+6*MiB)/MiB:.2f}] MiB")
        sec(f'{arm}: allocated bytes', a['allocB'])
    if '64MiB' in dl and '1MiB' in dl:
        band('CLAIM', 'heap follows knob: dLive(64MiB) - dLive(1MiB) >= 150 MiB', dl['64MiB'] - dl['1MiB'] >= 150 * MiB,
             f"{(dl['64MiB']-dl['1MiB'])/MiB:.2f} MiB")
    # part 1b
    p1b = {}
    for l in lines:
        if l.startswith('O29-P1B '):
            p = l.split()
            p1b[p[1]] = dict(kv.split('=') for kv in p[2:])
    a = p1b.get('p1b-1MiB'); c = p1b.get('p1b-unset')
    band('CLAIM', 'p1b K=1MiB: 0 cached, 50 failed, 0 blocks, dSize 0',
         a and a['cached'] == '0' and a['failed'] == '50' and a['blockCount'] == '0' and a['dSize'] == '0', a)
    band('VALID', 'p1b control K=unset: 50 cached, 0 failed', c and c['cached'] == '50' and c['failed'] == '0', c)
    h1b = a['h'] if a else '?'
    w1 = [w for w in warn if f'is {h1b} which is larger than 1048576' in w and 'wp1b-1MiB @ 49' in w]
    band('CLAIM', 'exactly 1 WARN line in the whole test, from p1b K=1MiB (50th failure, offset 49), naming h and K',
         len(warn) == 1 and len(w1) == 1, warn[:3])
    # part 2
    p2 = {}
    for l in lines:
        if l.startswith('O29-P2 '):
            p = l.split()
            p2[p[1]] = dict(kv.split('=') for kv in p[2:])
    u = p2.get('p2-unset'); f4 = p2.get('p2-4MiB')
    band('CLAIM', 'part 2 K=unset: 12 MiB block admitted then evicted inline (failed 0, evicted 1, eviction run 1, gone, size back)',
         u and u['failed'] == '0' and u['evicted'] == '1' and u['evictions'] == '1' and u['presentAfter'] == 'false'
         and u['blockCount'] == '0' and u['sizeAfter'] == u['sizeBefore'], u)
    band('CLAIM', 'part 2 K=4MiB: refused (failed 1, evicted 0, no eviction run, size unchanged)',
         f4 and f4['failed'] == '1' and f4['evicted'] == '0' and f4['evictions'] == '0' and f4['presentAfter'] == 'false'
         and f4['blockCount'] == '0' and f4['sizeAfter'] == f4['sizeBefore'], f4)
    if u:
        band('VALID', 'part 2: 12 MiB block h above hard limit, cache overhead below it',
             int(u['h']) > int(u['hardLimit']) > int(u['sizeBefore']), f"h={u['h']} hard={u['hardLimit']} before={u['sizeBefore']}")
    shut = [l for l in lines if l.startswith('O29-SHUTDOWN')]
    sec('shutdown', f'{len(shut)} lines; ' + '; '.join(sorted(set(l.split(' ', 2)[2] for l in shut))))
    # verdict (B2g as amended A3)
    claim_fail = [n for c_, n, ok in res if c_ == 'CLAIM' and not ok]
    valid_fail = [n for c_, n, ok in res if c_ == 'VALID' and not ok]
    refute = []
    for arm, K in KV.items():
        for r in ins.get(arm, []):
            if r['h'] > K and (r['acc'] or r['sa'] != r['sb']):
                refute.append(f'{arm} P={r["P"]} admitted although h>K')
    if f4 and f4['evicted'] != '0':
        refute.append('part 2: 12 MiB admitted under K=4MiB')
    if 'unset' in arms and int(arms['unset']['accepted']) != 12:
        refute.append('default does not behave as 16 MiB')
    if all(a_ in arms for a_ in ('1MiB', '64MiB')) and arms['1MiB']['accepted'] == arms['64MiB']['accepted']:
        refute.append('knob from conf changes nothing')
    if dl.get('1MiB', 0) > int(arms.get('1MiB', {}).get('sumE', 0)) + 100 * MiB:
        refute.append('rejecting arm retains heap of rejected blocks (counter capped, heap grows)')
    print('SUMMARY', f'{sum(ok for _,_,ok in res)} PASS, {sum(not ok for _,_,ok in res)} FAIL')
    if valid_fail or ('64MiB' in arms and arms['64MiB']['accepted'] != '16'):
        print('VERDICT B2g row "harness broken / invalid" -> Invalid', valid_fail)
    elif refute:
        print('VERDICT B2g refuting row -> Refuted (does not cap)', refute)
    elif claim_fail:
        print('VERDICT B2g row "direction holds, a claim band missed" -> Partial', claim_fail)
    else:
        print('VERDICT B2g row 1 "accepted set exactly {h <= K}, size deltas 0 for rejected, largest entry <= K, '
              'retained heap follows" -> Confirmed (caps)')


# -------------------------------------------------------------------------------------------- cluster
def J(p):
    return json.load(open(p))


def hist(p):
    t = open(p).read()
    tot = re.search(r'^Total\s+(\d+)\s+(\d+)', t, re.M)
    b = re.search(r'^\s*\d+:\s+(\d+)\s+(\d+)\s+\[B\s*$', t, re.M)
    return (int(tot.group(2)) if tot else None, int(b.group(2)) if b else None)


def cluster(od):
    L = os.path.join(od, 'load')
    blocks = []
    for l in open(os.path.join(L, 'blocks.txt')):
        d = dict(kv.split('=') for kv in l.split())
        blocks.append({k: int(v) for k, v in d.items()})
    meta = open(os.path.join(L, 'hfile-meta.txt')).read()
    nfiles = len([l for l in open(os.path.join(L, 'files.txt')) if re.search(r'\s[0-9a-f]{32}\s*$', l)])
    N = len(blocks)
    U = [b['uncompressedSizeWithoutHeader'] for b in blocks]
    D = sum(u + 33 for u in U)
    m = re.search(r'dataIndexCount=(\d+)', meta)
    band('VALID', 'load: one HFile', nfiles == 1, f'{nfiles} files')
    band('VALID', 'load: data-block headers == dataIndexCount (one-level index)', m and int(m.group(1)) == N, f'{N} headers, {m.group(0) if m else "?"}')
    band('VALID', 'load: N_total in [47, 51]', 47 <= N <= 51, N)
    band('VALID', 'load: D = sum(U+33) in [190, 205] MiB', 190 * MiB <= D <= 205 * MiB, f'{D} ({D/MiB:.2f} MiB)')
    def nrej(K):
        return sum(1 for u in U if u + 33 > K), sum(1 for u in U if u + 33 + 2048 > K)
    lo1, hi1 = nrej(4194304)
    lo2, hi2 = nrej(4718592)
    band('VALID', 'load: R2 knob above every block (hi count 0)', hi2 == 0, f'{lo2}/{hi2}')
    sec('load: blocks', f'N={N} lo/hi rejected at 4 MiB = {lo1}/{hi1}; U min {min(U)} max {max(U)} tail {U[-1]}')
    out = {}
    for X in ('R1', 'R2', 'R3', 'PC'):
        P = os.path.join(od, X)
        if not os.path.isdir(P):
            band('VALID', f'{X}: ran', False, 'missing'); continue
        S = [J(os.path.join(P, f'S{i}.json')) for i in range(3)]
        Hh = [hist(os.path.join(P, f'S{i}-hist.txt')) for i in range(3)]
        log = open(os.path.join(od, '..', f'cluster-run-run-{X}.log')).read()
        conf = open(os.path.join(P, 'conf-effective.txt')).read()
        warn = [l for l in open(os.path.join(P, 'warn-lines.txt')).read().splitlines() if l.strip()]
        o = dict(S=S, H=Hh, warn=warn)
        out[X] = o
        Kexp = {'R1': '4194304', 'R2': '4718592', 'R3': '(absent)', 'PC': '(absent)'}[X]
        bcexp = '0.1' if X == 'PC' else '0.4'
        band('VALID', f'{X}: /conf knob {Kexp}, policy LRU, cache size {bcexp}, no bucketcache',
             re.search(r'hbase.lru.max.block.size = ' + re.escape(Kexp) + r' ', conf)
             and 'hfile.block.cache.policy = LRU ' in conf and f'hfile.block.cache.size = {bcexp} ' in conf
             and 'hbase.bucketcache.ioengine = (absent)' in conf, conf.replace('\n', ' / '))
        thr = re.search(r'LruBlockCache.EvictionThread threads: (\d+)', log)
        oth = re.search(r'Adaptive / BucketCache threads: (\d+)', log)
        band('VALID', f'{X}: 1 LruBlockCache.EvictionThread, 0 adaptive/bucket threads',
             thr and thr.group(1) == '1' and oth and oth.group(1) == '0', f'{thr.group(0) if thr else "?"}; {oth.group(0) if oth else "?"}')
        rows = re.findall(r'scan end .*?: (\d+) row\(s\)', log)
        band('VALID', f'{X}: both scans returned 2000 rows', rows == ['2000', '2000'], rows)
        band('VALID', f'{X}: S0 failed inserts 0', S[0]['blockCacheFailedInsertionCount'] == 0, S[0]['blockCacheFailedInsertionCount'])
        band('VALID', f'{X}: histograms have Total and [B', all(h[0] and h[1] for h in Hh), Hh)
        cap = S[0]['blockCacheSize'] + S[0]['blockCacheFreeSize']
        o['cap'] = cap
        frac = 0.1 if X == 'PC' else 0.4
        band('VALID', f'{X}: cache capacity = {frac} x 1 GiB (+-2%)', abs(cap - frac * 1024 * MiB) <= 0.02 * frac * 1024 * MiB,
             f'{cap} ({cap/MiB:.2f} MiB)')
        dsz = [s['blockCacheSize'] - S[0]['blockCacheSize'] for s in S]
        ddb = [s['blockCacheDataBlockCount'] - S[0]['blockCacheDataBlockCount'] for s in S]
        dfl = [s['blockCacheFailedInsertionCount'] - S[0]['blockCacheFailedInsertionCount'] for s in S]
        dB = [h[1] - Hh[0][1] for h in Hh]
        dT = [h[0] - Hh[0][0] for h in Hh]
        o.update(dsz=dsz, ddb=ddb, dfl=dfl, dB=dB)
        ev = S[2]['blockCacheEvictionCount'] - S[0]['blockCacheEvictionCount']
        sec(f'{X}: deltas S1,S2', f'size {dsz[1]},{dsz[2]} ({dsz[1]/MiB:.2f},{dsz[2]/MiB:.2f} MiB); data {ddb[1]},{ddb[2]}; '
            f'failed {dfl[1]},{dfl[2]}; live [B {dB[1]},{dB[2]} ({dB[1]/MiB:.2f},{dB[2]/MiB:.2f} MiB); Total {dT[1]/MiB:.2f},{dT[2]/MiB:.2f} MiB; '
            f'evictions {ev}; hits S2-S1 {S[2]["blockCacheHitCount"]-S[1]["blockCacheHitCount"]}; '
            f'misses S1-S0 {S[1]["blockCacheMissCount"]-S[0]["blockCacheMissCount"]}, S2-S1 {S[2]["blockCacheMissCount"]-S[1]["blockCacheMissCount"]}; WARN {len(warn)}')
        if X != 'PC':
            band('VALID', f'{X}: no evictions S0..S2', ev == 0, ev)
        if X == 'R1':
            band('CLAIM', f'R1: dData(S1) in [{N-hi1}, {N-lo1+1}]', N - hi1 <= ddb[1] <= N - lo1 + 1, ddb[1])
            band('CLAIM', 'R1: dSize(S1), dSize(S2) in [0, 4.2 MiB]', all(0 <= x <= 4404019 for x in dsz[1:]), dsz[1:])
            band('CLAIM', f'R1: dFailed(S1) in [{lo1}, {hi1+2}], dFailed(S2) in [{2*lo1}, {2*hi1+4}]',
                 lo1 <= dfl[1] <= hi1 + 2 and 2 * lo1 <= dfl[2] <= 2 * hi1 + 4, dfl[1:])
            F = S[2]['blockCacheFailedInsertionCount']
            band('CLAIM', f'R1: WARN lines == floor(F/50) = {F//50} and >= 1, naming K 4194304',
                 len(warn) == F // 50 and len(warn) >= 1 and all('which is larger than 4194304' in w for w in warn), f'{len(warn)} lines, F={F}')
            band('CLAIM', 'R1: d live [B (S1, S2) < 30 MiB', all(x < 30 * MiB for x in dB[1:]), [f'{x/MiB:.2f} MiB' for x in dB[1:]])
        elif X in ('R2', 'R3'):
            band('CLAIM', f'{X}: dData(S1) in [{N}, {N+1}]', N <= ddb[1] <= N + 1, ddb[1])
            band('CLAIM', f'{X}: dSize(S1), dSize(S2) in [190, 205] MiB', all(190 * MiB <= x <= 205 * MiB for x in dsz[1:]),
                 [f'{x/MiB:.2f}' for x in dsz[1:]])
            band('CLAIM', f'{X}: dFailed(S1) = dFailed(S2) = 0', dfl[1] == 0 and dfl[2] == 0, dfl[1:])
            band('CLAIM', f'{X}: d live [B (S2) in [0.85 D, 1.15 D] = [{0.85*D/MiB:.1f}, {1.15*D/MiB:.1f}] MiB',
                 0.85 * D <= dB[2] <= 1.15 * D, f'{dB[2]/MiB:.2f} MiB')
        else:
            hard = 1.2 * 0.99 * cap
            band('CLAIM', f'PC: blockCacheSize S1, S2 <= hard limit {hard/MiB:.1f} MiB',
                 all(s['blockCacheSize'] <= hard for s in S[1:]), [f"{s['blockCacheSize']/MiB:.2f}" for s in S[1:]])
            band('CLAIM', f'PC: dSize(S1), dSize(S2) >= 0.75 cap = {0.75*cap/MiB:.1f} MiB', all(x >= 0.75 * cap for x in dsz[1:]),
                 [f'{x/MiB:.2f}' for x in dsz[1:]])
            band('CLAIM', f'PC: dData(S1) < N_total {N}', ddb[1] < N, ddb[1])
            band('CLAIM', 'PC: evictions S0..S2 > 0', ev > 0, ev)
            band('CLAIM', 'PC: d live [B (S2) within dSize(S2) +- 16 MiB', abs(dB[2] - dsz[2]) <= 16 * MiB,
                 f'{dB[2]/MiB:.2f} vs {dsz[2]/MiB:.2f} MiB')
    if 'R1' in out and 'R2' in out:
        diff = out['R2']['dB'][2] - out['R1']['dB'][2]
        band('CLAIM', 'R2 - R1 d live [B (S2) >= 150 MiB', diff >= 150 * MiB, f'{diff/MiB:.2f} MiB')
    print('SUMMARY', f'{sum(ok for _,_,ok in res)} PASS, {sum(not ok for _,_,ok in res)} FAIL')
    claim_fail = [n for c_, n, ok in res if c_ == 'CLAIM' and not ok]
    valid_fail = [n for c_, n, ok in res if c_ == 'VALID' and not ok]
    r1 = out.get('R1'); r2 = out.get('R2'); r3 = out.get('R3'); pc = out.get('PC')
    if valid_fail:
        print('VERDICT B3g validity failed -> Invalid', valid_fail)
    elif r3 and r3['dsz'][2] < 50 * MiB:
        print('VERDICT B3g row "R3 does not grow" -> Invalid')
    elif r1 and (r1['dsz'][2] >= 150 * MiB or r1['dB'][2] >= 150 * MiB or r1['ddb'][1] >= N // 2):
        print('VERDICT B3g row "R1 grows by ~D" -> Refuted (does not cap)')
    elif r1 and r2 and r2['dsz'][2] < 50 * MiB:
        print('VERDICT B3g row "R2 behaves like R1" -> Not confirmed')
    elif pc and any(n.startswith('PC:') for n in claim_fail):
        print('VERDICT B3g row "PC does not show a bound" -> Not confirmed', claim_fail)
    elif claim_fail:
        print('VERDICT B3g row "direction holds, a claim band missed" -> Partial', claim_fail)
    else:
        print('VERDICT B3g row 1 "R1 near baseline with failed insertions ~N per scan, R2/R3 grow by ~D, PC bounded" '
              '-> Confirmed (caps)')


if __name__ == '__main__':
    if sys.argv[1] == 'unit':
        unit(*sys.argv[2:5])
    else:
        cluster(sys.argv[2])
