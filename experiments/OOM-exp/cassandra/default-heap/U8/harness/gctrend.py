#!/usr/bin/env python3
"""U8 A11 (from A17 U17's gctrend.py; one change: Full GCs a jcmd histogram forces, "Heap Inspection Initiated GC",
are skipped, so the baseline histogram before the load is not read as the first Full GC of the load).
Live heap after every Full GC over time.
  gctrend.py <run-dir with gc.log* and load.t0>
Prints one JSON object: n_full, first_full_s (s after load start), after-Full MiB at load + 300/600/.../2400 s (the
last Full GC at or before that time), max after-Full MiB, capacity MiB, min headroom MiB (capacity - after), the slope
of after-Full MiB over the last 600 s of Full GCs (MiB/s), mean Full-GC pause ms. Times from the gc.log wall-clock
decoration ([2026-12-10T01:02:03.456-0700]) minus load.t0 (epoch s). Missing load.t0 -> times relative to the first
Full GC's wall time, load_t0 null. No Full GC -> n_full 0, the rest null.
"""
import glob, json, re, sys
from datetime import datetime

pat = re.compile(r'^\[([0-9T:.\-+]+)\]\[([0-9.]+)s\].*Pause Full.* (\d+)M->(\d+)M\((\d+)M\) ([0-9.]+)ms$')


def main(d):
    t0 = None
    try:
        t0 = float(open(d + '/load.t0').read().split()[0])
    except Exception:
        pass
    rows = []
    for f in sorted(glob.glob(d + '/gc.log*')):
        for line in open(f, errors='replace'):
            m = pat.match(line.rstrip())
            if not m or 'Heap Inspection' in line:
                continue
            try:
                wall = datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M:%S.%f%z').timestamp()
            except ValueError:
                continue
            rows.append((wall, int(m.group(3)), int(m.group(4)), int(m.group(5)), float(m.group(6))))
    rows.sort()
    out = {'load_t0': t0, 'n_full': len(rows)}
    if not rows:
        out.update(first_full_s=None, after_at=None, max_after_mib=None, capacity_mib=None, min_headroom_mib=None,
                   slope_last600_mib_s=None, mean_full_ms=None)
        print(json.dumps(out)); return 0
    base = t0 if t0 is not None else rows[0][0]
    rel = [(w - base, b, a, c, ms) for w, b, a, c, ms in rows]
    out['first_full_s'] = round(rel[0][0], 1)
    at = {}
    for mark in (300, 600, 900, 1200, 1500, 1800, 2100, 2400):
        prior = [r for r in rel if r[0] <= mark]
        at[str(mark)] = prior[-1][2] if prior else None
    out['after_at'] = at
    out['max_after_mib'] = max(r[2] for r in rel)
    out['capacity_mib'] = max(r[3] for r in rel)
    out['min_headroom_mib'] = min(r[3] - r[2] for r in rel)
    last = rel[-1][0]
    win = [r for r in rel if r[0] >= last - 600]
    if len(win) >= 2 and win[-1][0] > win[0][0]:
        out['slope_last600_mib_s'] = round((win[-1][2] - win[0][2]) / (win[-1][0] - win[0][0]), 4)
    else:
        out['slope_last600_mib_s'] = None
    out['mean_full_ms'] = round(sum(r[4] for r in rel) / len(rel), 1)
    out['last_full_s'] = round(last, 1)
    print(json.dumps(out))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
