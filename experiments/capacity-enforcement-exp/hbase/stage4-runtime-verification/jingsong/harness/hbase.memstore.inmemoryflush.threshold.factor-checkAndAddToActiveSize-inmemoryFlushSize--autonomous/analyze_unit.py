#!/usr/bin/env python3
"""Order 71 unit-tier analyzer (B2 as amended A1-A4 and the band list A9, frozen 2026-12-10).
Usage: analyze_unit.py <dir with probe-lines.txt and the surefire *.txt> [--n 50000]
Prints one line per band (PASS/FAIL) and a final 'VERDICT <row>' line (A9 mapping)."""
import re, sys, glob, os

C = 1056
TEXP = {'null': 2097148, '0.01': 1342177, '0.05': 6710886, '0.1': 13421772}
ORDER = ['null', '0.01', '0.05', '0.1']


def parse(path):
    out = {}
    pat = re.compile(r'^PROBE (?P<tag>.+?) T=(?P<T>-?\d+) c=(?P<c>\d+) predictedS=\d+ predictedF=\d+ F=(?P<F>\d+) '
                     r'minS=(?P<minS>-?\d+) maxS=(?P<maxS>-?\d+) maxActiveAfterPut=(?P<maxA>-?\d+) '
                     r'activeNow=(?P<act>-?\d+) heapPerCell=(?P<hpc>\S*) N=(?P<N>\d+) Sdist=(?P<sd>\S+) '
                     r'hpcMin=(?P<hmin>-?[0-9.]+) hpcMax=(?P<hmax>-?[0-9.]+)\s*$')
    for line in open(path, errors='replace'):
        m = pat.match(line.rstrip('\n'))
        if not m:
            continue
        d = m.groupdict()
        sd = {}
        if d['sd'] != '-':
            for part in d['sd'].split(','):
                s, k = part.split('x')
                sd[int(s)] = int(k)
        rec = dict(T=int(d['T']), c=int(d['c']), F=int(d['F']), maxA=int(d['maxA']), act=int(d['act']),
                   N=int(d['N']), sd=sd, hmin=float(d['hmin']), hmax=float(d['hmax']))
        tag = d['tag']
        if tag.startswith('sweep factor='):
            tag = 'sweep:' + tag.split('=', 1)[1]
        out[tag] = rec
    return out


def surefire(d):
    tot = None
    for f in glob.glob(os.path.join(d, 'org.*TestInMemoryFlushThresholdProbe.txt')):
        for line in open(f, errors='replace'):
            m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)', line)
            if m:
                tot = tuple(int(x) for x in m.groups())
                break
    return tot


def main():
    d = sys.argv[1]
    nexp = 50000
    if '--n' in sys.argv:
        nexp = int(sys.argv[sys.argv.index('--n') + 1])
    p = os.path.join(d, 'probe-lines.txt')
    recs = parse(p) if os.path.exists(p) else {}
    bands = []  # (name, ok, note)
    def band(name, ok, note):
        bands.append((name, ok, note))
        print('%s %s %s' % ('PASS' if ok else 'FAIL', name, note))
    sf = surefire(d)
    print('SUREFIRE run/fail/err/skip = %s' % (sf,))
    need = ['sweep:' + f for f in ORDER] + ['concurrent', 'replay-on', 'replay-off+1']
    missing = [t for t in need if t not in recs]
    valid = True
    notes = []
    if missing:
        valid = False; notes.append('missing PROBE lines: %s' % missing)
    for t, r in recs.items():
        if r['c'] != C or r['N'] != nexp:
            valid = False; notes.append('%s: c=%d N=%d (want %d, %d)' % (t, r['c'], r['N'], C, nexp))
    if sf is None or sf[0] != 3:
        notes.append('surefire did not run 3 tests: %s' % (sf,))
        valid = False
    band('U0-validity', valid, '; '.join(notes) or 'c=1056, N=%d on every line; 3 tests ran' % nexp)
    refuted = []
    notconf = []
    for f in ORDER:
        t = 'sweep:' + f
        if t not in recs:
            band('U1-T[%s]' % f, False, 'no line'); continue
        r = recs[t]; T = TEXP[f]; n = T // C + 1; Fexp = nexp // n
        band('U1-T[%s]' % f, r['T'] == T, 'T=%d expected %d' % (r['T'], T))
        if r['T'] != T:
            refuted.append('T[%s] not as traced' % f)
        band('U2-S,F[%s]' % f, r['sd'] == ({n * C: Fexp} if Fexp else {}),
             'Sdist=%s expected {%d: %d}' % (r['sd'], n * C, Fexp))
        if r['F'] == 0:
            notconf.append('F=0 in sweep[%s]' % f)
        over = [s for s in r['sd'] if s > r['T'] + C]
        if over:
            refuted.append('sweep[%s] S > T + c: %s' % (f, over))
        band('U3-maxActive[%s]' % f, r['maxA'] == (n - 1) * C, 'maxActiveAfterPut=%d expected %d' % (r['maxA'], (n - 1) * C))
    sw = [recs.get('sweep:' + f) for f in ORDER]
    if all(sw):
        svals = [tuple(sorted(r['sd'])) for r in sw]
        if len(set(svals)) < 4 or len(set(r['T'] for r in sw)) < 4:
            refuted.append('S or T does not move with the factor: %s' % svals)
        hs = [x for r in sw for x in (r['hmin'], r['hmax']) if x > 0]
        ok = bool(hs) and max(hs) / min(hs) <= 1.02
        band('U4-heapPerCell', ok, 'heap/cell min %.3f max %.3f ratio %.4f (band <= 1.02)' % (min(hs), max(hs), max(hs) / min(hs)) if hs else 'no heap data')
    else:
        band('U4-heapPerCell', False, 'sweep lines missing')
    r = recs.get('concurrent')
    if r:
        T = TEXP['0.01']; n = T // C + 1; Fexp = nexp // n
        inside = all(T < s <= T + C for s in r['sd'])
        band('U5-concurrent', inside and abs(r['F'] - Fexp) <= 1 and r['T'] == T,
             'T=%d Sdist=%s F=%d (every S in (%d, %d], F = %d +-1)' % (r['T'], r['sd'], r['F'], T, T + C, Fexp))
        over = [s for s in r['sd'] if s > r['T'] + C]
        if over:
            refuted.append('concurrent S > T + c: %s' % over)
    else:
        band('U5-concurrent', False, 'no line')
    a, b = recs.get('replay-on'), recs.get('replay-off+1')
    if a and b:
        ok = (a['F'] == 0 and a['act'] == nexp * C and b['F'] == 1 and b['sd'] == {nexp * C: 1} and b['act'] == C)
        band('U6-replay', ok, 'on: F=%d active=%d (want 0, %d); off+1: F=%d Sdist=%s active=%d (want 1, {%d: 1}, %d)'
             % (a['F'], a['act'], nexp * C, b['F'], b['sd'], b['act'], nexp * C, C))
    else:
        band('U6-replay', False, 'no line')
    failed = [n for n, ok, _ in bands if not ok]
    if not valid or notconf:
        v = 'Not confirmed (%s)' % '; '.join(notes + notconf)
    elif refuted:
        v = 'Refuted (%s)' % '; '.join(refuted)
    elif not failed:
        v = 'Confirmed - caps'
    else:
        v = 'Partial (failed: %s)' % ', '.join(failed)
    print('VERDICT ' + v)


if __name__ == '__main__':
    main()
