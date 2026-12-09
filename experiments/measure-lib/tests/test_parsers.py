#!/usr/bin/env python3
"""Offline known-answer tests of measure-lib's parsers (no JVM needed). Exit 0 = all pass."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jvm

HIST8 = """
 num     #instances         #bytes  class name
----------------------------------------------
   1:          1000      100032000  [B
   2:          1000          16000  KnownAnswer$Marker
   3:            12            480  java.lang.String
Total          2012      100048480
"""
HIST11 = """
 num     #instances         #bytes  class name (module)
-------------------------------------------------------
   1:          1000      100032000  [B (java.base@11.0.33)
   2:          1000          16000  KnownAnswer$Marker
Total          2000      100048000
"""
HIST_CUT = HIST8.split('Total')[0]          # a histogram cut with head: must be refused
NMT8 = """
Native Memory Tracking:

Total: reserved=1820740KB, committed=525120KB
-                 Java Heap (reserved=524288KB, committed=524288KB)
                            (mmap: reserved=524288KB, committed=524288KB)
-                  Internal (reserved=163890KB, committed=163890KB)
                            (malloc=163858KB #1234)
"""
NMT11 = """
Total: reserved=1820740KB, committed=525120KB
-                     Other (reserved=163840KB, committed=163840KB)
                            (malloc=163840KB #2)
"""
NMT_MARKER = "Native memory tracking is not enabled"

checks = []
def check(name, got, want):
    checks.append((name, got == want, got, want))

n, b, cl = jvm.parse_histogram(HIST8)
check('hist8 total bytes', b, 100048480); check('hist8 total instances', n, 2012)
check('hist8 marker count', cl['KnownAnswer$Marker'], (1000, 16000))
n, b, cl = jvm.parse_histogram(HIST11)
check('hist11 total bytes', b, 100048000); check('hist11 [B (module dropped)', cl['[B'], (1000, 100032000))
try:
    jvm.parse_histogram(HIST_CUT); check('cut histogram refused', 'accepted', 'ValueError')
except ValueError:
    check('cut histogram refused', 'ValueError', 'ValueError')
import re
def nmt_parse(text):
    res = {}
    for line in text.splitlines():
        line = line.strip()
        m = jvm._NMT_TOTAL.match(line)
        if m: res['Total'] = int(m.group(2)) * 1024
        m = jvm._NMT_ROW.match(line)
        if m: res[m.group(1).strip()] = int(m.group(3)) * 1024
    return res
check('nmt8 Internal committed', nmt_parse(NMT8).get('Internal'), 163890 * 1024)
check('nmt8 Java Heap committed', nmt_parse(NMT8).get('Java Heap'), 524288 * 1024)
check('nmt11 Other committed', nmt_parse(NMT11).get('Other'), 163840 * 1024)
check('nmt off -> no rows', nmt_parse(NMT_MARKER), {})

bad = 0
for name, ok, got, want in checks:
    print('%-4s %-32s got=%s want=%s' % ('PASS' if ok else 'FAIL', name, got, want))
    bad += not ok
print('parsers: %d/%d pass' % (len(checks) - bad, len(checks)))
sys.exit(1 if bad else 0)
