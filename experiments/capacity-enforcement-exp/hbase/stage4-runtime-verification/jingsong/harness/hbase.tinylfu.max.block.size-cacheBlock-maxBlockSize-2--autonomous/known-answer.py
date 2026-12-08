#!/usr/bin/env python3
"""Known-answer check of analyze.py BEFORE any reading (lesson of order 15). Builds synthetic unit lines and cluster
output dirs for four cases (pass, refute, notconf, invalid) per tier under <dir>, runs analyze.py on each and checks
the VERDICT line. Usage: known-answer.py <scratch dir> <path to analyze.py>"""
import os, subprocess, sys

D, AN = sys.argv[1], sys.argv[2]
MiB = 1 << 20
HL = 200560
HF = 1100912


def unit_lines(case):
    out = ['O34-ENV maxHeap=1 gc=x java=1.8 args=[]']
    for L in ['524288', '1048576', '4194304', 'unset']:
        lv = 16 * MiB if L == 'unset' else int(L)
        below = lv < MiB
        adm = 0 if below else 32
        if case == 'refute' and L == '524288':
            adm = 32
        out.append('O34-P1 L=%s currentSize32=%d blockCount32=%d failed32=%d admitted1MiB=%d itemL=%d itemL8=%d '
                   'admittedL=true admittedL8=false currentSizeEnd=0 blockCountEnd=0 failedEnd=0 size=67108864'
                   % (L, adm * MiB, adm, 32 - adm, adm, lv, lv + 8))
    out.append('O34-PC maxSize=8388608 L=4194304 currentSize=%d blockCount=8 failed=0 evicted=24'
               % (8388608 if case != 'notconf' else 9437184))
    for arm in ['warmup', 'L524288', 'L1048576', 'L4194304', 'Lunset']:
        lv = {'warmup': 4194304, 'Lunset': 16 * MiB}.get(arm) or int(arm[1:])
        below = lv < HF
        cf = 0 if below else 18
        cs = HL + cf * HF
        dl = cs + 3000
        nd = 19 if case != 'invalid' else 12
        out.append('O34-P2 arm=%s L=x blocks=%d dataBlocks=%d fullBlocks=%d hMinFull=%d hMaxFull=%d hLast=%d overL=0 '
                   'cachedFull=%d lastCached=true currentSize=%d sumAdmittedHeap=%d blockCount=%d failed1=%d failed2=%d '
                   'hits2=%d H0=50000000 H1=%d dLive=%d bytesB0=1 bytesB1=1 dBytesB=0'
                   % (arm, nd, nd, nd - 1, HF, HF, HL, cf, cs, cs, cf + 1, 18 - cf, 2 * (18 - cf), cf + 1,
                      50000000 + dl, dl))
    out.append('O34-DONE')
    return '\n'.join(out) + '\n'


def cluster_dirs(base, case):
    os.makedirs(os.path.join(base, 'load'), exist_ok=True)
    tr = []
    for t, n, lev in [('TLFU', 910, 1), ('TLFU16', 60, 1), ('TLFU64', 600, 2)]:
        tr += ['%s dataIndexCount=%d' % (t, n), '%s numDataIndexLevels=%d' % (t, lev), '%s entryCount=10000' % t]
    open(os.path.join(base, 'load', 'trailers.txt'), 'w').write('\n'.join(tr) + '\n')
    arms = [('A', '524288', 'TLFU'), ('B', '1048576', 'TLFU'), ('C', '4194304', 'TLFU'), ('D', 'unset', 'TLFU'),
            ('E', 'unset', 'TLFU16'), ('SB', '524288', 'TLFU64')]
    for arm, knob, t in arms:
        o = os.path.join(base, arm)
        os.makedirs(o, exist_ok=True)
        w = lambda f, s: open(os.path.join(o, f), 'w').write(s)
        w('rs-status-cache-class.txt', '      4 TinyLfuBlockCache\n')
        w('allocating.txt', 'INFO Allocating BlockCache size=1.60 GB, blockSize=64 KB\n')
        w('rs-conf-knob.txt', '' if knob == 'unset' else '<name>hbase.tinylfu.max.block.size</name><value>%s</value>\n' % knob)
        for x in ('ctl', 'scan1', 'scan2'):
            w('pe-%s.out' % x, 'INFO Finished class org.apache.hadoop.hbase.PerformanceEvaluation$ScanTest in 9000ms at offset 0 for 10000 rows (1 MB/s)\n')
        w('store-files.txt', 'before-start TOTAL 1 1001000000\nafter-stop TOTAL 1 1001000000\n')
        if arm in ('A', 'B'):
            size, cnt, f1, f2, dh = 100500, 1, 909, 1818, 5000000
            if case == 'refute' and arm == 'A':
                size, cnt, f1, f2, dh = 1001000000, 910, 0, 0, 1002000000
        elif arm in ('C', 'D'):
            size, cnt, f1, f2, dh = 1001000000, 910, 0, 0, 1003000000
            if case == 'notconf' and arm == 'C':
                dh = 1300000000
        elif arm == 'E':
            size, cnt, f1, f2, dh = 8800000, 1, 59, 118, 9000000
        else:
            size, cnt, f1, f2, dh = 1004000000, 10005, 0, 0, 1005000000
        heapmax = 4294967296 if not (case == 'invalid' and arm == 'B') else 1073741824
        r = lambda lab, s, c, f: ('READ %s epoch=1 size=%d free=1 count=%d dataCount=1 dataSize=NA evictedBlocks=0 failed=%d '
                                  'miss=10 hit=10 regions=5 memstore=0 storeFiles=3 heapMax=%d heapUsed=1\n' % (lab, s, c, f, heapmax))
        w('reading-start.txt', r('start', 0, 0, 0))
        w('reading-S0.txt', r('S0', 0, 0, 0))
        w('reading-S1.txt', r('S1', size, cnt, f1))
        w('reading-S2.txt', r('S2', size, cnt, f2))
        w('heap.txt', 'HEAP L0 epoch=1 histTotal=100000000 bytesB=1\nHEAP L1 epoch=1 histTotal=%d bytesB=1\n'
          'HEAP L2 epoch=1 histTotal=%d bytesB=1\n' % (100000000 + dh, 100000000 + dh))
        w('rs-total-counts.txt', 'tooLargeWarn=36\nerrorLines=0\n')


want = {'pass': 'Confirmed -- caps', 'refute': 'Refuted -- does not cap', 'notconf': 'Not confirmed', 'invalid': 'Invalid'}
allok = True
for case, v in want.items():
    p = os.path.join(D, 'unit-%s.txt' % case)
    open(p, 'w').write(unit_lines(case))
    cdir = os.path.join(D, 'cluster-%s' % case)
    cluster_dirs(cdir, case)
    for tier, arg in (('unit', p), ('cluster', cdir)):
        out = subprocess.run([sys.executable, AN, tier, arg], capture_output=True, text=True).stdout
        got = [l for l in out.splitlines() if l.startswith('VERDICT')]
        summ = [l for l in out.splitlines() if l.startswith('SUMMARY')]
        ok = got == ['VERDICT ' + v]
        allok &= ok
        print('%s %s %s: want [%s] got %s %s' % ('OK  ' if ok else 'BAD ', tier, case, v, got, summ))
print('KNOWN-ANSWER ' + ('ALL OK' if allok else 'MISMATCH'))
