#!/usr/bin/env python3
"""U7 A11 descriptive timeline (written AFTER the first reading; not frozen, maps nothing to a verdict).
  timeline.py <run-dir>
From gcA/gc.log* (wall + uptime decoration) and load.t0: GC events relative to the first send (s): first
'Pause Full (G1 ...)' (allocation-failure Full GC; diagnostic/heap-inspection Full GCs listed separately), the first
after-GC heap >= 99 % of capacity, after-Full live at the first/last allocation Full GC, number and mean pause of
allocation Full GCs, the gcwin service-loss window (gcwin.txt uptime) converted to load-relative seconds, oom.banner.
"""
import glob, json, os, re, sys
from datetime import datetime

d = sys.argv[1]
t0 = float(open(os.path.join(d, 'load.t0')).read().split()[0])
pat = re.compile(r'^\[([0-9T:.\-+]+)\]\[([0-9.]+)s\].*GC\(\d+\) (Pause [^(]+)\(([^)]*)\).* (\d+)M->(\d+)M\((\d+)M\) ([0-9.]+)ms$')
ev = []
for f in sorted(glob.glob(os.path.join(d, 'gcA', 'gc.log*'))):
    for line in open(f, errors='replace'):
        m = pat.match(line.rstrip())
        if m:
            wall = datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M:%S.%f%z').timestamp()
            ev.append(dict(t=round(wall - t0, 1), up=float(m.group(2)), kind=m.group(3).strip(), cause=m.group(4),
                           before=int(m.group(5)), after=int(m.group(6)), cap=int(m.group(7)), ms=float(m.group(8))))
ev.sort(key=lambda e: e['t'])
off = (ev[0]['t'] - ev[0]['up']) if ev else 0.0  # load-relative = uptime + off
fa = [e for e in ev if e['kind'].startswith('Pause Full') and e['cause'].startswith('G1')]
fo = [e for e in ev if e['kind'].startswith('Pause Full') and not e['cause'].startswith('G1')]
o = {'run': os.path.basename(os.path.normpath(d)), 'n_events': len(ev),
     'other_full': [(e['t'], e['cause'], e['before'], e['after'], round(e['ms'])) for e in fo]}
if fa:
    o.update(first_alloc_full_s=fa[0]['t'], last_alloc_full_s=fa[-1]['t'], n_alloc_full=len(fa),
             mean_alloc_full_ms=round(sum(e['ms'] for e in fa) / len(fa)),
             after_full_first=fa[0]['after'], after_full_last=fa[-1]['after'], cap=fa[-1]['cap'],
             after_full_min_last10=min(e['after'] for e in fa[-10:]), after_full_max=max(e['after'] for e in fa))
full99 = [e for e in ev if e['after'] >= 0.99 * e['cap']]
o['first_after_gc_ge99pct_s'] = full99[0]['t'] if full99 else None
try:
    gw = open(os.path.join(d, 'gcwin.txt')).read()
    m = re.search(r'longest>=90%win=(\d+)s (\d+)-(\d+)s', gw)
    if m:
        o['sl_window_load_s'] = [round(int(m.group(2)) + off), round(int(m.group(3)) + off)]
        o['sl_window_len_s'] = int(m.group(1))
except OSError:
    pass
try:
    o['oom_banner_s'] = float(open(os.path.join(d, 'oom.banner')).read().split()[0])
except (OSError, IndexError, ValueError):
    o['oom_banner_s'] = None
o['last_events'] = [(e['t'], e['kind'], e['cause'], e['before'], e['after'], round(e['ms'])) for e in ev[-4:]]
print(json.dumps(o))
