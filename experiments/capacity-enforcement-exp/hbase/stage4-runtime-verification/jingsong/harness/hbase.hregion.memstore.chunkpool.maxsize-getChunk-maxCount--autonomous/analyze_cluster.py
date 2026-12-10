#!/usr/bin/env python3
"""Order 66 cluster tier (B3 as amended A5-A9, 2026-12-09): frozen band check of one phase's arm folders.
Usage: analyze_cluster.py <phase-dir> [--arms P000,P005,P010,P020,P100]
Per arm folder (written by cluster-run.sh): conf/hbase-site.xml (P), master.log.copy (the standalone JVM's log),
marks.txt ('MARK <name> <epoch> <log line count>'), t-regions.txt ('REGION <encoded> <startkey>'),
heap-{B,L1,F1,L2,F2}.json (measure-lib live-heap with OnheapChunk instances), heap-mxbean.json (MemoryMXBean
HeapMemoryUsage, for the predicted N).
Definitions: U = 120 chunks per round (one 2 MiB chunk per region of t, each region gets 9-11 cells of ~130 B);
N = max count printed by 'Allocating data MemStoreChunkPool' (0 when the log says the data pool is not used);
R_x = live OnheapChunk instances in heap-x; T_x = live-heap Total; CH = 2,097,352 B per chunk (2 MiB byte[] + 200 B
of objects); A = 10 chunks (allowance: the 8 system stores of the standalone JVM that can hold a current chunk in an
active segment - hbase:meta info/table/rep_barrier, hbase:namespace info, master:store info/proc/rs/state - plus 2
for the snapshot segments of a system-region flush in progress at a reading);
binding = P > 0 and N < U. Resolutions: chunk counts exact; Total exact for live objects (forced full GC).
Bands (A8):
 C0 knob reached the limit: N == (int)((long)(max*0.4) * 0.9P / 2 MiB) +-1 (P>0); P=0: 'data poolSizePercentage
    is less than 0' line and no data pool
 C1 validity: t has 120 regions; in each round's flush window every one of the 120 regions logs a 'Finished flush';
    no region of t logs a 'Finished flush' outside the warm-up and round flush windows; no 'compaction requested=true'
 C2 positive control (usage passes every cap): R_L1, R_L2 in [U, U+A]
 C3 cap: R_F1, R_F2 in [min(N,U), min(N,U)+A]
 C4 no growth: R_F2 - R_F1 in [-A, A]
 C5 operand (P>0): 'data stats' line after each round flush: created Y <= N; Y == N when binding; else Y in [U, U+A]
 C6 disallow branch: TRACE 'The chunk pool is full. Reached maxCount= N' lines in each round's write window:
    >= 1, all with maxCount == N, when binding; 0 otherwise
 C7 real heap: (T_Fr - T_B) - (R_Fr - R_B)*CH in [-HEAP_LO, +HEAP_HI]
Verdict (B3g as amended A9): any missing/NA reading -> Not confirmed; R_F > N+A at a binding P, or Y > N, or
R_F2 > R_F1 + A, or R_F1 of the four P>0 arms within A of each other -> Refuted; else C1/C2 fail -> Not confirmed
(invalid run / limit not reached); else C7 fails -> Not confirmed (heap not explained by retained chunks); else any
other band fails (C0, C3 low side, C5, C6) -> Not confirmed; all pass at every arm -> Confirmed - caps.
"""
import json
import os
import re
import struct
import sys

MIB = 1048576
CHUNK = 2097152
CH = CHUNK + 200
U = 120
A = 10
HEAP_LO = 16 * MIB
HEAP_HI = 48 * MIB
ARMS = ['P000', 'P005', 'P010', 'P020', 'P100']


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
    if P is None:
        r['missing'].append('P')
        return r
    r['P'] = P
    logp = os.path.join(d, 'master.log.copy')
    log = open(logp, errors='replace').read().split('\n') if os.path.exists(logp) else []
    if len(log) < 10:
        r['missing'].append('master.log.copy')
        return r
    marks = {}
    if os.path.exists(os.path.join(d, 'marks.txt')):
        for ln in open(os.path.join(d, 'marks.txt')):
            f = ln.split()
            if len(f) == 4 and f[0] == 'MARK':
                marks[f[1]] = int(f[3])
    regions = set()
    if os.path.exists(os.path.join(d, 't-regions.txt')):
        for ln in open(os.path.join(d, 't-regions.txt')):
            f = ln.split()
            if len(f) >= 2 and f[0] == 'REGION' and re.fullmatch(r'[0-9a-f]{32}', f[1]):
                regions.add(f[1])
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
        mx = heap_max(load_json(os.path.join(d, 'heap-mxbean.json')))
        npred = None
        if mx is None:
            r['missing'].append('heap max')
        else:
            G = int(mx * f32(0.4))
            npred = int(G * f32(f32(1 - f32(0.1)) * f32(P)) / CHUNK)
        r['bands'].append(('C0', npred is not None and abs(N - npred) <= 1, 'N=%d predicted=%s (heap max %s)' % (N, npred, mx)))
    r['N'] = N
    binding = P > 0 and N < U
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

    def sl(a, b):
        if a not in marks or b not in marks:
            return None
        return (marks[a], marks[b])
    # C1: flush lines of t's regions by window
    fl = []
    for i, ln in enumerate(log):
        mm = re.search(r'Finished flush of .* for ([0-9a-f]{32}) in \d+ms', ln)
        if mm and mm.group(1) in regions:
            fl.append((i, mm.group(1), 'compaction requested=true' in ln))
    wins = {'warm': sl('flushstart-warm', 'warm-flush'), 'r1': sl('flushstart-r1', 'flush-r1'), 'r2': sl('flushstart-r2', 'flush-r2')}
    ok1 = len(regions) == U and all(w is not None for w in wins.values())
    per = {}
    outside = 0
    for i, enc, comp in fl:
        hit = None
        for name, w in wins.items():
            if w and w[0] <= i < w[1]:
                hit = name
        if hit is None:
            outside += 1
        else:
            per.setdefault(hit, set()).add(enc)
        if comp:
            ok1 = False
    for rr in ['r1', 'r2']:
        if per.get(rr, set()) != regions:
            ok1 = False
    if outside:
        ok1 = False
    r['bands'].append(('C1', ok1, 't regions=%d; flushed regions warm/r1/r2=%d/%d/%d; t flushes outside windows=%d; compaction requested=%d'
                       % (len(regions), len(per.get('warm', ())), len(per.get('r1', ())), len(per.get('r2', ())), outside, sum(1 for x in fl if x[2]))))
    for k in ['L1', 'L2']:
        if k in R:
            r['bands'].append(('C2', U <= R[k] <= U + A, 'R_%s=%d in [%d,%d]' % (k, R[k], U, U + A)))
    lo = min(N, U)
    hi = lo + A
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
    stats = {}
    for rr, (a, b) in {'r1': ('flush-r1', 'stats-r1'), 'r2': ('flush-r2', 'stats-r2')}.items():
        w = sl(a, b)
        y = None
        if w is not None:
            for ln in log[w[0]:w[1]]:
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
            ok = (Y == N) if binding else (Y <= N and U <= Y <= U + A)
            r['bands'].append(('C5', ok, '%s created=%d pool=%d reused=%d (N=%d)' % (rr, Y, y[1], y[3], N)))
            if Y > N:
                r['refute'].append('%s created %d > N %d' % (rr, Y, N))
    tr = {}
    for rr, (a, b) in {'r1': ('heap-B', 'flush-r1'), 'r2': ('heap-F1', 'flush-r2')}.items():
        w = sl(a, b)
        if w is None:
            r['missing'].append('marks for %s' % rr)
            continue
        ms = [int(x) for ln in log[w[0]:w[1]] for x in re.findall(r'The chunk pool is full\. Reached maxCount= (\d+)', ln)]
        tr[rr] = ms
        ok = (len(ms) >= 1 and all(x == N for x in ms)) if binding else len(ms) == 0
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
    arms = ARMS
    if '--arms' in sys.argv:
        arms = sys.argv[sys.argv.index('--arms') + 1].split(',')
    res, out = {}, []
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
        out.append('== %s P=%s U=%d N=%s binding=%s R=%s stats=%s trace=%s' % (
            a, r.get('P'), U, r.get('N'), r.get('binding'), r.get('R'), r.get('stats'), r.get('trace')))
        for b, ok, t in r['bands']:
            out.append('  %s %s  %s' % (b, 'PASS' if ok else 'FAIL', t))
            if not ok:
                fails.add(b)
        for m in r['missing']:
            out.append('  MISSING %s' % m)
            missing.append('%s %s' % (a, m))
        refute += ['%s: %s' % (a, x) for x in r['refute']]
    pos = [res[a]['R'].get('F1') for a in ['P005', 'P010', 'P020', 'P100'] if a in res and 'F1' in res[a].get('R', {})]
    if len(pos) == 4 and max(pos) - min(pos) <= A:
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
