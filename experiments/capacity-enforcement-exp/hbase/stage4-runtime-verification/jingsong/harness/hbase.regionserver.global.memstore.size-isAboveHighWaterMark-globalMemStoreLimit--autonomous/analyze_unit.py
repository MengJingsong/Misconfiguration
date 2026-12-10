#!/usr/bin/env python3
"""Order 85 unit-tier analysis (frozen with case-amended.md, A2 + A5 of 2026-12-10).

Usage: analyze_unit.py <readings.txt> <stalled arm> [<stalled arm> ...] --control <arm>
readings.txt holds 'GMC-RESULT <arm> k=v ...', 'GMC-LOG <arm> k=v ...' and 'GMC-ERROR <arm> ...' lines.
Per arm prints 'VALID <arm> ok|bad <why>', 'BAND <arm> <name> PASS|FAIL|NA <detail>', 'REC <arm> ...' (recorded only);
finally 'UNIT-VERDICT <verdict> | <reasons>'.
Frozen bands (A2): stalled arm: B1 maxHeap >= lowMark; B2 maxHeap <= limit + 8 * batchHeap; B3 blockedMs > 0 and
'Blocking updates' lines >= 1. Control arm: B2 only.
Validity (A2): no GMC-ERROR; GMC-RESULT and GMC-LOG present; tooBusy == 0; regions == 1; limit in
frac * heapMaxStart * [0.999, 1.001] (MemorySizeUtil reads the MXBean max; Parallel GC
max = 3 GiB minus one survivor space); batchHeap in [1,000,000, 1,200,000]; rows == 100 * (1 + writers * perWriter);
tuneOn=false; toomanywals == 0.
Verdict mapping (A5): any invalid arm -> Not confirmed; else any B2 FAIL -> Refuted — does not cap; else any B1/B3 FAIL
-> Not confirmed (limit never reached / no disallow evidence); else Confirmed — caps.
"""
import sys

GIB3 = 3 * 1024 ** 3


def parse(path):
    res, logs, errs = {}, {}, {}
    try:
        lines = open(path, errors='replace').read().splitlines()
    except OSError:
        lines = []
    for ln in lines:
        f = ln.split()
        if len(f) < 2:
            continue
        tag, arm = f[0], f[1]
        kv = {}
        for t in f[2:]:
            if '=' in t:
                k, v = t.split('=', 1)
                kv[k] = v
        if tag == 'GMC-RESULT':
            res[arm] = kv
        elif tag == 'GMC-LOG':
            logs[arm] = kv
        elif tag == 'GMC-ERROR':
            errs.setdefault(arm, []).append(ln)
    return res, logs, errs


def num(d, k):
    try:
        return float(d[k]) if '.' in d[k] else int(d[k])
    except (KeyError, ValueError, TypeError):
        return None


def main(argv):
    if '--control' not in argv or len(argv) < 4:
        print(__doc__)
        return 2
    i = argv.index('--control')
    path, stalled, controls = argv[1], argv[2:i], argv[i + 1:]
    res, logs, errs = parse(path)
    invalid, b2fail, b13fail = [], [], []
    for arm in stalled + controls:
        is_ctl = arm in controls
        r, lg = res.get(arm), logs.get(arm)
        why = []
        if arm in errs:
            why.append('GMC-ERROR')
        if r is None:
            why.append('no GMC-RESULT')
        if lg is None:
            why.append('no GMC-LOG')
        if r is not None:
            vals = {k: num(r, k) for k in ('frac', 'limit', 'lowMark', 'maxHeap', 'maxData', 'batchHeap',
                                           'blockedMs', 'tooBusy', 'perWriter', 'writers', 'rows', 'regions')}
            if any(v is None for v in vals.values()):
                why.append('NA field ' + ','.join(k for k, v in vals.items() if v is None))
            else:
                if vals['tooBusy'] != 0:
                    why.append('tooBusy=%d' % vals['tooBusy'])
                if vals['regions'] != 1:
                    why.append('regions=%d' % vals['regions'])
                hms = num(r, 'heapMaxStart') or 0
                lo, hi = 0.999 * vals['frac'] * hms, 1.001 * vals['frac'] * hms
                if not lo <= vals['limit'] <= hi:
                    why.append('limit %d not in [%d,%d]' % (vals['limit'], lo, hi))
                if not 1000000 <= vals['batchHeap'] <= 1200000:
                    why.append('batchHeap %d out of [1e6,1.2e6]' % vals['batchHeap'])
                if vals['rows'] != 100 * (1 + vals['writers'] * vals['perWriter']):
                    why.append('rows %d != expected' % vals['rows'])
        if lg is not None:
            if lg.get('tuneOn') != 'false':
                why.append('tuneOn=%s' % lg.get('tuneOn'))
            if lg.get('toomanywals') != '0':
                why.append('toomanywals=%s' % lg.get('toomanywals'))
        print('VALID %s %s %s' % (arm, 'bad' if why else 'ok', '; '.join(why) or '-'))
        if why:
            invalid.append(arm)
            for b in (['B2'] if is_ctl else ['B1', 'B2', 'B3']):
                print('BAND %s %s NA invalid arm' % (arm, b))
            continue
        lim, low, mx, bh = vals['limit'], vals['lowMark'], vals['maxHeap'], vals['batchHeap']
        ub = lim + 8 * bh
        ok2 = mx <= ub
        print('BAND %s B2 %s maxHeap=%d <= limit+8*batchHeap=%d (over limit by %d = %.2f batches)'
              % (arm, 'PASS' if ok2 else 'FAIL', mx, ub, mx - lim, (mx - lim) / bh))
        if not ok2:
            b2fail.append(arm)
        if not is_ctl:
            ok1 = mx >= low
            print('BAND %s B1 %s maxHeap=%d >= lowMark=%d' % (arm, 'PASS' if ok1 else 'FAIL', mx, low))
            nb = lg.get('blocking')
            try:
                nbi = int(nb)
            except (TypeError, ValueError):
                nbi = None
            ok3 = None if nbi is None else (vals['blockedMs'] > 0 and nbi >= 1)
            print('BAND %s B3 %s blockedMs=%d blocking_lines=%s' % (arm, {None: 'NA', True: 'PASS', False: 'FAIL'}[ok3],
                                                                   vals['blockedMs'], nb))
            if not ok1 or ok3 is not True:
                b13fail.append(arm)
        print('REC %s frac=%s limit=%d lowMark=%d maxHeap=%d maxData=%d maxData<maxHeap=%s blockedMs=%d '
              'blocking=%s unblocking=%s atOrAbove=%s samples=%s preFlushDelayed=%s loadMs=%s heapMaxStart=%s'
              % (arm, r.get('frac'), lim, low, mx, vals['maxData'], vals['maxData'] < mx, vals['blockedMs'],
                 lg.get('blocking'), lg.get('unblocking'), r.get('atOrAbove'), r.get('samples'),
                 r.get('preFlushDelayed'), r.get('loadMs'), r.get('heapMaxStart')))
    mh = {a: num(res.get(a, {}), 'maxHeap') for a in stalled}
    if all(v for v in mh.values()) and stalled:
        base = mh[stalled[0]]
        print('REC ratio ' + ' : '.join('%s=%.2f' % (a, v / base) for a, v in mh.items()))
    if invalid:
        v, why = 'Not confirmed', 'invalid arm(s) ' + ','.join(invalid)
    elif b2fail:
        v, why = 'Refuted — does not cap', 'maxHeap above limit + 8 batches in ' + ','.join(b2fail)
    elif b13fail:
        v, why = 'Not confirmed', 'limit not reached or no block evidence in ' + ','.join(b13fail)
    else:
        v, why = 'Confirmed — caps', 'all bands pass in %d arms' % len(stalled + controls)
    print('UNIT-VERDICT %s | %s' % (v, why))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
