#!/usr/bin/env python3
"""Cluster-tier bands and verdict (B3f/B3g as amended A5/A6), order 105.

Usage: check-cluster.py <outdir>   (reads <outdir>/*.readings.txt written by run-cluster.sh)
Prints one line per band (PASS / FAIL / MISS) and a final VERDICT line. Unknown or malformed lines are ignored;
an unreadable value (NA, empty, bad JSON) makes the band MISS, never PASS.
"""
import glob
import json
import os
import re
import sys

C16, C64 = 16777216, 67108864
Q40, QDEF = 41943040, 268435456
S_SET = (65746, 65754, 65762, 65770)  # A5: accounted bytes per PE entry from source: 65,746 + 8 per present
#   optional WALKey long (nonceGroup, nonce, origLogSeqNum); every variant gives k = 256 (16 MiB), 1021 (64 MiB), m = 638 (40 MiB)
S_MAX = 66000                   # filed per-entry upper allowance used in the bypass row
MIB = 1 << 20
ENTRY = 'org.apache.hadoop.hbase.wal.WAL$Entry'
KV_RE = re.compile(r'(\w+)=(\S*)')


def ceil(a, b):
    return -(-a // b)


def num(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def parse(path):
    d = {'gauge': {}, 'heap': {}, 'end': False}
    for raw in open(path, errors='replace'):
        line = raw.rstrip('\n')
        tag = line.split(' ', 1)[0]
        rest = line[len(tag) + 1:]
        if tag == 'RUN':
            d['run'] = dict(KV_RE.findall(rest))
        elif tag == 'INIT':
            d['init'] = rest
        elif tag == 'GAUGE':
            kv = dict(KV_RE.findall(rest))
            d['gauge'][kv.get('phase')] = num(kv.get('value'))
        elif tag == 'HEAP':
            m = re.match(r'phase=(\S+) ?(.*)$', rest)
            if not m:
                continue
            try:
                j = json.loads(m.group(2))
                d['heap'][m.group(1)] = (j['live_bytes'], j['classes'][ENTRY]['instances'])
            except (ValueError, KeyError, TypeError):
                d['heap'][m.group(1)] = None
        elif tag in ('PLATEAU', 'DRAINED'):
            d[tag.lower()] = num(dict(KV_RE.findall(rest)).get('reached'))
        elif tag == 'JSTACK':
            kv = dict(KV_RE.findall(rest))
            d['inPut'] = num(kv.get('inPut'))
        elif tag == 'QUOTAWARN':
            d['quotawarn'] = num(rest.strip())
        elif tag == 'END':
            d['end'] = True
    return d


def main(outdir):
    files = sorted(glob.glob(os.path.join(outdir, '*.readings.txt')))
    runs = {}
    for f in files:
        d = parse(f)
        if 'run' in d:
            runs[d['run']['name']] = d
    mode = 'instcheck' if any(n.startswith('I') for n in runs) else 'run'
    expect = ['I1', 'I2'] if mode == 'instcheck' else ['P1N1', 'P1N3', 'P1N6', 'P2Q40', 'P3DEF']
    print('mode', mode, 'runs', sorted(runs))
    missing = [n for n in expect if n not in runs or not runs[n]['end']]
    if missing:
        print('VERDICT Invalid run (runs missing or incomplete: %s)' % missing)
        return
    results = []

    def band(name, ok, text):
        results.append((name, ok))
        print('%s %s %s' % ('PASS' if ok else ('MISS' if ok is None else 'FAIL'), name, text))

    p1, p1ent, info = [], [], {}
    for name in expect:
        d = runs[name]
        r = d['run']
        n = 1 if r['n'] == 'default' else int(r['n'])
        c = C64 if r['c'] == 'default' else int(r['c'])
        q = QDEF if r['quota'] == 'absent' else int(r['quota'])
        kind = 'control' if q == Q40 else ('defaults' if r['c'] == 'default' else 'p1')
        G = d['gauge'].get('plateau')
        base, pl, dr = d['heap'].get('base'), d['heap'].get('plateau'), d['heap'].get('drain')
        init = d.get('init', '')
        band('%s.init' % name, ('replicationBatchSizeCapacity=%d' % c in init
                                and 'replicationBatchQueueCapacity=%d' % n in init), init[-120:])
        band('%s.plateau' % name, d.get('plateau') == 1 if d.get('plateau') is not None else None,
             'plateau reached=%s' % d.get('plateau'))
        if kind == 'control':
            exp = {s: ceil(Q40, s) for s in S_SET}          # entries m with used = m*s >= quota
            gex = sorted({m * s for s, m in exp.items()})
            ent_lo = min(exp.values())
            ent_hi = max(exp.values()) + 1
            band('%s.gauge' % name, None if G is None else G in gex, 'G %s, expected one of %s (quota 40 MiB)'
                 % (G, gex))
            band('%s.disallow' % name, None if d.get('quotawarn') is None else
                 (d.get('quotawarn') >= 1 and d.get('inPut') == 0),
                 'quota WARN lines %s; reader in put %s (expected >=1 and 0)' % (d.get('quotawarn'), d.get('inPut')))
        else:
            ks = {s: ceil(c, s) for s in S_SET}
            gex = sorted({(n + 2) * k * s for s, k in ks.items()})
            ent_lo = (n + 2) * min(ks.values())
            ent_hi = (n + 2) * max(ks.values()) + 1
            band('%s.gauge' % name, None if G is None else G in gex,
                 'G %s, expected (N+2)*k*s, one of %s' % (G, gex))
            band('%s.disallow' % name, None if d.get('inPut') is None else d.get('inPut') == 1,
                 'reader thread blocked in LinkedBlockingQueue.put: %s' % d.get('inPut'))
        dent = None if (base is None or pl is None) else pl[1] - base[1]
        band('%s.liveEntries' % name, None if dent is None else ent_lo <= dent <= ent_hi,
             'delta live WAL$Entry %s, expected [%d, %d]' % (dent, ent_lo, ent_hi))
        dlive = None if (base is None or pl is None) else pl[0] - base[0]
        if G is None or dlive is None:
            band('%s.liveHeap' % name, None, 'delta live %s, G %s' % (dlive, G))
        else:
            band('%s.liveHeap' % name, 0.95 * G <= dlive <= G + 24 * MIB,
                 'delta live %d (%.2f MiB), expected [0.95 G, G + 24 MiB] = [%.2f, %.2f] MiB'
                 % (dlive, dlive / MIB, 0.95 * G / MIB, (G + 24 * MIB) / MIB))
        gd = d['gauge'].get('drain')
        dd = None if (base is None or dr is None) else dr[1] - base[1]
        band('%s.drain' % name, None if (gd is None or dd is None or d.get('drained') is None) else
             (d.get('drained') == 1 and gd == 0 and 0 <= dd <= 1),
             'drained %s, gauge %s, delta live WAL$Entry after drain %s (expected 1, 0, [0, 1])'
             % (d.get('drained'), gd, dd))
        print('RECORD %s G=%s (%.3f MiB) base gauge=%s plateau2=%s dlive=%s dentries=%s drain dlive=%s'
              % (name, G, (G or 0) / MIB, d['gauge'].get('base'), d['gauge'].get('plateau2'), dlive, dent,
                 None if (base is None or dr is None) else dr[0] - base[0]))
        info[name] = (kind, n, c, G, dlive, dent)
        if kind == 'p1':
            p1.append((n, c, G, dlive))
            p1ent.append((n, c, dent))
    failed = [x[0] for x in results if x[1] is not True]
    ctrl = [v for v in info.values() if v[0] == 'control']
    p1g = [g for _, _, g, _ in p1]
    if any(not runs[n].get('plateau') for n in expect if info[n][0] == 'p1') or None in p1g or 0 in p1g:
        print('VERDICT Not confirmed (B3g row: plateau never reached or gauge 0/unreadable: source not running)')
        return
    if any(g > (n + 2) * (c + S_MAX) for n, c, g, _ in p1):
        print('VERDICT Refuted — does not cap (B3g row: gauge past (N+2)(C+s) with quota 1 GiB)')
        return
    if len(p1) >= 2 and max(p1g) - min(p1g) < C16:
        print('VERDICT Refuted — does not cap (B3g row: gauge identical across N)')
        return
    if ctrl and ctrl[0][3] is not None and ctrl[0][3] >= 6 * C16:
        print('VERDICT Not confirmed (B3g row: control did not cap; quota not applied)')
        return
    p1live = [x for _, _, _, x in p1]
    if (len(p1) >= 2 and None not in p1live and max(p1live) - min(p1live) < C16
            and all(not ok for nm, ok in results if nm.endswith('.liveHeap') and info[nm.split('.')[0]][0] == 'p1')):
        print('VERDICT Refuted — does not cap (B3g row: gauge follows N but live heap does not move)')
        return
    if not failed:
        print('VERDICT Confirmed — caps (%d/%d bands)' % (len(results), len(results)))
        return
    # B3g row 2: every Phase-1 gauge at (N+1)*B (shipper batch not counted) and nothing else missed
    nplus1 = (all(any(g == (n + 1) * ceil(c, s) * s for s in S_SET) for n, c, g, _ in p1)
              and all(e is not None and (n + 1) * ceil(c, S_SET[0]) <= e <= (n + 1) * ceil(c, S_SET[0]) + 1
                      for n, c, e in p1ent))
    others = [f for f in failed if not ((f.endswith('.gauge') or f.endswith('.liveEntries'))
                                        and info[f.split('.')[0]][0] == 'p1')]
    if nplus1 and not others:
        print('VERDICT Confirmed — caps (B3g row: plateau at (N+1)*B, shipper batch not counted)')
        return
    print('VERDICT Not confirmed (bands not passed: %s)' % ', '.join(failed))


if __name__ == '__main__':
    main(sys.argv[1])
