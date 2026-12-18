#!/usr/bin/env python3
"""Post-hoc, NOT frozen, not a verdict input: max STW share over 60 s windows from Cassandra's GCInspector lines
(system.log; INFO for GCs >= 200 ms), because the shipped GC log (10 x 10 MB, heap*=trace) rotates out the early run.
GCInspector logs at the end of each collection; a collection of d ms logged at time e is taken as [e-d, e].
usage: gcinspector-stw.py <system.log.warn-gc.gz> <t0_ms> [end_t_s]"""
import gzip, re, sys, datetime
f, t0 = sys.argv[1], int(sys.argv[2]); end = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
iv = []
for ln in gzip.open(f, 'rt', errors='replace'):
    m = re.search(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d,\d{3}) GCInspector\.java:\d+ - (G1 \w+ Generation) GC in (\d+)ms', ln)
    if not m: continue
    e = datetime.datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M:%S,%f').replace(tzinfo=datetime.timezone.utc).timestamp()
    e = (e * 1000 - t0) / 1000; d = int(m.group(3)) / 1000
    if e - d < end: iv.append((e - d, e, m.group(2)))
iv.sort(); mg = []
for a, b, k in iv:                      # merge overlaps (log lines can lag; never count a second twice)
    if mg and a <= mg[-1][1]: mg[-1] = (mg[-1][0], max(mg[-1][1], b), mg[-1][2])
    else: mg.append((a, b, k))
best = (0, None)
for s in [x[0] for x in iv] + [x[1] - 60 for x in iv]:
    tot = sum(max(0, min(b, s + 60) - max(a, s)) for a, b, _ in mg)
    if tot / 60 > best[0]: best = (tot / 60, s)
old = [x for x in iv if 'Old' in x[2]]
print(f'gcinspector_n={len(iv)} old_n={len(old)} total_s={sum(b-a for a,b,_ in mg):.1f} '
      f'max60_share={best[0]:.3f} at_t={best[1] if best[1] is None else round(best[1],1)} '
      f'longest_s={max([b-a for a,b,_ in iv] or [0]):.2f} first_t={iv[0][0] if iv else None:.1f}' if iv else 'none')
