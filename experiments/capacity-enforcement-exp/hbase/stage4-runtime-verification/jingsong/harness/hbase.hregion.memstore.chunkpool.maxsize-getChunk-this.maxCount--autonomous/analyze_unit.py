#!/usr/bin/env python3
"""Order 65 unit tier (B2 as amended A1-A4, 2026-12-08): frozen band check of the probe's CAP lines.
Usage: analyze_unit.py <readings.txt> [--k K]
Bands (A4): m(p) = 0/11/57/115 for p = 0.0/0.1/0.5/1.0 (ChunkCreator.java:95-97, 482: (int)(128 MiB x 0.9p / 1 MiB)),
e = min(K, m). MiB = 1048576.
 U0 maxCount == m on every line of the arm
 U1 created == e at loaded-r1, flushed-r1, loaded-r2, flushed-r2 (never above m, no growth in round 2)
 U2 loaded-r1 and loaded-r2: fromPool == e and held == K (K - e chunks made on demand: the disallow branch)
 U3 flushed-r1/-r2: mapped == e, poolSize == e, live OnheapChunk delta in [e, e+1]
 U4 flushed-r1/-r2: live-heap Total delta in [e*MiB - 2 MiB, e*MiB + 2 MiB]
 U5 loaded-r1/-r2 (positive control): live OnheapChunk delta in [K, K+1], Total delta in [K*MiB - 2 MiB, K*MiB + 4 MiB]
 U6 no growth: flushed-r2 chunks - flushed-r1 chunks in [-1, 1]
Verdict (B2g as amended A4): any missing/malformed/NA reading -> Not confirmed; created > m, or flushed mapped > e, or
flushed chunks > e+1, or round-2 growth > 1 -> Refuted; else U5 fails -> Not confirmed (limit not reached); else U4
fails -> Not confirmed (heap not explained by the pool, B2g row 3); else any other band fails -> Not confirmed;
all pass -> Confirmed - caps. TUNE line: recorded only.
"""
import re
import sys

MIB = 1048576
M = {'P00': (0.0, 0), 'P01': (0.1, 11), 'P05': (0.5, 57), 'P10': (1.0, 115)}
STAGES = ['loaded-r1', 'flushed-r1', 'loaded-r2', 'flushed-r2']
FIELDS = ['maxCount', 'created', 'fromPool', 'held', 'mapped', 'poolSize', 'chunks', 'totalDelta', 'K']


def parse(path):
    rows, tune, bad = {}, None, []
    for ln in open(path, errors='replace'):
        ln = ln.rstrip('\n')
        if ln.startswith('TUNE '):
            tune = ln
            continue
        if not ln.startswith('CAP '):
            continue
        kv = dict(re.findall(r'(\w+)=(\S+)', ln))
        try:
            arm, st = kv['arm'], kv['stage']
            vals = {f: int(kv[f]) for f in FIELDS}
        except (KeyError, ValueError):
            bad.append(ln)
            continue
        rows[(arm, st)] = vals
    return rows, tune, bad


def main():
    path = sys.argv[1]
    rows, tune, bad = parse(path)
    out = []
    fails, refute, missing = [], [], []
    if bad:
        missing.append('malformed CAP line(s): %d' % len(bad))
    K = None
    for arm, (p, m) in M.items():
        for st in STAGES:
            if (arm, st) not in rows:
                missing.append('%s %s missing' % (arm, st))
    if missing:
        out.append('MISSING/MALFORMED: ' + '; '.join(missing))
        out.append('VERDICT: Not confirmed (missing or malformed readings)')
        print('\n'.join(out))
        return 0
    K = rows[('P00', 'loaded-r1')]['K']
    out.append('K=%d' % K)

    def band(name, arm, st, ok, text):
        out.append('%-3s %-4s %-10s %s  %s' % (name, arm, st, 'PASS' if ok else 'FAIL', text))
        if not ok:
            fails.append(name)

    for arm, (p, m) in M.items():
        e = min(K, m)
        for st in STAGES:
            v = rows[(arm, st)]
            band('U0', arm, st, v['maxCount'] == m, 'maxCount=%d (m=%d)' % (v['maxCount'], m))
            band('U1', arm, st, v['created'] == e, 'created=%d (e=%d)' % (v['created'], e))
            if v['created'] > m:
                refute.append('%s %s created %d > maxCount %d' % (arm, st, v['created'], m))
            if st.startswith('loaded'):
                band('U2', arm, st, v['fromPool'] == e and v['held'] == K,
                     'fromPool=%d held=%d onDemand=%d (e=%d K=%d)' % (v['fromPool'], v['held'], v['held'] - v['fromPool'], e, K))
                band('U5', arm, st, K <= v['chunks'] <= K + 1 and K * MIB - 2 * MIB <= v['totalDelta'] <= K * MIB + 4 * MIB,
                     'chunks=%d in [%d,%d]; totalDelta=%.3f MiB in [%.0f,%.0f]' % (v['chunks'], K, K + 1, v['totalDelta'] / MIB, K - 2, K + 4))
            else:
                band('U3', arm, st, v['mapped'] == e and v['poolSize'] == e and e <= v['chunks'] <= e + 1,
                     'mapped=%d poolSize=%d chunks=%d (e=%d, chunks in [%d,%d])' % (v['mapped'], v['poolSize'], v['chunks'], e, e, e + 1))
                band('U4', arm, st, e * MIB - 2 * MIB <= v['totalDelta'] <= e * MIB + 2 * MIB,
                     'totalDelta=%.3f MiB in [%.0f,%.0f]' % (v['totalDelta'] / MIB, e - 2, e + 2))
                if v['mapped'] > e or v['chunks'] > e + 1:
                    refute.append('%s %s retained mapped=%d chunks=%d > e=%d' % (arm, st, v['mapped'], v['chunks'], e))
        g = rows[(arm, 'flushed-r2')]['chunks'] - rows[(arm, 'flushed-r1')]['chunks']
        band('U6', arm, 'r2-r1', -1 <= g <= 1, 'flushed chunks r2-r1=%d' % g)
        if g > 1:
            refute.append('%s retention grew in round 2 by %d' % (arm, g))
    out.append('TUNE (recorded only): %s' % (tune or 'absent'))
    if refute:
        verdict = 'Refuted (B2g row 2/4: %s)' % '; '.join(refute)
    elif 'U5' in fails:
        verdict = 'Not confirmed (B2g row 6: loaded usage did not pass the limit)'
    elif 'U4' in fails:
        verdict = 'Not confirmed (B2g row 3: retained heap not explained by the pool)'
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
