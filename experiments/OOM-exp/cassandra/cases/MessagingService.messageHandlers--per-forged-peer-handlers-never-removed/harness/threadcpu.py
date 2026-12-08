#!/usr/bin/env python3
"""U20 passive per-thread-group CPU sampler (2026-12-08, added after T1; instrument only, no safepoint, no JVM attach).
usage: threadcpu.py <pid> <stop-file> [interval-s=5]. Every interval reads /proc/<pid>/task/*/{comm,stat} and prints
epoch_ms,<group>=<cores used over the interval>,... for groups: gc (GC Thread#, G1 *), event (Messaging-EventLoop*),
other. Ends when the pid is gone or the stop file exists."""
import os, sys, time
pid, stop = sys.argv[1], sys.argv[2]; iv = float(sys.argv[3]) if len(sys.argv) > 3 else 5.0
HZ = os.sysconf('SC_CLK_TCK')
def group(c):
    if c.startswith('GC Thread') or c.startswith('G1 '): return 'gc'
    if c.startswith('Messaging-Even'): return 'event'
    return 'other'
def snap():
    d = {}
    for t in os.listdir('/proc/%s/task' % pid):
        try:
            c = open('/proc/%s/task/%s/comm' % (pid, t)).read().strip()
            f = open('/proc/%s/task/%s/stat' % (pid, t)).read().rsplit(')', 1)[1].split()
            d[t] = (group(c), int(f[11]) + int(f[12]))
        except (OSError, IndexError): pass
    return d
print('epoch_ms,gc_cores,event_cores,other_cores', flush=True)
prev = snap(); tp = time.time()
while not os.path.exists(stop) and os.path.exists('/proc/%s' % pid):
    time.sleep(iv)
    try: cur = snap()
    except OSError: break
    tn = time.time(); g = {'gc': 0, 'event': 0, 'other': 0}
    for t, (grp, ticks) in cur.items():
        g[grp] += ticks - prev.get(t, (grp, 0))[1] if t in prev else 0
    print('%d,%.2f,%.2f,%.2f' % (tn * 1000, g['gc'] / HZ / (tn - tp), g['event'] / HZ / (tn - tp), g['other'] / HZ / (tn - tp)), flush=True)
    prev, tp = cur, tn
