#!/usr/bin/env python3
"""Reassemble System.out fragments (logged one INFO line per print fragment) into READ/CHECK records."""
import re, sys
buf = []
for line in open(sys.argv[1], errors='replace'):
    m = re.match(r'^INFO  \[main\] \S+ (.*)$', line.rstrip('\n'))
    if m: buf.append(m.group(1))
s = ''.join(buf)
for rec in re.split(r'(?=READ test=|CHECK (?:PASS|FAIL) )', s):
    rec = rec.strip()
    if rec.startswith(('READ', 'CHECK')):
        # cut trailing non-record log text
        print(re.split(r'(?<=\S)(?=[A-Z][a-z]+ [a-z])', rec)[0] if False else rec)
