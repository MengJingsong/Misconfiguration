#!/usr/bin/env python3
"""Applies the frozen bands of A3 (unit) and A4 (cluster) of
hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous (order 34) to the run's readings.
Usage:  analyze.py unit <lines-TestTinyLfuMaxBlockSizeProbe.txt>
        analyze.py cluster <cluster out dir (holds load/ and one dir per arm)>
Each check prints one line: PASS/FAIL <id> [kind] <text>. Kinds: V validity, R refutation row, B band,
C control. Verdict (A4): any failed R -> Refuted; else any failed V -> Invalid; else any failed B or C ->
Not confirmed; else Confirmed -- caps. Lines tagged INFO are recorded only (no band)."""
import os, re, sys

MiB = 1 << 20
res = []


def chk(cid, kind, ok, text):
    res.append((cid, kind, bool(ok)))
    print('%s %s [%s] %s' % ('PASS' if ok else 'FAIL', cid, kind, text))


def info(text):
    print('INFO ' + text)


def kv(line):
    return dict(re.findall(r'(\w+)=([^\s]+)', line))


def verdict():
    failed = [(c, k) for c, k, ok in res if not ok]
    kinds = {k for _, k in failed}
    if 'R' in kinds:
        v = 'Refuted -- does not cap'
    elif 'V' in kinds:
        v = 'Invalid'
    elif kinds:
        v = 'Not confirmed'
    else:
        v = 'Confirmed -- caps'
    print('SUMMARY checks=%d failed=%d %s' % (len(res), len(failed), ' '.join('%s[%s]' % f for f in failed)))
    print('VERDICT ' + v)


def unit(path):
    lines = [l.strip() for l in open(path) if l.startswith('O34-')]
    env = [l for l in lines if l.startswith('O34-ENV')]
    done = any(l.startswith('O34-DONE') for l in lines)
    p1 = {kv(l)['L']: kv(l) for l in lines if l.startswith('O34-P1 ')}
    pc = [kv(l) for l in lines if l.startswith('O34-PC ')]
    p2 = {kv(l)['arm']: kv(l) for l in lines if l.startswith('O34-P2 ')}
    chk('U-V0', 'V', env and done, 'ENV and DONE lines present')
    chk('U-V1', 'V', set(p1) == {'524288', '1048576', '4194304', 'unset'} and len(pc) == 1
        and set(p2) == {'warmup', 'L524288', 'L1048576', 'L4194304', 'Lunset'},
        'part 1 x4, control x1, part 2 warm-up + 4 arms: P1 %s PC %d P2 %s' % (sorted(p1), len(pc), sorted(p2)))
    # Part 1 (filed B2f table, exact)
    for L, d in sorted(p1.items()):
        lv = 16 * MiB if L == 'unset' else int(L)
        below = lv < 1048576
        adm = int(d['admitted1MiB'])
        chk('U-P1-adm-%s' % L, 'R' if (below and adm > 0) else 'B', adm == (0 if below else 32),
            'L=%s admitted 1 MiB items %d (predicted %d)' % (L, adm, 0 if below else 32))
        cs = int(d['currentSize32'])
        chk('U-P1-cs-%s' % L, 'R' if (below and cs > 0) else 'B', cs == (0 if below else 33554432),
            'L=%s currentSize after 32 items %d (predicted %d)' % (L, cs, 0 if below else 33554432))
        f = int(d['failed32'])
        chk('U-P1-fail-%s' % L, 'B', f == (32 if below else 0), 'L=%s failedInserts after 32 %d (predicted %d)'
            % (L, f, 32 if below else 0))
        chk('U-P1-eqL-%s' % L, 'B', d['admittedL'] == 'true' and int(d['itemL']) == lv,
            'L=%s item of heapSize %s = L admitted: %s' % (L, d['itemL'], d['admittedL']))
        chk('U-P1-L8-%s' % L, 'R', d['admittedL8'] == 'false' and int(d['itemL8']) == lv + 8,
            'L=%s item of heapSize %s = L+8 rejected: admitted=%s' % (L, d['itemL8'], d['admittedL8']))
    for d in pc:
        chk('U-PC', 'C', int(d['currentSize']) <= 8388608 and int(d['blockCount']) <= 8,
            'positive control maxSize 8 MiB, L 4 MiB: currentSize %s <= 8388608, blockCount %s <= 8 (evicted %s)'
            % (d['currentSize'], d['blockCount'], d['evicted']))
    # Part 2
    for arm in ['L524288', 'L1048576', 'L4194304', 'Lunset']:
        d = p2.get(arm)
        if not d:
            continue
        L = arm[1:]
        lv = 16 * MiB if L == 'unset' else int(L)
        n, nd, nf = int(d['blocks']), int(d['dataBlocks']), int(d['fullBlocks'])
        hmin, hmax, hl = int(d['hMinFull']), int(d['hMaxFull']), int(d['hLast'])
        chk('U-V2-%s' % L, 'V', n == 19 and nd == 19 and nf == 18 and 1048576 < hmin and hmax < 1200000 and hl < 524288,
            'L=%s blocks %d DATA %d full %d heapSize full [%d, %d] in (1048576, 1200000), last %d < 524288'
            % (L, n, nd, nf, hmin, hmax, hl))
        H0, H1 = int(d['H0']), int(d['H1'])
        chk('U-V3-%s' % L, 'V', H0 > 0 and H1 > 0, 'L=%s heap readings H0 %d H1 %d' % (L, H0, H1))
        cs, sa, cf, f1 = int(d['currentSize']), int(d['sumAdmittedHeap']), int(d['cachedFull']), int(d['failed1'])
        last = d['lastCached'] == 'true'
        dl = int(d['dLive'])
        below = lv < hmin
        chk('U-P2-w-%s' % L, 'B', cs == sa, 'L=%s currentSize %d = sum of admitted blocks heapSize %d' % (L, cs, sa))
        chk('U-P2-last-%s' % L, 'B', last, 'L=%s last (small) block cached: %s' % (L, last))
        if below:
            chk('U-P2-full-%s' % L, 'R', cf == 0, 'L=%s full data blocks cached %d (predicted 0)' % (L, cf))
            chk('U-P2-cs-%s' % L, 'R' if cs > 10000000 else 'B', cs <= 524288,
                'L=%s currentSize %d <= 524288 (only the last block, %d)' % (L, cs, hl))
            chk('U-P2-fail-%s' % L, 'B', f1 == 18, 'L=%s failedInserts after 1st read %d (predicted 18)' % (L, f1))
            chk('U-P2-heap-%s' % L, 'R' if dl >= 10000000 else 'B', cs - MiB <= dl <= 1.02 * cs + MiB,
                'L=%s live heap delta %d in [currentSize - 1 MiB, 1.02 currentSize + 1 MiB] = [%d, %d]'
                % (L, dl, cs - MiB, int(1.02 * cs + MiB)))
        else:
            chk('U-P2-full-%s' % L, 'R' if (cf < 18 and last) else 'B', cf == 18,
                'L=%s full data blocks cached %d (predicted 18)' % (L, cf))
            lo, hi = 18 * 1048577 + hl, 18 * 1199999 + hl
            chk('U-P2-cs-%s' % L, 'B', lo <= cs <= hi, 'L=%s currentSize %d in [%d, %d]' % (L, cs, lo, hi))
            chk('U-P2-fail-%s' % L, 'B', f1 == 0, 'L=%s failedInserts after 1st read %d (predicted 0)' % (L, f1))
            chk('U-P2-heap-%s' % L, 'B', cs - MiB <= dl <= 1.02 * cs + MiB,
                'L=%s live heap delta %d in [currentSize - 1 MiB, 1.02 currentSize + 1 MiB] = [%d, %d]'
                % (L, dl, cs - MiB, int(1.02 * cs + MiB)))
        info('L=%s hits on 2nd read %s, failed after 2nd read %s, blockCount %s, [B delta %s, overL %s'
             % (L, d['hits2'], d['failed2'], d['blockCount'], d['dBytesB'], d['overL']))
    if 'warmup' in p2:
        info('warm-up arm (discarded): ' + ' '.join('%s=%s' % (k, p2['warmup'][k]) for k in
                                                     ['currentSize', 'cachedFull', 'failed1', 'dLive']))
    verdict()


def readf(p):
    try:
        return open(p).read()
    except OSError:
        return ''


def reading(o, label):
    t = readf(os.path.join(o, 'reading-%s.txt' % label))
    m = [l for l in t.splitlines() if l.startswith('READ ')]
    return kv(m[-1]) if m else {}


def num(d, k):
    try:
        return int(float(d.get(k, 'nan')))
    except ValueError:
        return None


ARMS = [('A', '524288', 'TLFU'), ('B', '1048576', 'TLFU'), ('C', '4194304', 'TLFU'), ('D', 'unset', 'TLFU'),
        ('E', 'unset', 'TLFU16'), ('SB', '524288', 'TLFU64')]


def cluster(base):
    tr = readf(os.path.join(base, 'load', 'trailers.txt'))
    def trv(t, k):
        m = re.search(r'^%s\s+%s=(\d+)' % (t, k), tr, re.M)
        return int(m.group(1)) if m else None
    N, N16 = trv('TLFU', 'dataIndexCount'), trv('TLFU16', 'dataIndexCount')
    chk('C-V0', 'V', N and N16 and trv('TLFU', 'numDataIndexLevels') == 1 and trv('TLFU16', 'numDataIndexLevels') == 1
        and trv('TLFU', 'entryCount') == 10000 and trv('TLFU16', 'entryCount') == 10000 and trv('TLFU64', 'entryCount') == 10000,
        'trailers: TLFU data blocks N=%s, TLFU16 N16=%s (single-level index), 10000 cells each (expected N 910, N16 60)'
        % (N, N16))
    info('TLFU64 trailer: dataIndexCount=%s numDataIndexLevels=%s' % (trv('TLFU64', 'dataIndexCount'),
                                                                     trv('TLFU64', 'numDataIndexLevels')))
    N = N or 0
    N16 = N16 or 0
    for arm, knob, table in ARMS:
        o = os.path.join(base, arm)
        if not os.path.isdir(o):
            chk('C-V-%s' % arm, 'V', False, 'arm %s missing' % arm)
            continue
        st, s0, s1, s2 = (reading(o, x) for x in ('start', 'S0', 'S1', 'S2'))
        cls = readf(os.path.join(o, 'rs-status-cache-class.txt'))
        alloc = readf(os.path.join(o, 'allocating.txt'))
        kn = readf(os.path.join(o, 'rs-conf-knob.txt')).strip()
        knob_ok = (kn == '') if knob == 'unset' else (kn == '<name>hbase.tinylfu.max.block.size</name><value>%s</value>' % knob)
        pes = {}
        for x in ('ctl', 'scan1', 'scan2'):
            pes[x] = bool(re.search(r'Finished class .* for 10000 rows', readf(os.path.join(o, 'pe-%s.out' % x))))
        sf = [l.split() for l in readf(os.path.join(o, 'store-files.txt')).splitlines()]
        sf_ok = len(sf) == 2 and sf[0][-2:] == sf[1][-2:] and sf[0][-2] == '1'
        heap = {}
        for l in readf(os.path.join(o, 'heap.txt')).splitlines():
            m = re.match(r'HEAP (L\d) .*histTotal=(\d+)', l)
            if m:
                heap[m.group(1)] = int(m.group(2))
        ok = ('TinyLfuBlockCache' in cls and not re.search(r'LruBlockCache|BucketCache|CombinedBlockCache', cls)
              and 'Allocating BlockCache' in alloc and knob_ok and all(pes.values()) and sf_ok
              and num(s1, 'heapMax') == 4294967296 and (num(s1, 'regions') or 0) >= 5
              and all(x in heap for x in ('L0', 'L1', 'L2')) and all(s for s in (st, s0, s1, s2)))
        chk('C-V-%s' % arm, 'V', ok, '%s: cache class [%s], Allocating line %s, knob in /conf [%s] (want %s), PE 10000 rows %s, '
            'one unchanged HFile %s, heapMax %s, regions %s, heap readings %s'
            % (arm, ' '.join(cls.split()), 'Allocating BlockCache' in alloc, kn, knob, pes, sf_ok, s1.get('heapMax'),
               s1.get('regions'), sorted(heap)))
        if not ok:
            continue
        size1, cnt1 = num(s1, 'size'), num(s1, 'count')
        dsz = size1 - num(s0, 'size')
        dF1, dF2 = num(s1, 'failed') - num(s0, 'failed'), num(s2, 'failed') - num(s0, 'failed')
        dH = heap['L1'] - heap['L0']
        chk('C-ctl-%s' % arm, 'C', num(s0, 'size') - num(st, 'size') < 20e6 and num(s0, 'failed') - num(st, 'failed') == 0,
            '%s control scan cacheBlocks=false: size %s -> %s (< 20 MB growth), failed %s -> %s (no change)'
            % (arm, st.get('size'), s0.get('size'), st.get('failed'), s0.get('failed')))
        if arm in ('A', 'B'):
            chk('C-size-%s' % arm, 'R' if dsz >= 0.5e9 else 'B', size1 < 20e6,
                '%s blockCacheSize S1 %d < 20e6 (S1 - S0 %d)' % (arm, size1, dsz))
            chk('C-count-%s' % arm, 'B', cnt1 < 50, '%s blockCacheCount S1 %d < 50' % (arm, cnt1))
            chk('C-fail1-%s' % arm, 'B', N - 1 <= dF1 <= N + 9, '%s failed insertions S1 - S0 %d in [N-1, N+9] = [%d, %d]'
                % (arm, dF1, N - 1, N + 9))
            chk('C-fail2-%s' % arm, 'B', 2 * (N - 1) <= dF2 <= 2 * (N - 1) + 20,
                '%s failed insertions S2 - S0 %d in [%d, %d]' % (arm, dF2, 2 * (N - 1), 2 * (N - 1) + 20))
            chk('C-heap-%s' % arm, 'R' if dH >= 0.5e9 else 'B', dH < 100e6, '%s live heap L1 - L0 %d < 100e6' % (arm, dH))
        elif arm in ('C', 'D'):
            chk('C-size-%s' % arm, 'B', 0.95e9 <= size1 <= 1.15e9, '%s blockCacheSize S1 %d in [0.95e9, 1.15e9]' % (arm, size1))
            chk('C-count-%s' % arm, 'B', N <= cnt1 <= N + 50, '%s blockCacheCount S1 %d in [N, N+50] = [%d, %d]'
                % (arm, cnt1, N, N + 50))
            chk('C-fail-%s' % arm, 'B', dF1 == 0 and dF2 == 0, '%s failed insertions S1 - S0 %d, S2 - S0 %d (predicted 0)'
                % (arm, dF1, dF2))
            chk('C-heap-%s' % arm, 'B', 0.9e9 <= dH <= 1.2e9, '%s live heap L1 - L0 %d in [0.9e9, 1.2e9]' % (arm, dH))
        elif arm == 'E':
            chk('C-size-E', 'R' if dsz >= 0.5e9 else 'B', size1 < 20e6, 'E blockCacheSize S1 %d < 20e6 (S1 - S0 %d)' % (size1, dsz))
            chk('C-count-E', 'B', cnt1 < 20, 'E blockCacheCount S1 %d < 20' % cnt1)
            chk('C-fail1-E', 'B', N16 - 1 <= dF1 <= N16 + 4, 'E failed insertions S1 - S0 %d in [N16-1, N16+4] = [%d, %d]'
                % (dF1, N16 - 1, N16 + 4))
            chk('C-fail2-E', 'B', 2 * (N16 - 1) <= dF2 <= 2 * (N16 - 1) + 10,
                'E failed insertions S2 - S0 %d in [%d, %d]' % (dF2, 2 * (N16 - 1), 2 * (N16 - 1) + 10))
            chk('C-heap-E', 'R' if dH >= 0.5e9 else 'B', dH < 100e6, 'E live heap L1 - L0 %d < 100e6' % dH)
        elif arm == 'SB':
            chk('C-size-SB', 'C', 0.95e9 <= size1 <= 1.15e9, 'SB (64 KiB blocks, knob 512 KiB) blockCacheSize S1 %d in [0.95e9, 1.15e9]' % size1)
            chk('C-fail-SB', 'C', dF1 == 0, 'SB failed insertions S1 - S0 %d (predicted 0)' % dF1)
        dh, dm = num(s2, 'hit') - num(s1, 'hit'), num(s2, 'miss') - num(s1, 'miss')
        warn = readf(os.path.join(o, 'rs-total-counts.txt')).replace('\n', ' ')
        info('%s recorded: S1 size %s count %s evicted %s; scan-2 hits %d misses %d (hit ratio %.3f); heap L0 %d L1 %d L2 %d '
             '(L2-L0 %d); %s; S2 size %s count %s'
             % (arm, s1.get('size'), s1.get('count'), s1.get('evictedBlocks'), dh, dm, dh / max(1, dh + dm),
                heap['L0'], heap['L1'], heap['L2'], heap['L2'] - heap['L0'], warn, s2.get('size'), s2.get('count')))
    verdict()


if __name__ == '__main__':
    {'unit': unit, 'cluster': cluster}[sys.argv[1]](sys.argv[2])
