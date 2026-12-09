#!/usr/bin/env python3
"""Heap after GC (whole heap, from each GC event's 'NK->MK(TK)' total) in a window of rs-gc.log.
Usage: gcheap.py <run dir> [from_epoch to_epoch]. Default window: the hold (last_frame_m .. close_m from meta.txt).
Prints: n events, min / last heap-after (MB), slope (MB/min) of a least-squares fit of the per-minute minima."""
import datetime, re, sys
R = sys.argv[1]
meta = dict(l.strip().split('=', 1) for l in open(R + '/meta.txt') if '=' in l)
if len(sys.argv) > 3: a, b = float(sys.argv[2]), float(sys.argv[3])
else: a, b = float(meta.get('last_frame_m', 0)), float(meta.get('close_m', 1e18))
ev = []
for l in open(R + '/rs-gc.log'):
    m = re.match(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+)([+-]\d{4})', l)
    if not m: continue
    t = datetime.datetime.strptime(m.group(1) + m.group(2), '%Y-%m-%dT%H:%M:%S.%f%z').timestamp()
    tot = re.findall(r'(\d+)K->(\d+)K\((\d+)K\), [\d.]+ secs\]', l)
    if tot and a <= t <= b: ev.append((t, int(tot[-1][1]) * 1024 / 1e6))
if not ev: print('no GC events in window'); sys.exit()
mins = {}
for t, h in ev: k = int((t - a) // 60); mins[k] = min(mins.get(k, 1e18), h)
xs = sorted(mins); slope = 0.0
if len(xs) > 1:
    mx = sum(xs) / len(xs); my = sum(mins[x] for x in xs) / len(xs)
    slope = sum((x - mx) * (mins[x] - my) for x in xs) / sum((x - mx) ** 2 for x in xs)
print('events %d  min %.1f MB  last %.1f MB  per-minute minima %s  slope %.2f MB/min' % (
    len(ev), min(h for _, h in ev), ev[-1][1], [round(mins[x], 1) for x in xs], slope))
