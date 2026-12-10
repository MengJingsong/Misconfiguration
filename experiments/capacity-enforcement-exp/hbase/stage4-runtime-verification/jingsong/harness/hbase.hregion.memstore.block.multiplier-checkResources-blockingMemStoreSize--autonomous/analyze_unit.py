#!/usr/bin/env python3
"""Order 75 unit-tier analyzer (frozen bands B5, unit part). Usage: analyze_unit.py <dir>
<dir> holds caprow-lines.txt (the CAPROW lines of the surefire output) and the surefire summary
org.apache.hadoop.hbase.regionserver.TestBlockingMemStoreSizeCap.txt. Prints one line per band and a VERDICT line."""
import glob
import os
import re
import sys

MB = 1024 * 1024
# Frozen case list (B2b) and thread count; the pre-freeze end-to-end check overrides them with
# ANALYZE_CASES="1:1,1:2,2:1,1:0" ANALYZE_THREADS=2 (the instcheck subset).
CASES = [tuple(int(x) for x in c.split(':')) for c in
         os.environ.get('ANALYZE_CASES', '1:1,1:2,1:4,1:8,2:4,1:0').split(',')]
THREADS = os.environ.get('ANALYZE_THREADS', '8')


def human(size):  # StringUtils.humanSize (hbase-procedure), as used in the exception message
    for shift, unit in ((40, 'T'), (30, 'G'), (20, 'M'), (10, 'K')):
        if size >= (1 << shift):
            return '%.1f %s' % (size / float(1 << shift), unit)
    return '%.0f' % size


def parse(d):
    rows = []
    p = os.path.join(d, 'caprow-lines.txt')
    if os.path.exists(p):
        for line in open(p):
            line = line.strip()
            if not line.startswith('CAPROW '):
                continue
            head, _, msg = line.partition(' msg=')
            kv = dict(t.split('=', 1) for t in head.split()[1:] if '=' in t)
            if 'mode' not in kv:
                continue
            kv['msg'] = msg if (_ and msg != 'null') else None  # String.format prints a null message as 'null'
            rows.append(kv)
    tests = None
    for f in glob.glob(os.path.join(d, 'org.apache.hadoop.hbase.regionserver.TestBlockingMemStoreSizeCap.txt')):
        m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', open(f).read())
        if m:
            tests = tuple(int(x) for x in m.groups())
    return rows, tests


def main(d):
    rows, tests = parse(d)
    res = []  # (band, ok, text)
    single = {}
    conc = None
    try:
        for r in rows:
            if r['mode'] == 'single':
                single[(int(r['flush']) // MB, int(r['mult']))] = r
            elif r['mode'] == 'concurrent':
                conc = r
    except (KeyError, ValueError) as e:
        print('MALFORMED %r' % e)
    ok0 = tests is not None and tests[0] == 2 and all(c in single for c in CASES) and conc is not None \
        and conc.get('threads') == THREADS and all(int(single[c]['flushRead']) == c[0] * MB for c in CASES if c in single)
    res.append(('U0 validity', ok0, 'tests=%s single=%s concurrent=%s' % (tests, sorted(single), conc is not None)))
    if not ok0:
        for b, ok, t in res:
            print('%s: %s  %s' % (b, 'PASS' if ok else 'FAIL', t))
        print('VERDICT: Not confirmed (U0: missing or invalid readings)')
        return 'Not confirmed'
    g = lambda c, k: int(single[c][k])
    refute = []
    pos = [c for c in CASES if c[1] > 0]
    # U1: cap per case
    for c in pos:
        B = c[0] * MB * c[1]
        hF, ld, rej, hR = g(c, 'hFinal'), g(c, 'lastDelta'), single[c]['rejected'], g(c, 'hAfterRejects')
        msg = single[c]['msg'] or ''
        okm = msg.startswith('Over memstore limit=%s,' % human(B))
        ok = okm and B < hF <= B + ld and rej == '100/100' and hR == hF
        res.append(('U1 cap F=%dMiB m=%d' % tuple(c), ok, 'B=%d hFinal=%d lastDelta=%d over=%d rejected=%s hAfterRejects=%d msg=%r'
                    % (B, hF, ld, hF - B, rej, hR, msg[:40])))
        if not single[c]['msg']:
            refute.append('never rejected (%s)' % (c,))
        if hF - ld > B:
            refute.append('accepted a write while over the cap (%s)' % (c,))
        if hR != hF:
            refute.append('rejected writes reached the memstore (%s)' % (c,))
    # U2: constant per-put heap delta in the filed range
    lds = sorted(set(g(c, 'lastDelta') for c in pos))
    res.append(('U2 h constant', len(lds) == 1 and 1100 <= lds[0] <= 1300, 'lastDelta values %s' % lds))
    h = max(lds)
    # U3: scaling with m (successive doublings of m at the smallest F) and the product F x m
    acc = {c: g(c, 'accepted') for c in pos}
    f0 = min(c[0] for c in pos)
    ms = sorted(c[1] for c in pos if c[0] == f0)
    ratios = [acc[(f0, b)] / float(acc[(f0, a)]) for a, b in zip(ms, ms[1:])]
    okr = len(ratios) >= 1 and all(abs(r - 2.0) <= 0.01 for r in ratios)
    res.append(('U3 accepted doubles with m', okr, 'accepted %s ratios %s' % ([acc[(f0, m)] for m in ms],
                                                                         ['%.4f' % r for r in ratios])))
    if any(r < 1.5 for r in ratios):
        refute.append('accepted count does not scale with m')
    pairs = [(a, b) for a in pos for b in pos if a[0] > b[0] and a[0] * a[1] == b[0] * b[1]]
    ok4 = len(pairs) >= 1 and all(abs(acc[a] - acc[b]) <= 1 and abs(g(a, 'hFinal') - g(b, 'hFinal')) <= h
                                  for a, b in pairs)
    res.append(('U4 product F x m', ok4, '; '.join('accepted%s-accepted%s=%d hFinal %d vs %d' % (
        a, b, acc[a] - acc[b], g(a, 'hFinal'), g(b, 'hFinal')) for a, b in pairs)))
    # U5: a flush lifts the block
    ok5 = all(g(c, 'hAfterFlush') < g(c, 'lastDelta') and single[c]['acceptedAfterFlush'] == 'true' for c in pos)
    res.append(('U5 flush lifts the block', ok5, 'hAfterFlush %s acceptedAfterFlush %s' % (
        [g(c, 'hAfterFlush') for c in pos], [single[c]['acceptedAfterFlush'] for c in pos])))
    # U6: m = 0
    z = [c for c in CASES if c[1] == 0][0]
    ok6 = g(z, 'accepted') == 0 and g(z, 'hFinal') == g(z, 'h0') > 0 and (single[z]['msg'] or '').startswith(
        'Over memstore limit=0,') and single[z]['rejected'] == '100/100' and single[z]['acceptedAfterFlush'] == 'false'
    res.append(('U6 m=0', ok6, 'accepted=%d h0=%d hFinal=%d rejected=%s acceptedAfterFlush=%s msg=%r' % (
        g(z, 'accepted'), g(z, 'h0'), g(z, 'hFinal'), single[z]['rejected'], single[z]['acceptedAfterFlush'],
        (single[z]['msg'] or '')[:30])))
    # U7: concurrent overshoot
    B = 4 * MB
    th = int(conc['threads'])
    hF = int(conc['hFinal'])
    lim = B + th * 100 * h
    ok7 = int(conc['busyThreads']) == th and B < hF <= lim
    res.append(('U7 concurrent', ok7, 'hFinal=%d over=%d limit B+%d*100*h=%d busyThreads=%s' % (hF, hF - B, th, lim,
                                                                                               conc['busyThreads'])))
    if hF > lim:
        refute.append('concurrent overshoot above threads*100*h')
    for b, ok, t in res:
        print('%s: %s  %s' % (b, 'PASS' if ok else 'FAIL', t))
    if refute:
        print('VERDICT: Refuted (%s)' % '; '.join(refute))
        return 'Refuted'
    failed = [b for b, ok, _ in res if not ok]
    if not failed:
        print('VERDICT: Confirmed — caps')
        return 'Confirmed'
    print('VERDICT: Partial (failed: %s)' % ', '.join(failed))
    return 'Partial'


if __name__ == '__main__':
    main(sys.argv[1])
