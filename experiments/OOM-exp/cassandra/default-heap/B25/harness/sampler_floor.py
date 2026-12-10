#!/usr/bin/env python3
"""A17 B25, descriptive only (written after DT-1, not a verdict input; DESIGN.FROZEN.md §7 is unchanged): from the 500 ms JMX
sampler.csv of a lifetime, the old-gen usage after the last collection (G1 Old Gen CollectionUsage) at the end of every 10th
session, its least-squares slope per session over all completed sessions, K_pool max, and the largest share of wall time spent
in old-generation (mixed/Full) collections over any 60 s window (G1 Old Generation CollectionTime). Reason: the shipped gc.log
rotation (10 x 10 MB with heap*=trace) keeps only the last seconds of a 31 GiB lifetime (DT-1: 12 s), so the frozen gc.log STW
reading covers too little; the sampler covers the whole lifetime.
usage: sampler_floor.py <logs-dir-of-lifetime>"""
import json, sys

d = sys.argv[1]
s = json.load(open(d + '/summary.json'))
sess = [x for x in s.get('sessions', []) if x.get('endpoint') != 'oom']
rows = []
lines = open(d + '/sampler.csv').read().splitlines()
cols = lines[0].split(',')
for l in lines[1:]:
    p = l.split(',')
    if len(p) == len(cols) and all(x.lstrip('-').isdigit() for x in p[:8]):
        rows.append({c: int(v) for c, v in zip(cols[:8], p[:8])})


def at(ms):
    best = None
    for r in rows:
        if r['ms'] <= ms:
            best = r
        else:
            break
    return best


ends = []
for i, x in enumerate(sess):
    nxt = sess[i + 1]['s_ms'] if i + 1 < len(sess) else x['s_ms'] + 16000
    r = at(nxt)
    ends.append((x['k'], round(r['old_coll_used'] / 1048576) if r else None))
ys = [(k, v) for k, v in ends if v is not None]
slope = None
if len(ys) >= 3:
    n = len(ys); mx = sum(k for k, _ in ys) / n; my = sum(v for _, v in ys) / n
    slope = round(sum((k - mx) * (v - my) for k, v in ys) / sum((k - mx) ** 2 for k, _ in ys), 1)
share, j = 0.0, 0
for i, r in enumerate(rows):
    while rows[j]['ms'] < r['ms'] - 60000:
        j += 1
    if r['ms'] - rows[j]['ms'] >= 55000:
        share = max(share, (r['old_ms'] - rows[j]['old_ms']) / (r['ms'] - rows[j]['ms']))
print(json.dumps({'old_after_coll_MiB_every10': [e for e in ends if e[0] % 10 == 0 or e is ends[-1]],
                  'slope_MiB_per_session': slope, 'K_pool_max_MiB': round(max(r['K_pool'] for r in rows) / 1048576) if rows else None,
                  'old_gc_time_max_share_60s': round(share, 3), 'old_gc_count_end': rows[-1]['old_n'] if rows else None,
                  'samples': len(rows)}))
