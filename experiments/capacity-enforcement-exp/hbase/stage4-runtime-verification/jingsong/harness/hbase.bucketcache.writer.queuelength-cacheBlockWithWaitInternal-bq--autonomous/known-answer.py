#!/usr/bin/env python3
"""Known-answer check of analyze.py before any reading (order 37): synthetic unit lines and cluster folders for
pass -> Confirmed, refute -> Refuted, heap-band miss -> Partial, limit not reached -> Not confirmed, invalid -> Invalid.
Usage: known-answer.py <analyze.py> <scratch dir>"""
import os, subprocess, sys

AN, W = sys.argv[1], sys.argv[2]
os.makedirs(W, exist_ok=True)
T = 3


def unit_lines(mode):
    L = ['O37-ENV java=1.8.0_514 maxHeap=3000000000 gcs=PS_Scavenge;PS_MarkSweep; args=[x]']
    for q in (16, 64, 1024, 4096):
        n = 4 * T * q + 64
        offers = [n // 3, n // 3, n - 2 * (n // 3)]
        if mode == 'invalid' and q == 16:
            offers = [10, 120, n - 130]
        exp = [min(q, o) for o in offers]
        S = sum(exp)
        staged = S + (5 if mode == 'refute' and q == 1024 else 0)
        actual = [e + (5 if mode == 'refute' and q == 1024 and i == 0 else 0) for i, e in enumerate(exp)]
        per = 66000 if mode != 'partial' else 70000
        dT = S * per
        L.append('O37-U1 arm=Q%d Q=%d T=3 N=%d offersPerQueue=[%s] expPerQueue=[%s] queuePerQueue=[%s] expAdmitted=%d '
                 'queued=%d staged=%d blockCount=%d failed=%d heapSize=%d expHeapSize=%d H0=1 H1=%d dTotal=%d dB=1 '
                 'rqeH0=0 rqeH1=%d offerMs=1' % (q, q, n, ','.join(map(str, offers)), ','.join(map(str, exp)),
                                                 ','.join(map(str, actual)), S, staged, staged, staged, n - staged,
                                                 S * 65800, S * 65800, dT + 1, dT, staged))
    L.append('O37-U2 Q=256 T=3 N1=3072 N2=3072 exp1=768 exp2=768 exp1PerQueue=[256,256,256] exp2PerQueue=[256,256,256] '
             'staged1=768 queued1=768 queuedAfterTake=0 stagedGated=1536 queuedGated=768 queueGatedPerQueue=n/a '
             'heapSizeGated=1 expHeapSize=1 failedGated=4608 stagedAfterRelease=0 queuedAfterRelease=0 drainMs=300 '
             'blockCountEnd=1536 realCacheSize=1')
    L.append('O37-U3 Q=16 T=3 N=78 waitMs=100 offersPerQueue=[26,26,26] expPerQueue=[16,16,16] queuePerQueue=[16,16,16] '
             'expAdmitted=48 staged=48 failed=30 elapsedMs=3010')
    L.append('O37-U4 Q=1024 T=3 N=768 offersPerQueue=[256,256,256] expAdmitted=768 staged=768 queued=768 failed=0 '
             'heapSize=5 expHeapSize=5')
    p = os.path.join(W, 'unit-%s.txt' % mode)
    open(p, 'w').write('\n'.join(L) + '\n')
    return p


def cluster_dir(mode):
    base = os.path.join(W, 'cluster-%s' % mode)
    for arm, q, stall in (('Q64', 64, True), ('Q1024', 1024, True), ('Q4096', 4096, True), ('CTL4096', 4096, False)):
        O = os.path.join(base, arm)
        os.makedirs(O, exist_ok=True)
        w = lambda f, s: open(os.path.join(O, f), 'w').write(s)
        w('rs-bucketcache-lines.txt', '... writerThreadNum=3, writerQLen=%d, persistencePath=null\n'
          % (q if not (mode == 'invalid' and q == 1024) else 999))
        w('rs-conf-knob.txt', '<name>hbase.bucketcache.writer.queuelength</name><value>%d</value>' % q)
        w('rs-cmdline.txt', '-Xms4g -Xmx4g -javaagent:/x/byteman/byteman.jar=script:/x\n')
        w('pe-read.out', ''.join('Finished class org.apache.hadoop.hbase.PerformanceEvaluation$RandomReadTest in 1ms at '
                                 'offset 0 for 10000 rows (1 MB/s)\n' for _ in range(8)))
        w('marks.txt', 'PE read rc=0 args=[x]\n')
        w('store-files.txt', 'before-start TOTAL 6 1\nafter-stop TOTAL 6 1\n')
        rqe_end = T * q + 3
        if mode == 'refute' and q == 1024:
            rqe_end = T * (2 * q + 1) + 50
        if mode == 'notreached' and q == 4096 and stall:
            rqe_end = 5000
        if not stall:
            rqe_end = 10
        failed = 20000 if stall else 0
        if mode == 'notreached' and q == 4096 and stall:
            failed = 0
        H0 = 40000000
        rise = rqe_end * 66500 if mode != 'partial' else rqe_end * 66500 + 60 * (1 << 20)
        w('heap.txt', 'HEAP H0 epoch=1 histTotal=%d bytesB=1 rqe=0\nHEAP mid1 epoch=2 histTotal=1 bytesB=1 rqe=%d\n'
          'HEAP Hend1 epoch=3 histTotal=%d bytesB=1 rqe=%d\nHEAP Hend2 epoch=4 histTotal=%d bytesB=1 rqe=%d\n'
          % (H0, rqe_end // 2, H0 + rise, rqe_end, H0 + rise + 1000, rqe_end)
          + ('HEAP Hdrain epoch=5 histTotal=%d bytesB=1 rqe=0\n' % H0 if stall else ''))
        w('reading-B0.txt', 'READ B0 epoch=1 l2CacheCount=2000 l2CacheSize=100 blockCacheFailedInsertionCount=5 '
          'regionCount=8 l2CacheMissCount=1\n')
        w('reading-S_end.txt', 'READ S_end epoch=3 l2CacheCount=%d l2CacheSize=100 blockCacheFailedInsertionCount=%d '
          'regionCount=8 l2CacheMissCount=2\n' % (2000 + rqe_end, 5 + failed))
        if stall:
            w('reading-S_drain.txt', 'READ S_drain epoch=5 l2CacheCount=1 l2CacheSize=999 regionCount=8\n')
            w('rs-hold-lines.txt', ''.join('O37 epoch=1 thread=main-BucketCacheWriter-%d HOLD begin entries=1 calls=9\n'
                                           % i for i in range(3)))
        else:
            w('rs-hold-lines.txt', 'O37 epoch=1 thread=main-BucketCacheWriter-0 HOLD first-call (rule active) entries=1\n')
    return base


expect = {'pass': ('Confirmed', 'Confirmed'), 'refute': ('Refuted', 'Refuted'), 'partial': ('Partial', 'Partial'),
          'invalid': ('Invalid', 'Invalid'), 'notreached': (None, 'Not confirmed')}
bad = 0
for mode, (eu, ec) in expect.items():
    if eu:
        out = subprocess.run(['python3', AN, 'unit', unit_lines(mode)], capture_output=True, text=True).stdout
        v = [l for l in out.splitlines() if l.startswith('VERDICT')][0]
        ok = v.split(': ', 1)[1].startswith(eu)
        bad += not ok
        print('%s unit %-10s -> %s' % ('OK ' if ok else 'BAD', mode, v))
    out = subprocess.run(['python3', AN, 'cluster', cluster_dir(mode)], capture_output=True, text=True).stdout
    v = [l for l in out.splitlines() if l.startswith('VERDICT')][0]
    ok = v.split(': ', 1)[1].startswith(ec)
    bad += not ok
    print('%s cluster %-10s -> %s' % ('OK ' if ok else 'BAD', mode, v))
print('KNOWN-ANSWER %s' % ('ALL OK' if bad == 0 else '%d BAD' % bad))
