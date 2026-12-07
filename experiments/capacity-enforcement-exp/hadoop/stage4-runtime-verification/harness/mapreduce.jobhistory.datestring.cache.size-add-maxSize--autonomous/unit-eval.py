#!/usr/bin/env python3
# Applies A3 (U1-U6, rows UV0-UV5) to run1 unit lines.txt. Usage: unit-eval.py lines.txt
import sys, re
L = [l.strip() for l in open(sys.argv[1]) if l.strip()]
kv = lambda l: dict(re.findall(r'([\w.]+)=(\S+)', l))
jvm = [kv(l) for l in L if l.startswith('JVM ')]
t0 = [kv(l) for l in L if l.startswith('T0 ')]
t1 = {int(kv(l)['cap']): kv(l) for l in L if l.startswith('T1 ')}
g1 = {int(re.search(r'cap=(\d+)', l).group(1)): int(kv(l)['grepDrops']) for l in L if l.startswith('T1GREP')}
t2 = {int(kv(l)['cap']): kv(l) for l in L if l.startswith('T2 ')}
t3a = [kv(l) for l in L if l.startswith('T3a ')]
t3b = [kv(l) for l in L if l.startswith('T3b ')]
ok = {}
# UV0 validity
ok['valid'] = bool(jvm) and jvm[0]['maxHeap'] and 'PS_MarkSweep' in jvm[0]['gcs'] and jvm[0]['java.version'].startswith('1.8') \
    and bool(t0) and abs(int(t0[0]['dHashSet']) - 10000) <= 10 and t0[0]['appenderCounted'] == '1' and len(t1) == 5 and len(t2) == 4
exp1 = {1000: (1000, '004001', '005000', 4000), 4999: (4999, '000002', '005000', 1), 5000: (5000, '000001', '005000', 0),
        5001: (5000, '000001', '005000', 0), 200000: (5000, '000001', '005000', 0)}
u1 = []
for c, e in exp1.items():
    r = t1[c]; got = (int(r['size']), r['firstKey'], r['lastKey'], int(r['drops']))
    u1.append(got == e and g1.get(c) == e[3]); print(f"U1 cap={c} got={got} grep={g1.get(c)} exp={e} {'ok' if u1[-1] else 'MISS'}")
ok['U1'] = all(u1)
N = 250000; u2 = []; u3 = []; per = {}
for c in (25000, 100000, 200000, 1000000):
    r = t2[c]; K = min(N, c); s = int(r['size']); de = int(r['dEntry']); dh = int(r['dHashSet']); dt = int(r['dTotal'])
    lo, hi = 0.7*270*K - 2**20, 1.3*270*K + 2**20
    u2.append(s == K and abs(de-K) <= 100 and abs(dh-K) <= 100); u3.append(lo <= dt <= hi); per[c] = dt/K
    print(f"U2/U3 cap={c} size={s} dEntry={de} dHashSet={dh} dTotal={dt} band=[{lo:.0f},{hi:.0f}] perKey={dt/K:.2f} dUsedMx={r['dUsedMx']} drops={r['drops']} "
          f"U2={'ok' if u2[-1] else 'MISS'} U3={'ok' if u3[-1] else 'MISS'}")
ok['U2'] = all(u2); ok['U3'] = all(u3)
ratio = max(per.values())/min(per.values()); ok['U4'] = ratio <= 1.3; print(f"U4 perKey max/min={ratio:.4f}")
r5 = int(t2[1000000]['dTotal'])/int(t2[200000]['dTotal']); ok['U5'] = r5 >= 1.1 and int(t2[1000000]['dEntry']) >= 249900
print(f"U5 dTotal(1M)/dTotal(200K)={r5:.4f} dEntry(1M)={t2[1000000]['dEntry']}")
a = t3a[0]; b = t3b[0]
ok['U6'] = a['thrown'] == 'java.lang.NullPointerException' and a['size'] == '1000' and a['has000000'] == 'false' and b['keys'] == '1' and b['setSize'] == '1000'
print(f"U6 T3a thrown={a['thrown']} at={a['at']} size={a['size']} has000000={a['has000000']}; T3b keys={b['keys']} setSize={b['setSize']}")
over = any(int(t1[c]['size']) > c for c in t1 if c < 5000) or any(int(t2[c]['size']) > c for c in t2 if c < N) or int(a['size']) > 1000
flat = int(t2[25000]['dEntry']) >= 0.9*N
print('items', ok)
if not ok['valid']: row = 'UV0 Invalid'
elif over or flat: row = 'UV1 Refuted — does not cap'
elif not ok['U5']: row = 'UV2 Not confirmed — undetermined'
elif all(ok[k] for k in ('U1','U2','U3','U4','U5')): row = 'UV3 Confirmed — caps'
elif ok['U1'] and ok['U2']: row = 'UV4 Not confirmed — undetermined'
else: row = 'UV5 Not confirmed — undetermined'
print('ROW', row, '| U6', 'holds (caveats confirmed)' if ok['U6'] else 'fails')
