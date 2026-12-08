#!/usr/bin/env python3
"""Applies the frozen unit criteria U1-U5 (case-amended A5) to rows-<run>.txt files. Written before the freeze.
Usage: check-unit.py <dir with rows-*.txt> ; prints PASS/MISS per criterion and run, INFO comparisons with predict-unit.py."""
import sys, re, glob, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
spec = importlib.util.spec_from_file_location('pu', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'predict-unit.py'))
pu = importlib.util.module_from_spec(spec); spec.loader.exec_module(pu)
EXPECT_L = {'L1M-r1': 1048576, 'L1M-r2': 1048576, 'L1M-r3': 1048576, 'L256K': 262144, 'L4M': 4194304}
def parse(line):
    m = re.match(r'CAP-ROW (\S+) (.*)', line)
    if not m: return None
    label, rest = m.groups()
    d = {'label': label}
    errpos = rest.find(' err=')
    if errpos >= 0: d['err'] = rest[errpos + 5:]; rest = rest[:errpos]
    for kv in rest.split():
        k, v = kv.split('=', 1); d[k] = int(v)
    return d
miss = 0; total = 0
def check(run, name, ok, note):
    global miss, total
    total += 1
    if not ok: miss += 1
    print('%s %-7s %-4s %s' % ('PASS' if ok else 'MISS', run, name, note))
d = sys.argv[1]
for run, L in EXPECT_L.items():
    f = os.path.join(d, 'rows-%s.txt' % run)
    if not os.path.exists(f): check(run, 'ALL', False, 'no rows file'); continue
    rows = [parse(l) for l in open(f, errors='replace') if l.startswith('CAP-ROW')]
    rows = [r for r in rows if r]
    env = [l for l in open(f, errors='replace') if l.startswith('CAP-ENV')]
    print('INFO %s %s' % (run, env[0].strip()[:300] if env else 'no CAP-ENV'))
    def get(label, n):
        for r in rows:
            if r['label'] == label and r['declared'] == n: return r
        return None
    # U4: limit read by reflection
    check(run, 'U4', all(r['limit'] == L for r in rows) and len(rows) == 16, 'limit=%s rows=%d' % (sorted(set(r['limit'] for r in rows)), len(rows)))
    # U1 + U2: rejected rows
    for lab, n, hdr, txt in ([('cap/challenge', x, 8, 'Sasl challenge too large(%d), max allowed is %d' % (x, L)) for x in (L + 1, 8 * L, 64 << 20)]
                             + [('cap/error-class', L + 1, 8, 'Exception class name length too large(%d), max allowed is %d' % (L + 1, L))]
                             + [('cap/error-msg', x, 45, 'Exception message length too large(%d), max allowed is %d' % (x, L)) for x in (L + 1, 8 * L)]):
        r = get(lab, n)
        if not r: check(run, 'U1', False, '%s %d missing' % (lab, n)); continue
        check(run, 'U1', r['err'].startswith('IOException:' + txt) and r['fedAtError'] == hdr and r['frames'] == 0,
              '%s N=%d err=%s fedAtError=%d frames=%d' % (lab, n, r['err'][:90], r['fedAtError'], r['frames']))
        check(run, 'U2', r['peakCumCap'] <= 64 and r['peakAllocHeap'] <= 64,
              '%s N=%d peakCumCap=%d peakAllocHeap=%d (<=64)' % (lab, n, r['peakCumCap'], r['peakAllocHeap']))
    # U3: admitted rows
    for n in (L // 2, L):
        r = get('cap/challenge', n)
        ok = r is not None and r['err'] == '-' and r['frames'] == 1 and r['maxFrame'] == 4 + n
        check(run, 'U3', ok, 'cap/challenge N=%d %s' % (n, r and 'err=%s frames=%d maxFrame=%d' % (r['err'], r['frames'], r['maxFrame'])))
    r = get('cap/error-msg', L // 2)
    check(run, 'U3', r is not None and r['err'].startswith('RemoteException:') and r['err'].endswith('(len=%d)' % (L // 2)),
          'cap/error-msg M=%d err=%s...%s' % (L // 2, r and r['err'][:16], r and r['err'][-16:]))
    # U5: controls
    for n in (L + 1, 8 * L, 64 << 20):
        r = get('ctl/lengthfield', n)
        ok = r is not None and r['err'] == '-' and r['frames'] == 1 and r['maxFrame'] == n + 8 and r['peakCumCap'] >= n + 8 and r['peakAllocHeap'] >= n - 65536
        check(run, 'U5', ok, 'ctl/lengthfield N=%d %s' % (n, r and 'frames=%d maxFrame=%d peakCumCap=%d peakAllocHeap=%d' % (r['frames'], r['maxFrame'], r['peakCumCap'], r['peakAllocHeap'])))
    for n in (L + 1, 8 * L, 64 << 20):
        r = get('ctl/blocking', n)
        ok = r is not None and r['err'] == '-' and r['seenBySaslClient'] == n and r['heapPeakDelta'] >= n
        check(run, 'U5', ok, 'ctl/blocking N=%d %s' % (n, r and 'seen=%d heapPeakDelta=%d err=%s' % (r['seenBySaslClient'], r['heapPeakDelta'], r['err'][:60])))
    # INFO: exact source-derived values (predict-unit.py) — not verdict criteria
    for lab, n, p in pu.readings(L):
        r = get(lab, n)
        if not r: continue
        diffs = [k for k in ('fed', 'frames', 'maxFrame', 'fedAtError', 'peakCumCap', 'peakAllocHeap') if r.get(k) != p[k]]
        print('INFO %-7s exact %-24s N=%-9d %s' % (run, lab, n, 'as predicted' if not diffs else 'differs: ' + ', '.join('%s=%s (pred %s)' % (k, r.get(k), p[k]) for k in diffs)))
print('SUMMARY unit criteria: %d checked, %d missed' % (total, miss))
