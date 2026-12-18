#!/usr/bin/env python3
"""U8 A11 supplementary reading (written AFTER the readings; not part of the frozen verdict mapping): when was the OOM
thrown, given that run-arm.sh's banner poll can be late (it is blocked while a jcmd -all histogram is pending)?
  oomtime.py <run-dir>      reads gc.log*, load.t0, stdout.log ("Heap dump file created [... in S secs]"), death
Prints: last GC pause before the dump's safepoint gap (L+s), first pause after it (or none), the dump duration S, the
death time, and t_oom_est = (end of the dump) - S, with the dump end = the first pause after the gap if any, else the
death time (an upper bound for the dump end, so t_oom_est is then an upper bound too).
"""
import glob, json, re, sys
from datetime import datetime
d = sys.argv[1]
t0 = float(open(d + '/load.t0').read().split()[0])
ws = []
for f in glob.glob(d + '/gc.log*'):
    for l in open(f, errors='replace'):
        m = re.match(r'\[([^]]+)\]\[[0-9.]+s\].*Pause .*ms$', l.rstrip())
        if m:
            ws.append(datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M:%S.%f%z').timestamp() - t0)
ws.sort()
S = re.search(r'Heap dump file created \[\d+ bytes in ([0-9.]+) secs\]', open(d + '/stdout.log', errors='replace').read())
S = float(S.group(1)) if S else None
death = float(open(d + '/death').read().split()[0])
gap = None
for a, b in zip(ws, ws[1:]):
    if b - a > 60: gap = (a, b); break
last_before = gap[0] if gap else ws[-1]
first_after = gap[1] if gap else None
end = first_after if first_after is not None else death
print(json.dumps({'last_pause_before_dump_s': round(last_before, 1), 'first_pause_after_dump_s': first_after and round(first_after, 1),
                  'dump_secs': S, 'death_s': death, 't_oom_est_s': round(end - S, 1) if S else None,
                  't_oom_est_kind': 'from first pause after the dump' if first_after is not None else 'upper bound (from death)'}))
