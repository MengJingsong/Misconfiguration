#!/usr/bin/env python3
"""Diagnostic (pre-freeze only): top class deltas between two jcmd GC.class_histogram files."""
import re, sys
def load(p):
    d = {}
    for l in open(p):
        m = re.match(r'\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)', l)
        if m: d[m.group(3)] = (int(m.group(1)), int(m.group(2)))
        m = re.match(r'Total\s+(\d+)\s+(\d+)', l)
        if m: d['TOTAL'] = (int(m.group(1)), int(m.group(2)))
    return d
a, b = load(sys.argv[1]), load(sys.argv[2])
rows = [(b.get(k, (0, 0))[1] - a.get(k, (0, 0))[1], b.get(k, (0, 0))[0] - a.get(k, (0, 0))[0], k) for k in set(a) | set(b)]
for db, dn, k in sorted(rows, reverse=True)[:int(sys.argv[3]) if len(sys.argv) > 3 else 25]:
    print('%+12d B %+8d inst  %s' % (db, dn, k))
