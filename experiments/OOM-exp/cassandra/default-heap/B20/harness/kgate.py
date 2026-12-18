#!/usr/bin/env python3
"""A11 B20 offline K gate (DESIGN §5 step 4): kgate.py <kcalc output of the T set> <n wide rows>
PASS only if kcalc parsed histograms (meanPartitionSize > 0, meanCells > 0) and K >= n; otherwise FAIL (stop D-T)."""
import re, sys
t = open(sys.argv[1], errors='replace').read(); n = int(sys.argv[2])
m = re.search(r'RESULT meanPartitionSize=([0-9.]+) meanCells=(\d+) .* K=(\d+)', t)
if not m: print('GATE FAIL (no RESULT line)'); sys.exit(1)
mps, mc, K = float(m.group(1)), int(m.group(2)), int(m.group(3))
if mps <= 0 or mc <= 0: print(f'GATE FAIL (histograms not parsed: meanPartitionSize={mps} meanCells={mc}, K={K} is the fallback)'); sys.exit(1)
print(('GATE PASS' if K >= n else 'GATE FAIL') + f' K_T={K} n={n} meanPartitionSize={mps} meanCells={mc}'); sys.exit(0 if K >= n else 1)
