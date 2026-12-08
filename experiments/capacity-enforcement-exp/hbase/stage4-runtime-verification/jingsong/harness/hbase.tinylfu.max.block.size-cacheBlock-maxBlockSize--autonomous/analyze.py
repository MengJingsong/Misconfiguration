#!/usr/bin/env python3
"""Applies the frozen bands of A4 (unit) and A8 (cluster) of
hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous (order 33) to the raw readings.
Usage: analyze.py unit <unit-O33.txt>
       analyze.py cluster <cluster out dir containing runC1 runC2 runC3 runC4 runC1b and expected-regions.txt>
Prints one line per band: PASS/FAIL <kind> <name> <reading> <band>; kind = CLAIM or VALID. Then a VERDICT line
(row of B2g / B3g). Recorded-only quantities are printed as INFO."""
import json, os, re, sys

res = []


def band(kind, name, val, ok, desc):
    res.append((kind, ok))
    print('%s %s %s reading=%s band=%s' % ('PASS' if ok else 'FAIL', kind, name, val, desc))


def kv(line):
    d = {}
    for tok in line.split():
        if '=' in tok:
            k, v = tok.split('=', 1)
            d[k] = v
    return d


def unit(path):
    lines = open(path).read().splitlines()
    u1 = [kv(l) for l in lines if l.startswith('O33 part=U1 ')]
    u2 = {}
    for l in lines:
        if l.startswith('O33 part=U2 '):
            d = kv(l)
            d['_groups'] = dict((m.group(1), [int(m.group(i)) for i in range(2, 6)])
                                for m in re.finditer(r'grp:(\S+?)=n(\d+),min(-?\d+),max(-?\d+),sum(\d+)', l))
            u2[d['arm']] = d
    hl = [kv(l) for l in lines if l.startswith('O33-H ')]
    # ---- U1
    ks = sorted(int(d['K']) for d in u1)
    band('VALID', 'U1.arms', ks, ks == [524288, 1048576, 2097152], 'K in {524288,1048576,2097152}')
    for d in u1:
        k = int(d['K'])
        exp = {'blockCount': 40, 'failedInserts': 20, 'currentSize': 20 * k + 20 * 65536, 'maxEntry': k,
               'presentK': 20, 'presentK8': 0, 'presentSmall': 20}
        for name, e in exp.items():
            band('CLAIM', 'U1.K=%d.%s' % (k, name), d[name], int(d[name]) == e, '== %d' % e)
        band('VALID', 'U1.K=%d.evictions' % k, d['evictions'], int(d['evictions']) == 0, '== 0')
    # ---- U2
    arms = ['K_default', 'K_reject', 'K_admit', 'K_low']
    band('VALID', 'U2.arms', sorted(u2), all(a in u2 for a in arms), 'K_default K_reject K_admit K_low present')
    if not all(a in u2 for a in arms):
        return verdict_unit()
    dflt = u2['K_default']
    hmin, hmax = int(dflt['aMin']), int(dflt['aMax'])
    band('VALID', 'U2.K_default.layout', 'aData=%s aMin=%d aMax=%d' % (dflt['aData'], hmin, hmax),
         int(dflt['aData']) == 40 and 1048576 < hmin <= hmax < 1052672, 'aData==40 and 1048576 < aMin <= aMax < 1052672')
    band('VALID', 'U2.knobs', 'K_reject=%s K_admit=%s K_low=%s' % (u2['K_reject']['knob'], u2['K_admit']['knob'],
                                                                 u2['K_low']['knob']),
         u2['K_reject']['knob'] == str(hmin - 8) and u2['K_admit']['knob'] == str(hmax) and u2['K_low']['knob'] == '524288'
         and dflt['knob'] == 'unset', 'K_reject=H_min-8, K_admit=H_max, K_low=524288, default unset')
    others = set()
    for a in arms:
        d = u2[a]
        band('VALID', 'U2.%s.cells' % a, 'A=%s B=%s' % (d['cellsA'], d['cellsB']),
             d['cellsA'] == '40,40' and d['cellsB'] == '400,400', 'A=40,40 B=400,400')
        band('VALID', 'U2.%s.evictions' % a, d['evictions'], d['evictions'] == '0', '== 0')
        admit = a in ('K_default', 'K_admit')
        band('CLAIM', 'U2.%s.fileA_DATA_cached' % a, d['aData'], int(d['aData']) == (40 if admit else 0),
             '== %d' % (40 if admit else 0))
        band('CLAIM', 'U2.%s.failed' % a, d['failed'], int(d['failed']) == (0 if admit else 80),
             '== %d' % (0 if admit else 80))
        if a == 'K_admit':
            band('CLAIM', 'U2.K_admit.aMax<=knob', d['aMax'], int(d['aMax']) <= int(d['knob']), '<= %s' % d['knob'])
        band('CLAIM', 'U2.%s.fileB_blocks' % a, d['bBlocks'], int(d['bBlocks']) == 7, '== 7')
        gsum = sum(v[3] for v in d['_groups'].values())
        band('CLAIM', 'U2.%s.currentSize==sum(getSize)' % a, '%s vs %d' % (d['currentSize'], gsum),
             int(d['currentSize']) == gsum, 'exact')
        others.add(d['otherBlocks'])
        cs, dh = int(d['currentSize']), int(d['dHeap'])
        band('CLAIM', 'U2.%s.dHeap' % a, '%d (%.2f MiB; currentSize %d)' % (dh, dh / 1048576.0, cs),
             cs - 10000000 <= dh <= cs + 10000000, '[%d, %d]' % (cs - 10000000, cs + 10000000))
        print('INFO U2.%s allocScans=%s dBytesB=%s sizeAfterA=%s failedAfterA=%s blockCount=%s' %
              (a, d['allocScans'], d['dBytesB'], d['sizeAfterA'], d['failedAfterA'], d['blockCount']))
    band('CLAIM', 'U2.otherBlocks_same_every_arm', sorted(others), len(others) == 1, 'one value')
    return verdict_unit(u2)


def verdict_unit(u2=None):
    claim_fail = [r for r in res if r[0] == 'CLAIM' and not r[1]]
    valid_fail = [r for r in res if r[0] == 'VALID' and not r[1]]
    if valid_fail:
        print('VERDICT unit: B2g row 5 Invalid run (%d validity bands missed)' % len(valid_fail))
    elif not claim_fail:
        print('VERDICT unit: B2g row 1 Confirmed - caps (all bands hold)')
    else:
        print('VERDICT unit: %d claim band(s) missed - match B2g rows 2-4/6 by hand (direction: see FAIL lines)'
              % len(claim_fail))


def load(p):
    return json.load(open(p))


def hist_total(p):
    for l in open(p):
        if l.startswith('Total'):
            return int(l.split()[2])
    return None


def cluster(d):
    exp_regions = open(os.path.join(d, 'expected-regions.txt')).read().strip()
    runs = ['C1', 'C2', 'C3', 'C4', 'C1b']
    admit = {'C1': True, 'C3': True, 'C1b': True, 'C2': False, 'C4': False}
    knob = {'C1': '(absent)', 'C1b': '(absent)', 'C2': '1048576', 'C3': '1114112', 'C4': '524288'}
    for r in runs:
        o = os.path.join(d, 'run' + r)
        if not os.path.isdir(o):
            band('VALID', '%s.present' % r, 'missing', False, 'run dir exists')
            continue
        S = [load(os.path.join(o, 'S%d.json' % i)) for i in range(4)]
        Hh = [hist_total(os.path.join(o, 'S%d-hist-excerpt.txt' % i)) for i in range(4)]
        # validity
        rb = []
        for f in ('R1', 'R2', 'R3'):
            m = re.findall(r'read_bytes=(\d+)', open(os.path.join(o, f + '.txt')).read())
            rb.append(int(m[-1]) if m else None)
        band('VALID', '%s.read_bytes' % r, rb, rb == [314572800, 314572800, 49152000], '[314572800, 314572800, 49152000]')
        band('VALID', '%s.evictions' % r, S[3]['blockCacheEvictionCount'], S[3]['blockCacheEvictionCount'] == 0, '== 0')
        band('VALID', '%s.regions' % r, [s['regionCount'] for s in S],
             all(str(s['regionCount']) == exp_regions for s in S), '== %s' % exp_regions)
        tv = open(os.path.join(o, 'threads-vmflags.txt')).read()
        ce = open(os.path.join(o, 'conf-effective.txt')).read()
        pol = ('TinyLfuBlockCacheStatsExecutor threads: 1' in tv and 'LruBlockCache.EvictionThread threads: 0' in tv
               and 'LruAdaptiveBlockCache.EvictionThread threads: 0' in tv and 'BucketCache writer threads: 0' in tv
               and 'MaxHeapSize=2147483648' in tv and 'hfile.block.cache.policy = TinyLFU |' in ce
               and 'hfile.block.cache.size = 0.4 |' in ce and 'hbase.bucketcache.ioengine = (absent)' in ce
               and ('hbase.tinylfu.max.block.size = %s |' % knob[r]) in ce)
        band('VALID', '%s.policy_knob' % r, 'knob=' + knob[r], pol, 'TinyLFU, 0.4, no L2, 2 GiB RS, knob as set')
        dc01 = S[1]['blockCacheCount'] - S[0]['blockCacheCount']
        ds01 = S[1]['blockCacheSize'] - S[0]['blockCacheSize']
        df02 = S[2]['blockCacheFailedInsertionCount'] - S[0]['blockCacheFailedInsertionCount']
        dm02 = S[2]['blockCacheDataMissCount'] - S[0]['blockCacheDataMissCount']
        dh02 = Hh[2] - Hh[0]
        dc23 = S[3]['blockCacheCount'] - S[2]['blockCacheCount']
        ds23 = S[3]['blockCacheSize'] - S[2]['blockCacheSize']
        if admit[r]:
            band('CLAIM', '%s.dCount_S0S1' % r, dc01, 300 <= dc01 <= 310, '[300, 310]')
            band('CLAIM', '%s.dSize_S0S1' % r, ds01, 314572800 <= ds01 <= 316000000, '[314572800, 316000000]')
            band('CLAIM', '%s.dFailed_S0S2' % r, df02, df02 == 0, '== 0')
            band('CLAIM', '%s.dHeap_S0S2' % r, '%d (%.2f MiB)' % (dh02, dh02 / 1048576.0),
                 275000000 <= dh02 <= 355000000, '[275000000, 355000000]')
        else:
            band('CLAIM', '%s.dCount_S0S1' % r, dc01, 0 <= dc01 <= 10, '[0, 10]')
            band('CLAIM', '%s.dSize_S0S1' % r, ds01, ds01 < 1000000, '< 1000000')
            band('CLAIM', '%s.dFailed_S0S2' % r, '%d (dDataMiss %d)' % (df02, dm02),
                 598 <= df02 <= 1200 and dm02 - 5 <= df02 <= dm02, '[598, 1200] and [dDataMiss-5, dDataMiss]')
            band('CLAIM', '%s.dHeap_S0S2' % r, '%d (%.2f MiB)' % (dh02, dh02 / 1048576.0),
                 -40000000 <= dh02 <= 40000000, '[-40000000, 40000000]')
        band('CLAIM', '%s.small_dCount_S2S3' % r, dc23, 750 <= dc23 <= 760, '[750, 760]')
        band('CLAIM', '%s.small_dSize_S2S3' % r, ds23, 45000000 <= ds23 <= 55000000, '[45000000, 55000000]')
        nw = sum(1 for _ in open(os.path.join(o, 'warn-lines.txt')))
        print('INFO %s failed S1=%d S2=%d S3=%d dataMiss S0..S3=%s hits S0..S3=%s warnLines=%d floor(F/50)=%d '
              'heapTotal S0..S3=%s dSize_S0S2=%d' % (
                  r, S[1]['blockCacheFailedInsertionCount'], S[2]['blockCacheFailedInsertionCount'],
                  S[3]['blockCacheFailedInsertionCount'], [s['blockCacheDataMissCount'] for s in S],
                  [s['blockCacheHitCount'] for s in S], nw, S[3]['blockCacheFailedInsertionCount'] // 50, Hh,
                  S[2]['blockCacheSize'] - S[0]['blockCacheSize']))
    claim_fail = [r for r in res if r[0] == 'CLAIM' and not r[1]]
    valid_fail = [r for r in res if r[0] == 'VALID' and not r[1]]
    if valid_fail:
        print('VERDICT cluster: B3g row 6 Invalid run (%d validity bands missed)' % len(valid_fail))
    elif not claim_fail:
        print('VERDICT cluster: B3g row 1 Confirmed - caps (all bands hold)')
    else:
        print('VERDICT cluster: %d claim band(s) missed - match B3g rows 2-5/7 by hand (see FAIL lines)' % len(claim_fail))


if __name__ == '__main__':
    if sys.argv[1] == 'unit':
        unit(sys.argv[2])
    else:
        cluster(sys.argv[2])
