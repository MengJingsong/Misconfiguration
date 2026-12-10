#!/usr/bin/env python3
"""Order 72 unit-tier analyzer (B2f/B2g as amended A2-A3, 2026-12-10).

Usage: analyze_unit.py <readings.txt> [N]      (N = puts per case, default 60000; the instcheck used 12000)
Reads the IMF-RESULT lines of the probe and checks the frozen bands U1-U7 per case; prints one line per band and
a final 'UNIT-VERDICT: <Confirmed — caps | Refuted — caps... | Partial | Not confirmed>' line.
Predictions are computed from the source formulas (A1 of the case, CompactingMemStore.java:133-149):
  T = (long)(factor * 268435456) / numCFs  (factor set), or chunksize - 4 (factor unset)
  c = 1052, n = T // c + 1, s = n * c, k = N // n, r = N - k * n, W = N * c
"""
import re
import sys

C = 1052
FLUSH = 268435456
CASES = {  # label: (factor, chunk, cfs, threads, replay, role)
    'u1': (None, None, 1, 1, False, 'cap'), 'u2': (None, 1048576, 1, 1, False, 'cap'),
    'u3': (0.005, None, 1, 1, False, 'cap'), 'u4': (0.02, None, 1, 1, False, 'cap'),
    'u5': (0.1, None, 1, 1, False, 'cap'), 'u6': (0.5, None, 1, 1, False, 'control'),
    'u7': (0.02, None, 2, 1, False, 'cap'), 'u8': (0.02, None, 1, 8, False, 'cap'),
    'u9': (0.02, None, 1, 1, True, 'replay'),
}
ALLOW_CELLS = 2  # U7: instrument exact (live class histogram after full GC); no other MSLAB cell object expected


def t_exp(factor, chunk, cfs):
    if factor is not None and factor != 0.0:
        return int(factor * FLUSH) // max(cfs, 1)
    return (chunk if chunk is not None else 2097152) - 4


def parse(path):
    res, errs = {}, []
    for line in open(path, errors='replace'):
        line = line.rstrip('\r\n')  # a line counts only if it starts with the tag (no leading text)
        if line.startswith('IMF-ERROR'):
            errs.append(line)
        if not line.startswith('IMF-RESULT '):
            continue
        f = line.split()
        if len(f) < 3:
            continue
        kv = {}
        for tok in f[2:]:
            if '=' in tok:
                k, v = tok.split('=', 1)
                kv[k] = v
        res[f[1]] = kv
    return res, errs


def ival(kv, key):
    v = kv.get(key)
    if v is None or not re.fullmatch(r'-?\d+', v):
        raise ValueError('missing or non-numeric %s=%r' % (key, v))
    return int(v)


def main():
    path = sys.argv[1]
    N = int(sys.argv[2]) if len(sys.argv) > 2 else 60000
    W = N * C
    res, errs = parse(path)
    fails = {'U1': [], 'cap': [], 'control': [], 'replay': [], 'other': []}
    refute = []
    missing = []
    for e in errs:
        print('ERROR-LINE', e)
    for lab, (fac, ch, cfs, thr, rep, role) in CASES.items():
        kv = res.get(lab)
        if kv is None:
            missing.append(lab)
            print('%s MISSING' % lab)
            continue
        try:
            T = ival(kv, 'T'); cell = ival(kv, 'cell'); fl = ival(kv, 'flushes'); mx = ival(kv, 'maxActive')
            aal = ival(kv, 'activeAfterLoad'); ae = ival(kv, 'activeEnd'); rd = ival(kv, 'regionDataSize')
            skip = ival(kv, 'skipListCells'); cs = ival(kv, 'cslmSegs')
            lcb = ival(kv, 'liveCellsBefore'); lca = ival(kv, 'liveCellsAfter')
            pushed = kv.get('flushedSizes(distinct)')
            if pushed is None or not re.fullmatch(r'\[(\d+(,\d+)*)?\]', pushed):
                raise ValueError('flushedSizes malformed %r' % pushed)
            pushed = [int(x) for x in pushed.strip('[]').split(',') if x]
            segs = kv.get('segs', '')
            seglist = [s.split(':') for s in segs.split(',') if s]
            if any(len(s) != 3 for s in seglist):
                raise ValueError('segs malformed %r' % segs)
        except ValueError as e:
            missing.append(lab)
            print('%s MALFORMED %s' % (lab, e))
            continue
        Te = t_exp(fac, ch, cfs)
        n = Te // C + 1; s = n * C; k = N // n; r = N - k * n
        ok1 = (T == Te and cell == C and kv.get('cms') == 'RecordingCMS')
        print('%s U1 T=%d expected %d, cell=%d expected %d, cms=%s -> %s' % (lab, T, Te, cell, C, kv.get('cms'),
                                                                          'PASS' if ok1 else 'FAIL'))
        if not ok1:
            fails['U1'].append(lab)
        chk = []
        if role in ('cap', 'control'):
            exp_fl = k
            exp_push = [s] if k > 0 else []
            exp_max = s if k > 0 else W
            exp_end = r * C
            exp_rd = W
        else:  # replay: no in-memory flush during the load, one push of W after stopReplayingFromWAL, then 1 cell
            exp_fl = 1; exp_push = [W]; exp_max = W; exp_end = C; exp_rd = W + C
        chk.append(('U2 flushes', fl, exp_fl, fl == exp_fl))
        chk.append(('U3 pushed sizes', pushed, exp_push, pushed == exp_push))
        chk.append(('U4 maxActive', mx, exp_max, mx == exp_max and (role != 'cap' or mx <= T + C)))
        if role == 'replay':
            chk.append(('U5 activeAfterLoad', aal, W, aal == W))
        chk.append(('U5 activeEnd', ae, exp_end, ae == exp_end))
        chk.append(('U6 regionDataSize', rd, exp_rd, rd == exp_rd))
        dlive = lca - lcb
        if role == 'cap':
            cs_segs = [x for x in seglist if x[0] == 'CSLMImmutableSegment' and int(x[1]) > 0]
            mut = [x for x in seglist if x[0] == 'MutableSegment']
            segok = all(int(x[1]) == n for x in cs_segs) and len(mut) == 1 and int(mut[0][1]) == r
            chk.append(('U7 skip-list cells = r + j*n (j=%d), each pipeline skip-list segment n=%d, active r=%d' % (cs, n, r),
                        skip, r + cs * n, skip == r + cs * n and segok))
            chk.append(('U7 live cell objects delta = skipListCells +-%d' % ALLOW_CELLS, dlive, skip,
                        abs(dlive - skip) <= ALLOW_CELLS))
        elif role == 'control':
            chk.append(('U7 live cell objects delta = N +-%d (control)' % ALLOW_CELLS, dlive, N,
                        abs(dlive - N) <= ALLOW_CELLS and skip == N))
        else:
            print('%s U7 recorded only: skipListCells=%d liveCellsDelta=%d segs=%s' % (lab, skip, dlive, segs))
        for name, got, exp, ok in chk:
            print('%s %s=%s expected %s -> %s' % (lab, name, got, exp, 'PASS' if ok else 'FAIL'))
            if not ok:
                fails[role].append('%s:%s' % (lab, name.split()[0]))
        # refutation evidence (B2g rows 'claim wrong'), only meaningful when T is as traced
        if role == 'cap' and ok1:
            if mx > T + C or any(p > T + C for p in pushed) or len(set(pushed)) > 1:
                refute.append('%s: active segment past T+c (maxActive=%d, pushed=%s, T+c=%d)' % (lab, mx, pushed, T + C))
            if k > 0 and fl == 0:
                refute.append('%s: no in-memory flush (flushes=0, activeEnd=%d)' % (lab, ae))
        print('%s recorded: storeHeap=%s regionHeap=%s segs=%s loadMs=%s liveNode %s->%s liveTotal %s->%s' % (
            lab, kv.get('storeHeap'), kv.get('regionHeap'), segs, kv.get('loadMs'), kv.get('liveNodeBefore'),
            kv.get('liveNodeAfter'), kv.get('liveTotalBefore'), kv.get('liveTotalAfter')))
    print('SUMMARY fails=%s missing=%s refute=%s' % (fails, missing, refute))
    if missing or errs:
        v = 'Not confirmed'
    elif fails['U1']:
        v = 'Not confirmed'
    elif refute and not fails['control']:
        v = 'Refuted — does not cap'
    elif fails['control'] or fails['cap']:
        v = 'Not confirmed'
    elif fails['replay']:
        v = 'Partial'
    else:
        v = 'Confirmed — caps'
    print('UNIT-VERDICT: %s' % v)


if __name__ == '__main__':
    main()
