#!/usr/bin/env python3
# B3 readings from run1/b3/<tag>/ (histo.txt, inPut.txt, gc.log, datadb-sizes.txt, out.txt). Usage: analyze-b3.py <run1/b3>
import os, re, sys, glob, statistics as st
D = sys.argv[1]; MiB = 1048576
R = {}
for d in sorted(glob.glob(os.path.join(D, 'r[0-9]*'))):
    tag = os.path.basename(d)
    samples = []; cur = None
    for l in open(os.path.join(d, 'histo.txt')):
        if l.startswith('T '): cur = {'t': int(l.split()[1]), 'buf': 0, 'total': None}; samples.append(cur)
        elif 'Buffer' in l and cur is not None: cur['buf'] = int(l.split()[1])
        elif l.startswith('Total') and cur is not None: cur['total'] = int(l.split()[2])
    samples = [s for s in samples if s['total'] is not None]
    ip = [int(x) for x in open(os.path.join(d, 'inPut.txt')).read().split()] if os.path.exists(os.path.join(d, 'inPut.txt')) else []
    sizes = [int(x) for x in open(os.path.join(d, 'datadb-sizes.txt')).read().split()]
    gc = open(os.path.join(d, 'gc.log')).read()
    full = [int(x) for x in re.findall(r'Pause Full \([^)]*\)\s+\d+M->(\d+)M', gc)]
    out = open(os.path.join(d, 'out.txt')).read()
    fin = re.search(r'Finished writing ([\d.]+)GB', out)
    oom = 'OutOfMemoryError' in out
    t0 = samples[0]['t'] if samples else 0
    tot = [s['total'] for s in samples]
    rest = samples[2:]
    flat = None
    if len(rest) >= 2:
        mid = rest[0]['t'] + (rest[-1]['t'] - rest[0]['t']) / 2
        a = [s['total'] for s in rest if s['t'] <= mid]; b = [s['total'] for s in rest if s['t'] > mid]
        if a and b: flat = (max(a), max(b), max(b) / max(a))
    r = dict(n=len(samples), P=max(tot) if tot else None, P0=tot[0] if tot else None, buf_max=max(s['buf'] for s in samples) if samples else None,
             buf_seq=[s['buf'] for s in samples], total_mib_seq=[round(x / MiB) for x in tot], flat=flat,
             inPut_n=len(ip), inPut_ge1=sum(1 for x in ip if x >= 1), inPut_frac=(sum(1 for x in ip if x >= 1) / len(ip)) if ip else None,
             inPut_max=max(ip) if ip else None,
             datadb_n=len(sizes), datadb_median_mib=round(st.median(sizes) / MiB, 2) if sizes else None,
             datadb_min_max_mib=(round(min(sizes) / MiB, 2), round(max(sizes) / MiB, 2)) if sizes else None, datadb_within10pct=sum(1 for x in sizes if abs(x / MiB - int(tag.split('-S')[1].split('-')[0])) <= 0.1 * int(tag.split('-S')[1].split('-')[0])), gc_full_after_max=max(full) if full else None, nfull=len(full),
             finished=fin.group(1) if fin else None, oom=oom, duration_s=round((samples[-1]['t'] - t0) / 1000) if samples else None)
    R[tag] = r
    print('==', tag)
    for k, v in r.items(): print(f'  {k}: {v}')
def P(prefix):
    for t, r in R.items():
        if t.startswith(prefix): return r
r1, r2, r3, r4 = P('r1-'), P('r2-'), P('r3-'), P('r4-')
if r1 and r2 and r3:
    d128 = (r3['P'] - r1['P']) / MiB; d64 = (r2['P'] - r1['P']) / MiB
    print('P(16)=%.1f P(64)=%.1f P(128)=%.1f MiB; P(128)-P(16)=%.1f (pred 270-670); P(64)-P(16)=%.1f (pred 115-290); ratio=%.3f (S4-A6 [1.75,2.92])'
          % (r1['P'] / MiB, r2['P'] / MiB, r3['P'] / MiB, d128, d64, d128 / d64 if d64 else float('nan')))
    print('implied k: from 128-16: %.2f, from 64-16: %.2f' % (d128 / 224, d64 / 96))
if r2 and r4:
    a = (r4['P'] - r4['P0']) / MiB; b = (r2['P'] - r2['P0']) / MiB
    print('RUN4: P-P0=%.1f MiB vs 2x run2 (P-P0)=%.1f MiB ratio=%.3f (pred 2 +-25%%)' % (a, 2 * b, a / b if b else float('nan')))
for t, r in R.items():
    if t.startswith('r5') and r2: print('RUN %s: P/P(2)=%.3f (pred within 15%%)' % (t, r['P'] / r2['P']))
    if t.startswith('r6'):
        for t5, r5 in R.items():
            if t5.startswith('r5') and t5.split('-')[-1] == t.split('-')[-1]: print('RUN %s vs %s: final Total/P(5)=%.3f max/P(5)=%.3f' % (t, t5, (r['total_mib_seq'][-1] * MiB) / r5['P'], r['P'] / r5['P']))
