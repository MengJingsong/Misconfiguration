#!/usr/bin/env python3
"""Unit-tier bands and verdict (B2f/B2g as amended A2/A3), order 105.

Usage: check-unit.py <nbb-readings.txt>
Reads the NBB / HEAP / ZERO / BEGIN / END lines written by TestNbBatchesBound and prints one line per band
(PASS / FAIL / MISS) and a final VERDICT line. Unknown or malformed lines are ignored.
"""
import json
import re
import sys

C = 65536
RUN_ARMS = ['N1', 'N2', 'N4', 'N8', 'N16', 'N4hold', 'quota']
INST_ARMS = ['N1', 'N2hold', 'quota']
ENTRY = 'org.apache.hadoop.hbase.wal.WAL$Entry'
KV_RE = re.compile(r'(\w+)=(\S*)')


def parse(path):
    nbb, heap, zero, begin, end = {}, {}, None, None, False
    with open(path, errors='replace') as f:
        for raw in f:
            line = raw.rstrip('\n')
            if line.startswith('BEGIN '):
                begin = dict(KV_RE.findall(line))
            elif line == 'END':
                end = True
            elif line.startswith('ZERO '):
                zero = dict(KV_RE.findall(line)).get('threw')
            elif line.startswith('NBB '):
                d = dict(KV_RE.findall(line))
                try:
                    rec = {k: int(d[k]) for k in ('n', 'quota', 'hold', 'queue', 'used', 's', 'k', 'inPut',
                                                    'qEntries', 'heldEntries')}
                except (KeyError, ValueError):
                    continue
                nbb[d.get('arm')] = rec
            elif line.startswith('HEAP '):
                m = re.match(r'HEAP arm=(\S+) phase=(\S+) (.*)$', line)
                if not m:
                    continue
                arm, phase, rest = m.groups()
                if rest.startswith('NA'):
                    heap[(arm, phase)] = None   # an unreadable reading: the band reads MISS
                    continue
                try:
                    j = json.loads(rest)
                    val = {'total': j['live_bytes'],
                           'entries': j.get('classes', {}).get(ENTRY, {}).get('instances')}
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue                    # a malformed line is ignored
                heap[(arm, phase)] = val
    return begin, end, nbb, heap, zero


def main(path):
    begin, end, nbb, heap, zero = parse(path)
    mode = (begin or {}).get('mode', 'run')
    arms = INST_ARMS if mode == 'instcheck' else RUN_ARMS
    print('mode', mode)
    if begin is None or not end or any(a not in nbb for a in arms):
        print('VERDICT Invalid run (readings incomplete: begin=%s end=%s arms=%s)' % (begin is not None, end,
                                                                                    sorted(nbb)))
        return
    svals = {nbb[a]['s'] for a in arms}
    s = nbb[arms[0]]['s']
    k = -(-C // s) if s > 0 else -1
    results = []  # (band, ok or None for missing, text)

    def band(name, ok, text):
        results.append((name, ok, text))
        print('%s %s %s' % ('PASS' if ok else ('MISS' if ok is None else 'FAIL'), name, text))

    band('s-constant', len(svals) == 1 and s > 0, 's values %s; k = ceil(C/s) = %d' % (sorted(svals), k))
    flat_used, notreached, bypass = [], False, False
    for a in arms:
        r = nbb[a]
        n = r['n']
        ent = (heap.get((a, 'plateau')) or {}).get('entries')
        if a == 'quota':
            m = -(-3 * C // s) if (3 * C) % s else 3 * C // s + 1
            q_exp = 3 if (3 * C) % s else 4
            band('quota.used', r['used'] == m * s, 'used %d, expected m*s = %d*%d = %d (quota 3C = %d)'
                 % (r['used'], m, s, m * s, 3 * C))
            band('quota.queue', r['queue'] == q_exp, 'queue %d, expected %d (< N=16)' % (r['queue'], q_exp))
            band('quota.notInPut', r['inPut'] == 0, 'reader in LinkedBlockingQueue.put: %d (expected 0)' % r['inPut'])
            band('quota.liveEntries', None if ent is None else (m <= ent <= m + 1),
                 'live WAL$Entry %s, expected [%d, %d]' % (ent, m, m + 1))
            continue
        b = n + 1 + r['hold']
        band('%s.queue' % a, r['queue'] == n, 'queue %d, expected N = %d' % (r['queue'], n))
        if r['queue'] < n:
            notreached = True
        band('%s.used' % a, r['used'] == b * k * s, 'used %d, expected (%d batches) * k * s = %d'
             % (r['used'], b, b * k * s))
        if r['used'] > (n + 2) * (C + s):
            bypass = True
        band('%s.inPut' % a, r['inPut'] == 1, 'reader blocked in LinkedBlockingQueue.put: %d' % r['inPut'])
        if r['hold']:
            band('%s.held' % a, r['heldEntries'] == k, 'held batch entries %d, expected k = %d'
                 % (r['heldEntries'], k))
        band('%s.liveEntries' % a, None if ent is None else (b * k <= ent <= b * k + 1),
             'live WAL$Entry %s, expected [%d, %d]' % (ent, b * k, b * k + 1))
        if not r['hold']:
            flat_used.append((n, r['used'], ent))
    if mode != 'instcheck':
        band('zero.rejected', zero == 'java.lang.IllegalArgumentException', 'N=0 construction threw %s' % zero)
    # recorded only: live-heap Total deltas
    for a in arms:
        pre, pl = heap.get((a, 'pre')), heap.get((a, 'plateau'))
        if pre and pl:
            print('RECORD %s live Total pre %d plateau %d delta %d; WAL$Entry pre %s'
                  % (a, pre['total'], pl['total'], pl['total'] - pre['total'], pre['entries']))
    flat = len(flat_used) >= 2 and len({u for _, u, _ in flat_used}) == 1
    heapflat = (len(flat_used) >= 2 and None not in [e for _, _, e in flat_used]
                and len({e for _, _, e in flat_used}) == 1)
    failed = [x for x in results if x[1] is not True]
    if bypass:
        print('VERDICT Refuted — does not cap (B2g row: used > (N+2)(C+s) with no quota binding)')
    elif flat and not notreached:
        print('VERDICT Refuted — does not cap (B2g row: used the same for every N while queue = N)')
    elif heapflat and not flat:
        print('VERDICT Refuted — does not cap (B2g row A3: accounted bytes follow N but live entries do not)')
    elif notreached:
        print('VERDICT Not confirmed (B2g row: queue < N, limit never reached); %d bands not passed' % len(failed))
    elif failed:
        print('VERDICT Not confirmed (bands not passed: %s)' % ', '.join(x[0] for x in failed))
    else:
        print('VERDICT Confirmed — caps (%d/%d bands)' % (len(results), len(results)))


if __name__ == '__main__':
    main(sys.argv[1])
