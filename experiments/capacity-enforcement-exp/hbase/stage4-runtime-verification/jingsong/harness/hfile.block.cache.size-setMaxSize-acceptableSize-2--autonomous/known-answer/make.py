#!/usr/bin/env python3
"""Synthetic known-answer inputs for analyze.py (order 30), written before the freeze.
unit-pass / unit-refute / unit-invalid / unit-async-slow; cluster-pass / cluster-refute / cluster-noresize."""
import math, os, struct, sys
OUT = sys.argv[1]
f32 = lambda x: struct.unpack('f', struct.pack('f', x))[0]
jf = lambda m, f: int(math.floor(f32(f32(float(m)) * f32(f))))
M, b, ov = 104_857_600, 65_656, 1_166_856

def unit(name, refute=False, invalid=False, slow=False):
    L = ['ENV java=1.8 b=%d' % b]
    acc0 = jf(M, 0.99)
    n = (acc0 - ov) // b; S0 = ov + n * b
    for tag, r in [('F1.00', 1.0), ('F0.98', .98), ('F0.75', .75), ('F0.50', .5), ('F0.25', .25), ('F0.10', .1)]:
        mp = int(r * M); acc, mn = jf(mp, .99), jf(mp, .95)
        fire = S0 > acc
        if fire and not (refute and tag == 'F0.50'):
            ev = math.ceil((S0 - mn) / b); S1 = S0 - ev * b; runs = 1
        else:
            ev, S1, runs = 0, S0, 0
        hb, ha = 140_000_000, 140_000_000 - (S0 - S1)
        L.append('ROW %s r=%s M=%d b=%d ov=%d acc0=%d S0=%d count0=%d fillRuns=0 fillEvicted=%d fillFail=0 Mp=%d acc=%d min=%d '
                 'fire=%s inProgBefore=false S1=%d count1=1 runsDelta=%d evictedBlocks=%d callMicros=5 maxAfter=%d S1later=-1 '
                 'runsLater=-1 heapBefore=%d heapAfter=%d heapDrop=%d heapUsedBefore=0 heapUsedAfter=0 freed=%d'
                 % (tag, r, M, b, ov, acc0, S0, n, 3 if (invalid and tag == 'F0.75') else 0, mp, acc, mn, str(fire).lower(), S1,
                    runs, ev, mp, hb, ha, hb - ha, S0 - S1))
        if tag == 'F0.50':
            L.append('POST F0.50 inserts=3200 Mp=%d acc=%d min=%d b=%d maxS=%d evictInserts=50 maxAfterEvict=%d runs=50 failIns=0 '
                     'finalS=1 finalCount=1 hard=%d' % (mp, acc, mn, b, acc - 10, mn - 5, int(f32(1.2 * acc))))
    lo = int(0.70 * M); n7 = math.ceil((lo - ov) / b); S7 = ov + n7 * b
    for tag, r in [('B0.71', .71), ('B0.705', .705)]:
        mp = int(r * M); acc, mn = jf(mp, .99), jf(mp, .95); fire = S7 > acc
        if fire:
            ev = math.ceil((S7 - mn) / b); S1 = S7 - ev * b; runs = 1
        else:
            ev, S1, runs = 0, S7, 0
        L.append('ROW %s r=%s M=%d b=%d ov=%d acc0=%d S0=%d count0=1 fillRuns=0 fillEvicted=0 fillFail=0 Mp=%d acc=%d min=%d fire=%s '
                 'inProgBefore=false S1=%d count1=1 runsDelta=%d evictedBlocks=%d callMicros=1 maxAfter=%d S1later=%d runsLater=%d '
                 'heapBefore=-1 heapAfter=-1 heapDrop=-1 heapUsedBefore=-1 heapUsedAfter=-1 freed=%d'
                 % (tag, r, M, b, ov, jf(M, .99), S7, mp, acc, mn, str(fire).lower(), S1, runs, ev, mp,
                    S7 if tag == 'B0.71' else -1, 0 if tag == 'B0.71' else -1, S7 - S1))
    for arm in 'TC':
        for i, ph in enumerate([500, 2500, 4500, 6500, 8500], 1):
            d = (9500.0 if slow else 0.4) if arm == 'T' else 10000.0 - ph
            L.append('TB %s%d sleepMs=%d fillMs=200 phaseMs=%d S0=1 ov=1 b=%d Mp=1 acc=1 min=1 fire=%s reached=true delayMs=%.1f '
                     'Send=1 evictedFill=0 runsFill=0 evicted=5' % (arm, i, ph, ph, b, 'true' if arm == 'T' else 'false', d))
    L.append('PCTRL Mp=52428800 acc=%d min=%d inserts=2000 maxS=%d finalS=%d count=1 runs=1 evicted=1 failIns=0'
             % (jf(52428800, .99), jf(52428800, .95), jf(52428800, .99) - 1, jf(52428800, .95)))
    L += ['DONE fullCacheShrink', 'DONE boundary', 'DONE asyncThread', 'DONE insertControl']
    os.makedirs(os.path.join(OUT, name), exist_ok=True)
    open(os.path.join(OUT, name, 'lines.txt'), 'w').write('\n'.join(L) + '\n')

def lt(ep):   # log line timestamp, UTC
    import datetime
    d = datetime.datetime.fromtimestamp(ep, datetime.timezone.utc)
    return d.strftime('%Y-%m-%dT%H:%M:%S,') + '%03d' % int(round((ep % 1) * 1000) % 1000)

def bd(x):
    return '%.2f MB' % (x / 2 ** 20)

def cluster(name, refute=False, noresize=False):
    H = 4_116_185_088
    O = os.path.join(OUT, name); mn_ = os.path.join(O, 'main'); pc = os.path.join(O, 'pc')
    for d in [mn_, pc]: os.makedirs(d, exist_ok=True)
    M0 = int(f32(f32(float(H)) * f32(0.4)))
    rd = lambda lab, s, f, cnt, ev: 'READ %s epoch=1.0 size=%d free=%d count=%d evicted=%d doNothing=0 aboveLWM=0 heapMax=%d heapUsed=1\n' % (lab, s, f, cnt, ev, H)
    open(os.path.join(mn_, 'reading-start.txt'), 'w').write(rd('start', 1_000_000, M0 - 1_000_000, 0, 0))
    S = jf(M0, .95) - 30_000
    open(os.path.join(mn_, 'reading-pre.txt'), 'w').write(rd('pre', S, M0 - S, 23000, 5000))
    t = 2_000_000_000.0
    mk = ['MARK B-start epoch=%.3f rsline=1' % (t + 1000), 'MARK B-end epoch=%.3f rsline=1' % (t + 1500)]
    alll = [lt(t - 100) + ' INFO  [main] hfile.BlockCacheFactory: Allocating BlockCache size=1.53 GB, blockSize=64 KB',
            lt(t - 99) + ' INFO  [x] regionserver.HeapMemoryManager: Starting, tuneOn=true']
    Bc = 66_900; Bb = 65_700
    ev, B = 5000, 3_000_000_000
    hx = lambda d, Bv, cnt: open(os.path.join(d, 'histogram-excerpt.txt'), 'w').write(
        'HIST epoch=1\n   1:       %d    %d  [B\n  10:  %d  %d  org.apache.hadoop.hbase.io.hfile.LruCachedBlock\n  11:  %d  %d  org.apache.hadoop.hbase.io.hfile.ExclusiveMemHFileBlock\nTotal  1  %d\n'
        % (cnt + 9000, Bv, cnt, cnt * 64, cnt + 20, cnt * 100, Bv + 10 ** 8))
    d = os.path.join(mn_, 'A-0.40'); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'reading-before.txt'), 'w').write(rd('b', S, M0 - S, S // Bc, ev))
    open(os.path.join(d, 'reading-after.txt'), 'w').write(rd('a', S, M0 - S, S // Bc, ev))
    l = [lt(t + 5) + ' INFO  [c] regionserver.HeapMemoryManager: Setting block cache heap size to %d and memstore heap size to %d' % (M0, M0),
         lt(t + 9) + ' TRACE [e] hfile.LruBlockCache: Block cache LRU eviction started; Attempting to free -%s of total=%s' % (bd(10 ** 6), bd(S))]
    open(os.path.join(d, 'rslog.txt'), 'w').write('\n'.join(l) + '\n'); alll += l
    hx(d, B, S // Bc)
    mk.append('MARK A-0.40-write epoch=%.3f rsline=1' % (t + 3))
    tt = t + 100
    for f in ['0.30', '0.20', '0.10']:
        Mf = int(f32(f32(float(H)) * f32(float(f))))
        d = os.path.join(mn_, 'A-' + f); os.makedirs(d, exist_ok=True)
        S1 = jf(Mf, .95) - 20_000
        if refute and f == '0.20': S1 = jf(Mf, .99) + 500_000
        open(os.path.join(d, 'reading-before.txt'), 'w').write(rd('b', S, M0 - S, S // Bc, ev))
        ev2 = ev + (S - S1) // Bc
        open(os.path.join(d, 'reading-after.txt'), 'w').write(rd('a', S1, Mf - S1, S1 // Bc, ev2))
        l = [lt(tt - 4.2) + ' TRACE [e] hfile.LruBlockCache: Block cache LRU eviction started; Attempting to free -%s of total=%s' % (bd(10 ** 6), bd(S))]
        if not (noresize and f == '0.20'):
            l += [lt(tt) + ' INFO  [c] regionserver.HeapMemoryManager: Setting block cache heap size to %d and memstore heap size to %d' % (Mf, M0),
                  lt(tt + 0.002) + ' TRACE [e] hfile.LruBlockCache: Block cache LRU eviction started; Attempting to free %s of total=%s' % (bd(S - jf(Mf, .95)), bd(S))]
        open(os.path.join(d, 'rslog.txt'), 'w').write('\n'.join(l) + '\n'); alll += l
        mk.append('MARK A-%s-write epoch=%.3f rsline=1' % (f, tt - 3))
        B = B - (S - S1) // Bc * Bb
        hx(d, B, S1 // Bc)
        S, ev, tt = S1, ev2, tt + 60
    # Phase B samples and eviction starts
    smp = []
    tb = t + 1000
    for k, f in enumerate(['0.40', '0.30', '0.20', '0.10']):
        Mf = int(f32(f32(float(H)) * f32(float(f))))
        alll.append(lt(tb + 120 * k) + ' INFO  [c] regionserver.HeapMemoryManager: Setting block cache heap size to %d and memstore heap size to %d' % (Mf, M0))
        for j in range(5, 120, 5):
            s = jf(Mf, .99) - 300_000
            if refute and f == '0.10' and j == 60: s = int(1.3 * jf(Mf, .99))
            smp.append('READ sample epoch=%.3f size=%d free=%d count=1 evicted=1 doNothing=0 aboveLWM=0 heapMax=%d heapUsed=1' % (tb + 120 * k + j, s, Mf - s, H))
            alll.append(lt(tb + 120 * k + j + 0.5) + ' TRACE [e] hfile.LruBlockCache: Block cache LRU eviction started; Attempting to free %s of total=%s'
                        % (bd(jf(Mf, .99) + 70_000 - jf(Mf, .95)), bd(jf(Mf, .99) + 70_000)))
    open(os.path.join(mn_, 'samples.txt'), 'w').write('\n'.join(smp) + '\n')
    open(os.path.join(mn_, 'marks.txt'), 'w').write('\n'.join(mk) + '\n')
    open(os.path.join(mn_, 'rslog-cache-lines.txt'), 'w').write('\n'.join(alll) + '\n')
    open(os.path.join(mn_, 'refusal-count.txt'), 'w').write('0\n')
    Mpc = int(f32(f32(float(H)) * f32(0.1)))
    open(os.path.join(pc, 'reading-start.txt'), 'w').write(rd('start', 500_000, Mpc - 500_000, 0, 0))
    open(os.path.join(pc, 'rslog-cache-lines.txt'), 'w').write(lt(t) + ' INFO  [main] hfile.BlockCacheFactory: Allocating BlockCache size=392.55 MB, blockSize=64 KB\n' + lt(t) + ' INFO [x] regionserver.HeapMemoryManager: Starting, tuneOn=false\n')
    open(os.path.join(pc, 'samples.txt'), 'w').write('\n'.join('READ sample epoch=%d size=%d free=%d count=1 evicted=1 doNothing=0 aboveLWM=0 heapMax=%d heapUsed=1'
                                                          % (t + i, s, Mpc - s, H) for i, s in enumerate([1_000_000, jf(Mpc, .99) - 2000, jf(Mpc, .95) - 3000])) + '\n')
    open(os.path.join(pc, 'reading-PC.txt'), 'w').write(rd('PC', jf(Mpc, .95) - 3000, Mpc - jf(Mpc, .95) + 3000, 1, 1))

unit('unit-pass'); unit('unit-refute', refute=True); unit('unit-invalid', invalid=True); unit('unit-async-slow', slow=True)
cluster('cluster-pass'); cluster('cluster-refute', refute=True); cluster('cluster-noresize', noresize=True)
