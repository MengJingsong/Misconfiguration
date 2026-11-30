#!/usr/bin/env python3
# Rejoin the O145 printf fragments (one log line per fragment in this build's test log) into one line per reading.
import re, sys
recs, cur = [], None
for l in open(sys.argv[1]):
    m = re.match(r'^INFO  \[main\] \S+ (.*)$', l.rstrip('\n'))
    if not m:
        if cur is not None: recs.append(cur); cur = None
        continue
    s = m.group(1)
    if s.startswith('O145 '):
        if cur is not None: recs.append(cur)
        cur = s
    elif cur is not None and re.match(r'^( [A-Za-z]+=|-?\d+$| final|$)', s):
        cur += s
    else:
        if cur is not None: recs.append(cur); cur = None
if cur is not None: recs.append(cur)
for r in recs: print(r)
