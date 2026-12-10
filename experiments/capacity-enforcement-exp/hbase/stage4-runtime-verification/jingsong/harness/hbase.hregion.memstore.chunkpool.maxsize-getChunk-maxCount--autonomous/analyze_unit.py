#!/usr/bin/env python3
"""Order 66 unit tier (B2 as amended A1-A4, 2026-12-09): frozen band check of the probe's CAP and MSLAB lines.
Usage: analyze_unit.py <readings.txt>
m(p) = 0/16/32/64 for p = 0.0/0.25/0.5/1.0 (ChunkCreator.java:95-97, 482: (int)(64 MiB x (1-0) x p / 1 MiB)),
e = min(N, m). MiB = 1048576. Instrument resolution: chunk counts exact (live histogram); Total bytes exact for live
objects after GC (TLAB-free), per chunk 1 MiB + ~230 B of objects.
 U0 maxCount == m on every line of the arm
 U1 created == e at loaded-r1, flushed-r1, loaded-r2, flushed-r2 (never above m, no growth in round 2)
 U2 loaded-r1/-r2: fromPool == e and held == N (N - e chunks made on demand: the disallow branch)
 U3 flushed-r1/-r2: mapped == e, poolSize == e, live OnheapChunk delta in [e, e+1]
 U4 flushed-r1/-r2: live-heap Total delta in [e*MiB - 2 MiB, e*MiB + 2 MiB]
 U5 loaded-r1/-r2 (positive control): live OnheapChunk delta in [N, N+1], Total delta in [N*MiB - 2 MiB, N*MiB + 4 MiB]
 U6 no growth: flushed-r2 chunks - flushed-r1 chunks in [-1, 1]
 M1 MSLAB live (control): maxCount 16, created == 16, mapped == N, chunks in [N, N+1], nullCopies == 0
 M2 MSLAB closed: created == 16, poolSize == 16, mapped == 16, chunks in [16, 17]
 M3 MSLAB closed: Total delta in [16 MiB - 2 MiB, 16 MiB + 2 MiB]
Verdict (B2g as amended A4): any missing/malformed/NA reading -> Not confirmed; created > m, or flushed mapped > e, or
flushed chunks > e+1, or round-2 growth > 1, or MSLAB created > 16 or closed chunks > 17 -> Refuted; else U5 or M1
fails -> Not confirmed (limit not reached); else U4 or M3 fails -> Not confirmed (retained heap not explained by the
pool); else any other band fails -> Not confirmed; all pass -> Confirmed - caps.
"""
import re
import sys

MIB = 1048576
M = {'P000': (0.0, 0), 'P025': (0.25, 16), 'P050': (0.5, 32), 'P100': (1.0, 64)}
STAGES = ['loaded-r1', 'flushed-r1', 'loaded-r2', 'flushed-r2']
FIELDS = ['maxCount', 'created', 'fromPool', 'held', 'mapped', 'poolSize', 'chunks', 'totalDelta', 'N']
MFIELDS = {'live': ['maxCount', 'created', 'mapped', 'poolSize', 'labs', 'nullCopies', 'chunks', 'totalDelta'],
           'closed': ['maxCount', 'created', 'mapped', 'poolSize', 'chunks', 'totalDelta']}


def parse(path):
    rows, mrows, bad = {}, {}, []
    for ln in open(path, errors='replace'):
        ln = ln.rstrip('\n')
        if ln.startswith('CAP '):
            kv = dict(re.findall(r'(\w+)=(\S+)', ln))
            try:
                rows[(kv['arm'], kv['stage'])] = {f: int(kv[f]) for f in FIELDS}
            except (KeyError, ValueError):
                bad.append(ln)
        elif ln.startswith('MSLAB '):
            kv = dict(re.findall(r'(\w+)=(\S+)', ln))
            try:
                st = kv['stage']
                mrows[st] = {f: int(kv[f]) for f in MFIELDS[st]}
            except (KeyError, ValueError):
                bad.append(ln)
    return rows, mrows, bad


def main():
    rows, mrows, bad = parse(sys.argv[1])
    out, fails, refute, missing = [], [], [], []
    if bad:
        missing.append('malformed line(s): %d' % len(bad))
    for arm in M:
        for st in STAGES:
            if (arm, st) not in rows:
                missing.append('%s %s missing' % (arm, st))
    for st in MFIELDS:
        if st not in mrows:
            missing.append('MSLAB %s missing' % st)
    if missing:
        out.append('MISSING/MALFORMED: ' + '; '.join(missing))
        out.append('VERDICT: Not confirmed (missing or malformed readings)')
        print('\n'.join(out))
        return 0
    N = rows[('P000', 'loaded-r1')]['N']
    out.append('N=%d' % N)

    def band(name, arm, st, ok, text):
        out.append('%-3s %-5s %-10s %s  %s' % (name, arm, st, 'PASS' if ok else 'FAIL', text))
        if not ok:
            fails.append(name)

    for arm, (p, m) in M.items():
        e = min(N, m)
        for st in STAGES:
            v = rows[(arm, st)]
            band('U0', arm, st, v['maxCount'] == m, 'maxCount=%d (m=%d)' % (v['maxCount'], m))
            band('U1', arm, st, v['created'] == e, 'created=%d (e=%d)' % (v['created'], e))
            if v['created'] > m:
                refute.append('%s %s created %d > maxCount %d' % (arm, st, v['created'], m))
            if st.startswith('loaded'):
                band('U2', arm, st, v['fromPool'] == e and v['held'] == N,
                     'fromPool=%d held=%d onDemand=%d (e=%d N=%d)' % (v['fromPool'], v['held'], v['held'] - v['fromPool'], e, N))
                band('U5', arm, st, N <= v['chunks'] <= N + 1 and N * MIB - 2 * MIB <= v['totalDelta'] <= N * MIB + 4 * MIB,
                     'chunks=%d in [%d,%d]; totalDelta=%.3f MiB in [%d,%d]' % (v['chunks'], N, N + 1, v['totalDelta'] / MIB, N - 2, N + 4))
            else:
                band('U3', arm, st, v['mapped'] == e and v['poolSize'] == e and e <= v['chunks'] <= e + 1,
                     'mapped=%d poolSize=%d chunks=%d (e=%d, chunks in [%d,%d])' % (v['mapped'], v['poolSize'], v['chunks'], e, e, e + 1))
                band('U4', arm, st, e * MIB - 2 * MIB <= v['totalDelta'] <= e * MIB + 2 * MIB,
                     'totalDelta=%.3f MiB in [%d,%d]' % (v['totalDelta'] / MIB, e - 2, e + 2))
                if v['mapped'] > e or v['chunks'] > e + 1:
                    refute.append('%s %s retained mapped=%d chunks=%d > e=%d' % (arm, st, v['mapped'], v['chunks'], e))
        g = rows[(arm, 'flushed-r2')]['chunks'] - rows[(arm, 'flushed-r1')]['chunks']
        band('U6', arm, 'r2-r1', -1 <= g <= 1, 'flushed chunks r2-r1=%d' % g)
        if g > 1:
            refute.append('%s retention grew in round 2 by %d' % (arm, g))
    lv, cl = mrows['live'], mrows['closed']
    band('M1', 'MSLAB', 'live', lv['maxCount'] == 16 and lv['created'] == 16 and lv['mapped'] == N
         and N <= lv['chunks'] <= N + 1 and lv['nullCopies'] == 0,
         'maxCount=%d created=%d mapped=%d chunks=%d nullCopies=%d (want 16,16,%d,[%d,%d],0)'
         % (lv['maxCount'], lv['created'], lv['mapped'], lv['chunks'], lv['nullCopies'], N, N, N + 1))
    band('M2', 'MSLAB', 'closed', cl['created'] == 16 and cl['poolSize'] == 16 and cl['mapped'] == 16 and 16 <= cl['chunks'] <= 17,
         'created=%d poolSize=%d mapped=%d chunks=%d (want 16,16,16,[16,17])' % (cl['created'], cl['poolSize'], cl['mapped'], cl['chunks']))
    band('M3', 'MSLAB', 'closed', 14 * MIB <= cl['totalDelta'] <= 18 * MIB, 'totalDelta=%.3f MiB in [14,18]' % (cl['totalDelta'] / MIB))
    for st, v in (('live', lv), ('closed', cl)):
        if v['created'] > 16:
            refute.append('MSLAB %s created %d > 16' % (st, v['created']))
    if cl['chunks'] > 17:
        refute.append('MSLAB closed retained chunks %d > 17' % cl['chunks'])
    if refute:
        verdict = 'Refuted (B2g rows 2/3/6: %s)' % '; '.join(refute)
    elif 'U5' in fails or 'M1' in fails:
        verdict = 'Not confirmed (loaded usage did not pass the limit)'
    elif 'U4' in fails or 'M3' in fails:
        verdict = 'Not confirmed (B2g row 4: retained heap not explained by the pool)'
    elif fails:
        verdict = 'Not confirmed (bands failed: %s)' % ','.join(sorted(set(fails)))
    else:
        verdict = 'Confirmed - caps (B2g row 1 with control row 5)'
    out.append('FAILED BANDS: %s' % (','.join(sorted(set(fails))) or 'none'))
    out.append('VERDICT: ' + verdict)
    print('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
