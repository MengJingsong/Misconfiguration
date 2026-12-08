#!/usr/bin/env python3
"""Known-answer inputs for analyze.py (order 28), written BEFORE any reading (A4 / lesson of order 15).
   make.py <outdir>  -> <outdir>/{unit-pass,unit-refute,unit-ctrlfail,unit-invalid}/ and
                        <outdir>/{cluster-pass,cluster-refute,cluster-ctrlfail,cluster-invalid}/out/
   Expected verdicts: pass -> Confirmed — caps; refute -> Refuted; ctrlfail -> Not confirmed — a control failed;
   invalid -> Invalid run."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import analyze as A

out = sys.argv[1]
HM = 954728448
S_ = 65536 + 152 + 16 + 24   # synthetic per-block step
O = 100000

def sim_trace(O, s, acc, mn, n):
    size, mx, cross, drops, pmin, pmax, firstc, above = O, O, 0, 0, 1 << 62, -1, -1, 0
    ev = 0; evb = 0; blocks = 0
    for i in range(n):
        before = size
        size += s; blocks += 1
        if size > acc:
            cross += 1; firstc = i if firstc < 0 else firstc
            k = -(-(size - mn) // s); size -= k * s; blocks -= k; ev += 1; evb += k
        if size < before:
            drops += 1; pmin = min(pmin, size); pmax = max(pmax, size)
        mx = max(mx, size)
    return dict(maxSeen=mx, end=size, evictions=ev, evictedBlocks=evb, blocks=blocks, crossings=cross, drops=drops,
                postEvictMin=pmin, postEvictMax=pmax, firstCross=firstc, aboveAcc=0)

def unit_lines(kind):
    L = ['ENV,java=1.8.0_514,vm=x,maxHeap=%d,gcs=PS Scavenge|PS MarkSweep' % HM, 'WARMUP done']
    def rd(lab, mo, f, accf=0.99, minf=0.95, **over):
        m = A.code_m(HM, f); acc = A.code_floor(m, accf); mn = A.code_floor(m, minf); hard = A.code_hard(acc)
        n = 3 * m // 65536
        if mo == 'S':
            t = sim_trace(O, S_, acc, mn, n)
        else:
            t = dict(maxSeen=acc + S_, end=mn - 10, evictions=40, evictedBlocks=1000, blocks=100)
        hd = int(t['end'] * 1.01) if mo == 'R' else 0
        d = dict(heapMax=HM, m=m, acc=acc, hard=hard, n=n, maxSeen=t['maxSeen'], end=t['end'], evictions=t['evictions'],
                 failedInserts=0, blocks=t['blocks'], heapDelta=hd, O=O, min=mn, s=S_, afterLoop=t['end'],
                 evictedBlocks=t['evictedBlocks'], pct=100, used0=0, used1=hd)
        d.update(over)
        L.append('READING,%s,%s,' % (lab, mo) + ','.join('%s=%d' % kv for kv in d.items()))
        if mo == 'S':
            y = {k: t[k] for k in ('crossings', 'firstCross', 'drops', 'aboveAcc', 'postEvictMin', 'postEvictMax')}
            L.append('SYNC,%s,' % lab + ','.join('%s=%d' % kv for kv in y.items()))
    for lab, f in (('f0.05', 0.05), ('f0.10', 0.10), ('f0.20', 0.20)):
        if kind == 'refute' and lab == 'f0.10':
            m = A.code_m(HM, f); acc = A.code_floor(m, 0.99)
            rd(lab, 'S', f, maxSeen=acc + 5 * S_)
        else:
            rd(lab, 'S', f)
    rd('f0.10-acc0.80', 'S', 0.10, 0.80, 0.70)
    for lab, f in (('f0.05', 0.05), ('f0.10', 0.10), ('f0.20', 0.20)):
        rd(lab, 'A', f)
    for lab, f in (('f0.10', 0.10), ('f0.20', 0.20)):
        rd(lab, 'R', f)
    m = A.code_m(HM, 0.20); n = m // 2 // 65536
    size = O + n * S_ + (S_ if kind == 'ctrlfail' else 0)
    L.append('READING,ctrl,S,m=%d,size=%d,evictions=0,blocks=%d,n=%d,O=%d,acc=%d' % (m, size, n, n, O, A.code_floor(m, 0.99)))
    if kind != 'invalid':
        L.append('DONE')
    return L

for kind in ('pass', 'refute', 'ctrlfail', 'invalid'):
    d = os.path.join(out, 'unit-' + kind); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'lines-TestAdaptiveLruAcceptableCap.txt'), 'w').write('\n'.join(unit_lines(kind)) + '\n')
    open(os.path.join(d, 'org.apache.hadoop.hbase.io.hfile.TestAdaptiveLruAcceptableCap.txt'), 'w').write(
        'Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 20 s\n')

HMC = 2147483648
SDISK = 2300000000
def cluster(kind):
    o = os.path.join(out, 'cluster-' + kind, 'out'); os.makedirs(os.path.join(o, 'load'), exist_ok=True)
    open(os.path.join(o, 'load', 'store-files.txt'), 'w').write('600000000 /x/a\nTOTAL 4 %d\nTOTAL 4 %d\n' % (SDISK, SDISK))
    for arm, f in (('F010', 0.1), ('F020', 0.2), ('F040', 0.4), ('C1', 0.4), ('C2', 0.4)):
        p = os.path.join(o, arm); os.makedirs(p, exist_ok=True)
        M = A.code_m(HMC, f); acc = A.code_floor(M, 0.99); mn = A.code_floor(M, 0.95)
        b0 = 400000
        if arm.startswith('F'):
            b1 = mn - 30000; b2 = mn - 20000; ev = (0, 20000, 40000)
            if kind == 'refute' and arm == 'F020':
                b2 = acc + 3 * A.BC
        elif arm == 'C1':
            b1 = b0 + 2 * A.MiB; b2 = b0 + 2 * A.MiB; ev = (0, 0, 0)
        else:
            b1 = b0 + int(0.15 * SDISK * (1.4 if kind == 'ctrlfail' else 1.0)); b2 = b1; ev = (0, 0, 0)
        rows = 300000 if arm == 'C2' else 2000000
        for k, v, e in (('B0', b0, ev[0]), ('B1', b1, ev[1]), ('B2', b2, ev[2])):
            open(os.path.join(p, 'reading-%s.txt' % k), 'w').write(
                'READ %s epoch=1.0 size=%d free=%d count=1 dataCount=1 evictedBlocks=%d failed=0 miss=1 hit=1 regions=6 heapMax=%d heapUsed=1\n'
                % (k, v, M - v, e, HMC))
        h0 = 60000000
        hh = [h0, h0 + int((b1 - b0) * 1.02), h0 + int((b2 - b0) * 1.02)]
        if arm == 'C1':
            hh = [h0, h0 + 5 * A.MiB, h0 + 6 * A.MiB]
        if kind == 'invalid' and arm == 'F040':
            hh = hh[:2]
        open(os.path.join(p, 'heap.txt'), 'w').write(''.join('HEAP H%d epoch=1 histTotal=%d jstatUsed=%d\n' % (i, v, v + 1000) for i, v in enumerate(hh)))
        open(os.path.join(p, 'samples.txt'), 'w').write('READ sample epoch=1 size=%d free=1\n' % (acc + 1000 if arm.startswith('F') else b1))
        tot = '%.2f MB' % ((acc + 60000) / 1048576.0)
        open(os.path.join(p, 'rs-s1-evict-started.txt'), 'w').write(('Attempting to free 8.00 MB of total=%s\n' % tot) * 5 if arm.startswith('F') else '')
        open(os.path.join(p, 'rs-s2-evict-started.txt'), 'w').write(('Attempting to free 8.00 MB of total=%s\n' % tot) * 5 if arm.startswith('F') else '')
        open(os.path.join(p, 'rs-cache-class-lines.txt'), 'w').write('INFO hfile.LruAdaptiveBlockCache: BlockCache evicted (MB): 0\n')
        for s in ('s1', 's2'):
            open(os.path.join(p, 'pe-%s.out' % s), 'w').write(
                'INFO Finished class org.apache.hadoop.hbase.PerformanceEvaluation$ScanTest in 50000ms at offset 0 for %d rows (40 MB/s)\n' % rows)
        open(os.path.join(p, 'store-files.txt'), 'w').write('before-start TOTAL 4 %d\nafter-stop TOTAL 4 %d\n' % (SDISK, SDISK))
for kind in ('pass', 'refute', 'ctrlfail', 'invalid'):
    cluster(kind)
print('written', out)
