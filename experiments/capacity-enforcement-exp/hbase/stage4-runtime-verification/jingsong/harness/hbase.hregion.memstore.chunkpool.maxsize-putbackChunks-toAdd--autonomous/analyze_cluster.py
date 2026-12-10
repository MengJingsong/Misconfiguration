#!/usr/bin/env python3
"""Order 67 cluster tier (B3 as amended A5-A9, 2026-12-10): frozen band check of one phase's arm folders.
Usage: analyze_cluster.py <phase-dir> [--arms P10,P05,P025,P01,P00,C01]
Per arm folder (written by cluster-run.sh): conf/hbase-site.xml (P), cluster-run.log (rows per client), rs.log.copy,
marks.txt ('MARK <name> <epoch> <RS-log line count>'), heap-{B,L1,F1,F60}.json (measure-lib live-heap with
OnheapChunk instances), rs-heap-mxbean.json (RS MemoryMXBean HeapMemoryUsage, for the predicted N).
Definitions: 4 PE clients x rows, presplit 8 (each region gets rows*4/8 rows, PerformanceEvaluation.java:475-485);
U = 8 x ceil(rows*4/8 / 1993) chunks (1052-B cells, 1993 per 2 MiB chunk); N = max count printed by 'Allocating
data MemStoreChunkPool' (0 when the log says the data pool is not used); R_x = live OnheapChunk instances in heap-x;
T_x = live-heap Total; CH = 2,097,352 B per chunk (2 MiB byte[] + 200 B of objects); A = 6 chunks (allowance: <= 4
system-region stores holding a current chunk + 1 ChunkPoolT active segment + 1 for rounding).
binding = P > 0 and N < U - 1.
Bands (A8):
 C0 knob reached the limit: N == (int)((long)(max*0.4f) * (0.9f*P) / 2 MiB) +-1 (P>0); P=0: 'data poolSizePercentage
    is less than 0' line and no data pool line
 C1 validity: 0 'Finished flush' lines of ChunkPoolT regions between marks heap-B and pe-r1 (no premature flush), and
    exactly 8 between pe-r1 and flush-r1 whose dataSizes sum to 4*rows*1052 +-0.5 %
 C2 positive control (usage passes every cap): R_L1 in [U-1, U+A]
 C3 cap: R_F1, R_F60 in [min(N,U-1), min(N,U+1)+A]
 C5 operand (P>0): first 'data stats' line after flush-r1: created Y <= N; Y == N when binding, else Y in
    [U-1, U+1+A]; current pool size X in [Y-A, Y]
 C6 disallow branch: TRACE 'The chunk pool is full. Reached maxCount= N' lines between heap-B and flush-r1:
    >= 1, all with maxCount == N, when binding; 0 otherwise
 C7 real heap: (T_x - T_B) - (R_x - R_B)*CH in [-16 MiB, +48 MiB] for x = F1, F60
Verdict (B3g as amended A9): any missing/NA reading -> Not confirmed; R_F1/R_F60 > N+A at a binding P, or Y > N, or
X > N, or R_F1 of the binding arms P05, P025, P01 within A of each other -> Refuted; else C1/C2 fail -> Not confirmed
(invalid run / limit not reached); else C7 fails -> Not confirmed (heap not explained by retained chunks); else any
other band fails -> Not confirmed; all pass at every arm -> Confirmed - caps.
"""
import json
import math
import os
import re
import struct
import sys

MIB = 1048576
CHUNK = 2097152
CH = CHUNK + 200
CELLS_PER_CHUNK = 1993
CELL = 1052
A = 6
HEAP_LO = 16 * MIB
HEAP_HI = 48 * MIB
CLIENTS, REGIONS = 4, 8


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def load_json(p):
    try:
        with open(p) as fh:
            return json.load(fh)
    except Exception:
        return None


def chunks_of(j):
    try:
        return int(j['classes']['org.apache.hadoop.hbase.regionserver.OnheapChunk']['instances'])
    except Exception:
        return None


def heap_max(j):
    if not j:
        return None
    m = re.search(r'max\W+(\d+)', json.dumps(j))
    return int(m.group(1)) if m else None


def arm(d):
    r = {'dir': d, 'missing': [], 'bands': [], 'refute': []}
    site = open(os.path.join(d, 'conf', 'hbase-site.xml')).read()
    m = re.search(r'chunkpool\.maxsize</name><value>([0-9.]+)<', site)
    P = float(m.group(1)) if m else None
    head = open(os.path.join(d, 'cluster-run.log')).readline()
    m = re.search(r'rows=(\d+)', head)
    rows = int(m.group(1)) if m else None
    if P is None or rows is None:
        r['missing'].append('P or rows')
        return r
    r['P'], r['rows'] = P, rows
    U = REGIONS * math.ceil(rows * CLIENTS / REGIONS / CELLS_PER_CHUNK)
    r['U'] = U
    logp = os.path.join(d, 'rs.log.copy')
    log = open(logp, errors='replace').read().split('\n') if os.path.exists(logp) else []
    if not log or log == ['']:
        r['missing'].append('rs.log.copy')
        return r
    marks = {}
    if os.path.exists(os.path.join(d, 'marks.txt')):
        for ln in open(os.path.join(d, 'marks.txt')):
            f = ln.split()
            if len(f) == 4 and f[0] == 'MARK':
                marks[f[1]] = int(f[3])

    def sl(a, b):
        if a not in marks or b not in marks:
            return None
        return log[marks[a]:marks[b]]
    N, nopool = None, False
    for ln in log:
        mm = re.search(r'Allocating data MemStoreChunkPool with chunk size (\S+ \S+), max count (\d+), initial count (\d+)', ln)
        if mm:
            N = int(mm.group(2))
        if 'data poolSizePercentage is less than 0' in ln:
            nopool = True
    if P == 0.0:
        ok0 = nopool and N is None
        N = 0
        r['bands'].append(('C0', ok0, 'P=0: no-pool line %s, data pool line %s' % (nopool, 'absent' if ok0 else 'present')))
    else:
        if N is None:
            r['missing'].append('pool line')
            return r
        mx = heap_max(load_json(os.path.join(d, 'rs-heap-mxbean.json')))
        npred = None
        if mx is None:
            r['missing'].append('heap max')
        else:
            G = int(mx * f32(0.4))
            npred = int(G * f32(f32(1 - f32(0.1)) * f32(P)) / CHUNK)
        r['bands'].append(('C0', npred is not None and abs(N - npred) <= 1, 'N=%d predicted=%s (heap max %s)' % (N, npred, mx)))
    r['N'] = N
    binding = P > 0 and N < U - 1
    r['binding'] = binding
    R, T = {}, {}
    for k in ['B', 'L1', 'F1', 'F60']:
        j = load_json(os.path.join(d, 'heap-%s.json' % k))
        c = chunks_of(j)
        if c is None or not j or 'live_bytes' not in j:
            r['missing'].append('heap-%s' % k)
        else:
            R[k], T[k] = c, int(j['live_bytes'])
    r['R'], r['T'] = R, T
    encs = set()
    for ln in log:
        for mm in re.finditer(r'ChunkPoolT,[^,]*,\d+\.([0-9a-f]{32})\.', ln):
            encs.add(mm.group(1))

    def flushes(s):
        fl = []
        for ln in s or []:
            mm = re.search(r'Finished flush of dataSize ~\S+ \S+/(\d+), heapSize ~\S+ \S+/(\d+), .* for ([0-9a-f]{32}) in (\d+)ms', ln)
            if mm and mm.group(3) in encs:
                fl.append((int(mm.group(1)), int(mm.group(2)), mm.group(3)))
        return fl
    pre, main = sl('heap-B', 'pe-r1'), sl('pe-r1', 'flush-r1')
    if pre is None or main is None:
        r['missing'].append('marks heap-B/pe-r1/flush-r1')
    else:
        f0, f1 = flushes(pre), flushes(main)
        want = CLIENTS * rows * CELL
        tot = sum(x[0] for x in f1)
        ok1 = len(f0) == 0 and len(f1) == 8 and len(set(x[2] for x in f1)) == 8 and abs(tot - want) <= 0.005 * want
        r['bands'].append(('C1', ok1, 'ChunkPoolT regions=%d; flushes before PE end=%d; measured flushes=%d dataSize sum=%d (want %d); heapSize sum=%d'
                           % (len(encs), len(f0), len(f1), tot, want, sum(x[1] for x in f1))))
    if 'L1' in R:
        r['bands'].append(('C2', U - 1 <= R['L1'] <= U + A, 'R_L1=%d in [%d,%d]' % (R['L1'], U - 1, U + A)))
    lo, hi = min(N, U - 1), min(N, U + 1) + A
    for k in ['F1', 'F60']:
        if k in R:
            r['bands'].append(('C3', lo <= R[k] <= hi, 'R_%s=%d in [%d,%d]' % (k, R[k], lo, hi)))
            if binding and R[k] > N + A:
                r['refute'].append('R_%s=%d > N+A=%d' % (k, R[k], N + A))
    y = None
    s = sl('flush-r1', 'stats-r1')
    if s is not None:
        for ln in s:
            mm = re.search(r'data stats \(chunk size=(\d+)\): current pool size=(\d+), created chunk count=(\d+), reused chunk count=(\d+)', ln)
            if mm:
                y = tuple(int(x) for x in mm.groups())
                break
    r['stats'] = y
    if P > 0:
        if y is None:
            r['missing'].append('stats r1')
        else:
            X, Y = y[1], y[2]
            ok = (Y == N) if binding else (Y <= N and U - 1 <= Y <= U + 1 + A)
            ok = ok and Y - A <= X <= Y
            r['bands'].append(('C5', ok, 'created Y=%d pool X=%d reused=%d (N=%d, X in [Y-%d,Y])' % (Y, X, y[3], N, A)))
            if Y > N:
                r['refute'].append('created %d > N %d' % (Y, N))
            if X > N:
                r['refute'].append('pool size %d > N %d' % (X, N))
    s = sl('heap-B', 'flush-r1')
    if s is None:
        r['missing'].append('marks for trace window')
    else:
        ms = [int(x) for ln in s for x in re.findall(r'The chunk pool is full\. Reached maxCount= (\d+)', ln)]
        ok = (len(ms) >= 1 and all(x == N for x in ms)) if binding else len(ms) == 0
        r['bands'].append(('C6', ok, 'pool-full lines=%d maxCounts=%s (binding=%s)' % (len(ms), sorted(set(ms)), binding)))
        r['trace'] = len(ms)
    for k in ['F1', 'F60']:
        if k in R and 'B' in R:
            res = (T[k] - T['B']) - (R[k] - R['B']) * CH
            r['bands'].append(('C7', -HEAP_LO <= res <= HEAP_HI, 'heap %s: dT=%.1f MiB dR=%d resid=%.1f MiB in [-%d,+%d]'
                               % (k, (T[k] - T['B']) / MIB, R[k] - R['B'], res / MIB, HEAP_LO // MIB, HEAP_HI // MIB)))
    return r


def main():
    ph = sys.argv[1]
    arms = ['P10', 'P05', 'P025', 'P01', 'P00', 'C01']
    if '--arms' in sys.argv:
        arms = sys.argv[sys.argv.index('--arms') + 1].split(',')
    res, out = {}, []
    missing, refute, fails = [], [], set()
    for a in arms:
        dd = os.path.join(ph, a)
        if not os.path.isdir(dd):
            out.append('%s: MISSING arm folder' % a)
            missing.append(a)
            continue
        try:
            res[a] = arm(dd)
        except Exception as e:
            out.append('%s: ERROR %r' % (a, e))
            missing.append('%s error' % a)
    for a in arms:
        if a not in res:
            continue
        r = res[a]
        out.append('== %s P=%s rows/client=%s U=%s N=%s binding=%s R=%s stats=%s trace=%s' % (
            a, r.get('P'), r.get('rows'), r.get('U'), r.get('N'), r.get('binding'), r.get('R'), r.get('stats'), r.get('trace')))
        for b, ok, t in r['bands']:
            out.append('  %s %s  %s' % (b, 'PASS' if ok else 'FAIL', t))
            if not ok:
                fails.add(b)
        for m in r['missing']:
            out.append('  MISSING %s' % m)
            missing.append('%s %s' % (a, m))
        refute += ['%s: %s' % (a, x) for x in r['refute']]
    pos = [res[a]['R'].get('F1') for a in ['P05', 'P025', 'P01'] if a in res and 'F1' in res[a].get('R', {})]
    if len(pos) == 3 and max(pos) - min(pos) <= A:
        refute.append('R_F1 flat across binding P: %s' % pos)
    if missing:
        verdict = 'Not confirmed (missing/NA: %s)' % '; '.join(missing)
    elif refute:
        verdict = 'Refuted (%s)' % '; '.join(refute)
    elif fails & {'C1', 'C2'}:
        verdict = 'Not confirmed (invalid run or limit not reached: %s)' % ','.join(sorted(fails))
    elif 'C7' in fails:
        verdict = 'Not confirmed (heap not explained by retained chunks)'
    elif fails:
        verdict = 'Not confirmed (bands failed: %s)' % ','.join(sorted(fails))
    else:
        verdict = 'Confirmed - caps (B3g row 1 with control rows 5 and 7)'
    out.append('FAILED BANDS: %s' % (','.join(sorted(fails)) or 'none'))
    out.append('VERDICT: ' + verdict)
    print('\n'.join(out))


if __name__ == '__main__':
    main()
