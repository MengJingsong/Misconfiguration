#!/usr/bin/env python3
"""U20 R0 analysis (design §2.5 H). usage: r0analyze.py <R0 run dir>
Reads r0-histo-{0..5}.txt (jcmd GC.class_histogram) and r0-steps.txt. N per step (distinct forged keys): 0, 1000, 4995, 19975, 19976, 19976.
Prints u = least-squares slope of histogram total bytes on N over steps 0-3, MBeans per peer, per-class slopes (top 15),
the fixed-step (4) and idle-step (5) deltas, and the gate."""
import re, sys
R = sys.argv[1]
N = {0: 0, 1: 1000, 2: 4995, 3: 19975, 4: 19976, 5: 19976}  # exact distinct forged keys: mixed host 273 = 198.51.100.20 repeats port-mode keys (5 in step 2, 20 in step 3); step 4 adds the fixed peer
pat = re.compile(r'^\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)')
H, T = {}, {}
for s in N:
    d = {}
    for l in open('%s/r0-histo-%d.txt' % (R, s)):
        m = pat.match(l)
        if m: d[m.group(3)] = (int(m.group(1)), int(m.group(2)))
        if l.startswith('Total'): T[s] = int(l.split()[2])
    H[s] = d
mb = {}
for l in open(R + '/r0-steps.txt'):
    m = re.match(r'^(\d) t=\d+ MBEANCOUNT=(\d+)', l)
    if m: mb[int(m.group(1))] = int(m.group(2))
def slope(xs, ys):
    n = len(xs); mx = sum(xs) / n; my = sum(ys) / n
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
S = [0, 1, 2, 3]; xs = [N[s] for s in S]
u = slope(xs, [T[s] for s in S])
print('totals (bytes): ' + ', '.join('step%d N=%d %d' % (s, N[s], T[s]) for s in N))
print('B (step 0 histogram total) = %d B = %.1f MiB' % (T[0], T[0] / 2**20))
print('u = slope(total, N) over steps 0-3 = %.0f B per forged peer' % u)
for s in (1, 2, 3):
    print('  point estimate step %d: (T%d - T0)/N = %.0f' % (s, s, (T[s] - T[0]) / N[s]))
print('MBEANCOUNT: ' + ', '.join('step%d %d' % (s, mb.get(s, -1)) for s in N))
if all(s in mb for s in S):
    print('MBeans per peer = slope %.3f; step1 delta %d (S3 expects 14000 +- 5)' % (slope(xs, [mb[s] for s in S]), mb[1] - mb[0]))
print('fixed step 4: total delta %d B (%.2f MiB), MBean delta %s' % (T[4] - T[3], (T[4] - T[3]) / 2**20, mb.get(4, 0) - mb.get(3, 0)))
print('idle step 5: total delta %d B (%.2f MiB), MBean delta %s' % (T[5] - T[4], (T[5] - T[4]) / 2**20, mb.get(5, 0) - mb.get(4, 0)))
cls = set().union(*[H[s].keys() for s in S])
rows = []
for c in cls:
    ys = [H[s].get(c, (0, 0))[1] for s in S]; ic = [H[s].get(c, (0, 0))[0] for s in S]
    rows.append((slope(xs, ys), slope(xs, ic), c))
rows.sort(reverse=True)
print('per-class slopes (top 15): bytes/peer, instances/peer, share of u')
for b, i, c in rows[:15]:
    print('  %9.1f  %7.3f  %5.1f%%  %s' % (b, i, 100 * b / u, c))
print('  top-15 sum %.0f B/peer (%.1f%% of u)' % (sum(r[0] for r in rows[:15]), 100 * sum(r[0] for r in rows[:15]) / u))
imh = [H[s].get('org.apache.cassandra.net.InboundMessageHandlers', (0, 0))[0] for s in N]
print('InboundMessageHandlers instances per step: %s (expect N+1, +1 after step 4)' % imh)
print('GATE u >= 2048: %s' % ('PASS' if u >= 2048 else 'FAIL'))
for H_ in (2048, 8192, 31744):
    ns = (H_ * 2**20 - T[0]) / u
    print('N*(%d) = %.0f; window [0.85, 1.05] = [%.0f, %.0f]' % (H_, ns, 0.85 * ns, 1.05 * ns))
