#!/usr/bin/env python3
# Rebuilds S4UNIT lines from the test log, where System.out is logged one printf fragment per line
# (one log line per fragment; an empty fragment is a separator space). The log file is cumulative
# across ant testsome runs; each run's 7 lines are numbered by their position (run k = lines 7k-6..7k).
import re, sys
path = sys.argv[1]
frags = []
for line in open(path, errors='replace'):
    m = re.match(r'^INFO  \[main\] (\S+) (.*?)\n?$', line)
    if m: frags.append((m.group(1), m.group(2)))
text = ''; stamps = []
for ts, f in frags:
    if f.startswith('S4UNIT'):
        stamps.append(ts)
    text += f if f != '' else ' '
parts = text.split('S4UNIT')[1:]
for i, p in enumerate(parts):
    p = re.sub(r'\s+', ' ', p).strip()
    p = p[:p.index('err=') + len('err=') + 4] if 'err=' in p else p
    print('run%d' % (i // 7 + 1), stamps[i], 'S4UNIT', p)
