#!/usr/bin/env python3
"""Order 70, unit tier (B2f/B2g as amended A3/A4, 2026-12-10): frozen band check of the probe's readings.txt.
Usage: analyze_unit.py <readings.txt>
Bands (MiB = 1,048,576; chunk 2 MiB; arms M = 400/300/200/100/0 MiB -> k = 200/150/100/50/0; n = 200):
  U0 (S0, validity): maxCount == created == poolSize == mapped == alive == 200; chunks in [200, 201];
     totalDelta in [398, 404] MiB.
  U1 (S1, operand follows the limit): maxCount == k and poolSize == k.
  U2 (S1, map retention): mapped == 200 and trimmedButMapped == 200 - k.
  U3 (S1, claim: memory not released): alive == 200 and chunks in [200, 201].
  U4 (S1, claim: heap): totalDelta(S1) - totalDelta(S0) in [-2, +2] MiB.
  U5 (CTL, instrument control): alive == k, chunks in [k, k+1],
     totalDelta(CTL) - totalDelta(S1) in [-(200-k)*2 - 2, -(200-k)*2 + 2] MiB.
  I1 (INUSE, positive control: same decrease, the put-back path releases): maxCount 50, poolAfterTune 50,
     poolAfterPutback 50, mapped 150, aliveInUse 0, aliveTrimmed 100, aliveKept 50, chunks in [150, 151],
     totalDelta in [298, 304] MiB.
Verdict (B2g as amended A4):
  Confirmed - does not cap: every band passes.
  Refuted - caps: U0, U1, U5 (as far as it is defined: alive/chunks == k) and I1's aliveInUse == 0 pass, and for every
     arm with k < 200: alive(S1) <= k + 1, chunks(S1) <= k + 1 and totalDelta(S1) - totalDelta(S0) <= -0.8*(200-k)*2 MiB.
  Not confirmed: anything else (a line missing, a field NA/unparsable, a control failing, a partial release).
"""
import re
import sys

MIB = 1048576
ARMS = [('M400', 400, 200), ('M300', 300, 150), ('M200', 200, 100), ('M100', 100, 50), ('M000', 0, 0)]
N = 200


def parse(path):
    tune, inuse = {}, None
    for line in open(path, errors='replace'):
        line = line.strip()
        if line.startswith('TUNE '):
            d = dict(re.findall(r'(\w+)=(\S+)', line))
            tune[(d.get('arm'), d.get('stage'))] = d
        elif line.startswith('INUSE '):
            inuse = dict(re.findall(r'(\w+)=(\S+)', line))
    return tune, inuse


def num(d, k):
    try:
        return int(d[k])
    except (KeyError, TypeError, ValueError):
        return None


def main():
    tune, inuse = parse(sys.argv[1])
    res = []  # (band, arm, ok, note)

    def band(b, arm, ok, note):
        res.append((b, arm, bool(ok), note))

    refute_ok = True
    for arm, m, k in ARMS:
        s0, s1, ctl = tune.get((arm, 'S0')), tune.get((arm, 'S1')), tune.get((arm, 'CTL'))
        if not (s0 and s1 and ctl):
            band('MISSING', arm, False, 'S0/S1/CTL line missing')
            refute_ok = False
            continue
        g = lambda d, f: num(d, f)
        v = [g(s0, f) for f in ('maxCount', 'created', 'poolSize', 'mapped', 'alive')]
        c0, t0 = g(s0, 'chunks'), g(s0, 'totalDelta')
        u0 = (all(x == N for x in v) and c0 is not None and N <= c0 <= N + 1
              and t0 is not None and 398 * MIB <= t0 <= 404 * MIB)
        band('U0', arm, u0, 'S0 %s chunks=%s totalDelta=%.2fMiB' % (v, c0, (t0 or 0) / MIB))
        u1 = g(s1, 'maxCount') == k and g(s1, 'poolSize') == k
        band('U1', arm, u1, 'maxCount=%s poolSize=%s k=%d' % (g(s1, 'maxCount'), g(s1, 'poolSize'), k))
        u2 = g(s1, 'mapped') == N and g(s1, 'trimmedButMapped') == N - k
        band('U2', arm, u2, 'mapped=%s trimmedButMapped=%s want %d/%d' % (g(s1, 'mapped'), g(s1, 'trimmedButMapped'), N, N - k))
        a1, c1, t1 = g(s1, 'alive'), g(s1, 'chunks'), g(s1, 'totalDelta')
        u3 = a1 == N and c1 is not None and N <= c1 <= N + 1
        band('U3', arm, u3, 'alive=%s chunks=%s' % (a1, c1))
        d1 = None if (t1 is None or t0 is None) else t1 - t0
        u4 = d1 is not None and -2 * MIB <= d1 <= 2 * MIB
        band('U4', arm, u4, 'S1-S0 total=%s MiB' % (None if d1 is None else round(d1 / MIB, 3)))
        a2, c2, t2 = g(ctl, 'alive'), g(ctl, 'chunks'), g(ctl, 'totalDelta')
        exp = -(N - k) * 2 * MIB
        d2 = None if (t2 is None or t1 is None) else t2 - t1
        u5 = (a2 == k and c2 is not None and k <= c2 <= k + 1 and d2 is not None
              and exp - 2 * MIB <= d2 <= exp + 2 * MIB)
        band('U5', arm, u5, 'CTL alive=%s chunks=%s CTL-S1 total=%s MiB (want %d +-2)'
             % (a2, c2, None if d2 is None else round(d2 / MIB, 3), exp // MIB))
        # refutation pattern for this arm
        if not (u0 and u1 and a2 == k and c2 is not None and k <= c2 <= k + 1):
            refute_ok = False
        if k < N:
            if not (a1 is not None and a1 <= k + 1 and c1 is not None and c1 <= k + 1
                    and d1 is not None and d1 <= -0.8 * (N - k) * 2 * MIB):
                refute_ok = False
    if inuse is None:
        band('I1', 'INUSE', False, 'INUSE line missing')
        refute_ok = False
    else:
        g = lambda f: num(inuse, f)
        c, t = g('chunks'), g('totalDelta')
        i1 = (g('maxCount') == 50 and g('poolAfterTune') == 50 and g('poolAfterPutback') == 50
              and g('mapped') == 150 and g('aliveInUse') == 0 and g('aliveTrimmed') == 100
              and g('aliveKept') == 50 and c is not None and 150 <= c <= 151
              and t is not None and 298 * MIB <= t <= 304 * MIB)
        band('I1', 'INUSE', i1, ' '.join('%s=%s' % (f, g(f)) for f in (
            'maxCount', 'poolAfterTune', 'poolAfterPutback', 'mapped', 'aliveInUse', 'aliveTrimmed',
            'aliveKept', 'chunks')) + ' totalDelta=%sMiB' % (None if t is None else round(t / MIB, 3)))
        if g('aliveInUse') != 0:
            refute_ok = False
    for b, arm, ok, note in res:
        print('%-7s %-6s %s  %s' % (b, arm, 'PASS' if ok else 'FAIL', note))
    failed = sorted({b for b, _, ok, _ in res if not ok})
    if not failed:
        print('VERDICT: Confirmed - does not cap')
    elif refute_ok:
        print('VERDICT: Refuted - caps (bands failed: %s)' % ','.join(failed))
    else:
        print('VERDICT: Not confirmed (bands failed: %s)' % ','.join(failed))


if __name__ == '__main__':
    main()
