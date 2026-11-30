#!/usr/bin/env python3
"""Order-42 instrument: patch BackupStore.java in a per-run source copy (never the repository).
  probe  : count reaches of line 601 and its true branch (static counters + one INFO line each), same line numbers
  ablate : remove the line-601 guard (lines 601-603 become comments), same line numbers
Usage: patch601.py probe|ablate <orig BackupStore.java> <out BackupStore.java>"""
import sys
mode, src, dst = sys.argv[1:4]
L = open(src).read().split('\n')
exp = {587: '    private int availableSize = 0;',
       600: '    int reserve(int requestedSize) {',
       601: '      if (availableSize == 0) {',
       602: '        return 0;',
       603: '      }'}
for n, t in exp.items():
    if L[n - 1] != t:
        sys.exit(f'line {n} mismatch: {L[n-1]!r}')
if mode == 'probe':
    L[586] = exp[587] + ' static long L601_REACHED = 0, L601_TRUE = 0;'
    L[599] = (exp[600] + ' L601_REACHED++; LOG.info("L601PROBE reached n=" + L601_REACHED'
              ' + " availableSize=" + availableSize + " requested=" + requestedSize);')
    L[600] = (exp[601] + ' L601_TRUE++; LOG.info("L601PROBE true n=" + L601_TRUE'
              ' + " requested=" + requestedSize);')
elif mode == 'ablate':
    L[600] = '      // ABLATED (order 42): if (availableSize == 0) {'
    L[601] = '      // ABLATED (order 42):   return 0;'
    L[602] = '      // ABLATED (order 42): }'
else:
    sys.exit('mode?')
open(dst, 'w').write('\n'.join(L))
print(f'{mode}: wrote {dst}')
