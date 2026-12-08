#!/usr/bin/env python3
"""Known-answer check of analyze.py before any reading (order 38; adapted from order 37): synthetic unit lines and cluster
folders for pass -> Confirmed, refute -> Refuted, heap-band miss -> Partial, limit not reached -> Not confirmed,
invalid -> Invalid, and (unit) flat heap -> Refuted. Usage: known-answer.py <analyze.py> <scratch dir>"""
import os, subprocess, sys

AN, W = sys.argv[1], sys.argv[2]
os.makedirs(W, exist_ok=True)


def unit_lines(mode):
    L = ['O38-ENV java=1.8.0_514 maxHeap=2000000000 gcs=PS_Scavenge;PS_MarkSweep; args=[x]']
    for t, q in ((3, 64), (3, 1), (3, 16), (3, 64), (3, 256), (1, 64)):
        arm = 'T%dQ%d' % (t, q) if len(L) > 1 else 'warmup'
        S = t * q
        att = 1000 + 4 * S
        offers = [att // t] * (t - 1) + [att - (t - 1) * (att // t)]
        if mode == 'invalid' and (t, q) == (3, 16) and arm != 'warmup':
            offers = [10] + offers[1:]
        exp = [q] * t
        act = [q + (5 if mode == 'refute' and q == 256 and i == 0 else 0) for i in range(t)]
        staged = sum(act)
        per = 66000 if mode != 'partial' else 70000
        if mode == 'flat':
            per = 66000 if q < 256 else 3000
        dT = S * per
        L.append('O38-U1 arm=%s T=%d Q=%d init=true attempts=%d offersPerQueue=[%s] expPerQueue=[%s] queuePerQueue=[%s] '
                 'allFull=true expAdmitted=%d queued=%d staged=%d blockCount=%d failed=%d heapSize=%d expHeapSize=%d '
                 'blockHeapMin=65800 blockHeapMax=65800 H0=1 H1=%d dTotal=%d dB=1 rqeH0=0 rqeH1=%d'
                 % (arm, t, q, att, ','.join(map(str, offers)), ','.join(map(str, exp)), ','.join(map(str, act)), S,
                    staged, staged, staged, att - staged, S * 65800, S * 65800, dT + 1, dT, staged))
    L.append('O38-U2 T=1 Q=64 init=true attempts1=1064 attempts2=1064 staged1=64 batch=64 ramAfterTake=64 '
             'queuedAfterTake=0 ramPeak=128 queuedPeak=64 ramAfterDrain=64 queuedAfterDrain=64 backingMap=64 '
             'heapSizePeak=1 heapSizeAfter=1 failed=2000 H0=1 Hpeak=1 Hafter=1 dPeak=%d dAfter=%d rqeH0=0 rqePeak=128 '
             'rqeAfter=64 realCacheSize=1' % (128 * 66000, 64 * 66000))
    L.append('O38-END')
    p = os.path.join(W, 'unit-%s.txt' % mode)
    open(p, 'w').write('\n'.join(L) + '\n')
    s = os.path.join(W, 'surefire-%s.txt' % mode)
    open(s, 'w').write('Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 50 s\n')
    return p, s


def cluster_dir(mode):
    T = 3
    base = os.path.join(W, 'cluster-%s' % mode)
    for arm, q, stall in (('Q16', 16, True), ('Q64', 64, True), ('Q1024', 1024, True), ('Q4096', 4096, True),
                          ('CTL4096', 4096, False)):
        O = os.path.join(base, arm)
        os.makedirs(O, exist_ok=True)
        w = lambda f, s: open(os.path.join(O, f), 'w').write(s)
        w('rs-bucketcache-lines.txt', '... Started bucket cache; ioengine=file:/x/bc, capacity=4 GB, blockSize=64 KB, '
          'writerThreadNum=3, writerQLen=%d, persistencePath=null\n' % (q if not (mode == 'invalid' and q == 1024) else 999))
        w('rs-conf-knob.txt', '<name>hbase.bucketcache.writer.queuelength</name><value>%d</value>' % q)
        w('rs-cmdline.txt', '-Xms4g -Xmx4g -javaagent:/x/byteman/byteman.jar=script:/x\n')
        w('pe-read.out', ''.join('Finished class org.apache.hadoop.hbase.PerformanceEvaluation$RandomReadTest in 1ms at '
                                 'offset 0 for 100000 rows (1 MB/s)\n' for _ in range(16)))
        w('marks.txt', 'PE read rc=0 args=[x]\n')
        w('store-files.txt', 'before-start TOTAL 6 1\nafter-stop TOTAL 6 1\n')
        rqe_end = T * q + 3
        if mode == 'refute' and q == 1024:
            rqe_end = T * (2 * q + 1) + 50
        if mode == 'notreached' and q == 4096 and stall:
            rqe_end = 5000
        if not stall:
            rqe_end = 0
        failed = 20000 if stall else 300
        if mode == 'notreached' and q == 4096 and stall:
            failed = 0
        H0 = 40000000
        rise = rqe_end * 66500 if mode != 'partial' else rqe_end * 66500 + 60 * (1 << 20)
        w('heap.txt', 'HEAP H0 epoch=1 histTotal=%d bytesB=1 rqe=0\nHEAP mid1 epoch=2 histTotal=1 bytesB=1 rqe=%d\n'
          'HEAP Hend1 epoch=3 histTotal=%d bytesB=1 rqe=%d\nHEAP Hend2 epoch=4 histTotal=%d bytesB=1 rqe=%d\n'
          % (H0, rqe_end // 2 if stall else 800, H0 + rise, rqe_end, H0 + rise + 1000, rqe_end)
          + ('HEAP Hdrain epoch=5 histTotal=%d bytesB=1 rqe=0\n' % H0 if stall else ''))
        w('reading-B0.txt', 'READ B0 epoch=1 l2CacheCount=2000 l2CacheSize=100 blockCacheFailedInsertionCount=5 '
          'regionCount=8 l2CacheMissCount=1\n')
        w('reading-S_end.txt', 'READ S_end epoch=3 l2CacheCount=%d l2CacheSize=100 blockCacheFailedInsertionCount=%d '
          'regionCount=8 l2CacheMissCount=2\n' % (2000 + rqe_end, 5 + failed))
        if stall:
            w('reading-S_drain.txt', 'READ S_drain epoch=5 l2CacheCount=1 l2CacheSize=999 regionCount=8\n')
            w('rs-hold-lines.txt', ''.join('O38 epoch=1 thread=main-BucketCacheWriter-%d HOLD begin entries=1 calls=9\n'
                                           % i for i in range(3)))
        else:
            w('rs-hold-lines.txt', 'O38 epoch=1 thread=main-BucketCacheWriter-0 HOLD first-call (rule active) entries=1\n')
    return base


expect = {'pass': ('Confirmed', 'Confirmed'), 'refute': ('Refuted', 'Refuted'), 'partial': ('Partial', 'Partial'),
          'invalid': ('Invalid', 'Invalid'), 'notreached': (None, 'Not confirmed'), 'flat': ('Refuted', None)}
bad = 0
for mode, (eu, ec) in expect.items():
    if eu:
        p, s = unit_lines(mode)
        out = subprocess.run(['python3', AN, 'unit', p, s], capture_output=True, text=True).stdout
        v = [l for l in out.splitlines() if l.startswith('VERDICT')][0]
        ok = v.split(': ', 1)[1].startswith(eu)
        bad += not ok
        print('%s unit %-10s -> %s' % ('OK ' if ok else 'BAD', mode, v))
    if ec:
        out = subprocess.run(['python3', AN, 'cluster', cluster_dir(mode)], capture_output=True, text=True).stdout
        v = [l for l in out.splitlines() if l.startswith('VERDICT')][0]
        ok = v.split(': ', 1)[1].startswith(ec)
        bad += not ok
        print('%s cluster %-10s -> %s' % ('OK ' if ok else 'BAD', mode, v))
print('KNOWN-ANSWER %s' % ('ALL OK' if bad == 0 else '%d BAD' % bad))
