#!/usr/bin/env python3
"""Known-answer inputs for analyze.py (A4/A7 check before any reading). Writes into the directory given."""
import os, sys
BS = 66560
base = sys.argv[1]
os.makedirs(base, exist_ok=True)

def unit_lines(overshoot=False):
    L = ['ENV java.version=1.8.0_514', 'ROW WARMUP phase=0 D0=1 C0=1', 'ROW WARMUP phase=created N=2 used=0', 'WARMUP done',
         '18:00:00 INFO [Time-limited test] io.ByteBuffAllocator: ROW used=999999 echoed log line must be ignored']
    for tag, n in (('U0', 0), ('U1', 1), ('U2', 10), ('U3', 100), ('U4', 620), ('U5', 1860), ('U6', 37)):
        u = n + (1 if overshoot and tag == 'U2' else 0)
        st = lambda used, pool, heap, dd: 'used=%d total=%d poolBytes=%d heapBytes=%d dD=%d dCount=%d' % (used, n, pool, heap, dd, used)
        L.append('ROW %s phase=0 D0=8192 C0=1 t=1' % tag)
        L.append('ROW %s phase=created N=%d expectN=%d class=x reservoir=true bufSize=%d %s' % (tag, n, n, BS, st(0, 0, 0, 0)))
        L.append('ROW %s phase=1 N=%d K=%d heldDirect=%d heldHeap=50 %s' % (tag, n, n + 50, u, st(u, u * BS, 50 * BS, u * BS + 300)))
        L.append('ROW %s phase=2 N=%d p2Direct=0 p2Heap=5 heapDelta=%d shapes=0:0d1h:665600/, %s' % (tag, n, 50 * BS, st(u, u * BS, 100 * BS, u * BS)))
        L.append('ROW %s phase=released N=%d %s' % (tag, n, st(u, u * BS, 100 * BS, u * BS)))
        L.append('ROW %s phase=3 N=%d K=%d heldDirect=%d heldHeap=50 poolDelta=%d heapDelta=%d %s' % (tag, n, n + 50, u, u * BS, 50 * BS, st(u, 2 * u * BS, 150 * BS, u * BS)))
        L.append('ROW %s phase=clean dD=0 dCount=0' % tag)
    for tag, n, u in (('CU2', 10, 10), ('CU3', 100, 40)):
        L.append('ROW %s phase=conc N=%d threads=16 iters=2000 maxUsedSeen=%d errors=0 free=%d used=%d total=%d poolBytes=1 heapBytes=1 dD=%d dCount=%d' % (tag, n, u, u, u, n, u * BS, u))
    L.append('ROW PC phase=1 N=1000 K=200 heldDirect=200 heldHeap=0 used=200 total=1000 poolBytes=%d heapBytes=0 dD=%d dCount=200' % (200 * BS, 200 * BS))
    L.append('DONE')
    return '\n'.join(L) + '\n'

open(os.path.join(base, 'unit-pass.txt'), 'w').write(unit_lines())
open(os.path.join(base, 'unit-refute.txt'), 'w').write(unit_lines(overshoot=True))

def cluster(d, c2used=512, c4used=1500, overshoot=False):
    B = 3000000
    for t, total, used in (('C0', 0, 0), ('C1', 64, 64), ('C2', 512, c2used), ('C3', 1860, min(c4used, 1860)), ('C4', 8192, c4used)):
        p = os.path.join(d, t); os.makedirs(p, exist_ok=True)
        r = lambda u, e: '%d used=%d total=%d pool=10 heap=20 memUsed=%d count=%d regions=10\n' % (e, u, total, B + u * BS, u + 5)
        open(os.path.join(p, 'idle-reading.txt'), 'w').write('[12:00:00] noise used=99999\n' + r(min(used, 3), 100))
        s = ''.join(r(min(used, k * 50), 100 + 5 * k) for k in range(1, 6))
        if overshoot and t == 'C1':
            s += r(65, 200)
        open(os.path.join(p, 'samples.txt'), 'w').write(s)
        open(os.path.join(p, 'final-reading.txt'), 'w').write(r(used, 300))
        lines = '' if used < total or total == 0 else '2026-12-08 INFO Pool already reached its max capacity : %d and no free buffers now.\n' % total
        open(os.path.join(p, 'poolfull-log-lines.txt'), 'w').write(lines)

cluster(os.path.join(base, 'cl-pass'))
cluster(os.path.join(base, 'cl-refute'), overshoot=True)
cluster(os.path.join(base, 'cl-nobind'), c2used=400, c4used=450)
