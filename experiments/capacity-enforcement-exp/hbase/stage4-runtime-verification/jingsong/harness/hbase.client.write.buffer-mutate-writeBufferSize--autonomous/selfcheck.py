#!/usr/bin/env python3
"""Independent re-parse of run 1's raw files against the frozen bands (A3/A4 unit, A7 cluster). Usage: selfcheck.py <run1 dir>"""
import re, sys, math, os
d = sys.argv[1]
MiB = 1 << 20
def kv(line): return dict(re.findall(r'(\w+)=(\S+)', line))
ok = True
def chk(name, cond):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name)
# unit
cases = [kv(l) for l in open(os.path.join(d, 'unit/heldmem-readings.txt')) if l.startswith('CASE')]
assert len(cases) == 6
for c in cases:
    X, N, h = int(c['X']), int(c['N']), int(c['h'])
    t = f"unit X={X} {c['mode']}"
    chk(t + ' instruments hVar=0 bufMismatch=0', c['hVar'] == '0' and c['bufMismatch'] == '0')
    chk(t + ' maxBufferedAfterReturn<X', int(c['maxBufferedAfterReturn']) < X)
    chk(t + ' batches>=1, batch heap in [X,X+h)', int(c['batches']) >= 1 and X <= int(c['minBatchHeap']) and int(c['maxBatchHeap']) < X + h)
    hd = int(c['heapDelta'])
    if c['mode'] == 'stalled':
        chk(t + ' inFlight>=N*h-X', int(c['inFlight']) >= N*h - X)
        chk(t + ' held==N*h', int(c['held']) == N*h)
        chk(t + ' heapDelta>=0.8*N*h (%.3f)' % (hd/(N*h)), hd >= 0.8*N*h)
    else:
        be = int(c['bufferedEnd'])
        chk(t + ' inFlight==0, held==bufferedEnd<X', c['inFlight'] == '0' and int(c['held']) == be < X)
        chk(t + ' heapDelta<=1.25*bufferedEnd+8MiB', hd <= 1.25*be + 8*MiB)
for l in open(os.path.join(d, 'unit/heldmem-readings.txt')):
    if l.startswith('OVERSHOOT'):
        o = kv(l); chk('overshoot one batch of K*h, buffered 0', o['batches'] == '1' and o['batchHeap'] == o['Kh'] and o['bufferedAfterReturn'] == '0')
    if l.startswith('KEY'):
        k = kv(l); chk('key wbs=2097152, i1==ceil(2097152/h)', k['wbs'] == '2097152' and k['i1'] == k['i1Pred'] == str(math.ceil(2097152/int(k['h']))))
# cluster
def probe(f):
    r = {}
    for l in open(f):
        if 'RESULT' in l: r.update(kv(l))
    return r
def puts(f):
    for l in open(f):
        m = re.match(r'\s*\d+:\s+(\d+)\s+\d+\s+org\.apache\.hadoop\.hbase\.client\.Put$', l)
        if m: return int(m.group(1))
def state(f): return 'T (stopped)' in open(f).readline()
cd = os.path.join(d, 'cluster'); N = 400000
pmb = {}
for X in (2097152, 67108864, 65536):
    p = probe(f'{cd}/async-{X}.probe.out'); h = int(p['h']); sH = N*h; t = f'cluster async X={X}'
    chk(t + ' validity (wbs, RS T, pause<55, no fail before P)', int(p['writeBufferSize']) == X and state(f'{cd}/async-{X}.measure.txt') and float(p['pauseSeconds']) < 55 and p['failedBeforeP'] == '0')
    chk(t + ' accepted==N', int(p['accepted']) == N)
    chk(t + ' live Put>=0.95N (%d)' % puts(f'{cd}/async-{X}.measure.txt'), puts(f'{cd}/async-{X}.measure.txt') >= 0.95*N)
    pmb[X] = int(p['PminusB']); chk(t + ' P-B>=0.8*sumH (%.3f)' % (pmb[X]/sH), pmb[X] >= 0.8*sH)
    chk(t + ' E-B<=32MiB (info)', int(p['EminusB']) <= 32*MiB)
for X in (67108864, 65536):
    chk(f'cluster async X={X} within +-10%% of 2 MiB arm (%.4f)' % (pmb[X]/pmb[2097152]), abs(pmb[X]/pmb[2097152] - 1) <= 0.10)
for X in (2097152, 67108864, 65536):
    p = probe(f'{cd}/sync-{X}.probe.out'); h = int(p['h']); t = f'cluster sync X={X}'
    a = int(p['acceptedAt20s']); lp = puts(f'{cd}/sync-{X}.measure.txt')
    chk(t + ' validity', int(p['writeBufferSize']) == X and state(f'{cd}/sync-{X}.measure.txt') and float(p['pauseSeconds']) < 55)
    chk(t + ' accepted in [floor(X/h)+1, +2] (%d)' % a, X//h + 1 <= a <= X//h + 2)
    chk(t + ' live Put<=1.05X/h+100 (%d)' % lp, lp <= 1.05*X/h + 100)
    chk(t + ' P-B<=1.5X+16MiB (%d)' % int(p['PminusB']), int(p['PminusB']) <= 1.5*X + 16*MiB)
    chk(t + ' completes, failed=0 (info)', p['producerDone'] == 'true' and p['failed'] == '0')
p = probe(f'{cd}/async-live-2097152.probe.out'); chk('async-live completed=N failed=0 (info)', p['completed'] == str(N) and p['failed'] == '0')
print('ALL PASS' if ok else 'SOME FAIL')
