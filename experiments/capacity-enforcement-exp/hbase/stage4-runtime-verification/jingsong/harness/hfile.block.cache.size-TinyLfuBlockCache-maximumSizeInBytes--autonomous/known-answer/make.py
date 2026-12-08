#!/usr/bin/env python3
"""Synthetic known-answer inputs for analyze.py (both tiers): pass -> Confirmed, refute -> Refuted,
ctrlfail -> Not confirmed, invalid -> Invalid. Usage: make.py <outdir>; then run analyze.py on each case."""
import os, struct, sys
MiB = 1 << 20
def f32(x): return struct.unpack('f', struct.pack('f', x))[0]
def code_m(h, f): return int(f32(f32(float(h)) * f32(f)))
W = 65808
def unit_case(d, mode):
    os.makedirs(d, exist_ok=True)
    hm = 2075918336
    L = ['ENV,java=1.8,gc=PS', 'WARMUP done']
    arms = [('A8F', 8 * MiB), ('A8S', 8 * MiB), ('A32F', 32 * MiB), ('A32S', 32 * MiB), ('A128F', 128 * MiB), ('A128S', 128 * MiB),
            ('B002', code_m(hm, 0.02)), ('B005', code_m(hm, 0.05)), ('B010', code_m(hm, 0.10)), ('P', 67108864)]
    for a, m in arms:
        n = -(-4 * m // W); ins = n + n // 4; bc = m // W; cs = bc * W
        if mode == 'refute' and a == 'A32F':
            cs = m + 5 * W
        hd = int(cs * 1.004)
        L.append('READING,%s,m=%d,size=%d,hmBefore=%d,hmAfter=%d,w=%d,origHeap=%d,n=%d,inserts=%d,inserts2=%d,reads=1,hits=1,cs=%d,bc=%d,ev=%d,evicted=%d,maxCs=%d,maxBc=%d,samples=10,samplesOverM=0,samplesOver105=0,waitMs=0,csAtHeap=%d,bcAtHeap=%d,heap0=1,heap1=1,heap2=1,heapDelta=%d,heapFreed=%d,bytes0=1,bytes1=1,bytesDelta=%d'
                 % (a, m, m, hm, hm, W, W, n, ins, n // 4, cs, bc, ins - bc, ins - bc, cs, bc + 3, cs, bc, hd, hd, hd))
    m = 32 * MiB; n = (m // 2) // W; ev = 3 if mode == 'ctrlfail' else 0
    L.append('READING,CTRL,m=%d,size=%d,hmBefore=%d,hmAfter=%d,w=%d,origHeap=%d,n=%d,inserts=%d,inserts2=0,reads=0,hits=0,cs=%d,bc=%d,ev=%d,evicted=%d,maxCs=%d,maxBc=%d,samples=1,samplesOverM=0,samplesOver105=0,waitMs=0,csAtHeap=0,bcAtHeap=0,heap0=1,heap1=1,heap2=1,heapDelta=%d,heapFreed=1,bytes0=1,bytes1=1,bytesDelta=1'
             % (m, m, hm, hm, W, W, n, n, n * W, n, ev, ev, n * W, n, n * W))
    if mode != 'invalid':
        L.append('DONE')
    open(os.path.join(d, 'lines-TestTinyLfuCapBound.txt'), 'w').write('\n'.join(L) + '\n')
    open(os.path.join(d, 'org.apache.hadoop.hbase.io.hfile.TestTinyLfuCapBound.txt'), 'w').write('Tests run: 1, Failures: 0, Errors: 0, Skipped: 0\n')
    open(os.path.join(d, 'org.apache.hadoop.hbase.io.hfile.TestTinyLfuBlockCache.txt'), 'w').write('Tests run: 6, Failures: 0, Errors: 0, Skipped: 0\n')
def rl(label, size, free, count, ev, regions=6, hm=4294967296):
    return 'READ %s epoch=1.0 size=%d free=%d count=%d dataCount=%d evictedBlocks=%d failed=0 miss=1 hit=1 regions=%d memstore=0 heapMax=%d heapUsed=1\n' % (
        label, size, free, count, count, ev, regions, hm)
def cluster_case(d, mode):
    os.makedirs(os.path.join(d, 'load'), exist_ok=True)
    open(os.path.join(d, 'load', 'store-files.txt'), 'w').write('TOTAL 4 4300000000\nTOTAL 4 4300000000\n')
    for a, f, e in (('F010', 0.1, 60000), ('F020', 0.2, 55000), ('F040', 0.4, 45000)):
        ad = os.path.join(d, a); os.makedirs(ad, exist_ok=True)
        C = code_m(4294967296, f); bw = 66700; S = (C // bw) * bw; b0 = 3000000
        if mode == 'refute' and a == 'F020':
            S = C + 10 * bw
        b0e = 5 if mode == 'ctrlfail' else 0
        regions = 5 if (mode == 'invalid' and a == 'F040') else 6
        for k, sz, ev in (('start', 0, 0), ('b0', b0, b0e), ('after-scan', S, e - 5000), ('S1', S, e), ('S2', S, e)):
            open(os.path.join(ad, 'reading-%s.txt' % k), 'w').write(rl(k, sz, C - sz, sz // bw, ev, regions))
        open(os.path.join(ad, 'samples.txt'), 'w').write(''.join(rl('sample', min(S, C), 0, 1, 1) for _ in range(5)))
        L0 = 60000000; L1 = L0 + int((S - b0) * 1.003)
        open(os.path.join(ad, 'heap.txt'), 'w').write('HEAP L0 epoch=1 histTotal=%d bytesB=%d jstatUsed=1\nHEAP L1 epoch=1 histTotal=%d bytesB=%d jstatUsed=1\nHEAP L2 epoch=1 histTotal=%d bytesB=%d jstatUsed=1\n'
                                                     % (L0, 20000000, L1, 20000000 + S - b0, L1, 20000000 + S - b0))
        open(os.path.join(ad, 'store-files.txt'), 'w').write('before-start TOTAL 4 4300000000\nafter-stop TOTAL 4 4300000000\n')
        open(os.path.join(ad, 'allocating.txt'), 'w').write('2026 INFO BlockCacheFactory: Allocating BlockCache size=409.60 MB, blockSize=64 KB\n')
        open(os.path.join(ad, 'rs-status-cache-class.txt'), 'w').write('      3 TinyLfuBlockCache\n')
        os.makedirs(os.path.join(ad, 'heap-L0'), exist_ok=True)
        open(os.path.join(ad, 'heap-L0', 'histogram-excerpt.txt'), 'w').write(' 900:             1             56  org.apache.hadoop.hbase.io.hfile.TinyLfuBlockCache\nTotal 1 1\n')
        fin = lambda t, n: ''.join('Finished class org.apache.hadoop.hbase.PerformanceEvaluation$%s in 1000ms at offset %d for %d rows\n' % (t, i * n, n) for i in range(4))
        open(os.path.join(ad, 'pe-base.out'), 'w').write(fin('ScanTest', 1000000))
        open(os.path.join(ad, 'pe-scan.out'), 'w').write(fin('ScanTest', 1000000))
        open(os.path.join(ad, 'pe-rr.out'), 'w').write(fin('RandomReadTest', 250000))
o = sys.argv[1]
for mode in ('pass', 'refute', 'ctrlfail', 'invalid'):
    unit_case(os.path.join(o, 'unit-' + mode), mode)
    cluster_case(os.path.join(o, 'cluster-' + mode), mode)
