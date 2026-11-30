#!/usr/bin/env python3
"""Readings for the o202 cluster tier (B3f/B3g with S4-A8). usage: analyze-cluster.py <logs/cluster dir>"""
import csv, os, statistics, sys
MiB = 1 << 20; S = 8 * MiB
B = sys.argv[1]
runs = [('b64', 64, 'blocking'), ('b128', 128, 'blocking'), ('b256', 256, 'blocking'), ('u4096', 4096, 'uncapped'),
        ('nb64', 64, 'nonblocking'), ('sp128', 128, 'sparse')]
out = {}
for label, T, kind in runs:
    d = os.path.join(B, label)
    f = os.path.join(d, 'samples-%d.csv' % T)
    if not os.path.exists(f):
        print(label, 'missing'); continue
    rows = list(csv.DictReader(open(f)))
    ph = {}
    for l in open(os.path.join(d, 'phases.csv')):
        ms, name = l.strip().split(',')
        ph[name] = int(ms)
    for r in rows:
        for k in ('ms', 'A', 'D', 'J', 'N', 'L', 'free'):
            r[k] = int(r[k])
    pre_flush = [r for r in rows if r['ms'] < ph['flush']]
    during = [r for r in rows if ph['stress_start'] <= r['ms'] <= ph['stress_end']]
    first0 = next((r['ms'] for r in rows if r['P'] == '0'), None)
    endp = ph.get('release', ph['stop'])
    Amax = max(r['A'] for r in pre_flush); Dmax = max(r['D'] for r in pre_flush); Jmax = max(r['J'] for r in pre_flush)
    Nmax = max(r['N'] for r in rows if r['ms'] < endp)
    plateau = None
    if first0 is not None:
        pl = [r['A'] for r in rows if first0 <= r['ms'] <= ph['stress_end']]
        plateau = statistics.median(pl) if pl else None
    after0 = [r for r in rows if first0 is not None and first0 <= r['ms'] < endp]
    p_after = {v: sum(1 for r in after0 if r['P'] == v) for v in ('0', '1', 'E')}
    p_all = {v: sum(1 for r in rows if r['P'] == v) for v in ('0', '1', 'E')}
    q_all = {v: sum(1 for r in rows if r['Q'] == v) for v in ('0', '1', 'E')}
    over = [r for r in rows if r['ms'] < endp and (r['A'] > T * MiB + S or r['D'] > T * MiB + S)]
    over_ok = [r for r in over if r['P'] == '1']
    last_pre = [r for r in rows if r['ms'] < endp]
    lp = last_pre[-1]
    Lmax = max(r['L'] for r in rows)
    freemin = min(r['free'] for r in rows)
    rel = open(os.path.join(d, 'release.txt')).read().strip().splitlines() if os.path.exists(os.path.join(d, 'release.txt')) else []
    post_rel = [r for r in rows if 'release' in ph and r['ms'] >= ph['release']]
    print('== %s T=%d MiB (%s)  rows=%d  stress %.1f s' % (label, T, kind, len(rows), (ph['stress_end'] - ph['stress_start']) / 1000))
    print('  Amax(pre-flush)=%d (%.4f MiB)  Dmax=%d (%.4f MiB)  Jmax=%d (%.2f MiB)  T+S=%d  Nmax=%d' % (Amax, Amax / MiB, Dmax, Dmax / MiB, Jmax, Jmax / MiB, T * MiB + S, Nmax))
    print('  first P=0 at +%s ms after stress start; plateau(median A from first P=0 to stress end)=%s (%s MiB)' % (
        None if first0 is None else first0 - ph['stress_start'], plateau, None if plateau is None else '%.4f' % (plateau / MiB)))
    print('  P after first 0 (until release/stop): %s ; P all rows: %s ; Q all rows: %s ; Lmax=%d' % (p_after, p_all, q_all, Lmax))
    print('  rows with A or D > T+S before release: %d (of which P=1: %d)' % (len(over), len(over_ok)))
    print('  last row before release/stop (after flush): A=%d D=%d J=%d N=%d P=%s Q=%s  D<=A: %s' % (lp['A'], lp['D'], lp['J'], lp['N'], lp['P'], lp['Q'], lp['D'] <= lp['A']))
    print('  min free on volume: %d (%.2f GiB)' % (freemin, freemin / (1 << 30)))
    if rel: print('  release probes:', ' | '.join(x.split(' ', 1)[1][:40] for x in rel))
    if post_rel: print('  sampler rows after release: P=%s' % ''.join(r['P'] for r in post_rel))
    errs = sorted(set(r['perr'][:90] for r in rows if r['P'] != '1'))
    for e in errs[:3]: print('  P error text:', e)
    qerrs = sorted(set(r['qerr'][:90] for r in rows if r['Q'] != '1'))
    for e in qerrs[:3]: print('  Q error text:', e)
    out[label] = dict(T=T, plateau=plateau, Amax=Amax)
if all(out.get(k, {}).get('plateau') for k in ('b64', 'b128', 'b256')):
    print('plateau ratios 128/64 = %.3f, 256/128 = %.3f' % (out['b128']['plateau'] / out['b64']['plateau'], out['b256']['plateau'] / out['b128']['plateau']))
