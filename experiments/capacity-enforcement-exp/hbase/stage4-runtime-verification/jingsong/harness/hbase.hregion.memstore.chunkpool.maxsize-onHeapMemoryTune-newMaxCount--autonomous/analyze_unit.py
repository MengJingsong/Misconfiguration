#!/usr/bin/env python3
"""Unit-tier analysis, order 69 (B2f/B2g as amended A1-A4, 2026-12-10).

Usage: analyze_unit.py <phase-dir> [<phase-dir> ...]   (each holds <rep>-T<T>/s4-lines.txt)

Reads the 'S4 key=value' lines of each arm (one surefire JVM per T) and the live-heap JSON the probe embedded
('heapjson.<label>=' lines; jvm.py live-heap: histogram Total + OnheapChunk instances).
Deltas are taken against the method's own baseline (A.base / B.base), because an earlier method's ChunkCreator stays
reachable from its never-stopped statistics executor (seen pre-freeze; constant during a method).

Frozen bands per arm, T in {256, 192, 64, 0}, N = 256:
  counters (exact): before.poolSize=N, before.maxCount=N, before.mapped=N, after.poolSize=T, after.maxCount=T,
     after.mapped=N, after.leaked=N-T, cleared.mapped=0, cleared.poolSize=T, B.before.fromPool=N,
     B.tuned.maxCount=T, B.tuned.poolSize=0, B.after.poolSize=T, B.after.mapped=T
  OnheapChunk live-instance deltas (exact): A.before +N, A.after +N, A.cleared +T, B.before +N, B.after +T
  live-bytes deltas, MiB (+-8 MiB, filed tolerance): A.before N, A.after N, A.cleared T, B.before N, B.after T
Row mapping (B2g), per arm:
  'confirmed'      every band holds (for T=256 this is the no-op control)
  'refuted'        T<256 and A.after bytes delta within 8 MiB of T, or A.after OnheapChunk delta == T, or after.mapped == T
  'not confirmed'  any heap reading NA; or B.after bytes delta within 8 MiB of N (T<256); or A.cleared bytes delta within
                   8 MiB of N (T<256); or after.poolSize == N (T<256); or A.before bytes delta < N/2
  'partial'        otherwise (some band missed)
Tier: 'Confirmed' if all arms confirmed; 'Refuted' if any arm refuted and none not-confirmed; 'Not confirmed' if any
arm not confirmed; else 'Partial'.
"""
import json
import os
import re
import sys

N = 256
MB = 1024 * 1024
TOL = 8.0
CH = 'org.apache.hadoop.hbase.regionserver.OnheapChunk'


def parse(path):
    kv, heap = {}, {}
    for line in open(path, errors='replace'):
        line = line.rstrip('\n')
        if not line.startswith('S4 '):
            continue
        k, _, v = line[3:].partition('=')
        if k.startswith('heapjson.'):
            lab = k[len('heapjson.'):]
            try:
                d = json.loads(v)
                heap[lab] = (int(d['live_bytes']), int(d['classes'][CH]['instances']))
            except Exception:
                heap[lab] = None
        else:
            kv[k] = v
    return kv, heap


def arm(path, T):
    kv, heap = parse(path)
    res, misses = [], []

    def band(name, got, lo, hi):
        ok = got is not None and lo <= got <= hi
        res.append((name, got, '%s..%s' % (lo, hi) if lo != hi else str(lo), 'ok' if ok else 'MISS'))
        if not ok:
            misses.append(name)
        return got

    def iv(k):
        try:
            return int(kv[k])
        except Exception:
            return None
    exact = {'before.poolSize': N, 'before.maxCount': N, 'before.mapped': N, 'after.poolSize': T,
             'after.maxCount': T, 'after.mapped': N, 'after.leaked': N - T, 'cleared.mapped': 0,
             'cleared.poolSize': T, 'B.before.fromPool': N, 'B.tuned.maxCount': T, 'B.tuned.poolSize': 0,
             'B.after.poolSize': T, 'B.after.mapped': T}
    for k, e in exact.items():
        band(k, iv(k), e, e)
    na = False
    d = {}
    for m, base, labs in (('A', 'A.base', {'A.before': N, 'A.after': N, 'A.cleared': T}),
                          ('B', 'B.base', {'B.before': N, 'B.after': T})):
        b = heap.get(base)
        for lab, e in labs.items():
            h = heap.get(lab)
            if b is None or h is None:
                na = True
                band(lab + '.chunkDelta', None, e, e)
                band(lab + '.MiBDelta', None, e - TOL, e + TOL)
                d[lab] = (None, None)
                continue
            cd = h[1] - b[1]
            md = round((h[0] - b[0]) / MB, 2)
            band(lab + '.chunkDelta', cd, e, e)
            band(lab + '.MiBDelta', md, e - TOL, e + TOL)
            d[lab] = (md, cd)
    near = lambda x, e: x is not None and abs(x - e) <= TOL
    if na:
        row = 'not confirmed'
    elif T < N and (near(d['A.after'][0], T) or d['A.after'][1] == T or iv('after.mapped') == T):
        row = 'refuted'
    elif T < N and (near(d['B.after'][0], N) or near(d['A.cleared'][0], N) or iv('after.poolSize') == N):
        row = 'not confirmed'
    elif d['A.before'][0] is not None and d['A.before'][0] < N / 2:
        row = 'not confirmed'
    elif misses:
        row = 'partial'
    else:
        row = 'confirmed'
    return row, res, misses


def main(dirs):
    rows = []
    for D in dirs:
        for sub in sorted(os.listdir(D)):
            m = re.fullmatch(r'([a-z0-9]+)-T(\d+)', sub)
            p = os.path.join(D, sub, 's4-lines.txt')
            if not m:
                continue
            T = int(m.group(2))
            if not os.path.exists(p):
                rows.append((D, sub, T, 'not confirmed', [], ['s4-lines.txt missing']))
                continue
            row, res, misses = arm(p, T)
            rows.append((D, sub, T, row, res, misses))
    for D, sub, T, row, res, misses in rows:
        print('== %s/%s  T=%d  row=%s  misses=%s' % (os.path.basename(D.rstrip('/')), sub, T, row, misses))
        for name, got, exp, st in res:
            print('   %-22s %-10s expect %-14s %s' % (name, got, exp, st))
    kinds = [r[3] for r in rows]
    if not kinds:
        tier = 'Not confirmed'
    elif all(k == 'confirmed' for k in kinds):
        tier = 'Confirmed'
    elif 'not confirmed' in kinds:
        tier = 'Not confirmed'
    elif 'refuted' in kinds:
        tier = 'Refuted'
    else:
        tier = 'Partial'
    print('UNIT TIER: %s  (arms: %s)' % (tier, ', '.join('%s=%s' % (r[1], r[3]) for r in rows)))


if __name__ == '__main__':
    main(sys.argv[1:])
