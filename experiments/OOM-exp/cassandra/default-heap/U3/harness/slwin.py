#!/usr/bin/env python3
"""Descriptive (added after the first reading; changes no verdict): STW fraction of every 60 s window ending at a JVM
pause end between +60 s and a stop time, from gc-pauses.log; prints the share of such windows >= 90 % and the minimum,
plus the after-Full live trend. usage: slwin.py <logs dir> <stop t (s after clients start)>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verdict
from datetime import datetime
L, stop = sys.argv[1], float(sys.argv[2])
t_cl = verdict.num(r'CLIENTS start epoch=([\d.]+)', verdict.rd(os.path.join(L, 'summary-raw.txt')))
instr = ('Diagnostic Command', 'Heap Inspection Initiated GC', 'Heap Dump Initiated GC')
P = []
for ln in verdict.rd(os.path.join(L, 'gc-pauses.log')).splitlines():
    m = verdict.RX.search(ln)
    if m and not any(x in m.group(3) for x in instr):
        w = datetime.strptime(m.group(1)[:23], '%Y-%m-%dT%H:%M:%S.%f').timestamp() - t_cl
        P.append((w, float(m.group(7)) / 1000, m.group(3), int(m.group(5))))
fr = []
for w, d, k, a in P:
    if 60 <= w <= stop:
        lo = w - 60
        fr.append((w, sum(min(dd, ww - lo) for ww, dd, *_ in P if lo < ww <= w) / 60))
ge = [f for _, f in fr if f >= 0.9]
full = [(w, a, d) for w, d, k, a in P if 'Full' in k and w <= stop]
print('windows=%d ge90=%d share=%.3f min=%.3f first_ge90_end=%s' % (len(fr), len(ge), len(ge) / max(1, len(fr)),
      min(f for _, f in fr) if fr else -1, next((round(w, 1) for w, f in fr if f >= 0.9), None)))
print('full_gcs=%d mean_full_ms=%.0f' % (len(full), 1000 * sum(d for *_, d in full) / max(1, len(full))))
for t in (60, 120, 300, 600, 900, 1200, 1800, 2400, 3000, 3600):
    x = [a for w, a, d in full if w <= t]
    if x and t <= stop + 1:
        print('after_full_at<=%d s: %d MiB' % (t, x[-1]))
