#!/usr/bin/env python3
"""Order 66, written 2026-12-10 AFTER the run-1 readings (not frozen; owner call 1). Re-checks band C0 with the
global memstore size the server itself logged when it built its pools ('MemStoreFlusher: globalMemStoreLimit=X M',
X in MiB with one decimal, HRegionServer -> MemorySizeUtil.getGlobalMemStoreSize at init) instead of the frozen
instrument (MemoryMXBean heap max read after start-up x 0.4). Resolution: X has 0.05 MiB rounding, so N is predicted
as a range. Usage: lenient_c0.py <phase-dir>"""
import math, os, re, struct, sys
def f32(x): return struct.unpack('f', struct.pack('f', x))[0]
MIB = 1048576; CHUNK = 2097152
ph = sys.argv[1]; allok = True
for a in sorted(os.listdir(ph)):
    d = os.path.join(ph, a)
    if not os.path.isdir(d) or not a.startswith('P'): continue
    P = float(re.search(r'chunkpool\.maxsize</name><value>([0-9.]+)<', open(os.path.join(d, 'conf', 'hbase-site.xml')).read()).group(1))
    log = open(os.path.join(d, 'master.log.copy'), errors='replace').read()
    g = re.search(r'globalMemStoreLimit=([0-9.]+) M', log)
    n = re.search(r'Allocating data MemStoreChunkPool with chunk size \S+ \S+, max count (\d+)', log)
    nopool = 'data poolSizePercentage is less than 0' in log
    if P == 0.0:
        ok = nopool and n is None
        print('%s P=%s no-pool line %s -> C0(lenient) %s' % (a, P, nopool, 'PASS' if ok else 'FAIL'))
    else:
        G = float(g.group(1)) * MIB; N = int(n.group(1))
        frac = f32(f32(1 - f32(0.1)) * f32(P))
        lo = int((G - 0.05 * MIB) * frac / CHUNK); hi = int((G + 0.05 * MIB) * frac / CHUNK)
        ok = lo - 1 <= N <= hi + 1
        print('%s P=%s logged globalMemStoreLimit=%s MiB -> predicted N in [%d,%d] (+-1); logged N=%d -> C0(lenient) %s' % (a, P, g.group(1), lo, hi, N, 'PASS' if ok else 'FAIL'))
    allok &= ok
print('C0(lenient) all arms: %s' % ('PASS' if allok else 'FAIL'))
