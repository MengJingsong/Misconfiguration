#!/usr/bin/env python3
"""Order 65 cluster tier (B3 as amended A5-A8, 2026-12-08): frozen band check of one phase's arm folders.
Usage: analyze_cluster.py <phase-dir> [--arms P00,P01,P05,P10]
Per arm folder (written by cluster-run.sh): conf/hbase-site.xml (P), cluster-run.log (rows), rs.log.copy (RS log),
marks.txt ('MARK <name> <epoch> <RS-log line count>'), heap-{B,L1,F1,L2,F2}.json (measure-lib live-heap with
OnheapChunk instances), rs-heap-mxbean.json (RS MemoryMXBean HeapMemoryUsage, for the predicted N).
Definitions: U = ceil(rows / 1993) chunks per round (1052-B cells, 1993 per 2 MiB chunk); N = max count printed by
'Allocating data MemStoreChunkPool' (0 when the log says the data pool is not used); R_x = live OnheapChunk instances
in heap-x; T_x = live-heap Total; CH = 2,097,352 B per chunk (2 MiB byte[] + 200 B of objects); A = 6 chunks
(allowance: <= 4 system-region stores holding a current chunk + TestTable's active segment + 1 for U's rounding).
binding = P > 0 and N < U - 1.
Bands (A8):
 C0 knob reached the limit: N == (int)((long)(max*0.4) * 0.9P / 2 MiB) +-1 (P>0); P=0: 'data poolSizePercentage
    is less than 0' line and no data pool
 C1 validity: exactly 3 'Finished flush' lines of TestTable (warm-up, r1, r2) and each round flush dataSize ==
    rows*1052 +-0.5 %
 C2 positive control (usage passes every cap): R_L1, R_L2 in [U-1, U+A]
 C3 cap: R_F1, R_F2 in [min(N,U-1), min(N,U+1)+A]
 C4 no growth: R_F2 - R_F1 in [-A, A]
 C5 operand (P>0): 'data stats' line after each round flush: created Y <= N; Y == N when N < U-1; else Y in [U-1, U+1+A]
 C6 disallow branch: TRACE 'The chunk pool is full. Reached maxCount= N' lines in each round's write window:
    >= 1, all with maxCount == N, when N < U-1; 0 otherwise
 C7 real heap: (T_Fr - T_B) - (R_Fr - R_B)*CH in [-HEAP_LO, +HEAP_HI]
Verdict (B3g as amended A8): any missing/NA reading -> Not confirmed; R_F > N+A at a P with N < U-1, or Y > N, or
R_F2 > R_F1 + A, or R_F1 of the three P>0 arms within A of each other -> Refuted; else C1/C2 fail -> Not confirmed
(invalid run / limit not reached); else C7 fails -> Not confirmed (heap not explained by retained chunks); else any
other band fails (C0, C3 low side, C5, C6) -> Not confirmed; all pass at P00, P01, P05, P10 -> Confirmed - caps.
"""
import json
import math
import os
import re
import sys

MIB = 1048576
CHUNK = 2097152
CH = CHUNK + 200
CELLS_PER_CHUNK = 1993
CELL = 1052
A = 6
HEAP_LO = 16 * MIB
HEAP_HI = 48 * MIB


def f32(x):
    import struct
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
    s = json.dumps(j)
    m = re.search(r'max\W+(\d+)', s)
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
    U = math.ceil(rows / CELLS_PER_CHUNK)
    r['U'] = U
    logp = os.path.join(d, 'rs.log.copy')
    log = open(logp, errors='replace').read().split('\n') if os.path.exists(logp) else []
    if not log:
        r['missing'].append('rs.log.copy')
    marks = {}
    if os.path.exists(os.path.join(d, 'marks.txt')):
        for ln in open(os.path.join(d, 'marks.txt')):
            f = ln.split()
            if len(f) == 4 and f[0] == 'MARK':
                marks[f[1]] = int(f[3])
    # N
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
        if mx is None:
            r['missing'].append('heap max')
            npred = None
        else:
            G = int(mx * f32(0.4))
            npred = int(G * f32(f32(1 - f32(0.1)) * f32(P)) / CHUNK)
        r['bands'].append(('C0', npred is not None and abs(N - npred) <= 1, 'N=%d predicted=%s (heap max %s)' % (N, npred, mx)))
    r['N'] = N
    binding = P > 0 and N < U - 1   # P = 0: no pool, the check is never reached (fixed pre-freeze, instcheck)
    r['binding'] = binding
    # heap readings
    R, T = {}, {}
    for k in ['B', 'L1', 'F1', 'L2', 'F2']:
        j = load_json(os.path.join(d, 'heap-%s.json' % k))
        c = chunks_of(j)
        if c is None or not j or 'live_bytes' not in j:
            r['missing'].append('heap-%s' % k)
        else:
            R[k], T[k] = c, int(j['live_bytes'])
    r['R'], r['T'] = R, T
    # flush lines of TestTable
    enc = None
    for ln in log:
        mm = re.search(r'TestTable,,\d+\.([0-9a-f]{32})\.', ln)
        if mm:
            enc = mm.group(1)
            break
    fl = []
    if enc:
        for ln in log:
            mm = re.search(r'Finished flush of dataSize ~\S+ \S+/(\d+), heapSize ~\S+ \S+/(\d+), .* for ' + enc + r' in (\d+)ms', ln)
            if mm:
                fl.append((int(mm.group(1)), int(mm.group(2)), int(mm.group(3))))
    r['flushes'] = fl
    want = rows * CELL
    ok1 = len(fl) == 3 and all(abs(x[0] - want) <= 0.005 * want for x in fl[1:])
    r['bands'].append(('C1', ok1, 'TestTable %s finished flushes=%d dataSizes=%s (round want %d)' % (enc, len(fl), [x[0] for x in fl], want)))
    if 'L1' in R and 'L2' in R:
        for k in ['L1', 'L2']:
            r['bands'].append(('C2', U - 1 <= R[k] <= U + A, 'R_%s=%d in [%d,%d]' % (k, R[k], U - 1, U + A)))
    lo, hi = min(N, U - 1), min(N, U + 1) + A
    for k in ['F1', 'F2']:
        if k in R:
            r['bands'].append(('C3', lo <= R[k] <= hi, 'R_%s=%d in [%d,%d]' % (k, R[k], lo, hi)))
            if binding and R[k] > N + A:
                r['refute'].append('R_%s=%d > N+A=%d' % (k, R[k], N + A))
    if 'F1' in R and 'F2' in R:
        g = R['F2'] - R['F1']
        r['bands'].append(('C4', -A <= g <= A, 'R_F2-R_F1=%d' % g))
        if g > A:
            r['refute'].append('round-2 growth %d' % g)
    # stats lines and trace lines by RS-log slices
    def sl(a, b):
        if a not in marks or b not in marks:
            return None
        return log[marks[a]:marks[b]]
    stats = {}
    for rr, (a, b) in {'r1': ('flush-r1', 'stats-r1'), 'r2': ('flush-r2', 'stats-r2')}.items():
        s = sl(a, b)
        y = None
        if s is not None:
            for ln in s:
                mm = re.search(r'data stats \(chunk size=(\d+)\): current pool size=(\d+), created chunk count=(\d+), reused chunk count=(\d+)', ln)
                if mm:
                    y = tuple(int(x) for x in mm.groups())
        stats[rr] = y
    r['stats'] = stats
    if P > 0:
        for rr, y in stats.items():
            if y is None:
                r['missing'].append('stats %s' % rr)
                continue
            Y = y[2]
            if binding:
                ok = Y == N
            else:
                ok = Y <= N and U - 1 <= Y <= U + 1 + A
            r['bands'].append(('C5', ok, '%s created=%d pool=%d reused=%d (N=%d)' % (rr, Y, y[1], y[3], N)))
            if Y > N:
                r['refute'].append('%s created %d > N %d' % (rr, Y, N))
    tr = {}
    win = {'r1': ('heap-B', 'flush-r1'), 'r2': ('heap-F1', 'flush-r2')}
    for rr, (a, b) in win.items():
        s = sl(a, b)
        if s is None:
            r['missing'].append('marks for %s' % rr)
            continue
        ms = [int(x) for ln in s for x in re.findall(r'The chunk pool is full\. Reached maxCount= (\d+)', ln)]
        tr[rr] = ms
        if binding:
            ok = len(ms) >= 1 and all(x == N for x in ms)
        else:
            ok = len(ms) == 0
        r['bands'].append(('C6', ok, '%s pool-full lines=%d maxCounts=%s' % (rr, len(ms), sorted(set(ms)))))
    r['trace'] = {k: len(v) for k, v in tr.items()}
    for k in ['F1', 'F2']:
        if k in R and 'B' in R:
            res = (T[k] - T['B']) - (R[k] - R['B']) * CH
            r['bands'].append(('C7', -HEAP_LO <= res <= HEAP_HI, 'heap %s: dT=%.1f MiB dR=%d resid=%.1f MiB in [-%d,+%d]'
                               % (k, (T[k] - T['B']) / MIB, R[k] - R['B'], res / MIB, HEAP_LO // MIB, HEAP_HI // MIB)))
    return r


def main():
    ph = sys.argv[1]
    arms = ['P00', 'P01', 'P05', 'P10']
    if '--arms' in sys.argv:
        arms = sys.argv[sys.argv.index('--arms') + 1].split(',')
    res = {}
    out = []
    for a in arms:
        d = os.path.join(ph, a)
        if not os.path.isdir(d):
            out.append('%s: MISSING arm folder' % a)
            continue
        try:
            res[a] = arm(d)
        except Exception as e:
            out.append('%s: ERROR %r' % (a, e))
    missing, refute, fails = [], [], set()
    for a in arms:
        if a not in res:
            missing.append(a)
            continue
        r = res[a]
        out.append('== %s P=%s rows=%s U=%s N=%s binding=%s R=%s stats=%s trace=%s' % (
            a, r.get('P'), r.get('rows'), r.get('U'), r.get('N'), r.get('binding'), r.get('R'), r.get('stats'), r.get('trace')))
        for b, ok, t in r['bands']:
            out.append('  %s %s  %s' % (b, 'PASS' if ok else 'FAIL', t))
            if not ok:
                fails.add(b)
        for m in r['missing']:
            out.append('  MISSING %s' % m)
            missing.append('%s %s' % (a, m))
        refute += ['%s: %s' % (a, x) for x in r['refute']]
    pos = [res[a]['R'].get('F1') for a in ['P01', 'P05', 'P10'] if a in res and 'F1' in res[a].get('R', {})]
    if len(pos) == 3 and max(pos) - min(pos) <= A:
        refute.append('R_F1 flat across P>0: %s' % pos)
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
