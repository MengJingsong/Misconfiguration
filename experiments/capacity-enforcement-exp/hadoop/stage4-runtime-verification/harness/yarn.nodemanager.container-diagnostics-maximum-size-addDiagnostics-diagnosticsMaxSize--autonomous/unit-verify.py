#!/usr/bin/env python3
# Checks the unit tier's per-attempt DIAG lines against A3: L_n = min(M, 586 n), no L > M, state RUNNING, caps; default == 10000.
import sys, collections
rows = collections.defaultdict(list)
for line in open(sys.argv[1]):
    if line.startswith('DIAG,'):
        _, arm, n, L, cap, st = line.strip().split(',')
        rows[arm].append((int(n), int(L), int(cap), st))
Ms = {'M1000': 1000, 'M10000': 10000, 'Mdefault': 10000, 'M1000000': 1000000}
for arm, r in rows.items():
    if arm in Ms:
        M = Ms[arm]
        bad = [x for x in r if x[1] != min(M, 586 * x[0])]
        over = [x for x in r if x[1] > M]
        nonrun = [x for x in r if x[3] != 'RUNNING']
        caps = sorted(set(x[2] for x in r))
        print(arm, 'attempts', len(r), '| L != min(M,586n):', len(bad), '| L > M:', len(over), '| non-RUNNING:', len(nonrun),
              '| capacity steps:', caps, '| L at n=1,2,17,18,1706,1707,2000:',
              [x[1] for x in r if x[0] in (1, 2, 17, 18, 1706, 1707, 2000)])
    else:
        print(arm, r)
print('default arm == M10000 arm attempt by attempt:', rows['Mdefault'] == rows['M10000'])
