#!/usr/bin/env python3
"""A17 U18 (new, 2026-12-10): GC summary of one shipped gc.log (JDK 11 unified logging, -Xlog:gc=info,heap*=trace).
Prints: number of pauses by kind, max 'Humongous regions: a->b' (a), last 'Pause Full' line, last heap 'X->Y(Z)'
after any pause, whether 'ReportJavaOutOfMemory' appears, and the max STW share in any 10-s window of uptime.
Usage: python3 -I gcsum.py gc.log [gc.log.N ...]  (malformed lines are skipped; empty input -> NA fields)."""
import re, sys
P = re.compile(r'\]\[(\d+\.\d+)s\].*GC\(\d+\) (Pause [A-Za-z]+(?: \([^)]*\))*) (\d+)M->(\d+)M\((\d+)M\) (\d+\.\d+)ms')
HU = re.compile(r'GC\(\d+\) Humongous regions: (\d+)->(\d+)')
kinds = {}; pauses = []; hmax = None; last_full = None; last = None; rep = False
for fn in sys.argv[1:]:
    try: fh = open(fn, errors='replace')
    except OSError: continue
    for l in fh:
        m = P.search(l)
        if m:
            t, kind, a, b, c, ms = float(m[1]), m[2], int(m[3]), int(m[4]), int(m[5]), float(m[6])
            k = kind.split(' (')[0] + (' (G1 Humongous Allocation)' if 'Humongous Allocation' in kind else '')
            kinds[k] = kinds.get(k, 0) + 1; pauses.append((t, ms / 1000.0)); last = (kind, a, b, c, ms)
            if kind.startswith('Pause Full'): last_full = (kind, a, b, c, ms)
            continue
        h = HU.search(l)
        if h: hmax = max(hmax or 0, int(h[1]))
        if 'ReportJavaOutOfMemory' in l: rep = True
stw = None
if pauses:
    stw = 0.0; T = pauses[-1][0]; t0 = pauses[0][0] - 10
    w = t0
    while w <= T:
        s = sum(min(d, max(0.0, min(t, w + 10) - max(t - d, w))) for t, d in pauses if t > w and t - d < w + 10)
        stw = max(stw, s / 10.0); w += 1.0
print('pauses', kinds or 'NA')
print('humongous_regions_max', hmax if hmax is not None else 'NA')
print('last_full', last_full or 'NA')
print('last_pause', last or 'NA')
print('report_java_oom', rep)
print('max_stw_share_10s', ('%.3f' % stw) if stw is not None else 'NA')
