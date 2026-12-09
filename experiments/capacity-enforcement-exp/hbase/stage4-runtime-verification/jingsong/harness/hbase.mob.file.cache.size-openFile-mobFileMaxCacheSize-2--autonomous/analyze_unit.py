#!/usr/bin/env python3
"""Frozen analysis of the unit tier (B2f/B2g as amended, A3-A5) for order 59.

Usage: analyze_unit.py <dir> [F K]
  <dir> holds lines-<method>.txt (the 'O59 ...' lines of each surefire fork) and <arm>/<phase>.heap.json.
  Methods: cap0 cap20 cap50 cap1000 (or, for known-answer/instcheck inputs, any lines-*.txt; the arm's C and
  F/K are read from its START line).
Prints one line per band (PASS/FAIL/MISSING), then 'UNIT VERDICT: <row>'.
"""
import glob
import json
import os
import re
import sys

N_UNIT = 4 * 1024 * 1024        # instrument/JVM allowance for live-heap deltas (A3)
ENTRY_LO, ENTRY_HI = 88, 160    # heap bytes per root-index entry: objects 88-120 + serialized block copy <= 40 (A3)
FIXED_HI = 65536                # fixed per-reader heap allowance (A3)
FDS_PER_READER = 2              # unit tier: data stream + .crc stream (ChecksumFSInputChecker), A3
SLACK = 2                       # +0..2 transient readers/fds allowance (A3)


def pred(c, n):
    """Cache size after n distinct sequential misses (A3 step 5)."""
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


def parse_lines(path):
    rows = []
    for line in open(path, errors='replace'):
        if not line.startswith('O59 ARM='):
            continue
        kv = dict(re.findall(r'(\w+)=(\S+)', line))
        rows.append(kv)
    return rows


def num(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def heap_classes(d, arm, phase):
    try:
        j = json.load(open(os.path.join(d, arm, phase + '.heap.json')))
        return {k.split('.')[-1]: v['instances'] for k, v in j['classes'].items()}, j.get('live_bytes')
    except Exception:
        return None, None


def analyze(d):
    out = []
    results = {}
    files = sorted(glob.glob(os.path.join(d, 'lines-*.txt')))
    if not files:
        out.append('MISSING no lines-*.txt in %s' % d)
        return out, 'Not confirmed', {}
    for f in files:
        rows = parse_lines(f)
        start = [r for r in rows if r.get('PHASE') == 'START']
        if not start:
            out.append('MISSING %s: no START line' % os.path.basename(f))
            results[os.path.basename(f)] = {'missing': True}
            continue
        arm = start[0]['ARM']
        c = num(start[0]['CAP'])
        F, K = num(start[0]['F']), num(start[0]['K'])
        s = {r['at']: r for r in rows if r.get('PHASE') == 'SAMPLE' and r.get('ARM') == arm}
        p1 = [r for r in rows if r.get('PHASE') == 'PASS1' and r.get('ARM') == arm]
        p2 = [r for r in rows if r.get('PHASE') == 'PASS2' and r.get('ARM') == arm]
        res = {'C': c, 'F': F, 'K': K, 'bands': [], 'missing': False}
        results[arm] = res

        def band(name, ok, detail):
            if ok is None:
                res['missing'] = True
                out.append('MISSING [%s C=%s] %s: %s' % (arm, c, name, detail))
            else:
                res['bands'].append((name, ok))
                out.append('%s [%s C=%s] %s: %s' % ('PASS' if ok else 'FAIL', arm, c, name, detail))

        if not all(k in s for k in ('before', 'p1', 'p2')) or not p1 or not p2:
            band('samples present', None, 'samples=%s pass1=%d pass2=%d' % (sorted(s), len(p1), len(p2)))
            continue
        b, a1, a2 = s['before'], s['p1'], s['p2']
        vals = [num(x.get(k)) for x in (b, a1, a2) for k in ('size', 'miss', 'evicted', 'mobFds', 'liveHeap')]
        if any(v is None for v in vals) or num(p1[0].get('badValues')) is None:
            band('readings numeric', None, 'a field is NA or malformed')
            continue
        # validity
        res['bad'] = num(p1[0]['badValues'])
        band('V1 pass-1 values resolved (512 B)', res['bad'] == 0, 'badValues=%d' % res['bad'])
        band('V2 before: size 0, miss 0, mobFds 0',
             num(b['size']) == 0 and num(b['miss']) == 0 and num(b['mobFds']) == 0,
             'size=%s miss=%s mobFds=%s' % (b['size'], b['miss'], b['mobFds']))
        # operand
        mx = max(num(p1[0]['maxSize']), num(p2[0]['maxSize']))
        pmax = 0 if c <= 0 else min(F, c + 1)
        res['max'] = mx
        band('U1 max size seen == %d' % pmax, mx == pmax, 'max=%d' % mx)
        e1 = pred(c, F) if c < F else (F if c > 0 else 0)
        e2 = pred(c, 2 * F) if c < F else (F if c > 0 else 0)
        res['size_p1'], res['size_p2'] = num(a1['size']), num(a2['size'])
        band('U1 size after pass 1 == %d' % e1, num(a1['size']) == e1, 'size=%s' % a1['size'])
        band('U1 size after pass 2 == %d' % e2, num(a2['size']) == e2, 'size=%s' % a2['size'])
        if c <= 0:
            em, ee = 0, 0
        elif c < F:
            em, ee = 2 * F, pred_evicted(c, 2 * F)
        else:
            em, ee = F, 0
        band('U2 miss/evicted after pass 2 == %d/%d' % (em, ee),
             num(a2['miss']) == em and num(a2['evicted']) == ee, 'miss=%s evicted=%s' % (a2['miss'], a2['evicted']))
        # resource: live readers, fds, heap
        cb, hb = heap_classes(d, arm, 'before')
        c2, h2 = heap_classes(d, arm, 'p2')
        n2 = num(a2['size'])
        if cb is None or c2 is None or hb is None or h2 is None:
            band('U3 live reader objects', None, 'heap json missing/NA')
            band('U5 live heap', None, 'heap json missing/NA')
        else:
            dr = c2['HFilePreadReader'] - cb['HFilePreadReader']
            res['dReaders'] = dr
            band('U3 live CachedMobFile after pass 2 == size (%d)' % n2, c2['CachedMobFile'] == n2,
                 'CachedMobFile=%d (before %d)' % (c2['CachedMobFile'], cb['CachedMobFile']))
            band('U3 delta HFilePreadReader in [size, size+%d]' % SLACK, n2 <= dr <= n2 + SLACK, 'delta=%d' % dr)
            dh = num(a2['liveHeap']) - num(b['liveHeap'])
            res['dHeap'] = dh
            lo = n2 * K * ENTRY_LO - N_UNIT
            hi = n2 * (K * ENTRY_HI + FIXED_HI) + N_UNIT
            band('U5 delta live heap in [%d, %d]' % (lo, hi), lo <= dh <= hi, 'delta=%d B (%.2f MiB)' % (dh, dh / 2**20))
        fd2 = num(a2['mobFds'])
        res['fds'] = fd2
        band('U4 MOB fds after pass 2 in [%d, %d]' % (FDS_PER_READER * n2, FDS_PER_READER * n2 + SLACK),
             FDS_PER_READER * n2 <= fd2 <= FDS_PER_READER * n2 + SLACK, 'mobFds=%d' % fd2)

    verdict = decide(results, out)
    return out, verdict, results


def decide(results, out):
    arms = {r['C']: r for r in results.values() if not r.get('missing') and 'C' in r}
    if any(r.get('missing') for r in results.values()) or not arms:
        return 'Not confirmed (a reading is missing or malformed)'
    if any(r.get('bad', 0) > 0 for r in arms.values()):
        return 'Not confirmed (MOB values not resolved: the MOB path was not taken)'
    ctrl = [r for c, r in arms.items() if c >= r['F']]
    binding = [r for c, r in arms.items() if 0 < c < r['F']]
    # B2g row 2: single-threaded max size > C+1
    for r in binding:
        if r['max'] > r['C'] + 1:
            return 'Refuted (row 2: single-threaded max size %d > C+1 = %d)' % (r['max'], r['C'] + 1)
    # B2g row 4: positive control
    for r in ctrl:
        if r['size_p2'] < 0.75 * r['F'] or r['dHeap'] < 0.5 * r['F'] * r['K'] * ENTRY_LO:
            return 'Not confirmed (row 4: positive control C=%d did not hold the readers)' % r['C']
    # B2g row 3: operand capped, resource grows with F
    for r in binding:
        for cr in ctrl:
            if r['fds'] >= 0.5 * cr['fds'] or r['dReaders'] >= 0.5 * cr['dReaders'] or r['dHeap'] >= 0.5 * cr['dHeap']:
                return 'Refuted (row 3: C=%d size capped but readers/fds/heap near the C=%d level)' % (r['C'], cr['C'])
    if all(ok for r in arms.values() for _, ok in r['bands']):
        return 'Confirmed (row 1: caps)'
    return 'Partial (a frozen band missed; no refuting or control row applies)'


if __name__ == '__main__':
    lines, verdict, _ = analyze(sys.argv[1])
    for l in lines:
        print(l)
    print('UNIT VERDICT: ' + verdict)
