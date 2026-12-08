#!/usr/bin/env python3
"""Synthetic known-answer inputs for analyze.py (order 31). make.py <outdir>; then analyze.py on each case.
Expected: unit-pass -> Confirmed, unit-refute (U1 peak over hard) -> Refuted - does not cap, unit-invalid (no DONE)
-> Invalid, unit-ctl (U0 off) -> Not confirmed, unit-u2 (VIOLATION) -> Refuted - caps;
cluster-pass -> Confirmed, cluster-refute (sample over hard+30BC) -> Refuted - does not cap,
cluster-noevict (no evictions) -> Not confirmed, cluster-partial (no pass-a eviction start above A in C1) -> Partial - caps,
cluster-c4 (C4 = C3) -> Refuted - caps."""
import os, sys, math, struct
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from analyze import M_of, A_of, min_of, hard_of, f32
OUT = sys.argv[1]
H = 2306867200
b = 65976
def unit_lines(mode):
    L = ['ENV heapMax=%d gcs=G1_Young_Generation,G1_Old_Generation, java=1.8.0_514 args=x' % H,
         'READING W f=0.02 CONTROL halfFill size=1 evictions=0 evicted=0 blocks=1 inserted=1 b=1 overhead=1 ms=1',
         'WARMUP done']
    held = 209715200
    live = held + 1000000 if mode != 'ctl' else held * 2
    L.append('READING U0 heldHeapSize=%d liveDelta=%d mxDelta=%d blocks=3178' % (held, live, live))
    for fs in ('0.05', '0.10', '0.20'):
        M = M_of(H, float(fs)); A = A_of(M); mn = min_of(M); hd = hard_of(A); O = 300000
        n = int(math.ceil(0.5 * M / b))
        L.append('READING U1 f=%s CONTROL halfFill size=%d evictions=0 evicted=0 blocks=%d inserted=%d b=%d overhead=%d ms=300'
                 % (fs, O + n * b, n, n, b, O))
        peak = hd - 1 + b if not (mode == 'refute' and fs == '0.10') else hd + 5 * b
        ins = n + int(math.ceil(3.0 * M / b)); settled = mn - 1000; blocks = (settled - O) // b
        failed = 10; evicted = ins - failed - blocks
        L.append('READING U1 f=%s heapMax=%d refM=%d maxSize=%d acceptable=%d min=%d hard=%d b=%d inserted=%d halfInserted=%d '
                 'peakAfterCall=%d peakSampled=%d atEnd=%d settled=%d liveDelta=%d mxDelta=1 evictions=20 evicted=%d '
                 'failedInserts=%d blockCount=%d overhead=%d histBase=1 histAfter=2'
                 % (fs, H, M, M, A, mn, hd, b, ins, n, peak, peak - 10, A, settled, int(settled * 1.01), evicted, failed, blocks, O))
    for a_s in ('0.50', '0.75', '0.99'):
        a = float(a_s); M = M_of(H, 0.10); A = A_of(M, a); mn = min_of(M, f32(f32(a) - f32(0.04)))
        viol = 1 if (mode == 'u2' and a_s == '0.75') else 0
        L.append('READING U2 a=%s heapMax=%d maxSize=%d acceptable=%d min=%d b=%d peakAfterCall=%d final=%d evictions=30 '
                 'failedInserts=0 evicted=500 blockCount=100 inserted=600 crossings=30 drops=30 postDropMax=%d postDropMin=%d '
                 'violations=%d overhead=300000' % (a_s, H, M, A, mn, b, A - 100 + (b * 2 if viol else 0), A - 5000, mn - 10, mn - 100, viol))
    M = M_of(H, 0.10); A = A_of(M); mn = min_of(M); hd = hard_of(A)
    L.append('READING U3 k=16 heapMax=%d maxSize=%d acceptable=%d min=%d hard=%d peak=%d atEnd=1 settled=%d failedInserts=5 '
             'evictions=10 evicted=%d blockCount=100 offered=%d' % (H, M, A, mn, hd, hd + 3 * b, mn - 10, 10000 - 5 - 100, 10000))
    if mode != 'invalid':
        L.append('DONE')
    return L
for mode in ('pass', 'refute', 'invalid', 'ctl', 'u2'):
    d = os.path.join(OUT, 'unit-' + mode); os.makedirs(d, exist_ok=True)
    for rep in (1, 2, 3):
        open(os.path.join(d, 'lines-rep%d.txt' % rep), 'w').write('\n'.join(unit_lines(mode if rep == 2 or mode in ('invalid',) else 'pass')) + '\n')
        open(os.path.join(d, 'surefire-rep%d.txt' % rep), 'w').write('Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 90 s\n')

HJ = 2147483648; S_disk = 3300000000
ARMS = {'C1': (0.1, 0.99, 0.95), 'C2': (0.2, 0.99, 0.95), 'C3': (0.4, 0.99, 0.95), 'C4': (0.4, 0.5, 0.45), 'C3ctl': (0.4, 0.99, 0.95)}
def rd(label, size, M, ev, mem=0):
    return 'READ %s epoch=1.0 size=%d free=%d count=1 dataCount=1 evictedBlocks=%d failed=0 miss=1 hit=1 regions=10 memstore=%d heapMax=%d heapUsed=1\n' % (label, size, M - size, ev, mem, HJ)
def mib(x): return '%.2f MB' % (x / 2**20)
def cluster(mode):
    d = os.path.join(OUT, 'cluster-' + mode)
    os.makedirs(os.path.join(d, 'load'), exist_ok=True)
    open(os.path.join(d, 'load', 'store-files.txt'), 'w').write('1 a\nTOTAL 8 %d\nTOTAL 8 %d\n' % (S_disk, S_disk))
    for arm, (f, af, mf) in ARMS.items():
        o = os.path.join(d, arm); os.makedirs(o, exist_ok=True)
        if mode == 'c4' and arm == 'C4': af, mf = 0.99, 0.95
        M = M_of(HJ, f); A = A_of(M, af); mn = min_of(M, mf); hd = hard_of(A)
        w = lambda n, s: open(os.path.join(o, n), 'w').write(s)
        w('store-files.txt', 'before-start TOTAL 8 %d\nafter-stop TOTAL 8 %d\n' % (S_disk, S_disk))
        w('allocating.txt', 'x INFO hfile.BlockCacheFactory: Allocating BlockCache size=%s, blockSize=64 KB\n' % mib(M))
        w('rs-cmdline.txt', '-Xmx1G -XX:+UseG1GC -Xms2g -Xmx2g -XX:+UseG1GC\n')
        w('rs-cache-class-lines.txt', 'x INFO hfile.LruBlockCache: totalSize=1\n')
        w('rs-total-counts.txt', 'evictStartTotal=10\nrejectTotal=0\noom /x/a.log:0\noom /x/a.out:0\n')
        s0 = 600000
        w('reading-B0.txt', rd('B0', s0, M, 0))
        if arm == 'C3ctl':
            sc = s0 + int(S_disk / 6 * 1.006)
            w('reading-Bc.txt', rd('Bc', sc, M, 0))
            w('heap.txt', 'HEAP H0 epoch=1 histTotal=30000000 jstatUsed=1\nHEAP Hc epoch=2 histTotal=%d jstatUsed=1\n' % (30000000 + sc - s0))
            w('pe-ctl.out', 'Finished class org.apache.hadoop.hbase.PerformanceEvaluation$ScanTest in 1ms at offset 0 for 500000 rows (1 MB/s)\n')
            continue
        ev = 0 if (mode == 'noevict' and arm == 'C2') else 1000
        s2 = mn - 21000
        w('reading-Ba.txt', rd('Ba', A - 100000, M, ev // 2 if ev else 0))
        w('reading-B2.txt', rd('B2', s2, M, ev))
        w('heap.txt', 'HEAP H0 epoch=1 histTotal=30000000 jstatUsed=1\nHEAP H1 epoch=2 histTotal=%d jstatUsed=1\nHEAP H2 epoch=3 histTotal=%d jstatUsed=1\n' % (30000000 + A, 30000000 + int((s2 - s0) * 1.002)))
        peak = A + 50000 if not (mode == 'refute' and arm == 'C3') else hd + 40 * 70000
        w('samples.txt', 'READ sample epoch=1 size=%d free=1\nREAD sample epoch=2 size=%d free=1\n' % (s0, peak))
        w('rs-a-evict-started.txt', 't | Attempting to free 1.00 MB of total=%s\nt | Attempting to free -1.00 MB of total=%s\n' % (mib(A + 60000 if not (mode == 'partial' and arm == 'C1') else A - 60000), mib(mn - 9000)))
        w('rs-b-evict-started.txt', 't | Attempting to free 1.00 MB of total=%s\n' % mib(A + 70000))
        w('rs-a-rejects.txt', ''); w('rs-b-rejects.txt', '')
        w('pe-a.out', 'Finished class org.apache.hadoop.hbase.PerformanceEvaluation$ScanTest in 1ms at offset 0 for 3000000 rows (1 MB/s)\n')
        w('pe-b.out', ''.join('Finished class org.apache.hadoop.hbase.PerformanceEvaluation$RandomReadTest in 1ms at offset %d for 375000 rows (1 MB/s)\n' % (i * 375000) for i in range(8)))
for mode in ('pass', 'refute', 'noevict', 'partial', 'c4'):
    cluster(mode)
print('made', OUT)
