#!/usr/bin/env python3
"""Frozen analysis of the cluster tier (B3f/B3g as amended, A6-A8) for order 59.

Usage: analyze_cluster.py <readings-dir> <F> <K>
  <readings-dir> = $RUN/c-<label>/readings: samples.txt ('O59C ARM=.. CAP=.. PHASE=base|p1|p2 ...' lines) and
  <arm>/client.txt ('pass1: MOBCAP cmd=read ok=.. bad=..', 'pass2: ...').
Arms are taken from samples.txt; an arm with C >= F is a positive control (no binding cap).
Prints one line per band (PASS/FAIL/MISSING), then 'CLUSTER VERDICT: <row>'.
"""
import os
import re
import sys

N_CLUSTER = 12 * 1024 * 1024    # RegionServer background allowance for live-heap deltas (A7)
ENTRY_LO, ENTRY_HI = 88, 160    # heap bytes per root-index entry: objects 88-120 + serialized block copy <= 40 (A3/A7)
FIXED_HI = 65536                # fixed per-reader heap allowance
FDS_PER_READER = 1              # cluster tier: HFileSystem on LocalFileSystem keeps one raw stream (A7)
SLACK = 2


def pred(c, n):
    if c <= 0:
        return 0
    if n <= c + 1:
        return n
    k0 = int(c * 0.5)
    return k0 + 1 + ((n - c - 2) % (c + 1 - k0))


def pred_evicted(c, n):
    if c <= 0 or n <= c + 1:
        return 0
    k0 = int(c * 0.5)
    per = c + 1 - k0
    return ((n - c - 2) // per + 1) * per


def num(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def analyze(d, F, K):
    out = []
    samples = {}
    path = os.path.join(d, 'samples.txt')
    if not os.path.exists(path):
        return ['MISSING samples.txt'], 'Not confirmed (a reading is missing or malformed)'
    for line in open(path, errors='replace'):
        if not line.startswith('O59C ARM='):
            continue
        kv = dict(re.findall(r'(\w+)=(\S+)', line))
        samples.setdefault(kv['ARM'], {})[kv['PHASE']] = kv
    res = {}
    for arm, ph in samples.items():
        any_s = next(iter(ph.values()))
        c = num(any_s.get('CAP'))
        r = {'C': c, 'bands': [], 'missing': False}
        res[arm] = r

        def band(name, ok, detail):
            if ok is None:
                r['missing'] = True
                out.append('MISSING [%s C=%s] %s: %s' % (arm, c, name, detail))
            else:
                r['bands'].append((name, ok))
                out.append('%s [%s C=%s] %s: %s' % ('PASS' if ok else 'FAIL', arm, c, name, detail))

        # client validity
        bad = None
        cpath = os.path.join(d, arm, 'client.txt')
        if os.path.exists(cpath):
            reads = [dict(re.findall(r'(\w+)=(\S+)', l)) for l in open(cpath)
                     if re.match(r'^pass[12]: MOBCAP cmd=read ', l)]
            exc = [l for l in open(cpath) if 'Exception' in l]
            if len(reads) == 2 and all(num(x.get('ok')) is not None for x in reads):
                bad = sum(num(x['bad']) for x in reads) + sum(F - num(x['ok']) for x in reads) + len(exc)
        if bad is None:
            band('V1 client read passes present', None, 'client.txt missing or incomplete')
        else:
            r['bad'] = bad
            band('V1 both read passes: %d values of 512 B, no exception' % F, bad == 0, 'bad=%d' % bad)
        if not all(p in ph for p in ('base', 'p1', 'p2')):
            band('samples present', None, 'phases=%s' % sorted(ph))
            continue
        b, a1, a2 = ph['base'], ph['p1'], ph['p2']
        need = ['mobFds', 'liveHeap', 'CachedMobFile', 'HFilePreadReader', 'jmxCount', 'jmxMiss', 'jmxEvicted']
        if any(num(x.get(k)) is None for x in (b, a1, a2) for k in need):
            band('readings numeric', None, 'a field is NA: ' + ' '.join(
                '%s.%s' % (p, k) for p, x in (('base', b), ('p1', a1), ('p2', a2)) for k in need if num(x.get(k)) is None))
            continue
        band('V2 base: CachedMobFile 0, jmxCount 0, jmxMiss 0, mobFds 0',
             all(num(b[k]) == 0 for k in ('CachedMobFile', 'jmxCount', 'jmxMiss', 'mobFds')),
             'CachedMobFile=%s jmxCount=%s jmxMiss=%s mobFds=%s' % (b['CachedMobFile'], b['jmxCount'], b['jmxMiss'], b['mobFds']))
        ctrl = c >= F
        e1 = F if ctrl else pred(c, F)
        e2 = F if ctrl else pred(c, 2 * F)
        if c <= 0:
            e1 = e2 = 0
        r['size'] = num(a2['CachedMobFile'])
        r['maxcount'] = max(num(x[k]) for x in (a1, a2) for k in ('CachedMobFile', 'jmxCount'))
        band('C1 cache count after pass 1 == %d (live CachedMobFile and JMX)' % e1,
             num(a1['CachedMobFile']) == e1 and num(a1['jmxCount']) == e1,
             'CachedMobFile=%s jmxCount=%s' % (a1['CachedMobFile'], a1['jmxCount']))
        band('C1 cache count after pass 2 == %d (live CachedMobFile and JMX)' % e2,
             num(a2['CachedMobFile']) == e2 and num(a2['jmxCount']) == e2,
             'CachedMobFile=%s jmxCount=%s' % (a2['CachedMobFile'], a2['jmxCount']))
        if c <= 0:
            em, ee = 0, 0
        elif ctrl:
            em, ee = F, 0
        else:
            em, ee = 2 * F, pred_evicted(c, 2 * F)
        band('C2 JMX miss/evicted after pass 2 == %d/%d' % (em, ee),
             num(a2['jmxMiss']) == em and num(a2['jmxEvicted']) == ee,
             'miss=%s evicted=%s' % (a2['jmxMiss'], a2['jmxEvicted']))
        n2 = e2
        dr = num(a2['HFilePreadReader']) - num(b['HFilePreadReader'])
        r['dReaders'] = dr
        band('C3 delta HFilePreadReader in [%d, %d]' % (n2, n2 + SLACK), n2 <= dr <= n2 + SLACK, 'delta=%d' % dr)
        fd2 = num(a2['mobFds'])
        r['fds'] = fd2
        band('C4 MOB fds after pass 2 in [%d, %d]' % (FDS_PER_READER * n2, FDS_PER_READER * n2 + SLACK),
             FDS_PER_READER * n2 <= fd2 <= FDS_PER_READER * n2 + SLACK, 'mobFds=%d' % fd2)
        dh = num(a2['liveHeap']) - num(b['liveHeap'])
        r['dHeap'] = dh
        lo = n2 * K * ENTRY_LO - N_CLUSTER
        hi = n2 * (K * ENTRY_HI + FIXED_HI) + N_CLUSTER
        band('C5 delta live heap in [%d, %d]' % (lo, hi), lo <= dh <= hi, 'delta=%d B (%.2f MiB)' % (dh, dh / 2**20))
    return out, decide(res, F, K)


def decide(res, F, K):
    if not res or any(r['missing'] for r in res.values()):
        return 'Not confirmed (a reading is missing or malformed)'
    if any(r.get('bad', 0) > 0 for r in res.values()):
        return 'Not confirmed (reads failed or values not resolved; B3g row 6 / control check)'
    ctrl = [r for r in res.values() if r['C'] >= F]
    binding = [r for r in res.values() if 0 < r['C'] < F]
    if not ctrl:
        return 'Not confirmed (no positive-control arm)'
    for r in binding:
        if r['maxcount'] > r['C'] + 1:
            return 'Refuted (row 2: cache count %d > C+1 = %d)' % (r['maxcount'], r['C'] + 1)
    for r in ctrl:
        if r['fds'] < 0.5 * F * FDS_PER_READER or r['dHeap'] < 0.5 * F * K * ENTRY_LO:
            return 'Not confirmed (row 4: positive control C=%d did not hold the readers)' % r['C']
    for r in binding:
        for cr in ctrl:
            if r['fds'] >= 0.5 * cr['fds'] or r['dReaders'] >= 0.5 * cr['dReaders'] or r['dHeap'] >= 0.5 * cr['dHeap']:
                return 'Refuted (row 3: C=%d count capped but fds/readers/heap near the C=%d level)' % (r['C'], cr['C'])
    if all(ok for r in res.values() for _, ok in r['bands']):
        return 'Confirmed (row 1: caps)'
    return 'Partial (a frozen band missed; no refuting or control row applies)'


if __name__ == '__main__':
    lines, verdict = analyze(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
    for l in lines:
        print(l)
    print('CLUSTER VERDICT: ' + verdict)
