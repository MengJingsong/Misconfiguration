#!/usr/bin/env python3
"""Check the unit-tier RESULT lines against the frozen B2f predictions (A3, A5) and print one verdict line per item.
Written after run 1's readings; it implements only the frozen criteria (case-amended.FROZEN.md A3, A5, A6)."""
import re, sys, collections
KiB = 1024.0; MiB = 1024.0 * 1024.0
rows = []
for line in open(sys.argv[1]):
    if line.startswith('RESULT') and 'rep=warmup' not in line:
        rows.append(dict(re.findall(r'(\w+)=(\S+)', line)))
def band(n, cap, dh):
    lo = (n * 12.75 * KiB + 4 * cap) / MiB - 4; hi = (n * 21.25 * KiB + 4 * cap) / MiB + 4
    return lo, hi, lo <= dh <= hi
fails = []
def chk(ok, msg):
    print(('PASS ' if ok else 'MISS ') + msg)
    if not ok: fails.append(msg)
by = collections.defaultdict(dict)
for r in rows:
    key = (r['scen'], int(r['Q']), r.get('P', '-'))
    by[r['rep']][key] = r
for r in rows:
    s, q, rep = r['scen'], int(r['Q']), r['rep']
    dh = float(r['dHeapMiB']); cap = int(r['dequeCap'])
    tag = f"{rep} {s} Q={q} P={r.get('P')} K={r.get('K')}"
    if s in ('DRAIN', 'CTRL', 'KSCALE', 'STALL'):
        rq, rt, ot, k = int(r['rejectQ']), int(r['rejectT']), int(r['other']), int(r['K'])
        fc, pq, mq, qm = int(r['finalCalls']), int(r['peakQueue']), int(r['maxQueueInRejectMsg']), int(r['queueAtMeasure'])
        chk(pq <= q, f"{tag}: peakQueue {pq} <= Q")
        if rq > 0: chk(mq == q, f"{tag}: maxQueueInRejectMsg {mq} == Q (rejectQ={rq})")
        if s == 'STALL':
            b, a = int(r['blocked']), int(r['alive'])
            n = fc + qm + b
            chk(a > 0 and b == a, f"{tag}: every live producer BLOCKED ({b}/{a}); writer {r['writerState']}")
            chk(qm < q if q >= 1000 else qm <= q, f"{tag}: queueAtMeasure {qm} < Q")
        else:
            n = fc
            chk(ot == 0, f"{tag}: other {ot} == 0")
            chk(fc == k - rq - rt, f"{tag}: finalCalls {fc} == A {k-rq-rt}")
        lo, hi, ok = band(n, cap, dh)
        chk(ok, f"{tag}: dH {dh:.3f} MiB in count band [{lo:.2f}, {hi:.2f}] (N={n}, {dh*1024/max(n,1):.2f} KiB/held call)")
        if s == 'DRAIN' and q == 16 and r['P'] == '64':
            chk(rq > 0, f"{tag}: rejectQ {rq} > 0 (check fires)")
            chk(fc >= 160, f"{tag}: finalCalls {fc} >= 10Q=160")
        if s == 'DRAIN' and q == 100000:
            chk(rq == 0 and fc == 6400, f"{tag}: rejectQ {rq} == 0 and finalCalls {fc} == 6400")
        if s == 'CTRL':
            chk(fc == 64 and rt == k - 64, f"{tag}: finalCalls {fc} == 64, rejectT {rt} == K-64")
            d = float(by[rep][('DRAIN', 1000, '64')]['dHeapMiB'])
            chk(dh <= 0.1 * d, f"{tag}: dH {dh:.3f} <= 10% of DRAIN Q=1000 P=64 ({d:.3f})")
        if s == 'KSCALE':
            d = by[rep][('DRAIN', 1000, '64')]
            hr = dh / float(d['dHeapMiB']); cr = fc / int(d['finalCalls'])
            chk(abs(hr / cr - 1) <= 0.25, f"{tag}: dH ratio {hr:.3f} vs finalCalls ratio {cr:.3f} (within 25%)")
for rep in sorted(by):
    a = by[rep].get(('PRE', 1000, '-')); b = by[rep].get(('PRE', 10000000, '-'))
    d = float(b['dHeapMiB']) - float(a['dHeapMiB'])
    chk(a['dequeCap'] == '1024' and b['dequeCap'] == '16777216', f"{rep} PRE dequeCap {a['dequeCap']} / {b['dequeCap']}")
    chk(60 <= d <= 68, f"{rep} PRE dH(1e7)-dH(1000) = {d:.3f} MiB in [60, 68]")
print(f"SUMMARY runs={len(rows)} misses={len(fails)}")
