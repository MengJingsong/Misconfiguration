#!/usr/bin/env python3
"""Known-answer inputs for analyze.py (built before any reading). Writes ./unit-{pass,refute,invalid}/ and
./cluster-{pass,refute,notconf}/out/{main,pc}/ with the line formats the harness and HBase 2.6.7 print."""
import math, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/..')
from analyze import jfloor_mul, jcast_mul

def unit(name, mode):
    d = name; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    M0, ov, b = 67108864, 55000, 65760
    n = -(-(int(0.94 * M0) - ov) // b); F = ov + n * b
    L = ['ENV java=1.8.0 maxHeap=2051014656']
    def row(tag, mp):
        accP, minP = jfloor_mul(mp, 0.99), jfloor_mul(mp, 0.95)
        fire = F > accP
        ev = -(-(F - minP) // b) if fire else 0
        sa = F - ev * b
        if mode == 'refute' and tag == 'K3':
            ev, sa, fire_runs = 0, F, 0
        runs = 1 if (fire and not (mode == 'refute' and tag == 'K3')) else 0
        fe = 3 if (mode == 'invalid') else 0
        heap = tag in ('K4', 'W1')
        freed = F - sa
        L.append('ROW %s M0=%d F=%d n=%d b=%d bRem=0 ov=%d acc0=%d fillEvRuns=%d fillEvicted=%d fillFail=0 Mp=%d '
                 'accP=%d minP=%d fire=%s sizeBeforeCall=%d sizeAfter=%d count=%d evRuns=%d evicted=%d callMicros=5 '
                 'maxAfter=%d heapBefore=%d heapAfter=%d heapDrop=%d freed=%d'
                 % (tag, M0, F, n, b, ov, jfloor_mul(M0, 0.99), fe, fe, mp, accP, minP, str(fire).lower(), F, sa,
                    n - ev, runs, ev, mp, 300000000 if heap else -1, 300000000 - int(freed * 0.999) if heap else -1,
                    int(freed * 0.999) if heap else -1, freed))
        if heap:
            L.append('POST %s inserts=2048 Mp=%d accP=%d minP=%d ov=%d b=%d maxSize=%d evictInserts=200 '
                     'maxAfterEvict=%d minAfterEvict=%d evRuns=200 failIns=0 finalSize=%d finalCount=240 hard=%d'
                     % (tag, mp, accP, minP, ov, b, accP + 10, minP, minP - b, minP, int(1.2 * accP)))
    row('W1', M0 // 4); L.append('WARMUP done')
    for k, mp in [('K0', M0), ('K1', math.ceil(F / 0.99) + 2 * b), ('K2', math.floor(F / 0.99) - 2 * b),
                  ('K3', M0 // 2), ('K4', M0 // 4), ('K5', int(0.05 * M0)), ('K6', 2 * M0)]:
        row(k, int(mp))
    L.append('DONE caseA')
    for i, s in enumerate([500, 2500, 4500, 6500, 8500]):
        L.append('TB T%d sleepMs=%d fillMs=80 phaseMs=%d F=%d n=%d b=%d ov=%d Mp=%d accP=1 fire=true target=1 '
                 'reached=true delayMs=%.1f sizeEnd=1 enterMs=1 evRunsAfterFill=0 evictedFill=0 evRunsAfter=1 evicted=480'
                 % (i + 1, s, s + 80, F, n, b, ov, M0 // 2, 12.0 if mode != 'refute' else 6000.0))
    for i, s in enumerate([500, 2500, 4500, 6500, 8500]):
        L.append('TB C%d sleepMs=%d fillMs=80 phaseMs=%d F=%d n=%d b=%d ov=%d Mp=%d accP=1 fire=false target=1 '
                 'reached=true delayMs=%.1f sizeEnd=1 enterMs=1 evRunsAfterFill=0 evictedFill=0 evRunsAfter=1 evicted=20'
                 % (i + 1, s, s + 80, F, n, b, ov, int(F / 0.97), 10000 - s - 80))
    L.append('DONE caseB')
    open(d + '/lines-TestAdaptiveLruSetMaxSizeCap.txt', 'w').write('\n'.join(L) + '\n')
    open(d + '/org.apache.hadoop.hbase.io.hfile.TestAdaptiveLruSetMaxSizeCap.txt', 'w').write(
        'Tests run: 2, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 80 s\n')

def lt(ms):  # node-local log timestamp
    import datetime
    t = datetime.datetime(2026, 12, 8, 4, 0, 0) + datetime.timedelta(milliseconds=ms)
    return t.strftime('%Y-%m-%dT%H:%M:%S') + ',%03d' % (ms % 1000)

def mb(x):
    return '%.2f MB' % (x / 1048576.0)

def cluster(name, mode):
    base = name + '/out'; shutil.rmtree(name, ignore_errors=True)
    H = 2147483648
    M = {t: jcast_mul(H, t) for t in (0.4, 0.3, 0.2, 0.1)}
    mins = {t: jfloor_mul(M[t], 0.95) for t in M}
    acc = {t: jfloor_mul(M[t], 0.99) for t in M}
    mn = base + '/main'
    for sub in ['P0.4', 'step-0.3', 'step-0.2', 'step-0.1', 'scan-0.1', 'grow-0.4']:
        os.makedirs(mn + '/' + sub)
    E0 = 1796730000.0
    def rd(path, label, size, maxs, count, ev=5000):
        open(path, 'w').write('READ %s epoch=%.3f size=%d free=%d count=%d evicted=%d doNothing=10 aboveLWM=0 '
                              'heapMax=%d heapUsed=1\n' % (label, E0, size, maxs - size, count, ev, H))
    rd(mn + '/reading-start.txt', 'start', 700000, M[0.4], 0, 0)
    marks = ['MARK load-start epoch=%.3f rsline=10' % E0, 'SCAN fill start=%.3f end=%.3f' % (E0 + 100, E0 + 200)]
    marks.append('SCAN scan01 start=%.3f end=%.3f' % (E0 + 400, E0 + 500))
    open(mn + '/marks.txt', 'w').write('\n'.join(marks) + '\n')
    smp = ['READ sample epoch=%.3f size=%d free=1 count=1 evicted=0' % (E0 + 150, acc[0.4] - 1000),
           'READ sample epoch=%.3f size=%d free=1 count=1 evicted=0' % (E0 + 450, acc[0.1] - 1000)]
    open(mn + '/samples.txt', 'w').write('\n'.join(smp) + '\n')
    allL = ['%s INFO  [main] hfile.BlockCacheFactory: Allocating BlockCache size=819.20 MB, blockSize=64 KB' % lt(0),
            '%s INFO  [main] regionserver.HeapMemoryManager: Starting, tuneOn=true' % lt(10)]
    nc = []
    for i in range(3):
        nc.append('%s DEBUG [chore] regionserver.HeapMemoryManager: No changes made by HeapMemoryTuner.' % lt(300000 + 5000 * i))
        nc.append('%s TRACE [ev] hfile.LruAdaptiveBlockCache: Block cache LRU eviction started; Attempting to free -1.20 MB of total=%s'
                  % (lt(300100 + 10000 * i), mb(mins[0.4] - 1000000)))
    open(mn + '/P0.4/rslog-nc.txt', 'w').write('\n'.join(nc) + '\n')
    allL += nc
    rd(mn + '/reading-P0.4.txt', 'P0.4', mins[0.4] - 30000, M[0.4], 12000)
    B0 = 1100000000
    def heap(path, used, lru):
        open(path + '/heap_info.txt', 'w').write(' garbage-first heap   total 2097152K, used %dK [0x0, 0x0)\n' % (used // 1024))
        open(path + '/histogram-excerpt.txt', 'w').write(
            '  12:         %d         960000  org.apache.hadoop.hbase.io.hfile.LruCachedBlock\nTotal  100  %d\n' % (lru, used))
    heap(mn + '/P0.4', B0, 12000)
    T = 400000
    for t in (0.3, 0.2, 0.1):
        L = ['%s INFO  [chore] regionserver.HeapMemoryManager: Setting block cache heap size to %d and memstore heap size to %d'
             % (lt(T), M[t], M[0.4])]
        L.append('%s TRACE [ev] hfile.LruAdaptiveBlockCache: Block cache LRU eviction started; Attempting to free %s of total=%s'
                 % (lt(T + 3), mb(mins[0.4] - mins[t]), mb(mins[0.4])))
        plateau = mins[t] - 30000 if mode != 'refute' else acc[0.4]
        L.append('%s TRACE [ev] hfile.LruAdaptiveBlockCache: Block cache LRU eviction completed; freed=%s, total=%s, single=1 MB, multi=0 B, memory=0 B'
                 % (lt(T + 90), mb(mins[0.4] - mins[t]), mb(plateau)))
        L.append('%s INFO  [ev] hfile.LruAdaptiveBlockCache: BlockCache evicted (MB): 194, overhead (%%): -62, heavy eviction counter: 0, current caching DataBlock (%%): 100' % lt(T + 10003))
        if mode == 'notconf' and t == 0.2:
            L = []
        open(mn + '/step-%s/rslog.txt' % t, 'w').write('\n'.join(L) + '\n')
        allL += L
        rd(mn + '/reading-P%s.txt' % t, 'P%s' % t, plateau, M[t], int(12000 * mins[t] / mins[0.4]))
        heap(mn + '/step-%s' % t, int(B0 - 0.95 * (M[0.4] - M[t]) * 1.01), int(12000 * mins[t] / mins[0.4]))
        T += 60000
    L = ['%s TRACE [ev] hfile.LruAdaptiveBlockCache: Block cache LRU eviction started; Attempting to free 8.10 MB of total=%s'
         % (lt(T + 100 * i), mb(acc[0.1] + 70000)) for i in range(5)]
    open(mn + '/scan-0.1/rslog.txt', 'w').write('\n'.join(L) + '\n'); allL += L
    rd(mn + '/reading-P0.1-after-scan.txt', 'P0.1-after-scan', mins[0.1] - 20000, M[0.1], 3000)
    L = ['%s INFO  [chore] regionserver.HeapMemoryManager: Setting block cache heap size to %d and memstore heap size to %d'
         % (lt(T + 60000), M[0.4], M[0.4])]
    open(mn + '/grow-0.4/rslog.txt', 'w').write('\n'.join(L) + '\n'); allL += L
    rd(mn + '/reading-P-grow.txt', 'P-grow', mins[0.1] - 20000, M[0.4], 3000)
    open(mn + '/rslog-cache-lines.txt', 'w').write('\n'.join(allL) + '\n')
    pc = base + '/pc'; os.makedirs(pc + '/PC')
    open(pc + '/rslog-cache-lines.txt', 'w').write(
        '%s INFO  [main] hfile.BlockCacheFactory: Allocating BlockCache size=204.80 MB, blockSize=64 KB\n'
        '%s TRACE [ev] hfile.LruAdaptiveBlockCache: Block cache LRU eviction started; Attempting to free 8.10 MB of total=212.00 MB\n'
        % (lt(0), lt(100000)))
    rd(pc + '/reading-PC.txt', 'PC', mins[0.1] - 25000, M[0.1], 3000)
    heap(pc + '/PC', 450000000, 3000)

if __name__ == '__main__':
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    for n, m in [('unit-pass', 'pass'), ('unit-refute', 'refute'), ('unit-invalid', 'invalid')]:
        unit(n, m)
    for n, m in [('cluster-pass', 'pass'), ('cluster-refute', 'refute'), ('cluster-notconf', 'notconf')]:
        cluster(n, m)
