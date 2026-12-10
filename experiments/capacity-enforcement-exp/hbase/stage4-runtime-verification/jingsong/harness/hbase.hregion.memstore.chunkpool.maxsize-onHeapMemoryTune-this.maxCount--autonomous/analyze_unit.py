#!/usr/bin/env python3
"""Order 68 unit tier (B2 as amended A3-A4, 2026-12-10): frozen band check of the probe's CAP lines.
Usage: analyze_unit.py <readings.txt>
Predictions: poolsim.unit_arm(P, D) (exact model of ChunkCreator, frozen with this file); arms P000/P025/P050/P100,
stages U0-init, U1-loaded, U1-flushed, U2-tuneUp, U3-loaded, U3-flushed, U4-tuneDown, U5a-tuneUpAgain, U5-loaded,
U5-flushed. CH = 262144 B (chunk), MiB = 1048576.
 UA maxCount == sim (U0 = 256P, U2/U5a raised by line 444 = 512P, U4 = 128P)
 UB created == sim (the check's operand; never above maxCount)
 UC loaded stages: fromPool == sim and held == D (D - fromPool chunks made on demand: the disallow branch)
 UD mapped == sim and poolSize == sim
 UE live OnheapChunk delta in [mapped, mapped + 1]
 UF live-heap Total delta in [chunks*CH - 2 MiB, chunks*(CH + 1024) + 2 MiB]
Verdict (B2g as amended A4), first match wins:
 1 any arm/stage missing, malformed or NA -> Not confirmed (missing readings)
 2 P000 shows a pool (maxCount, created or poolSize != 0) -> Not confirmed (harness error, B2g row 9)
 3 main claim refuted (B2g rows 2-4) -> Refuted: for P>0 U2 maxCount <= U0 maxCount (line 444 not reached / no
   raise); or U3-flushed created > U2 maxCount or poolSize > U3 maxCount (overshoot); or for P025/P050
   U3-flushed poolSize == U1-flushed poolSize where the model predicts them different (raised cap not honoured); or
   U3-flushed poolSize equal for P025 and P050 where the model predicts them different (key does not govern)
 4 secondary claim refuted (B2g rows 5, 7) -> Refuted (secondary clause): for P>0 U4 mapped < U3-flushed mapped - 1
   (the decrease freed chunks); or for P025/P050 U5-flushed poolSize >= U3-flushed poolSize where the model
   predicts it smaller (pool regrew)
 5 UF fails -> Not confirmed (heap not explained by the counters, B2g row 8)
 6 any other band fails -> Not confirmed (bands failed)
 7 all pass -> Confirmed - caps
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import poolsim  # noqa: E402

MIB = 1048576
CH = 262144
ARMS = {'P000': 0.0, 'P025': 0.25, 'P050': 0.5, 'P100': 1.0}
STAGES = ['U0-init', 'U1-loaded', 'U1-flushed', 'U2-tuneUp', 'U3-loaded', 'U3-flushed', 'U4-tuneDown',
          'U5a-tuneUpAgain', 'U5-loaded', 'U5-flushed']
FIELDS = ['D', 'maxCount', 'created', 'fromPool', 'held', 'mapped', 'poolSize', 'chunks', 'totalDelta']


def parse(path):
    rows, bad = {}, []
    for ln in open(path, errors='replace'):
        ln = ln.rstrip('\n')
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
    return rows, bad


def main():
    rows, bad = parse(sys.argv[1])
    out, fails, missing = [], [], []
    if bad:
        missing.append('malformed CAP line(s): %d' % len(bad))
    for arm in ARMS:
        for st in STAGES:
            if (arm, st) not in rows:
                missing.append('%s %s missing' % (arm, st))
    if missing:
        out.append('MISSING/MALFORMED: ' + '; '.join(missing[:12]))
        out.append('VERDICT: Not confirmed (missing or malformed readings)')
        print('\n'.join(out))
        return 0
    D = rows[('P000', 'U0-init')]['D']
    out.append('D=%d' % D)

    def band(name, arm, st, ok, text):
        out.append('%-2s %-4s %-16s %s  %s' % (name, arm, st, 'PASS' if ok else 'FAIL', text))
        if not ok:
            fails.append(name)

    sims = {}
    for arm, P in ARMS.items():
        sim = poolsim.unit_arm(P, D)
        sims[arm] = sim
        for st in STAGES:
            v, s = rows[(arm, st)], sim[st]
            band('UA', arm, st, v['maxCount'] == s['maxCount'], 'maxCount=%d sim=%d' % (v['maxCount'], s['maxCount']))
            band('UB', arm, st, v['created'] == s['created'], 'created=%d sim=%d' % (v['created'], s['created']))
            if st.endswith('loaded'):
                band('UC', arm, st, v['fromPool'] == s['fromPool'] and v['held'] == D,
                     'fromPool=%d held=%d onDemand=%d sim fromPool=%d' % (v['fromPool'], v['held'], v['held'] - v['fromPool'], s['fromPool']))
            band('UD', arm, st, v['mapped'] == s['mapped'] and v['poolSize'] == s['poolSize'],
                 'mapped=%d poolSize=%d sim %d/%d' % (v['mapped'], v['poolSize'], s['mapped'], s['poolSize']))
            band('UE', arm, st, v['mapped'] <= v['chunks'] <= v['mapped'] + 1, 'chunks=%d mapped=%d' % (v['chunks'], v['mapped']))
            lo, hi = v['chunks'] * CH - 2 * MIB, v['chunks'] * (CH + 1024) + 2 * MIB
            band('UF', arm, st, lo <= v['totalDelta'] <= hi,
                 'totalDelta=%.3f MiB in [%.3f, %.3f]' % (v['totalDelta'] / MIB, lo / MIB, hi / MIB))
    R = lambda a, s, f: rows[(a, s)][f]  # noqa: E731
    ctrl = [st for st in STAGES if R('P000', st, 'maxCount') or R('P000', st, 'created') or R('P000', st, 'poolSize')]
    main_ref, sec_ref = [], []
    for arm in ('P025', 'P050', 'P100'):
        if R(arm, 'U2-tuneUp', 'maxCount') <= R(arm, 'U0-init', 'maxCount'):
            main_ref.append('%s line 444 did not raise maxCount' % arm)
        if R(arm, 'U3-flushed', 'created') > R(arm, 'U2-tuneUp', 'maxCount') or R(arm, 'U3-flushed', 'poolSize') > R(arm, 'U3-flushed', 'maxCount'):
            main_ref.append('%s overshoot' % arm)
        if R(arm, 'U4-tuneDown', 'mapped') < R(arm, 'U3-flushed', 'mapped') - 1:
            sec_ref.append('%s decrease freed chunks (mapped %d -> %d)' % (arm, R(arm, 'U3-flushed', 'mapped'), R(arm, 'U4-tuneDown', 'mapped')))
    for arm in ('P025', 'P050'):
        S = lambda st, f: sims[arm][st][f]  # noqa: E731
        if S('U3-flushed', 'poolSize') != S('U1-flushed', 'poolSize') and R(arm, 'U3-flushed', 'poolSize') == R(arm, 'U1-flushed', 'poolSize'):
            main_ref.append('%s raised cap not honoured' % arm)
        if S('U5-flushed', 'poolSize') < S('U3-flushed', 'poolSize') and R(arm, 'U5-flushed', 'poolSize') >= R(arm, 'U3-flushed', 'poolSize'):
            sec_ref.append('%s pool regrew after re-increase' % arm)
    if sims['P025']['U3-flushed']['poolSize'] != sims['P050']['U3-flushed']['poolSize'] and R('P025', 'U3-flushed', 'poolSize') == R('P050', 'U3-flushed', 'poolSize'):
        main_ref.append('U3 pool equal for P025 and P050')
    for arm in ARMS:
        out.append('SUMMARY %s U1-flushed mapped=%d U3-flushed mapped=%d U4 mapped=%d U5-flushed mapped=%d pool U3/U5=%d/%d'
                   % (arm, R(arm, 'U1-flushed', 'mapped'), R(arm, 'U3-flushed', 'mapped'), R(arm, 'U4-tuneDown', 'mapped'),
                      R(arm, 'U5-flushed', 'mapped'), R(arm, 'U3-flushed', 'poolSize'), R(arm, 'U5-flushed', 'poolSize')))
    out.append('FAILED BANDS: %s' % (','.join(sorted(set(fails))) or 'none'))
    if ctrl:
        verdict = 'Not confirmed (harness error: P000 shows a pool at %s)' % ','.join(ctrl)
    elif main_ref:
        verdict = 'Refuted (main claim: %s)' % '; '.join(main_ref)
    elif sec_ref:
        verdict = 'Refuted (secondary clause: %s) - main claim holds, effect caps' % '; '.join(sec_ref)
    elif 'UF' in fails:
        verdict = 'Not confirmed (B2g row 8: heap not explained by the counters)'
    elif fails:
        verdict = 'Not confirmed (bands failed: %s)' % ','.join(sorted(set(fails)))
    else:
        verdict = 'Confirmed - caps (B2g rows 1 and 6 with control row 9)'
    out.append('VERDICT: ' + verdict)
    print('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
