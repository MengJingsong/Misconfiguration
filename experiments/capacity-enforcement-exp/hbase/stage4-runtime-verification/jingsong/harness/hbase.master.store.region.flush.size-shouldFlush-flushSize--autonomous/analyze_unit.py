#!/usr/bin/env python3
"""Order 57 unit-tier analysis (B2 as amended A3-A5, frozen). Usage: analyze_unit.py READINGS [--main]

READINGS: the probe's readings.txt (CAP / FLUSHES lines). --main also applies the frozen arm set (5 arms x 3 reps)
and the cross-arm relation; without it (instcheck) only the per-rep bands run.

Per rep (c = heap of one cell, s = once-per-segment overhead, both measured in the rep; W = N x c + s; T writers;
per-flush heap = HFile entries x c + s; cells at the end = (hend - s)/c, or 0 when hend = 0; CEIL = 4F + T*c + 1024):
  cap rep (W > F):
    U1  F <= max(h) <= CEIL
    U2  files >= 1 and files >= floor((W - hend)/CEIL); T=1 also files <= floor((W - hend)/F) + 1
    U3  every per-flush heap <= CEIL; T=1: at most one per-flush heap < F (T=8: sub-F flushes recorded only)
    U4  hend < F and |kvDelta - cells_end| <= 128 (live KeyValue instances at quiescence = cells the counter holds)
  control rep (W <= F):
    U5  files == 0, |max - W| <= 1024, |hend - W| <= 1024, |kvDelta - N| <= 128
  every rep:
    V   cell conservation sum(entries) + cells_end == N exactly, and len(entries) == files (validity)
  --main relation:
    U7  mean max(h): F1M-T1 < F4M-T1 < F16M-T1 < F128M-T1
Verdict (B2g as amended A5): any U1 upper / U3 upper violation -> Refuted (ceiling did not bind); U2 lower violation with
no U1 violation -> Refuted (check does not trigger flushes); U7 fails -> Refuted (usage does not follow F); U4 kvDelta
above hend/c + 128 -> Refuted (counter capped, real heap grows); a U3 sub-F excess, U5, V, U4 low side, a missing or
malformed rep -> Not confirmed; all hold -> Confirmed - caps.
"""
import re, sys

MIB = 1 << 20
ARMS = {'F1M-T1': (1 * MIB, 1), 'F4M-T1': (4 * MIB, 1), 'F16M-T1': (16 * MIB, 1), 'F128M-T1': (128 * MIB, 1),
        'F1M-T8': (1 * MIB, 8)}
REPS = 3
CAP_KEYS = ['arm', 'rep', 'F', 'T', 'N', 'c', 's', 'W', 'maxW', 'maxS', 'max', 'files', 'f2files', 'hend', 'blocked',
            'kvBase', 'kvEnd', 'kvDelta', 'totBase', 'totEnd', 'totDelta', 'writeMs', 'samples']


def parse(path):
    caps, fl, bad = {}, {}, []
    for ln, line in enumerate(open(path, errors='replace'), 1):
        line = line.rstrip('\n')
        if line.startswith('CAP '):
            kv = dict(re.findall(r'(\w+)=(\S+)', line))
            if any(k not in kv for k in CAP_KEYS):
                bad.append((ln, 'CAP line missing keys')); continue
            try:
                d = {k: (kv[k] if k == 'arm' else int(kv[k])) for k in CAP_KEYS}
            except ValueError:
                bad.append((ln, 'CAP line non-integer value')); continue
            caps[(d['arm'], d['rep'])] = d
        elif line.startswith('FLUSHES '):
            m = re.match(r'FLUSHES arm=(\S+) rep=(\d+) entries=([\d,]*)$', line)
            if not m:
                bad.append((ln, 'FLUSHES line malformed')); continue
            fl[(m.group(1), int(m.group(2)))] = [int(x) for x in m.group(3).split(',') if x]
    return caps, fl, bad


def check_rep(d, entries):
    """returns list of (band, ok, kind, text); kind: refute | nc (not confirmed) | info"""
    out = []
    F, T, c, W, mx, files, hend, N = d['F'], d['T'], d['c'], d['W'], d['max'], d['files'], d['hend'], d['N']
    sg = d['s']
    if c <= 0 or W <= 0 or sg < 0:
        return [('V', False, 'nc', 'c, s or W not valid (NA reading): c=%d s=%d W=%d' % (c, sg, W))]
    heaps = [e * c + sg for e in entries]
    if len(heaps) != files:
        out.append(('V', False, 'nc', 'FLUSHES entries %d != files %d' % (len(heaps), files)))
    cells_end = (hend - sg) / c if hend > 0 else 0.0
    resid = N - sum(entries) - cells_end
    out.append(('V', resid == 0, 'nc', 'N - sum(entries) - cells_end = %s (== 0)' % resid))
    if W > F:
        hi = 4 * F + T * c + 1024
        out.append(('U1-upper', mx <= hi, 'refute', 'max(h)=%d <= 4F+T*c+1024=%d' % (mx, hi)))
        out.append(('U1-lower', mx >= F, 'nc', 'max(h)=%d >= F=%d' % (mx, F)))
        lo = (W - hend) // hi
        out.append(('U2-lower', files >= 1 and files >= lo, 'refute', 'files=%d >= max(1, %d)' % (files, lo)))
        if T == 1:
            up = (W - hend) // F + 1
            out.append(('U2-upper', files <= up, 'nc', 'files=%d <= %d' % (files, up)))
        over = [h for h in heaps if h > hi]
        out.append(('U3-upper', not over, 'refute', 'per-flush heap <= %d: %d above' % (hi, len(over))))
        sub = [h for h in heaps if h < F]
        if T == 1:
            out.append(('U3-subF', len(sub) <= 1, 'nc', 'flushes with heap < F: %d (<= 1)' % len(sub)))
        else:
            out.append(('U3-subF', True, 'info', 'flushes with heap < F: %d (recorded only, T=%d)' % (len(sub), T)))
        out.append(('U4-hend', hend < F, 'nc', 'hend=%d < F' % hend))
        dk = d['kvDelta'] - cells_end
        out.append(('U4-kv', dk <= 128, 'refute', 'kvDelta=%d - cells_end=%.1f = %.1f <= 128' % (d['kvDelta'], cells_end, dk)))
        out.append(('U4-kv-low', dk >= -128, 'nc', 'kvDelta - cells_end = %.1f >= -128' % dk))
    else:
        out.append(('U5-files', files == 0, 'nc', 'control: files=%d == 0' % files))
        out.append(('U5-max', abs(mx - W) <= 1024, 'nc', 'control: |max-W|=%d <= 1024' % abs(mx - W)))
        out.append(('U5-hend', abs(hend - W) <= 1024, 'nc', 'control: |hend-W|=%d <= 1024' % abs(hend - W)))
        out.append(('U5-kv', abs(d['kvDelta'] - N) <= 128, 'nc', 'control: |kvDelta-N|=%d <= 128' % abs(d['kvDelta'] - N)))
    return out


def main():
    path = sys.argv[1]
    main_mode = '--main' in sys.argv
    caps, fl, bad = parse(path)
    worst = 'Confirmed'
    reasons = []

    def down(kind, why):
        nonlocal worst
        if kind == 'refute':
            worst = 'Refuted'
        elif kind == 'nc' and worst != 'Refuted':
            worst = 'Not confirmed'
        reasons.append(why)
    for ln, why in bad:
        down('nc', 'line %d: %s' % (ln, why))
    keys = sorted(k for k in caps if not k[0].endswith('-warm'))
    if main_mode:
        for a in ARMS:
            for r in range(1, REPS + 1):
                if (a, r) not in caps:
                    down('nc', 'missing rep %s/%d' % (a, r))
                elif (caps[(a, r)]['F'], caps[(a, r)]['T']) != ARMS[a]:
                    down('nc', 'rep %s/%d has F/T %s' % (a, r, (caps[(a, r)]['F'], caps[(a, r)]['T'])))
    print('%-10s %3s %10s %2s %10s %10s %6s %10s %7s %8s %s' % ('arm', 'rep', 'F', 'T', 'W', 'max', 'files', 'hend',
                                                               'blocked', 'kvDelta', 'max/F'))
    for k in keys:
        d = caps[k]
        print('%-10s %3d %10d %2d %10d %10d %6d %10d %7d %8d %.3f' % (d['arm'], d['rep'], d['F'], d['T'], d['W'],
              d['max'], d['files'], d['hend'], d['blocked'], d['kvDelta'], d['max'] / d['F']))
    for k in keys:
        if k not in fl:
            down('nc', 'no FLUSHES line for %s/%d' % k); continue
        for band, ok, kind, text in check_rep(caps[k], fl[k]):
            if kind != 'info':
                print('  %s/%d %-10s %s  %s' % (k[0], k[1], band, 'ok ' if ok else 'FAIL', text))
            else:
                print('  %s/%d %-10s rec  %s' % (k[0], k[1], band, text))
            if not ok:
                down(kind, '%s/%d %s: %s' % (k[0], k[1], band, text))
        hs = [e * caps[k]['c'] + caps[k]['s'] for e in fl[k]]
        if hs:
            print('  %s/%d per-flush heap MiB: min %.3f median %.3f max %.3f (n=%d)' % (
                k[0], k[1], min(hs) / MIB, sorted(hs)[len(hs) // 2] / MIB, max(hs) / MIB, len(hs)))
    if main_mode:
        means = {}
        for a in ('F1M-T1', 'F4M-T1', 'F16M-T1', 'F128M-T1'):
            v = [caps[(a, r)]['max'] for r in range(1, REPS + 1) if (a, r) in caps]
            means[a] = sum(v) / len(v) if v else None
        print('U7 mean max(h) MiB: ' + ', '.join('%s=%s' % (a, 'NA' if m is None else '%.3f' % (m / MIB))
                                                for a, m in means.items()))
        vals = list(means.values())
        ok = None not in vals and all(vals[i] < vals[i + 1] for i in range(len(vals) - 1))
        print('  U7 %s monotonic in F' % ('ok ' if ok else 'FAIL'))
        if not ok:
            down('refute' if None not in vals else 'nc', 'U7 relation: %s' % means)
    print('VERDICT unit: %s%s' % (worst, ' - caps' if worst == 'Confirmed' else ''))
    for r in reasons:
        print('  reason: %s' % r)
    return 0


if __name__ == '__main__':
    sys.exit(main())
