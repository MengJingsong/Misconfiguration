#!/usr/bin/env python3
"""Applies the frozen cluster criteria C1-C5 (case-amended A10) to cluster-readings.txt, server-sent.txt, server-errors.txt.
Written before the freeze. Usage: check-cluster.py <cluster dir>"""
import sys, re, os
from collections import defaultdict
d = sys.argv[1]; L = 1048576; MiB = 1 << 20
probes = []
for line in open(os.path.join(d, 'cluster-readings.txt'), errors='replace'):
    if not line.startswith('PROBE '): continue
    p = {}
    m = re.search(r' rejectText=\[(.*?)\] ', line); p['rejectText'] = m.group(1) if m else None
    m = re.search(r' outcome=(\S+)', line); p['outcome'] = m.group(1) if m else None
    for k, v in re.findall(r' (\w+)=(-?\d+)\b', line.split(' rejectText=')[0] + ' ' + line.split('] ', 1)[-1].split(' outcome=')[0]):
        p[k] = int(v)
    for k in ('impl', 'mode', 'oom'):
        m = re.search(r' %s=(\S+)' % k, line); p[k] = m.group(1) if m else None
    probes.append(p)
miss = 0; total = 0
def check(name, ok, note):
    global miss, total
    total += 1
    if not ok: miss += 1
    print('%s %-3s %s' % ('PASS' if ok else 'MISS', name, note))
def runs(impl, mode, n): return [p for p in probes if p['impl'] == impl and p['mode'] == mode and p['n'] == n]
def fmt(p): return 'outcome=%s seen=%d old=%d heap=%d direct=%d jdkDirect=%d rejectText=[%s] remoteMsgLen=%d maxXRun=%d oom=%s' % (
    p['outcome'], p['maxChallengeSeen'], p['oldGenPeakDelta'], p['heapPeakDelta'], p['directPeakDelta'], p['jdkDirectPeakDelta'],
    p['rejectText'], p['remoteMsgLen'], p['maxXRun'], p['oom'])
print('INFO probe lines: %d (expected 36)' % len(probes))
check('C0', len(probes) == 36, 'all 36 runs produced a PROBE line')
# C1: stimulus delivered
sent = defaultdict(int)
for line in open(os.path.join(d, 'server-sent.txt')):
    m = re.match(r'\s*(\d+) Will send token of size (\d+)', line)
    if m: sent[int(m.group(2))] += int(m.group(1))
for n, need in ((524288, 3), (1048576, 3), (1048577, 6), (8388608, 6), (134217728, 6)):
    check('C1', sent[n] >= need, 'server sent a %d-byte challenge %d times (>= %d runs)' % (n, sent[n], need))
errs = defaultdict(int)
for line in open(os.path.join(d, 'server-errors.txt')):
    m = re.match(r'\s*(\d+) (\d+)$', line)
    if m: errs[int(m.group(2))] += int(m.group(1))
for m_, need in ((524288, 3), (1048577, 3), (8388608, 6)):
    check('C1', errs[m_] >= need, 'server SASL error entries with a %d-char message: %d (>= %d runs)' % (m_, errs[m_], need))
# C2 + C3: Netty runs past the limit
for mode, n, txt in [('challenge', x, 'Sasl challenge too large(%d), max allowed is %d' % (x, L)) for x in (1048577, 8388608, 134217728)] + \
                    [('error', x, 'Exception message length too large(%d), max allowed is %d' % (x, L)) for x in (1048577, 8388608)]:
    rs = runs('netty', mode, n)
    check('C2', len(rs) == 3, 'netty %s %d: %d runs' % (mode, n, len(rs)))
    for p in rs:
        check('C2', p['outcome'] == 'FAIL' and p['rejectText'] == txt and p['maxChallengeSeen'] == -1 and p['oom'] == 'none', 'netty %s %d %s' % (mode, n, fmt(p)))
        check('C3', p['oldGenPeakDelta'] <= 4 * MiB and p['directPeakDelta'] <= int(2.5 * MiB), 'netty %s %d old=%d (<=4 MiB) direct=%d (<=2.5 MiB)' % (mode, n, p['oldGenPeakDelta'], p['directPeakDelta']))
# C4: admitted up to L
for n in (524288, 1048576):
    for p in runs('netty', 'challenge', n):
        check('C4', p['outcome'] == 'OK' and p['maxChallengeSeen'] == n and p['directPeakDelta'] <= 3 * MiB, 'netty challenge %d %s' % (n, fmt(p)))
    check('C4', len(runs('netty', 'challenge', n)) == 3, 'netty challenge %d: 3 runs' % n)
for p in runs('netty', 'error', 524288):
    check('C4', p['outcome'] == 'FAIL' and (p['remoteMsgLen'] == 524288 or p['maxXRun'] == 524288) and p['rejectText'] == '-', 'netty error 524288 %s' % fmt(p))
# C5: positive control (blocking)
for n in (1048577, 8388608, 134217728):
    rs = runs('blocking', 'challenge', n)
    check('C5', len(rs) == 3, 'blocking challenge %d: %d runs' % (n, len(rs)))
    for p in rs:
        check('C5', p['outcome'] == 'OK' and p['maxChallengeSeen'] == n and p['oldGenPeakDelta'] >= n - MiB, 'blocking challenge %d %s' % (n, fmt(p)))
for p in runs('blocking', 'error', 8388608):
    check('C5', p['outcome'] == 'FAIL' and (p['remoteMsgLen'] == 8388608 or p['maxXRun'] == 8388608) and p['oldGenPeakDelta'] >= 8388608 - MiB, 'blocking error 8388608 %s' % fmt(p))
# Refuted-row screen (B3g row 3 as amended): any Netty run past the limit accepted, seen > L, OOM, or memory >= N/2
ref = [p for p in probes if p['impl'] == 'netty' and p['n'] > L and (p['outcome'] == 'OK' or p['maxChallengeSeen'] > L or p['oom'] != 'none'
       or p['oldGenPeakDelta'] >= p['n'] // 2 or p['directPeakDelta'] >= p['n'] // 2)]
print('%s REF refuted-row screen: %d Netty runs past the limit show acceptance/OOM/usage >= N/2' % ('FOUND' if ref else 'NONE', len(ref)))
# INFO
for impl, mode, n in [('netty', 'challenge', 524288), ('netty', 'challenge', 1048576), ('netty', 'error', 524288)]:
    for p in runs(impl, mode, n): print('INFO %s %s %d %s' % (impl, mode, n, fmt(p)))
print('SUMMARY cluster criteria: %d checked, %d missed' % (total, miss))
