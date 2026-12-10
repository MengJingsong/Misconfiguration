#!/usr/bin/env python3
"""Order 70, cluster tier (B3f/B3g as amended A8/A9, 2026-12-10): frozen band check.
Usage: analyze_cluster.py <cluster phase dir containing arm dirs A, T30, T20, T10, C>
Per arm dir: cluster-run.log (header 'maxsize=<P> stepdown=<F|none>'), marks.txt, rs.log.copy, heap-S0/S1/S2.json.
Notation: R_x = live OnheapChunk instances at reading x (measure-lib live-heap), T_x = live-heap Total bytes;
M0 = data pool max count the RegionServer logged at start ('Allocating data MemStoreChunkPool ... max count M0,
initial count I'); k = the count in the RS line 'data max count for chunks decreased from M0 to k'; Y = memstore heap
size in 'Setting block cache heap size to X and memstore heap size to Y'; A = 10 chunks (allowance for chunks held by
active memstores of system tables, traced in A7); MiB = 1,048,576; chunk = 2,097,152 B.
Bands:
  C1 (every arm, validity): pool line present with initial count == M0; 'index poolSizePercentage is less than 0'
     line; 'HeapMemoryManager: Starting, tuneOn=true'; heap-S0/S1/S2 parse with an OnheapChunk count and a Total.
  C2 (stepdown arms): exactly one 'decreased from M0 to k' line, after MARK trigger; one 'Setting block cache heap
     size' line; |k - int(Y * maxsize / 2097152)| <= 1; no 'increased' line.  (A and C arms: no 'max count for
     chunks' line at all.)
  C3 (stepdown arms, pool full before the trim): R_S0 in [M0, M0 + A].
  C4 (stepdown arms, claim): R_S1 >= M0 - A.
  C5 (stepdown arms, claim persists through a load + flush): R_S2 in [M0 - A, M0 + A].
  C6 (stepdown arms, heap): T_S1 - T_S0 in [-(2A + 32), +(2A + 32)] MiB = [-52, +52] MiB.
  C7 (stepdown arms, the check fired): the first 'data stats' line after MARK tuned shows
     'current pool size' <= k and 'created chunk count' == M0.
  C8 (arm A, no tune): R_S0, R_S1, R_S2 in [M0 - A, M0 + A]; T_S1 - T_S0 in [-52, +52] MiB.
  C9 (arm C, positive control): R_S0, R_S1, R_S2 in [M_C - A, M_C + A] (M_C = arm C's logged max count) and
     T_S1(A) - T_S1(C) >= 0.8 * (M0_A - M_C) * 2 MiB.
Verdict (B3g as amended A9):
  Confirmed - does not cap: every band of every arm passes.
  Refuted - caps: C1 and C2 pass in every stepdown arm, C9 passes, and in every stepdown arm R_S1 <= k + 2A and
     T_S1 - T_S0 <= -0.8 * (M0 - k - 2A) * 2 MiB.
  Not confirmed: anything else (a missing arm/file/line, an NA reading, a control failing, a partial drop).
"""
import json
import os
import re
import sys

MIB = 1048576
CHUNK = 2097152
AL = 10
HW = (2 * AL + 32) * MIB
CLS = 'org.apache.hadoop.hbase.regionserver.OnheapChunk'


def heap(d, x):
    try:
        j = json.load(open(os.path.join(d, 'heap-%s.json' % x)))
        return int(j['classes'][CLS]['instances']), int(j['live_bytes'])
    except Exception:
        return None, None


def marks(d):
    m = {}
    try:
        for line in open(os.path.join(d, 'marks.txt')):
            f = line.split()
            if len(f) == 4 and f[0] == 'MARK':
                m[f[1]] = int(f[3])
    except OSError:
        pass
    return m


def arm(d):
    r = {'dir': d}
    try:
        head = open(os.path.join(d, 'cluster-run.log')).readline()
    except OSError:
        return None
    mo = re.search(r'maxsize=(\S+) stepdown=(\S+)', head)
    if not mo:
        return None
    r['P'] = float(mo.group(1))
    r['F'] = mo.group(2)
    try:
        lines = open(os.path.join(d, 'rs.log.copy'), errors='replace').read().split('\n')
    except OSError:
        lines = []
    r['lines'] = lines
    r['marks'] = marks(d)
    pool = [re.search(r'Allocating data MemStoreChunkPool with chunk size .*, max count (\d+), initial count (\d+)', l)
            for l in lines]
    pool = [p for p in pool if p]
    r['M0'] = int(pool[0].group(1)) if pool else None
    r['I0'] = int(pool[0].group(2)) if pool else None
    r['indexoff'] = any('index poolSizePercentage is less than 0' in l for l in lines)
    r['tuneon'] = any('HeapMemoryManager: Starting, tuneOn=true' in l for l in lines)
    r['dec'] = [(i, int(a), int(b)) for i, l in enumerate(lines, 1)
                for a, b in re.findall(r'data max count for chunks decreased from (\d+) to (\d+)', l)]
    r['inc'] = [i for i, l in enumerate(lines, 1) if 'max count for chunks increased' in l]
    r['set'] = [(i, int(a), int(b)) for i, l in enumerate(lines, 1)
                for a, b in re.findall(r'Setting block cache heap size to (\d+) and memstore heap size to (\d+)', l)]
    r['stats'] = [(i, int(a), int(b)) for i, l in enumerate(lines, 1)
                  for a, b in re.findall(r'data stats \(chunk size=\d+\): current pool size=(\d+), created chunk count=(\d+)', l)]
    for x in ('S0', 'S1', 'S2'):
        r['R' + x], r['T' + x] = heap(d, x)
    return r


def inr(v, lo, hi):
    return v is not None and lo <= v <= hi


def main():
    base = sys.argv[1]
    arms = {}
    for name in ('A', 'T30', 'T20', 'T10', 'C'):
        p = os.path.join(base, name)
        arms[name] = arm(p) if os.path.isdir(p) else None
    res = []

    def band(b, a, ok, note):
        res.append((b, a, bool(ok), note))

    refute = True
    for name, r in arms.items():
        if r is None:
            band('MISSING', name, False, 'arm dir or cluster-run.log header missing')
            refute = False
            continue
        M0 = r['M0']
        c1 = (M0 is not None and r['I0'] == M0 and r['indexoff'] and r['tuneon']
              and all(r[k] is not None for k in ('RS0', 'RS1', 'RS2', 'TS0', 'TS1', 'TS2')))
        band('C1', name, c1, 'M0=%s I0=%s indexoff=%s tuneOn=%s R=%s/%s/%s T=%s/%s/%s MiB' % (
            M0, r['I0'], r['indexoff'], r['tuneon'], r['RS0'], r['RS1'], r['RS2'],
            *[None if r[k] is None else round(r[k] / MIB, 1) for k in ('TS0', 'TS1', 'TS2')]))
        dT = None if (r['TS1'] is None or r['TS0'] is None) else r['TS1'] - r['TS0']
        if r['F'] != 'none':
            trig = r['marks'].get('trigger')
            k = r['dec'][0][2] if len(r['dec']) == 1 else None
            Y = r['set'][0][2] if len(r['set']) == 1 else None
            c2 = (len(r['dec']) == 1 and trig is not None and r['dec'][0][0] > trig and r['dec'][0][1] == M0
                  and Y is not None and abs(k - int(Y * r['P'] / CHUNK)) <= 1 and not r['inc'])
            band('C2', name, c2, 'dec=%s set=%s trigger@%s k_from_Y=%s' % (
                r['dec'], r['set'], trig, None if Y is None else int(Y * r['P'] / CHUNK)))
            band('C3', name, M0 is not None and inr(r['RS0'], M0, M0 + AL), 'R_S0=%s want [%s,%s]' % (
                r['RS0'], M0, None if M0 is None else M0 + AL))
            band('C4', name, M0 is not None and r['RS1'] is not None and r['RS1'] >= M0 - AL,
                 'R_S1=%s want >= %s (refute-if <= k+2A = %s)' % (
                     r['RS1'], None if M0 is None else M0 - AL, None if k is None else k + 2 * AL))
            band('C5', name, M0 is not None and inr(r['RS2'], M0 - AL, M0 + AL), 'R_S2=%s want [%s,%s]' % (
                r['RS2'], None if M0 is None else M0 - AL, None if M0 is None else M0 + AL))
            band('C6', name, inr(dT, -HW, HW), 'T_S1-T_S0=%s MiB want +-52' % (
                None if dT is None else round(dT / MIB, 2)))
            tuned = r['marks'].get('tuned')
            post = [s for s in r['stats'] if tuned is not None and s[0] > tuned]
            c7 = bool(post) and k is not None and post[0][1] <= k and post[0][2] == M0
            band('C7', name, c7, 'first stats after tune: %s (pool size, created) want <= %s, == %s' % (
                post[0][1:] if post else None, k, M0))
            if not (c1 and c2 and r['RS1'] is not None and k is not None and r['RS1'] <= k + 2 * AL
                    and dT is not None and dT <= -0.8 * (M0 - k - 2 * AL) * CHUNK):
                refute = False
        else:
            band('C2', name, not r['dec'] and not r['inc'], 'no tune expected; dec=%s inc=%s' % (r['dec'], r['inc']))
            if name == 'A':
                ok = (M0 is not None and all(inr(r[x], M0 - AL, M0 + AL) for x in ('RS0', 'RS1', 'RS2'))
                      and inr(dT, -HW, HW))
                band('C8', name, ok, 'R=%s/%s/%s want [%s,%s]; T_S1-T_S0=%s MiB' % (
                    r['RS0'], r['RS1'], r['RS2'], None if M0 is None else M0 - AL,
                    None if M0 is None else M0 + AL, None if dT is None else round(dT / MIB, 2)))
    a, c = arms.get('A'), arms.get('C')
    if c is not None:
        MC = c['M0']
        ok1 = MC is not None and all(inr(c[x], MC - AL, MC + AL) for x in ('RS0', 'RS1', 'RS2'))
        diff = None
        ok2 = False
        if a is not None and a['TS1'] is not None and c['TS1'] is not None and a['M0'] is not None and MC is not None:
            diff = a['TS1'] - c['TS1']
            ok2 = diff >= 0.8 * (a['M0'] - MC) * CHUNK
        band('C9', 'C', ok1 and ok2, 'M_C=%s R=%s/%s/%s; T_S1(A)-T_S1(C)=%s MiB want >= %s' % (
            MC, c['RS0'], c['RS1'], c['RS2'], None if diff is None else round(diff / MIB, 1),
            None if (a is None or a['M0'] is None or MC is None) else round(0.8 * (a['M0'] - MC) * 2, 1)))
        if not (ok1 and ok2):
            refute = False
    else:
        band('C9', 'C', False, 'arm C missing')
        refute = False
    for b, n, ok, note in res:
        print('%-7s %-4s %s  %s' % (b, n, 'PASS' if ok else 'FAIL', note))
    # recorded only: pre-trigger stats line (c = M0 - pool size), LBQ$Node deltas
    for name, r in arms.items():
        if r is None:
            continue
        pre = r['marks'].get('stats-pre')
        st = [s for s in r['stats'] if pre is not None and s[0] <= pre]
        print('RECORDED %-4s stats lines=%s last-before-S0=%s' % (name, [s[1:] for s in r['stats']], st[-1][1:] if st else None))
    failed = sorted({b for b, _, ok, _ in res if not ok})
    stepdown = [n for n, r in arms.items() if r is not None and r['F'] != 'none']
    if not failed:
        print('VERDICT: Confirmed - does not cap')
    elif refute and stepdown:
        print('VERDICT: Refuted - caps (bands failed: %s)' % ','.join(failed))
    else:
        print('VERDICT: Not confirmed (bands failed: %s)' % ','.join(failed))


if __name__ == '__main__':
    main()
