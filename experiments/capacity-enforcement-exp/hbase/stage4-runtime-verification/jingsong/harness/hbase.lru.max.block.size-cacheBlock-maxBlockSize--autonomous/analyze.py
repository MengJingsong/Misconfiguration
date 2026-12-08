#!/usr/bin/env python3
"""Frozen bands of case amendments A4 (unit, B2f/B2g) and A8 (cluster, B3f/B3g), order 24.
Usage: analyze.py unit <unit-dir>      (reads unit-O24.txt, unit-warn.txt, unit-counts.txt)
       analyze.py cluster <out-dir>    (reads run{A,B,C}/M*.json, M*-hist.txt, warn-lines.txt, count-*.txt,
                                        threads.txt, conf-effective.txt)
Prints one line per band: CLAIM|SECONDARY|VALID <name> PASS|FAIL <detail>, then a verdict line."""
import json, os, re, sys

MiB = 1048576
results = []


def band(kind, name, ok, detail):
    results.append((kind, name, bool(ok)))
    print(f"{kind} {name} {'PASS' if ok else 'FAIL'} {detail}")


def parse_kv(line):
    return dict(re.findall(r'(\w+)=(\S+)', line))


def unit(d):
    rows = {}
    for line in open(os.path.join(d, 'unit-O24.txt')):
        if line.startswith('O24 '):
            label = line.split()[1]
            rows[label] = parse_kv(line)
    warns = [l for l in open(os.path.join(d, 'unit-warn.txt')) if 'Trying to cache too large a block' in l]
    counts = open(os.path.join(d, 'unit-counts.txt')).read()
    m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', counts)
    band('VALID', 'surefire', m and m.group(1) == '1' and m.group(2) == '0' and m.group(3) == '0', counts.strip())
    accept, reject = ['default', 'eq', '8MiB'], ['eqMinus1', '1MiB']
    missing = [a for a in accept + reject if a not in rows]
    band('VALID', 'all-arms-present', not missing, f"missing={missing}")
    if missing:
        return verdict_unit()
    h = int(rows['default']['h'])
    band('VALID', 'h-range', 4194304 < h < 4195328, f"h={h} (4 MiB payload + header + overhead < 1 KiB)")
    band('VALID', 'knob-eq-is-h', rows['eq']['knob'] == str(h) and rows['eqMinus1']['knob'] == str(h - 1),
         f"eq={rows['eq']['knob']} eqMinus1={rows['eqMinus1']['knob']}")
    for a in accept + reject:
        r = {k: (int(v) if re.fullmatch(r'-?\d+', v) else v) for k, v in rows[a].items()}
        n = r['nBig']
        if a in accept:
            band('CLAIM', f'{a}-admitted', r['blocksBig'] == n and r['dataBlocksBig'] == n and r['failed'] == 0
                 and r['hitsBig'] == n and r['dSizeBig'] == n * r['eBig'],
                 f"blocks={r['blocksBig']} data={r['dataBlocksBig']} failed={r['failed']} hits={r['hitsBig']} "
                 f"dSize={r['dSizeBig']} pred={n * r['eBig']}")
            lo, hi = n * r['eBig'] - 2 * MiB, n * r['eBig'] + 6 * MiB
            band('CLAIM', f'{a}-heap', lo <= r['dHeapB'] <= hi,
                 f"dHeapB={r['dHeapB']} ({r['dHeapB'] / MiB:.2f} MiB) band=[{lo},{hi}]")
        else:
            band('CLAIM', f'{a}-rejected', r['blocksBig'] == 0 and r['dataBlocksBig'] == 0 and r['dSizeBig'] == 0
                 and r['hitsBig'] == 0 and r['failed'] == n,
                 f"blocks={r['blocksBig']} data={r['dataBlocksBig']} dSize={r['dSizeBig']} hits={r['hitsBig']} "
                 f"failed={r['failed']}")
            band('CLAIM', f'{a}-heap', -2 * MiB <= r['dHeapB'] <= 6 * MiB,
                 f"dHeapB={r['dHeapB']} ({r['dHeapB'] / MiB:.2f} MiB) band=[-2 MiB,+6 MiB]")
            w = [l for l in warns if f"which is larger than {r['knob']}" in l]
            band('CLAIM', f'{a}-warn', len(w) == 1, f"WARN lines naming limit {r['knob']}: {len(w)}")
        band('CLAIM', f'{a}-small-control', r['blocksSmall'] == 40 and r['dataBlocksSmall'] == 40
             and r['failedAfterSmall'] == 0 and r['hitsSmall'] == 40 and r['dSizeSmall'] == 40 * r['eSmall'],
             f"blocks={r['blocksSmall']} failed+={r['failedAfterSmall']} hits={r['hitsSmall']} "
             f"dSize={r['dSizeSmall']} pred={40 * r['eSmall']}")
        print(f"SECONDARY {a}-alloc RECORDED allocBigB={r['allocBigB']} ({r['allocBigB'] / MiB:.1f} MiB)")
    acc = min(int(rows[a]['dHeapB']) for a in accept)
    rej = max(int(rows[a]['dHeapB']) for a in reject)
    band('CLAIM', 'heap-follows-knob', acc - rej >= 150 * MiB, f"min accept {acc / MiB:.1f} MiB - max reject {rej / MiB:.1f} MiB")
    band('SECONDARY', 'total-warn-lines', len(warns) == 2, f"{len(warns)} (2 expected: one per rejecting arm of 50)")
    return verdict_unit()


def verdict_unit():
    claim = [r for r in results if r[0] in ('CLAIM', 'VALID')]
    if all(r[2] for r in claim):
        print("VERDICT unit: B2g row 1 'Table B2f matches' -> Confirmed - caps")
    else:
        print("VERDICT unit: some CLAIM/VALID band failed -> see B2g rows (not Confirmed): "
              + ",".join(r[1] for r in claim if not r[2]))


def j(p):
    return json.load(open(p))


def hist(p):
    t = open(p).read()
    tot = re.search(r'^Total\s+(\d+)\s+(\d+)', t, re.M)
    b = re.search(r'^\s*\d+:\s+(\d+)\s+(\d+)\s+\[B\s*$', t, re.M)
    return int(tot.group(2)), int(b.group(2))


def cluster(d):
    D = {}
    for X in 'ABC':
        o = os.path.join(d, f'run{X}')
        M = [j(os.path.join(o, f'M{i}.json')) for i in range(4)]
        Hh = [hist(os.path.join(o, f'M{i}-hist.txt')) for i in range(4)]
        warn = sum(1 for l in open(os.path.join(o, 'warn-lines.txt')) if 'Trying to cache too large a block' in l)
        thr = open(os.path.join(o, 'threads.txt')).read()
        conf = open(os.path.join(o, 'conf-effective.txt')).read()
        cnt = {}
        for f in ('count-small', 'count-big1', 'count-big2'):
            m = re.findall(r'^(\d+) row\(s\)', open(os.path.join(o, f + '.txt')).read(), re.M)
            cnt[f] = int(m[-1]) if m else None
        D[X] = (M, Hh, warn, thr, conf, cnt)
        dl = lambda k, a, b: M[b][k] - M[a][k]
        knob = {'A': '(absent)', 'B': '8388608', 'C': '1048576'}[X]
        ev = len(re.findall(r'^"[^"]*\.LruAdaptiveBlockCache\.EvictionThread"', thr, re.M))
        band('VALID', f'{X}-policy', ev == 1 and 'hfile.block.cache.policy = AdaptiveLRU' in conf
             and f'hbase.lru.max.block.size = {knob}' in conf, f"evictionThreads={ev} conf={conf.strip()!r}")
        band('VALID', f'{X}-counts', cnt == {'count-small': 10000, 'count-big1': 4000, 'count-big2': 4000}, str(cnt))
        cap = M[0]['blockCacheSize'] + M[0]['blockCacheFreeSize']
        band('VALID', f'{X}-no-eviction', 0.99 * cap > 520 * MiB and dl('blockCacheEvictionCount', 0, 3) == 0,
             f"maxSize={cap} ({cap / MiB:.1f} MiB) evictions M0->M3={dl('blockCacheEvictionCount', 0, 3)}")
        sc, ss = dl('blockCacheDataBlockCount', 0, 1), dl('blockCacheSize', 0, 1)
        band('CLAIM', f'{X}-small-control', 1420 <= sc <= 1440 and 94 * MiB <= ss <= 104 * MiB
             and dl('blockCacheFailedInsertionCount', 0, 1) == 0,
             f"dData={sc} dSize={ss} ({ss / MiB:.2f} MiB) dFailed={dl('blockCacheFailedInsertionCount', 0, 1)}")
        bc, bs, bf = dl('blockCacheDataBlockCount', 1, 2), dl('blockCacheSize', 1, 2), dl('blockCacheFailedInsertionCount', 1, 2)
        db = Hh[2][1] - Hh[1][1]
        if X in 'AB':
            band('CLAIM', f'{X}-tbig-cached', 96 <= bc <= 102 and 380 * MiB <= bs <= 400 * MiB and bf == 0 and warn == 0,
                 f"dData={bc} dSize={bs} ({bs / MiB:.2f} MiB) dFailed={bf} warn={warn}")
            band('CLAIM', f'{X}-heap', 375 * MiB <= db <= 410 * MiB, f"d[B M1->M2={db} ({db / MiB:.2f} MiB) band=[375,410] MiB")
        else:
            band('CLAIM', f'{X}-tbig-rejected', 0 <= bc <= 2 and bs < MiB and bf >= 96 and warn >= 1,
                 f"dData={bc} dSize={bs} ({bs / MiB:.3f} MiB) dFailed={bf} warn={warn}")
            band('CLAIM', f'{X}-heap', -12 * MiB <= db <= 12 * MiB, f"d[B M1->M2={db} ({db / MiB:.2f} MiB) band=[-12,+12] MiB")
        print(f"SECONDARY {X}-M3-M2 RECORDED dFailed={dl('blockCacheFailedInsertionCount', 2, 3)} "
              f"dMiss={dl('blockCacheMissCount', 2, 3)} dHit={dl('blockCacheHitCount', 2, 3)} "
              f"dData={dl('blockCacheDataBlockCount', 2, 3)} dSize={dl('blockCacheSize', 2, 3)}")
        print(f"SECONDARY {X}-hist RECORDED Total={[h[0] for h in Hh]} [B={[h[1] for h in Hh]} "
              f"dTotal M1->M2={(Hh[2][0] - Hh[1][0]) / MiB:.2f} MiB")
    a = min(D[X][1][2][1] - D[X][1][1][1] for X in 'AB')
    c = D['C'][1][2][1] - D['C'][1][1][1]
    band('CLAIM', 'heap-follows-knob', a - c >= 350 * MiB, f"min(A,B) d[B - C d[B = {(a - c) / MiB:.2f} MiB (>= 350)")
    claim = [r for r in results if r[0] in ('CLAIM', 'VALID')]
    if all(r[2] for r in claim):
        print("VERDICT cluster: B3g row 1 'B3f matches' -> Confirmed - caps")
    else:
        print("VERDICT cluster: some CLAIM/VALID band failed -> see B3g rows (not Confirmed): "
              + ",".join(r[1] for r in claim if not r[2]))


if __name__ == '__main__':
    {'unit': unit, 'cluster': cluster}[sys.argv[1]](sys.argv[2])
