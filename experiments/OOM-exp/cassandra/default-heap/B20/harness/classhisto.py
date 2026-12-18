#!/usr/bin/env python3
"""A11 B20: the last complete class histogram in a JDK 11 -Xlog:classhisto*=trace log (one is printed before and one after
every Full GC). classhisto.py <classhisto.log>
Prints: histograms=<n> full_gcs=<n distinct GC ids>; then for the last complete histogram: uptime, kind (before/after full
gc), Total bytes, byte[] ([B) instances and bytes, byte[] share of Total, and the top 12 rows. 'none' if no histogram."""
import re, sys
H = []; cur = None
head = re.compile(r'^\[([0-9.]+)s\] (?:GC\((\d+)\) )?Class Histogram \((before|after) full gc\)\s*$')
row = re.compile(r'^\[[0-9.]+s\] GC\((\d+)\)\s+\d+:\s+(\d+)\s+(\d+)\s+(.*)$')
tot = re.compile(r'^\[[0-9.]+s\] GC\((\d+)\) Total\s+(\d+)\s+(\d+)\s*$')
try:
    lines = open(sys.argv[1], errors='replace').read().splitlines()
except OSError as e:
    print(f'none (unreadable: {e})'); sys.exit(0)
for l in lines:
    m = head.match(l)
    if m and not l.rstrip().endswith('ms'):
        cur = {'t': float(m.group(1)), 'kind': m.group(3), 'rows': [], 'total': None, 'gc': None}; continue
    if cur is None: continue
    m = row.match(l)
    if m: cur['gc'] = int(m.group(1)); cur['rows'].append((int(m.group(2)), int(m.group(3)), m.group(4).split(' (')[0])); continue
    m = tot.match(l)
    if m: cur['total'] = (int(m.group(2)), int(m.group(3))); H.append(cur); cur = None
if not H:
    print('none'); sys.exit(0)
gcs = {h['gc'] for h in H}
print(f'histograms={len(H)} full_gcs={len(gcs)}')
h = H[-1]
b = [r for r in h['rows'] if r[2] == '[B']
bi, bb = (b[0][0], b[0][1]) if b else (0, 0)
print(f"last: uptime={h['t']}s kind={h['kind']} full gc GC({h['gc']}) total_bytes={h['total'][1]} total_MiB={h['total'][1]/2**20:.0f} "
      f"byte[]_instances={bi} byte[]_MiB={bb/2**20:.0f} byte[]_share={bb/h['total'][1]:.3f}")
for r in h['rows'][:12]:
    print(f'  {r[1]/2**20:10.1f} MiB {r[0]:>11} {r[2]}')
