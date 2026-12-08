#!/usr/bin/env python3
# Synthetic known-answer inputs for analyze.py (order 27). Written before any reading; formats copied from the probe's
# print statements, cluster-run.sh and order 25's raw files. Usage: make.py <dir>
import math, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import analyze as an
base = sys.argv[1]
MAX, NIT, O, B = 10 * 1024 * 1024, 400, 10000, 65712
A = an.acceptable(MAX)
def row(lab, mode, f, final=None, failed=None, count=None, evicted=0, mx=None, retained=None):
    H = an.hard(f, A); k = -(-(H - O) // B)
    final = O + k * B if final is None else final
    count = k if count is None else count
    failed = NIT - k if failed is None else failed
    mx = final if mx is None else mx
    retained = int(final * 1.003) if retained is None else retained
    return ('ROW %s mode=%s f=%s O=%d OV=%d A=%d H=%d B=%d Bexp=%d final=%d max=%d count=%d failed=%d evicted=%d '
            'evictionRuns=5 evictCalls=9 firstFail=%d sizeAtFirstFail=%d okInserts=%d exactSteps=%d cachedKeys=%d '
            'cachedPrefix=%d pct=100 base=1 withCache=2 released=3 retained=%d collected=true'
            % (lab, mode, f, O, O, A, H, B, B, final, mx, count, failed, evicted, k, O + k * B - B if False else max(H, O + k * B), k, k, count, count, retained))
def unit(d, variant):
    os.makedirs(d, exist_ok=True)
    L = ['ENV java=1.8 ARRAY=16', 'WARMUP done']
    for lab, f in (('S0.5', 0.5), ('S1.0', 1.0), ('S1.2', 1.2), ('S2.0', 2.0), ('N0.5', 0.5)):
        mode = lab[0]
        if variant == 'refute' and lab == 'S1.2':
            L.append(row(lab, mode, f, final=O + 400 * B, failed=0, count=400))
        else:
            L.append(row(lab, mode, f))
    nfinal = A - 3 * B
    for lab, f in (('N1.2', 1.2), ('N2.0', 2.0)):
        r = row(lab, 'N', f, final=nfinal, failed=0, count=150, evicted=250, mx=A - 10)
        L.append(r)
    H = an.hard(1.2, A)
    for i in range(1, 11):
        cnt = -(-(H - O) // B) + (i % 3)
        fin = O + cnt * B
        L.append('CREP %d f=1.2 O=%d A=%d H=%d B=%d final=%d count=%d failed=%d evicted=0 overshoot=%d finalCheck=%d'
                 % (i, O, A, H, B, fin, cnt, NIT - cnt, fin - H, fin))
    if variant != 'invalid':
        L.append('DONE')
    open(os.path.join(d, 'lines.txt'), 'w').write('\n'.join(L) + '\n')
    open(os.path.join(d, 'sf.txt'), 'w').write('Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 9 s\n')
M4, M2, BC = an.M400, an.M200, an.BC
A4, MIN4 = an.acceptable(M4), int(math.floor(an.fmul(M4, 0.95)))
A2, MIN2 = an.acceptable(M2), int(math.floor(an.fmul(M2, 0.95)))
def rd(lab, size, count, evicted, failed, miss, heapMax=2147483648):
    return ('READ %s epoch=1.0 size=%d free=1 count=%d dataCount=1 evicted=%d failed=%d miss=%d hit=0 regions=6 '
            'heapMax=%d heapUsed=1\n' % (lab, size, count, evicted, failed, miss, heapMax))
def carm(d, a, variant):
    os.makedirs(os.path.join(d, a, 'P'), exist_ok=True); os.makedirs(os.path.join(d, a, 'CLR'), exist_ok=True)
    p = lambda n: os.path.join(d, a, n)
    ov, miss = 300000, 24000
    alloc = 'Allocating BlockCache size=%s, blockSize=64 KB\n' % ('200 MB' if a == 'PC200' else '400 MB')
    if variant == 'invalid' and a == 'F06':
        alloc = 'Allocating BlockCache size=819.20 MB\n'
    open(p('allocating.txt'), 'w').write(alloc)
    open(p('rs-cache-lines-head.txt'), 'w').write('x hfile.LruAdaptiveBlockCache: BlockCache evicted (MB): 0\n')
    for s in ('s1', 's2'):
        open(p('pe-%s.out' % s), 'w').write('Finished class org.apache.hadoop.hbase.PerformanceEvaluation$ScanTest in 76203ms at offset 0 for 1500000 rows (19 MB/s)\n')
    open(p('reading-start.txt'), 'w').write(rd('start', ov, 3, 0, 0, 10))
    if a in ('F03', 'F06'):
        f = 0.3 if a == 'F03' else 0.6
        if variant == 'refute' and a == 'F03':
            f = 0.6
        H = an.hard(f, A4); size = H + 40000; cnt = (size - ov) // 66000
        open(p('reading-S1.txt'), 'w').write(rd('S1', size, cnt + 3, 0, miss - cnt, miss + 10))
        open(p('reading-S2.txt'), 'w').write(rd('S2', size, cnt + 3, 0, 2 * miss - cnt, 2 * miss + 10))
        open(p('rs-s1-counts.txt'), 'w').write('lines=9 rejectTrace=%d evictStart=5 evictCompleted=0 evictedMB=3\n' % (miss - cnt))
        open(p('rs-s2-counts.txt'), 'w').write('lines=9 rejectTrace=%d evictStart=5 evictCompleted=0 evictedMB=3\n' % miss)
        open(p('rs-s1-hardlimit-values.txt'), 'w').write('  %d The hard limit size is %.2f MB\n' % (miss - cnt, an.hard(0.3 if a == 'F03' else 0.6, A4) / 2 ** 20))
        drop = size - ov
    else:
        A, MN = (A2, MIN2) if a == 'PC200' else (A4, MIN4)
        if variant == 'pcfail' and a == 'PC200':
            A, MN = A4, MIN4
        size = MN - 1000 if a != 'BASE' else ov + 100000
        ev = 18000 if a != 'BASE' else 0
        open(p('reading-S1.txt'), 'w').write(rd('S1', size, 6000, ev, 0, miss + 10))
        open(p('reading-S2.txt'), 'w').write(rd('S2', size, 6000, 2 * ev, 0, 2 * miss + 10))
        for s in ('s1', 's2'):
            open(p('rs-%s-max-evict-total.txt' % s), 'w').write('maxTotalBytes=%d n=50\n' % (A + 50000))
        drop = size - ov
    open(p('reading-CLR.txt'), 'w').write(rd('CLR', ov, 3, 0, 0, 2 * miss + 10))
    cnt2 = int(open(p('reading-S2.txt')).read().split('count=')[1].split()[0])
    open(p('P/histogram-excerpt.txt'), 'w').write('   1:  %d  %d  org.apache.hadoop.hbase.io.hfile.LruCachedBlock\nTotal  9  %d\n' % (cnt2, cnt2 * 64, 100000000 + int(drop * 1.01)))
    open(p('CLR/histogram-excerpt.txt'), 'w').write('   1:  3  192  org.apache.hadoop.hbase.io.hfile.LruCachedBlock\nTotal  9  %d\n' % 100000000)
def cluster(d, variant):
    os.makedirs(os.path.join(d, 'load'), exist_ok=True)
    open(os.path.join(d, 'load', 'reading-after-load.txt'), 'w').write(rd('after-load', 300000, 0, 0, 0, 0))
    for a in ['F03', 'F06', 'F12u', 'F12s', 'PC200', 'BASE']:
        carm(d, a, variant)
for v in ('pass', 'refute', 'invalid'):
    unit(os.path.join(base, 'unit-' + v), v)
for v in ('pass', 'refute', 'pcfail', 'invalid'):
    cluster(os.path.join(base, 'cluster-' + v), v)
print('made', base)
