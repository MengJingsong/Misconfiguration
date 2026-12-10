#!/usr/bin/env python3
# B23 A17 (added after the freeze, descriptive only; not used by verdict.py): per-minute n1 STW share, Full-GC count and
# heap after GC from n1's GC log, and K / acked writes / old gen from poll1.log, relative to load start. usage: stw_timeline.py <run dir>
import sys, os, re, glob, datetime
d = sys.argv[1]
drv = open(f'{d}/logs/driver.log').read(); L0 = float(re.search(r'^(\d+\.\d+) .* load start', drv, re.M).group(1))
TS = re.compile(r'^\[(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})([+-]\d{4})\]')
STOP = re.compile(r'Total time for which application threads were stopped: ([0-9.]+) seconds')
FULL = re.compile(r'Pause Full .* (\d+)M->(\d+)M\((\d+)M\) ([0-9.]+)ms')
stw = {}; full = {}; after = {}
for f in glob.glob(f'{d}/n1/logs/gc.log*'):
    for l in open(f, errors='replace'):
        m = TS.match(l)
        if not m: continue
        t = datetime.datetime.strptime(m.group(1) + m.group(2), '%Y-%m-%dT%H:%M:%S.%f%z').timestamp() - L0
        if t < 0: continue
        mi = int(t // 60)
        s = STOP.search(l)
        if s: stw[mi] = stw.get(mi, 0) + float(s.group(1))
        g = FULL.search(l)
        if g: full[mi] = full.get(mi, 0) + 1; after[mi] = int(g.group(2))
rows = {}
L = open(f'{d}/logs/poll1.log').read().split('\n'); h = L[0].split()
for l in L[1:]:
    x = l.split()
    if len(x) == len(h) and x[0].isdigit():
        r = dict(zip(h, map(int, x))); t = r['epoch_ms'] / 1000 - L0
        if t >= 0: rows[int(t // 60)] = r
print('minute  STW_share  full_GCs  heap_after_last_full_MiB  K(last)  acked_writes(last)  old_coll_MiB(last)')
for mi in range(0, max(list(stw) + list(rows) + [0]) + 1):
    r = rows.get(mi, {})
    print(f"{mi:>3}-{mi+1:<3} {stw.get(mi, 0)/60:9.3f} {full.get(mi, 0):9d} {after.get(mi, '-'):>25} {r.get('K', '-'):>8} {r.get('wr_done', '-'):>19} {round(r['old_coll']/2**20) if r else '-':>19}")
