#!/usr/bin/env python3
"""Known-answer check of analyze.py (order 29) before the freeze: builds fake unit and cluster outputs that must
read Confirmed, and broken variants that must read Refuted / Partial / Not confirmed. Prints PASS/FAIL per case."""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
MiB = 1 << 20
PAY = [512 << 10, 2 << 20, (4 << 20) - 4096, (4 << 20) + 4096, 8 << 20, 15 << 20, 17 << 20, 32 << 20]


def unit_files(d, mutate=None):
    L = ['O29-ENV maxHeap=2051014656 gc=PS Scavenge;PS MarkSweep; java=1.8.0_514 allocEnabled=true']
    arms = [('warmup', 16 * MiB, 3), ('unset', 16 * MiB, 8), ('1MiB', MiB, 8), ('4MiB', 4 * MiB, 8), ('64MiB', 64 * MiB, 8)]
    for arm, K, n in arms:
        size = 0; failed = 0; acc = 0; sumE = 0; mx = 0
        for P in PAY[:n]:
            for i in range(2):
                h = P + 288; e = h + 192
                a = h <= K
                if mutate == 'leak' and arm == '1MiB' and P == 2 << 20:
                    a = True
                sb = size
                if a:
                    size += e; acc += 1; sumE += e; mx = max(mx, h)
                else:
                    failed += 1
                L.append(f'O29-INS,{arm},{"unset" if arm in ("warmup","unset") else K},{P},{h},{str(a).lower()},{sb},{size},{failed},{acc},0,{e}')
        dl = sumE + 40000
        if mutate == 'heap' and arm == '4MiB':
            dl += 20 * MiB
        L.append(f'O29-ARM {arm} K=x accepted={acc} failed={failed} blockCount={acc} dataBlockCount={acc} maxEntry={mx} '
                 f'sizeMinusOverhead={size} sumE={sumE} evicted=0 evictions=0 live0=9000000 live1={9000000+dl} dLive={dl} '
                 f'dLiveMiB=0 allocB=1 overhead=1 maxSize=268435456 acceptable=265751101')
    h1 = (1 << 20) + 4096 + 288
    L.append(f'O29-P1B p1b-1MiB K=1048576 P=1052672 h={h1} cached=0 failed=50 blockCount=0 dSize=0 evicted=0')
    L.append(f'O29-P1B p1b-unset K=unset P=1052672 h={h1} cached=50 failed=0 blockCount=50 dSize=52643200 evicted=0')
    L.append('O29-P2 p2-unset K=unset h=12583200 sizeBefore=9000 sizeAfter=9000 failed=0 evicted=1 evictions=1 blockCount=0 '
             'presentAfter=false maxSize=8388608 acceptable=8304721 hardLimit=9965665')
    L.append('O29-P2 p2-4MiB K=4194304 h=12583200 sizeBefore=9000 sizeAfter=9000 failed=1 evicted=0 evictions=0 blockCount=0 '
             'presentAfter=false maxSize=8388608 acceptable=8304721 hardLimit=9965665')
    open(os.path.join(d, 'o.txt'), 'w').write('\n'.join(L) + '\n')
    open(os.path.join(d, 'w.txt'), 'w').write(
        f'2026-12-08T12:00:00,000 WARN  [main] hfile.LruBlockCache: Trying to cache too large a block wp1b-1MiB @ 49 is {h1} which is larger than 1048576\n')
    open(os.path.join(d, 'c.txt'), 'w').write('Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 9 s\n')


def cluster_files(d, mutate=None):
    od = os.path.join(d, 'out'); L = os.path.join(od, 'load'); os.makedirs(L)
    U = [4199671] * 48 + [3277824]
    open(os.path.join(L, 'blocks.txt'), 'w').write(''.join(
        f'fileOffset={i} onDiskSizeWithoutHeader={u+1028} uncompressedSizeWithoutHeader={u}\n' for i, u in enumerate(U)))
    open(os.path.join(L, 'hfile-meta.txt'), 'w').write('dataIndexCount=49 entryCount=2000 ')
    open(os.path.join(L, 'files.txt'), 'w').write('-rw-r--r-- 1 u g 205000000 Dec  8 05:00 0123456789abcdef0123456789abcdef\n')
    D = sum(u + 33 for u in U)
    for X in ('R1', 'R2', 'R3', 'PC'):
        P = os.path.join(od, X); os.makedirs(P)
        cap = int((0.1 if X == 'PC' else 0.4) * 1024 * MiB)
        base = dict(regionCount=3, blockCacheSize=315616, blockCacheCount=2, blockCacheDataBlockCount=1,
                    blockCacheFailedInsertionCount=0, blockCacheMissCount=0, blockCacheHitCount=0, blockCacheEvictionCount=0)
        Bb = 20 * MiB
        if X == 'R1':
            ds = [0, 3279000, 3279000]; dd = [0, 1, 1]; df = [0, 49, 98]; dB = [0, -5 * MiB, -5 * MiB]; ev = 0
            if mutate == 'refute':
                ds = [0, D, D]; dd = [0, 49, 49]; df = [0, 0, 0]; dB = [0, D, D]
        elif X in ('R2', 'R3'):
            ds = [0, D + 49 * 200, D + 49 * 200]; dd = [0, 49, 49]; df = [0, 0, 0]; dB = [0, D - MiB, D - MiB]; ev = 0
        else:
            ds = [0, int(0.93 * cap), int(0.94 * cap)]; dd = [0, 23, 23]; df = [0, 0, 0]; dB = [0, int(0.93 * cap), int(0.94 * cap)]; ev = 30
            if mutate == 'pc':
                ev = 0
        for i in range(3):
            s = dict(base); s['blockCacheSize'] += ds[i]; s['blockCacheDataBlockCount'] += dd[i]
            s['blockCacheFailedInsertionCount'] += df[i]; s['blockCacheFreeSize'] = cap - s['blockCacheSize']
            s['blockCacheEvictionCount'] += ev if i == 2 else 0
            json.dump(s, open(os.path.join(P, f'S{i}.json'), 'w'))
            open(os.path.join(P, f'S{i}-hist.txt'), 'w').write(
                f' num     #instances         #bytes  class name\n----\n   1:          10314       {Bb+dB[i]}  [B\n'
                f'   2:   5  6  java.lang.String\nTotal        385135       {Bb+dB[i]+20000000}\n')
        F = df[2]
        open(os.path.join(P, 'warn-lines.txt'), 'w').write(''.join(
            f'WARN Trying to cache too large a block x @ {j} is 4200999 which is larger than 4194304\n' for j in range(F // 50)))
        K = {'R1': '4194304', 'R2': '4718592'}.get(X, '(absent)')
        open(os.path.join(P, 'conf-effective.txt'), 'w').write(
            f'CONF hfile.block.cache.policy = LRU | source hbase-site.xml\nCONF hfile.block.cache.size = {"0.1" if X=="PC" else "0.4"} | source x\n'
            f'CONF hbase.lru.max.block.size = {K} | source x\nCONF hbase.bucketcache.ioengine = (absent) | source -\n')
        open(os.path.join(d, f'cluster-run-run-{X}.log'), 'w').write(
            'LruBlockCache.EvictionThread threads: 1\nAdaptive / BucketCache threads: 0\n'
            'rc=0 scan end x: 2000 row(s)\nrc=0 scan end y: 2000 row(s)\n')
    return od


def check(name, args, expect):
    r = subprocess.run([sys.executable, os.path.join(HERE, 'analyze.py')] + args, capture_output=True, text=True)
    v = [l for l in r.stdout.splitlines() if l.startswith('VERDICT')]
    ok = bool(v) and expect in v[0]
    print(f"{'PASS' if ok else 'FAIL'} {name}: expect '{expect}' got {v[0] if v else r.stdout[-500:] + r.stderr[-800:]}")
    if not ok:
        print(r.stdout)
    return ok


allok = True
for mut, exp in [(None, 'Confirmed'), ('leak', 'Refuted'), ('heap', 'Partial')]:
    d = tempfile.mkdtemp(); unit_files(d, mut)
    allok &= check(f'unit {mut}', ['unit', f'{d}/o.txt', f'{d}/w.txt', f'{d}/c.txt'], exp)
for mut, exp in [(None, 'Confirmed'), ('refute', 'Refuted'), ('pc', 'Not confirmed')]:
    d = tempfile.mkdtemp(); od = cluster_files(d, mut)
    allok &= check(f'cluster {mut}', ['cluster', od], exp)
print('SELFTEST', 'PASS' if allok else 'FAIL')
