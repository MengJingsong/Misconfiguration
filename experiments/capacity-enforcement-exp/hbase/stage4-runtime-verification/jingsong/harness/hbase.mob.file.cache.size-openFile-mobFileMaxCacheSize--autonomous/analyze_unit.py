#!/usr/bin/env python3
"""Order 58, unit tier (B2) analysis: applies the frozen bands (case-amended A6/A7) to the arm folders
written by unit-run.sh and prints one line per band (PASS/FAIL/NA) and the verdict.
Usage: analyze_unit.py <unit-phase-dir> [--f F] [--rounds R] [--serial S,S,..] [--nconc N]
(defaults: F = 200, rounds = 6, serial arms 0,10,50,1000 (the largest is the positive control), 3 concurrent repeats; T = 32)
Arms are found by name: serial-S<S>[...], conc-S10-*  (instcheck names ic-serial-S<S>, ic-conc-S10)."""
import glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cachesim import sim

KIB, MIB = 1024, 1024 * 1024
T = 32


def kv(line):
    return dict(re.findall(r'(\w+)=(-?\d+)', line))


def read_arm(d):
    """Returns dict with RESULT, CONF, LOAD fields, surefire counts, stats lines in window, live-heap ok flags."""
    a = {'dir': d}
    for f in glob.glob(os.path.join(d, 'summary-*.txt')):
        for line in open(f, errors='replace'):
            for tag in ('O58-RESULT', 'O58-CONF', 'O58-LOAD', 'O58-WARM', 'O58-BASE', 'O58-END'):
                if line.startswith(tag + ' '):
                    a[tag] = {k: int(v) for k, v in kv(line).items()}
    # surefire counts
    a['surefire'] = None
    for f in glob.glob(os.path.join(d, '*TestMobFileCacheBound.txt')):
        m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)', open(f).read())
        if m:
            a['surefire'] = tuple(int(x) for x in m.groups())
    # MobFileCache Statistics lines between the measured-window markers (log4j lines only)
    stats, inwin, seen_start, seen_end = 0, False, False, False
    p = os.path.join(d, 'log-extract.txt')
    if os.path.exists(p):
        for line in open(p, errors='replace'):
            if re.search(r'TestMobFileCacheBound\(\d+\): O58-MARK measured-start', line):
                inwin, seen_start = True, True
            elif re.search(r'TestMobFileCacheBound\(\d+\): O58-MARK measured-end', line):
                inwin, seen_end = False, True
            elif inwin and re.search(r'mob\.MobFileCache\(\d+\): MobFileCache Statistics', line):
                stats += 1
        a['disabled_line'] = 'MobFileCache disabled' in open(p, errors='replace').read()
    a['stats'] = stats if (seen_start and seen_end) else None
    # live-heap JSON validity
    ok = True
    js = glob.glob(os.path.join(d, 'livheap-*.json'))
    if len(js) != 2:
        ok = False
    for f in js:
        try:
            j = json.load(open(f))
            if not isinstance(j.get('live_bytes'), int) or j['live_bytes'] <= 0:
                ok = False
        except Exception:
            ok = False
    a['heap_ok'] = ok
    return a


def main():
    args = sys.argv[1:]
    base = args[0]
    F = int(args[args.index('--f') + 1]) if '--f' in args else 200
    R = int(args[args.index('--rounds') + 1]) if '--rounds' in args else 6
    expected = [int(x) for x in (args[args.index('--serial') + 1] if '--serial' in args else '0,10,50,1000').split(',')]
    nconc = int(args[args.index('--nconc') + 1]) if '--nconc' in args else 3
    arms = sorted(d for d in glob.glob(os.path.join(base, '*')) if os.path.isdir(d))
    serial, conc = {}, []
    for d in arms:
        n = os.path.basename(d)
        m = re.match(r'(?:ic-)?serial-S(\d+)$', n)
        if m:
            serial[int(m.group(1))] = read_arm(d)
        elif re.match(r'(?:ic-)?conc-S10', n):
            conc.append(read_arm(d))
    rows = []  # (band, kind, status, detail); kind: V (validity), C (count/cap), H (heap), P (concurrent), L (leak)

    def band(name, kind, cond, detail):
        st = 'NA' if cond is None else ('PASS' if cond else 'FAIL')
        rows.append((name, kind, st, detail))
        return st

    for S in expected:
        a = serial.get(S)
        if a is None or 'O58-RESULT' not in a:
            band('V-present S=%d' % S, 'V', None, 'arm or RESULT line missing')
            continue
        r = a['O58-RESULT']
        p = sim(S, F)
        sf = a['surefire']
        band('V-surefire S=%d' % S, 'V', sf is not None and sf[0] == 1 and sf[1] == 0 and sf[2] == 0, 'surefire %s' % (sf,))
        band('V-conf S=%d' % S, 'V', a.get('O58-CONF', {}).get('confSize') == S and r.get('S') == S, 'confSize %s' % a.get('O58-CONF', {}).get('confSize'))
        band('V-load S=%d' % S, 'V', a.get('O58-LOAD', {}).get('mobFiles') == F, 'mobFiles %s (want %d)' % (a.get('O58-LOAD', {}).get('mobFiles'), F))
        band('V-gets S=%d' % S, 'V', r.get('gets') == F and r.get('bad') == 0, 'gets %s bad %s' % (r.get('gets'), r.get('bad')))
        if S > 0:
            band('V-miss S=%d' % S, 'V', r.get('miss') == F, 'miss %s (want %d: every Get a cache miss on a distinct MOB file)' % (r.get('miss'), F))
        else:
            band('V-disabled S=0', 'V', r.get('miss') == 0 and a.get('disabled_line'), 'miss %s, "MobFileCache disabled" logged %s' % (r.get('miss'), a.get('disabled_line')))
        band('V-heap-readings S=%d' % S, 'V', a['heap_ok'], 'two live-heap JSON files with live_bytes')
        band('U1 maxSize S=%d' % S, 'C', r.get('maxSize') == p['max'], '%s (pred %d)' % (r.get('maxSize'), p['max']))
        band('U2 finalSize S=%d' % S, 'C', r.get('finalSize') == p['final'], '%s (pred %d)' % (r.get('finalSize'), p['final']))
        band('U3 evicted S=%d' % S, 'C', r.get('evicted') == p['evicted'], '%s (pred %d)' % (r.get('evicted'), p['evicted']))
        band('U4 evict-calls(Statistics lines) S=%d' % S, 'C', None if a['stats'] is None else a['stats'] == p['evict_calls'], '%s (pred %d)' % (a['stats'], p['evict_calls']))
        band('U5 dCachedMobFile S=%d' % S, 'L', r.get('dCached') == r.get('finalSize'), 'dCached %s, finalSize %s' % (r.get('dCached'), r.get('finalSize')))
        band('U5 dHFilePreadReader S=%d' % S, 'L', r.get('dPread') == r.get('finalSize'), 'dPread %s, finalSize %s' % (r.get('dPread'), r.get('finalSize')))
        band('U6 mobFdsEnd S=%d' % S, 'L', r.get('mobFdsEnd') == r.get('finalSize'), 'mobFdsEnd %s, finalSize %s' % (r.get('mobFdsEnd'), r.get('finalSize')))
        band('U6 mobFdsMax S=%d' % S, 'C', r.get('mobFdsMax') == r.get('maxSize'), 'mobFdsMax %s, maxSize %s' % (r.get('mobFdsMax'), r.get('maxSize')))
        if S in (10, 50):
            # refutation checks: count not capped
            rows.append(('R-count S=%d' % S, 'R',
                         'FAIL' if max(r.get('maxSize', 0), r.get('finalSize', 0), r.get('dCached', 0), r.get('mobFdsEnd', 0)) > S + 1 else 'PASS',
                         'max(maxSize, finalSize, dCached, mobFdsEnd) = %d vs S+1 = %d' % (max(r.get('maxSize', 0), r.get('finalSize', 0), r.get('dCached', 0), r.get('mobFdsEnd', 0)), S + 1)))
    # heap bands
    Sref = max(expected)
    dl = {S: (serial[S]['O58-RESULT'].get('dLive') if S in serial and 'O58-RESULT' in serial[S] and serial[S]['heap_ok'] else None) for S in expected}
    ref = dl.get(Sref)
    refcnt = sim(Sref, F)['final'] if Sref is not None else None
    floor = refcnt * 40 * KIB if refcnt else None
    band('U7 dLive(S=%s) >= %s x 40 KiB (positive control moves)' % (Sref, refcnt), 'H0', None if ref is None else ref >= floor, '%s B (floor %s B)' % (ref, floor))
    for S in sorted(dl):
        if S == Sref:
            continue
        if S == 0:
            band('U8 |dLive(0)| <= 2 MiB', 'H', None if dl[0] is None else abs(dl[0]) <= 2 * MIB, '%s B' % dl[0])
            continue
        if ref is None or dl[S] is None:
            band('U8 dLive S=%d' % S, 'H', None, 'NA')
            continue
        pred = sim(S, F)['final'] / refcnt * ref
        allow = 2 * MIB + 0.10 * pred
        band('U8 dLive S=%d within pred +- allow' % S, 'H', abs(dl[S] - pred) <= allow, '%d B; pred %.0f B (final %d/%d x dLive(%d)); allow %.0f B' % (dl[S], pred, sim(S, F)['final'], refcnt, Sref, allow))
        if ref is not None and ref >= (floor or 0):
            rows.append(('R-heapflat S=%d' % S, 'R', 'FAIL' if dl[S] >= 0.5 * ref else 'PASS', 'dLive(%d) = %d vs 0.5 x dLive(%d) = %.0f' % (S, dl[S], Sref, 0.5 * ref)))
    # concurrent bands
    if len(conc) < nconc:
        band('V-conc-present', 'V', None, '%d of %d repeats' % (len(conc), nconc))
    for i, a in enumerate(conc):
        tag = os.path.basename(a['dir'])
        r = a.get('O58-RESULT')
        if r is None:
            band('V-conc %s' % tag, 'V', None, 'RESULT missing')
            continue
        S = r.get('S', -1)
        gets = T * R
        sf = a['surefire']
        band('V-conc surefire %s' % tag, 'V', sf is not None and sf[0] == 1 and sf[1] == 0 and sf[2] == 0, 'surefire %s' % (sf,))
        band('V-conc gets %s' % tag, 'V', r.get('gets') == gets and r.get('bad') == 0 and r.get('errors') == 0 and r.get('miss') == gets and S == 10,
             'S %s gets %s bad %s errors %s miss %s' % (S, r.get('gets'), r.get('bad'), r.get('errors'), r.get('miss')))
        band('V-conc heap-readings %s' % tag, 'V', a['heap_ok'], '')
        smax = max(r.get('sampledMaxSize', 0), r.get('finalSize', 0))
        band('P1 sampled max size <= S+2T-1=%d %s' % (S + 2 * T - 1, tag), 'P', smax <= S + 2 * T - 1, 'sampledMax %s, final %s' % (r.get('sampledMaxSize'), r.get('finalSize')))
        band('P2 finalSize <= S+T=%d %s' % (S + T, tag), 'P', r.get('finalSize', 10 ** 9) <= S + T, '%s' % r.get('finalSize'))
        band('P3 dCached = dPread = finalSize %s' % tag, 'L', r.get('dCached') == r.get('finalSize') and r.get('dPread') == r.get('finalSize'), 'dCached %s dPread %s final %s' % (r.get('dCached'), r.get('dPread'), r.get('finalSize')))
        band('P4 mobFdsEnd = finalSize %s' % tag, 'L', r.get('mobFdsEnd') == r.get('finalSize'), '%s vs %s' % (r.get('mobFdsEnd'), r.get('finalSize')))
        rows.append(('recorded %s' % tag, '-', 'INFO', 'sampledMaxFds %s evicted %s samples %s fdSamples %s dLive %s' % (r.get('sampledMaxFds'), r.get('evicted'), r.get('samples'), r.get('fdSamples'), r.get('dLive'))))
    # verdict
    for b in rows:
        print('%-60s %-3s %-5s %s' % b)
    st = lambda kinds, s: any(k in kinds and x == s for _, k, x, _ in rows)
    if st(('V', 'H0'), 'FAIL') or st(('V', 'H0', 'C', 'L', 'H', 'P'), 'NA'):
        verdict = 'Not confirmed'
    elif st(('R', 'L'), 'FAIL'):
        verdict = 'Refuted - does not cap'
    elif st(('C', 'H', 'P'), 'FAIL'):
        verdict = 'Partial'
    else:
        verdict = 'Confirmed - caps'
    print('UNIT VERDICT: %s  (bands: %d PASS, %d FAIL, %d NA)' % (verdict, sum(1 for b in rows if b[2] == 'PASS'), sum(1 for b in rows if b[2] == 'FAIL'), sum(1 for b in rows if b[2] == 'NA')))


if __name__ == '__main__':
    main()
