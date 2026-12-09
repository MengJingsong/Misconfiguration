#!/usr/bin/env python3
# B9 (copied from B6): GC-log summary per run: heap capacity, max heap occupancy after a Full GC (live heap at the end), count of Full GCs
# and concurrent mode failures, worst 60-s stopped share. Usage: gcsum.py <run dir>...
import re, sys
for d in sys.argv[1:]:
    g = open(d + '/logs/gc-rs.log', errors='replace').read()
    full = [(int(a), int(b), int(c)) for a, b, c in re.findall(r'\] (\d+)K->(\d+)K\((\d+)K\), \[Metaspace', g)]
    st = [(float(t), float(s)) for t, s in re.findall(r': ([\d.]+): Total time for which application threads were stopped: ([\d.]+) seconds', g)]
    worst = 0.0
    for i, (t0, _) in enumerate(st):
        worst = max(worst, sum(s for t, s in st[i:] if t - t0 <= 60))
    mx = max(full, key=lambda x: x[1]) if full else None
    print(d.rstrip('/').split('/')[-1], 'fullGCs', len(full), 'CMF', g.count('concurrent mode failure'),
          'max_live_after_fullGC_MiB', round(mx[1] / 1024, 1) if mx else None, 'heap_cap_MiB', round(mx[2] / 1024, 1) if mx else None,
          'worst60s_stopped_s', round(worst, 1))
