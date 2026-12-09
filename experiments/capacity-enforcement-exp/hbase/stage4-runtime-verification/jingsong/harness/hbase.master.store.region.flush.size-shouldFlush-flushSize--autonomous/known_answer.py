#!/usr/bin/env python3
"""Order 57: known-answer inputs for analyze_unit.py and analyze_cluster.py (analysis-script freeze).
Builds hand-made inputs under known-answer/ (next to this file), runs both analyzers and compares the VERDICT line
with the expected one. Usage: known_answer.py  (exit 0 iff every case matches)."""
import json, os, shutil, subprocess, sys

H = os.path.dirname(os.path.abspath(__file__))
K = os.path.join(H, 'known-answer')
MIB = 1 << 20
C, S = 1152, 512


def cap(arm, rep, F, T, N, mx, entries, hend, kvd, blocked=0, c=C, s=S):
    W = N * c + s
    return ('CAP arm=%s rep=%d F=%d T=%d N=%d c=%d s=%d W=%d maxW=%d maxS=%d max=%d files=%d f2files=0 hend=%d '
            'blocked=%d kvBase=2 kvEnd=%d kvDelta=%d totBase=1 totEnd=2 totDelta=1 writeMs=1 samples=1\n'
            'FLUSHES arm=%s rep=%d entries=%s\n') % (arm, rep, F, T, N, c, s, W, mx, mx, mx, len(entries), hend, blocked,
                                                    kvd + 2, kvd, arm, rep, ','.join(map(str, entries)))


def good_rep(arm, rep, F, T, N=65536):
    per = F // C + 1                              # cells per flush (heap just above F)
    if N * C + S <= F:                            # control
        return cap(arm, rep, F, T, N, N * C + S, [], N * C + S, N)
    k = N // per
    rest = N - k * per
    if rest * C + S >= F:                         # keep the remainder under F
        k += 1; rest = N - k * per
    hend = rest * C + S if rest > 0 else 0
    return cap(arm, rep, F, T, N, int(1.4 * F), [per] * k, hend, rest)


def unit_inputs():
    arms = [('F1M-T1', MIB, 1), ('F4M-T1', 4 * MIB, 1), ('F16M-T1', 16 * MIB, 1), ('F128M-T1', 128 * MIB, 1),
            ('F1M-T8', MIB, 8)]
    good = ''.join(good_rep(a, r, F, T) for a, F, T in arms for r in (1, 2, 3))
    cases = {}
    cases['u-pass.txt'] = (good, 'Confirmed - caps', True)
    # refute: max above 4F + T*c + 1024 in one rep
    bad = good.replace(cap('F4M-T1', 2, 4 * MIB, 1, 0, 0, [], 0, 0).split(' N=')[0], 'XX', 0)
    lines = good.splitlines(True)
    for i, ln in enumerate(lines):
        if ln.startswith('CAP arm=F4M-T1 rep=2 '):
            parts = ln.split(' ')
            parts = [('max=%d' % (16 * MIB + 2048 + C)) if p.startswith('max=') else p for p in parts]
            lines[i] = ' '.join(parts)
    cases['u-refute-max.txt'] = (''.join(lines), 'Refuted', True)
    # malformed line + missing rep
    lines = [ln for ln in good.splitlines(True) if not ln.startswith(('CAP arm=F16M-T1 rep=3 ', 'FLUSHES arm=F16M-T1 rep=3 '))]
    lines.append('CAP arm=F16M-T1 rep=3 F=16777216 T=1 garbage\n')
    cases['u-malformed-missing.txt'] = (''.join(lines), 'Not confirmed', True)
    # NA: c = 0 in one rep (failed reading)
    lines = good.splitlines(True)
    for i, ln in enumerate(lines):
        if ln.startswith('CAP arm=F1M-T8 rep=1 '):
            lines[i] = ln.replace(' c=%d ' % C, ' c=0 ')
    cases['u-na.txt'] = (''.join(lines), 'Not confirmed', True)
    # control failed: F128 rep flushes once
    lines = good.splitlines(True)
    for i, ln in enumerate(lines):
        if ln.startswith('CAP arm=F128M-T1 rep=1 '):
            lines[i] = ln.replace(' files=0 ', ' files=1 ')
        if ln.startswith('FLUSHES arm=F128M-T1 rep=1 '):
            lines[i] = 'FLUSHES arm=F128M-T1 rep=1 entries=100\n'
    cases['u-control-fail.txt'] = (''.join(lines), 'Not confirmed', True)
    return cases


def fin(n, h, enc='abc123'):
    return ('%d:2026-12-08T20:00:00,000 INFO  [x] regionserver.HRegion: Finished flush of dataSize ~1 MB/%d, '
            'heapSize ~1 MB/%d, currentSize=0 B/0 for %s in 10ms, sequenceid=5, compaction requested=false\n') % (n, h - 100, h, enc)


def cluster_arm(base, name, F, wl, forced, P, R, nsamp=60, nerr=0, knob=True, e2=True, extra=''):
    d = os.path.join(base, name)
    os.makedirs(d)
    with open(os.path.join(d, 'cluster-run.log'), 'w') as f:
        f.write('=== cluster-run.sh main %s F=%d alters=50 start\n' % (name, F))
        if knob:
            f.write('KNOB-OK flushSize=%d\n' % F)
    with open(os.path.join(d, 'flush-lines.txt'), 'w') as f:
        f.write('10:2026 INFO MasterRegionFlusherAndCompactor: Constructor flushSize=%d, flushPerChanges=1000000\n' % F)
        n = 20
        for h in wl:
            f.write('%d:2026 INFO HRegion: Flushing abc123 4/4 column families, dataSize=1 MB heapSize=1 MB\n' % n); n += 1
            f.write(fin(n, h)); n += 1
        f.write('%d:2026 INFO HMaster: Force flush master local region.\n' % n); n += 1
        f.write(fin(n, forced)); n += 1
        f.write(fin(n, 4096)); n += 1               # close flush
        f.write(extra)
    B = 100 * MIB
    json.dump({'live_bytes': B}, open(os.path.join(d, 'heap-B.json'), 'w'))
    json.dump({'live_bytes': B + R + forced}, open(os.path.join(d, 'heap-E1.json'), 'w'))
    if e2:
        json.dump({'live_bytes': B + R}, open(os.path.join(d, 'heap-E2.json'), 'w'))
    with open(os.path.join(d, 'samples.jsonl'), 'w') as f:
        for i in range(nsamp):
            f.write(json.dumps({'epoch': i, 'live_bytes': B + int(P * (i + 1) / nsamp), 'kv': 1}) + '\n')
        for i in range(nerr):
            f.write(json.dumps({'epoch': i, 'error': 'InstanceNotFound'}) + '\n')
    return d


def cluster_cases():
    out = {}
    W = 250 * MIB

    def std(base, mod=None):
        arms = []
        for F, P in ((8, 40), (32, 70), (128, 160)):
            Fb = F * MIB
            per = Fb + 3 * MIB
            k = int((W - 5 * MIB) // per) if F < 128 else 1
            wl = [per] * k
            forced = W - sum(wl)
            if F < 128 and forced > Fb:
                forced = Fb - MIB
            kw = dict(F=Fb, wl=wl, forced=forced, P=P * MIB, R=30 * MIB)
            if mod:
                mod(F, kw)
            arms.append(cluster_arm(base, 'F%d-r1' % F, **kw))
        return arms
    cases = [('c-pass', None, 'Confirmed - caps'),
             ('c-refute-over', lambda F, kw: kw['wl'].__setitem__(0, 4 * kw['F'] + 2 * MIB) if F == 8 else None, 'Refuted'),
             ('c-malformed-noE2', lambda F, kw: kw.update(e2=False, extra='99:garbled Finished flush of heapSize ~ x\n') if F == 32 else None, 'Not confirmed'),
             ('c-na-samples', lambda F, kw: kw.update(nsamp=0, nerr=30) if F == 128 else None, 'Not confirmed'),
             ('c-subF', lambda F, kw: kw['wl'].extend([MIB, MIB]) if F == 8 else None, 'Not confirmed')]
    for name, mod, exp in cases:
        base = os.path.join(K, name)
        out[name] = (std(base, mod), exp)
    return out


def main():
    if os.path.exists(K):
        shutil.rmtree(K)
    os.makedirs(K)
    results, allok = [], True
    for name, (text, exp, main_mode) in unit_inputs().items():
        p = os.path.join(K, name)
        open(p, 'w').write(text)
        r = subprocess.run([sys.executable, os.path.join(H, 'analyze_unit.py'), p] + (['--main'] if main_mode else []),
                           stdout=subprocess.PIPE, universal_newlines=True)
        v = [ln for ln in r.stdout.splitlines() if ln.startswith('VERDICT')][-1].split(': ', 1)[1]
        ok = v == exp
        allok &= ok
        results.append(('analyze_unit.py', name, exp, v, ok))
    for name, (dirs, exp) in cluster_cases().items():
        r = subprocess.run([sys.executable, os.path.join(H, 'analyze_cluster.py')] + dirs + ['--main'],
                           stdout=subprocess.PIPE, universal_newlines=True)
        open(os.path.join(K, name + '.out'), 'w').write(r.stdout)
        v = [ln for ln in r.stdout.splitlines() if ln.startswith('VERDICT')][-1].split(': ', 1)[1]
        ok = v == exp
        allok &= ok
        results.append(('analyze_cluster.py', name, exp, v, ok))
    with open(os.path.join(K, 'RESULTS.txt'), 'w') as f:
        for row in results:
            line = '%s | %s | expected %s | actual %s | %s' % (row[0], row[1], row[2], row[3], 'MATCH' if row[4] else 'MISMATCH')
            print(line); f.write(line + '\n')
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())
