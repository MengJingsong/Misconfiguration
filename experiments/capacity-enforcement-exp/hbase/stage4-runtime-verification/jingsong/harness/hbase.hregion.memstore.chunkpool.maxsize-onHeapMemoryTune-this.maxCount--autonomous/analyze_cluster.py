#!/usr/bin/env python3
"""Order 68 cluster tier (B3 as amended A7-A9, 2026-12-10): frozen band check of one phase's arm folders.
Usage: analyze_cluster.py <phase-dir> [--arms P000,P010,P025,P050,P100]
Per arm folder (cluster-run.sh): conf/hbase-site.xml (P), cluster-run.log (rows), rs.log.copy, marks.txt
('MARK <name> <epoch> <RS-log line count>'), heap-{B,LA,FA,T1,LC,FC,T2,T3,LE,FE}.json (measure-lib live-heap with
OnheapChunk instances), rs-heap-mxbean.json (RS heap max).
Definitions (A7): U = ceil(rows/1993) TestTable chunks per round; S = 3 system-store chunks taken at start; W = 11
warm-up chunks; N0, N1 = predicted data-pool maxCount at memstore 0.25 / 0.45 of the RS heap max (caps.py, Java
float semantics); sim = poolsim.cluster_arm(P, N0, N1, U) (exact pool model); R_x = live OnheapChunk instances;
T_x = live-heap Total; CH = 2,097,352 B per chunk; A = 6 chunks (system stores moving chunks + rounding).
Bands (A8):
 C0 knob/limit: P>0: 'Allocating data MemStoreChunkPool ... max count N' with N == N0 +-1; in tune window up1:
    'data max count for chunks increased from N0 to N1' (N1 predicted +-1); down: 'decreased from N1 to N0'; up2:
    'increased from N0 to N1'. P=0: the 'data poolSizePercentage is less than 0' line and no 'data max count' line.
    Every P: one 'and memstore heap size to G' line in each tune window (G = g1, g0, g1 predicted).
 C1 validity: exactly 4 'Finished flush' lines of TestTable (warm-up, A, C, E); rounds' dataSize == rows*1052 +-0.5 %
 C2 positive control (usage passes every cap): R_LA, R_LC, R_LE within sim +-A
 C3 kept chunks: R_B, R_FA, R_T1, R_FC, R_T2, R_T3, R_FE within sim +-A
 C4 disallow branch: TRACE 'The chunk pool is full. Reached maxCount= X' lines per round window (A: heap-B..flush-A,
    C: heap-T1..flush-C, E: heap-T3..flush-E): count within [max(0, sim_od - A), sim_od + A], every X == the round's
    maxCount (A: N0, C and E: N1); P=0: 0 lines
 C5 real heap at B-relative points FA, T1, FC, T2, T3, FE: (T_x - T_B) - (R_x - R_B)*CH in [-16 MiB, +48 MiB]
Verdict (B3g as amended A9), first match wins:
 1 any missing/NA reading -> Not confirmed
 2 a tune window without its 'memstore heap size to' line -> Not confirmed (tuner did not run, runbook)
 3 main claim refuted -> Refuted: P>0 and no 'increased' line in window up1 (line 444 not reached); or where
   sim_FC - sim_FA > 2A, R_FC <= R_FA + A (raised cap not honoured); or R_FA > N0 + A, R_FC > N1 + A or R_FE > N1 + A
   (overshoot); or R_FA of P010, P025, P050 within A of each other (key does not govern)
 4 secondary clause refuted -> Refuted (secondary clause): where sim leaked at T2 > 2A, R_T2 < R_FC - A (the decrease
   freed chunks); or where sim_od_E > sim_od_C + 2A and the TRACE instrument passes C4 in rounds A and C,
   od_E < sim_od_E - A (the pool queue regrew)
 5 C1 or C2 fails -> Not confirmed (invalid run / limit not reached)
 6 C5 fails -> Not confirmed (heap not explained by kept chunks)
 7 any other band fails -> Not confirmed
 8 all pass -> Confirmed - caps
Recorded only: stats lines, VERIF-TUNER lines, index pool lines, loaded-point heap, heap-occupancy alarm lines.
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import caps as capsmod  # noqa: E402
import poolsim  # noqa: E402

MIB = 1048576
CHUNK = 2097152
CH = CHUNK + 200
CELLS_PER_CHUNK = 1993
CELL = 1052
A = 6
HEAP_LO = 16 * MIB
HEAP_HI = 48 * MIB
POINTS = ['B', 'LA', 'FA', 'T1', 'LC', 'FC', 'T2', 'T3', 'LE', 'FE']
KEPT = ['B', 'FA', 'T1', 'FC', 'T2', 'T3', 'FE']
LOADED = ['LA', 'LC', 'LE']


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
    r = {'dir': d, 'missing': [], 'bands': [], 'refute': [], 'sec': [], 'notune': []}
    site = open(os.path.join(d, 'conf', 'hbase-site.xml')).read()
    m = re.search(r'chunkpool\.maxsize</name><value>([0-9.]+)<', site)
    P = float(m.group(1)) if m else None
    m = re.search(r'rows=(\d+)', open(os.path.join(d, 'cluster-run.log')).readline())
    rows = int(m.group(1)) if m else None
    if P is None or rows is None:
        r['missing'].append('P or rows')
        return r
    U = math.ceil(rows / CELLS_PER_CHUNK)
    r.update(P=P, rows=rows, U=U)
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

    def sl(a, b):
        if a not in marks or b not in marks:
            r['missing'].append('marks %s..%s' % (a, b))
            return []
        return log[marks[a]:marks[b]]
    mx = heap_max(load_json(os.path.join(d, 'rs-heap-mxbean.json')))
    if mx is None:
        r['missing'].append('heap max')
        return r
    g0, g1, n0, n1 = capsmod.caps(mx, P) if P > 0 else (*capsmod.caps(mx, 0.1)[:2], 0, 0)
    r.update(N0=n0, N1=n1, heapmax=mx)
    # C0 pool line
    N, nopool = None, False
    for ln in log:
        mm = re.search(r'Allocating data MemStoreChunkPool with chunk size \S+ \S+, max count (\d+), initial count', ln)
        if mm:
            N = int(mm.group(1))
        if 'data poolSizePercentage is less than 0' in ln:
            nopool = True
    if P == 0.0:
        anymc = any('data max count for chunks' in ln for ln in log)
        r['bands'].append(('C0', nopool and N is None and not anymc,
                           'P=0: no-pool line %s, data pool line %s, data max-count lines %s' % (nopool, N, anymc)))
    else:
        if N is None:
            r['missing'].append('pool line')
        else:
            r['bands'].append(('C0', abs(N - n0) <= 1, 'start N=%d predicted N0=%d (heap max %d)' % (N, n0, mx)))
    # tune windows
    tunes = {}
    for name, frm, to, g in (('up1', n0, n1, g1), ('down', n1, n0, g0), ('up2', n0, n1, g1)):
        s = sl('tune-%s-written' % name, 'tune-%s-applied' % name)
        gs = [int(x) for ln in s for x in re.findall(r'and memstore heap size to (\d+)', ln)]
        mcl = [(x[0], int(x[1]), int(x[2])) for ln in s
               for x in re.findall(r'data max count for chunks (increased|decreased) from (\d+) to (\d+)', ln)]
        tunes[name] = (gs, mcl)
        if not gs:
            r['notune'].append(name)
        r['bands'].append(('C0', len(gs) == 1 and abs(gs[0] - g) <= 256, 'tune %s: memstore heap size lines %s (predicted %d)' % (name, gs, g)))
        if P > 0:
            kind = 'decreased' if name == 'down' else 'increased'
            ok = len(mcl) == 1 and mcl[0][0] == kind and abs(mcl[0][1] - frm) <= 1 and abs(mcl[0][2] - to) <= 1
            r['bands'].append(('C0', ok, 'tune %s: data max count lines %s (predicted %s %d -> %d)' % (name, mcl, kind, frm, to)))
            if name == 'up1' and gs and not any(x[0] == 'increased' for x in mcl):
                r['refute'].append('tune applied but no increased line (line 444 not reached)')
        else:
            r['bands'].append(('C0', len(mcl) == 0, 'tune %s: data max count lines %s (none expected, no pool)' % (name, mcl)))
    r['tunes'] = tunes
    # heap readings
    R, T = {}, {}
    for k in POINTS:
        j = load_json(os.path.join(d, 'heap-%s.json' % k))
        c = chunks_of(j)
        if c is None or not j or 'live_bytes' not in j:
            r['missing'].append('heap-%s' % k)
        else:
            R[k], T[k] = c, int(j['live_bytes'])
    r['R'], r['T'] = R, T
    sim, od = poolsim.cluster_arm(P, n0, n1, U)
    r['sim'] = {k: sim[k]['mapped'] for k in POINTS}
    r['sim_od'] = od
    # C1 flushes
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
                fl.append(int(mm.group(1)))
    want = rows * CELL
    r['bands'].append(('C1', len(fl) == 4 and all(abs(x - want) <= 0.005 * want for x in fl[1:]),
                       'TestTable %s finished flushes=%d dataSizes=%s (round want %d)' % (enc, len(fl), fl, want)))
    for k in LOADED + KEPT:
        if k in R:
            b = 'C2' if k in LOADED else 'C3'
            r['bands'].append((b, abs(R[k] - sim[k]['mapped']) <= A, 'R_%s=%d sim=%d +-%d' % (k, R[k], sim[k]['mapped'], A)))
    # C4 trace lines
    tr = {}
    for rnd, (a, b, mc) in {'A': ('heap-B', 'flush-A', n0), 'C': ('heap-T1', 'flush-C', n1), 'E': ('heap-T3', 'flush-E', n1)}.items():
        ms = [int(x) for ln in sl(a, b) for x in re.findall(r'The chunk pool is full\. Reached maxCount= (\d+)', ln)]
        tr[rnd] = len(ms)
        if P == 0.0:
            ok = len(ms) == 0
        else:
            ok = max(0, od[rnd] - A) <= len(ms) <= od[rnd] + A and all(abs(x - mc) <= 1 for x in ms)
        r['bands'].append(('C4', ok, 'round %s pool-full lines=%d sim=%d maxCounts=%s (want %d)' % (rnd, len(ms), od[rnd] if P > 0 else 0, sorted(set(ms)), mc)))
    r['trace'] = tr
    # C5 heap
    for k in ['FA', 'T1', 'FC', 'T2', 'T3', 'FE']:
        if k in R and 'B' in R:
            res = (T[k] - T['B']) - (R[k] - R['B']) * CH
            r['bands'].append(('C5', -HEAP_LO <= res <= HEAP_HI, 'heap %s: dT=%.1f MiB dR=%d resid=%.1f MiB in [-%d,+%d]'
                               % (k, (T[k] - T['B']) / MIB, R[k] - R['B'], res / MIB, HEAP_LO // MIB, HEAP_HI // MIB)))
    # refutation rows
    if P > 0 and all(k in R for k in KEPT):
        if sim['FC']['mapped'] - sim['FA']['mapped'] > 2 * A and R['FC'] <= R['FA'] + A:
            r['refute'].append('R_FC=%d <= R_FA+A=%d (raised cap not honoured)' % (R['FC'], R['FA'] + A))
        for k, n in (('FA', n0), ('FC', n1), ('FE', n1)):
            if R[k] > n + A:
                r['refute'].append('R_%s=%d > maxCount+A=%d (overshoot)' % (k, R[k], n + A))
        if sim['T2']['leaked'] > 2 * A and R['T2'] < R['FC'] - A:
            r['sec'].append('R_T2=%d < R_FC-A=%d (decrease freed chunks)' % (R['T2'], R['FC'] - A))
        c4ok = {t.split()[1]: ok for b, ok, t in r['bands'] if b == 'C4'}
        if od['E'] > od['C'] + 2 * A and c4ok.get('A') and c4ok.get('C') and tr.get('E', 0) < od['E'] - A:
            r['sec'].append('E pool-full lines %d < sim %d - A (pool queue regrew)' % (tr.get('E', 0), od['E']))
    return r


def main():
    ph = sys.argv[1]
    arms = ['P000', 'P010', 'P025', 'P050', 'P100']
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
    missing, refute, sec, notune, fails = [], [], [], [], set()
    for a in arms:
        if a not in res:
            missing.append(a)
            continue
        r = res[a]
        out.append('== %s P=%s rows=%s U=%s N0=%s N1=%s' % (a, r.get('P'), r.get('rows'), r.get('U'), r.get('N0'), r.get('N1')))
        out.append('   R=%s' % r.get('R'))
        out.append('   sim=%s sim_od=%s trace=%s' % (r.get('sim'), r.get('sim_od'), r.get('trace')))
        for b, ok, t in r['bands']:
            out.append('  %s %s  %s' % (b, 'PASS' if ok else 'FAIL', t))
            if not ok:
                fails.add(b)
        for m in r['missing']:
            out.append('  MISSING %s' % m)
            missing.append('%s %s' % (a, m))
        notune += ['%s %s' % (a, x) for x in r['notune']]
        refute += ['%s: %s' % (a, x) for x in r['refute']]
        sec += ['%s: %s' % (a, x) for x in r['sec']]
    fa = [res[a]['R'].get('FA') for a in ['P010', 'P025', 'P050'] if a in res and 'FA' in res[a].get('R', {})]
    if len(fa) == 3 and max(fa) - min(fa) <= A:
        refute.append('R_FA flat across P010/P025/P050: %s' % fa)
    out.append('FAILED BANDS: %s' % (','.join(sorted(fails)) or 'none'))
    if missing:
        verdict = 'Not confirmed (missing/NA: %s)' % '; '.join(missing)
    elif notune:
        verdict = 'Not confirmed (tuner did not run: %s)' % '; '.join(notune)
    elif refute:
        verdict = 'Refuted (main claim: %s)' % '; '.join(refute)
    elif sec:
        verdict = 'Refuted (secondary clause: %s) - main claim holds, effect caps' % '; '.join(sec)
    elif fails & {'C1', 'C2'}:
        verdict = 'Not confirmed (invalid run or limit not reached: %s)' % ','.join(sorted(fails))
    elif 'C5' in fails:
        verdict = 'Not confirmed (heap not explained by kept chunks)'
    elif fails:
        verdict = 'Not confirmed (bands failed: %s)' % ','.join(sorted(fails))
    else:
        verdict = 'Confirmed - caps (B3g rows 1 and 8 with control row 9)'
    out.append('VERDICT: ' + verdict)
    print('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
