#!/usr/bin/env python3
# Applies A6 (C1-C4, rows K0-K5) to run1 cluster samples.txt / counts.txt. Usage: cluster-eval.py <logs/cluster dir>
import sys, re, statistics as st
d = sys.argv[1]
S = {}
for l in open(d + '/samples.txt'):
    f = l.split()
    if f[0] != 'SAMPLE': continue
    kv = dict(x.split("=", 1) for x in f[4:])  # 2026-12-05: was f[5:] (parse index off by one; criteria unchanged)
    S.setdefault(f[1], []).append((int(kv['HashSet']), int(kv['TreeMapEntry']), int(kv['Total']), kv['OU_KB']))
C = {}
for l in open(d + '/counts.txt'):
    m = re.match(r'COUNTS (\S+) cap=(\d+) evictions=(\d+)(?: found="([^"]*)" occupied="([^"]*)")?', l)
    if m: C[m.group(1)] = (int(m.group(2)), int(m.group(3)), m.group(4), m.group(5))
med = {a: tuple(st.median(x[i] for x in v) for i in range(3)) for a, v in S.items()}
for a, v in S.items():
    print(a, 'samples', [(x[0], x[1], x[2], x[3]) for x in v], 'median', med[a])
b = med['B0']; N = 250000
arms = ['C1M', 'C200K', 'C100K', 'C25K']; ok = {'C1': True, 'C2': True, 'C3': True}; dl = {}
valid = len(S.get('B0', [])) == 3 and all(len(S.get(a, [])) == 3 for a in arms) and C['B0'][2] == 'Found 0 directories to load'
for a in arms:
    cap, ev, found, occ = C[a]; K = min(N, cap)
    dh, de, dt = med[a][0]-b[0], med[a][1]-b[1], med[a][2]-b[2]; dl[a] = (dh, de, dt)
    lo, hi = 0.7*270*K - 2*2**20, 1.3*270*K + 2*2**20
    c1 = abs(dh-K) <= 1000 and abs(de-K) <= 1000; c2 = ev == max(0, N-cap); c3 = lo <= dt <= hi
    valid &= found == f'Found {N} directories to load'
    ok['C1'] &= c1; ok['C2'] &= c2; ok['C3'] &= c3
    print(f"{a} cap={cap} K={K} dHashSet={dh:.0f} dEntry={de:.0f} dTotal={dt:.0f} band=[{lo:.0f},{hi:.0f}] perKey={dt/K:.1f} evictions={ev} "
          f"({found}; {occ}) C1={'ok' if c1 else 'MISS'} C2={'ok' if c2 else 'MISS'} C3={'ok' if c3 else 'MISS'}")
c4 = dl['C1M'][0] >= 240000 and dl['C1M'][2] > dl['C200K'][2]
print(f"C4 dHashSet(C1M)={dl['C1M'][0]:.0f} dTotal(C1M)={dl['C1M'][2]:.0f} > dTotal(C200K)={dl['C200K'][2]:.0f}: {c4}")
over = any(max(dl[a][0], dl[a][1]) > C[a][0] + 1000 for a in arms if C[a][0] < N)
flat = dl['C25K'][2] >= 0.8 * dl['C1M'][2]
print('valid', valid, 'items', ok, 'C4', c4, 'overshoot', over, 'flat', flat)
if not valid: row = 'K0 Invalid'
elif over or flat: row = 'K1 Refuted — does not cap'
elif not c4: row = 'K2 Not confirmed — undetermined'
elif ok['C1'] and ok['C2'] and ok['C3']: row = 'K3 Confirmed — caps'
elif ok['C1'] and ok['C2']: row = 'K4 Not confirmed — undetermined'
else: row = 'K5 Not confirmed — undetermined'
print('ROW', row, '(step 9 S2 would override to K1; see step9 files)')
