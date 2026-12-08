#!/usr/bin/env python3
"""Independent re-parse of the raw files against the frozen bands (A3/A4 unit, A7/A8 cluster).
Case hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous. Usage: selfcheck.py <unit readings> <cluster dir>"""
import re, sys, os, glob

checks = []
def chk(name, ok, detail):
    checks.append((name, ok))
    print(("PASS " if ok else "FAIL ") + name + " :: " + detail)

def kv(line):
    return dict(re.findall(r'(\w+)=(\S+)', line))

# ---------------- unit ----------------
unit_file, cdir = sys.argv[1], sys.argv[2]
lines = open(unit_file).read().splitlines()
arms = {}
for l in lines:
    if l.startswith('ARM '):
        d = kv(l); arms[(d['variant'], d['arm'])] = d
    if l.startswith('BATCHES '):
        d = kv(l); m = re.search(r'sizes=\[([^\]]*)\]', l)
        arms[('batches', d['arm'])] = [int(x) for x in m.group(1).split(',')]
M = {'K256': 262144, 'K1M': 1048576, 'DEF': 2097152, 'K4M': 4194304, 'PS1M': 1048576}
c = 10320
batch_fail = []
for a, m in M.items():
    for v in ('getScanner', 'subclass'):
        d = arms[(v, a)]
        c = int(d['cMin'])
        up = 1.02 * (3 * m + c)
        x1 = int(d['x1'])
        chk(f'unit {a}/{v} maxCacheSize=2M', int(d['maxCacheSize']) == 2 * m, d['maxCacheSize'])
        chk(f'unit {a}/{v} suspended', d['suspended'] == 'true', d['suspended'])
        chk(f'unit {a}/{v} x1 in [2M, 1.02(3M+c)]', 2 * m <= x1 <= up and x1 % c == 0, f'{x1} in [{2*m}, {up:.0f}] rows={x1//c}')
        flat = d['x1'] == d['x2'] and d['rpc1'] == d['rpc2'] and (v == 'getScanner' or d['onNext1'] == d['onNext2'])
        chk(f'unit {a}/{v} flat during 2 s wait', flat, f"x {d['x1']}->{d['x2']} rpc {d['rpc1']}->{d['rpc2']}")
        pk = max(int(d['peakDrainSampled']), int(d.get('peakOnNext', 0)))
        chk(f'unit {a}/{v} peak <= 1.02(3M+c)', pk <= up, f'{pk} <= {up:.0f}')
        chk(f'unit {a}/{v} rows 6400 cVar 0', d['rows'] == '6400' and d['cVar'] == '0', f"rows={d['rows']} cVar={d['cVar']} c={c}")
    b = arms[('batches', a)][:-1]
    lo, hi = 0.98 * m, 1.02 * (m + c)
    bad = [x for x in b if not (lo <= x <= hi)]
    if bad: batch_fail.append(a)
    chk(f'unit {a} batches (ex last) in [0.98M, 1.02(M+c)]', not bad,
        f'{len(b)} batches, out of band: {bad[:5]} (index {[i for i,x in enumerate(b) if not lo<=x<=hi][:5]}), band [{lo:.0f}, {hi:.0f}]; upper bound alone holds: {all(x <= hi for x in b)}')
r = int(arms[('getScanner', 'K4M')]['x1']) / int(arms[('getScanner', 'K256')]['x1'])
chk('unit scaling x1(K4M)/x1(K256) >= 8', r >= 8, f'{r:.2f}')
for l in lines:
    if l.startswith('CONTROL'):
        d = kv(l); chk(f"unit control {d['kind']} = 6400*c", d['rows'] == '6400' and int(d['sum']) == 6400 * c, l)
lg = arms[('subclass', 'LARGE-default')]; lp = arms[('subclass', 'LARGE-partial')]
chk('unit large default peak in [6.4e6, 6.7e6], one onNext', 6.4e6 <= int(lg['peakOnNext']) <= 6.7e6 and lg['onNextTotal'] == '1', lg['peakOnNext'])
cb = 102480
chk('unit large partial peak <= 1.02(3M+c_big)', int(lp['peakOnNext']) <= 1.02 * (3 * 262144 + cb), lp['peakOnNext'])
key_arms = ['K256', 'K1M', 'DEF', 'K4M']
unit_fail = [n for n, ok in checks if not ok and n.startswith('unit') and not n.startswith('unit PS1M') and 'large' not in n]
only_lower_batch = all(('batches' in n) for n in unit_fail)
print('UNIT failed checks (key arms):', unit_fail)
print('UNIT row:', 'U-C Confirmed' if not unit_fail else ('U-P Partial (only batch band)' if only_lower_batch else 'see table'))

# ---------------- cluster ----------------
def hist(f):
    b = kvn = 0
    if not os.path.exists(f):  # committed excerpts: <run>.<phase>.hist-excerpt.txt (same line format)
        f = f[:-4] + '.hist-excerpt.txt'
    if not os.path.exists(f): return None, None
    for l in open(f):
        p = l.split()
        if len(p) >= 4 and p[3] == '[B': b = int(p[2])
        if len(p) >= 4 and re.match(r'^org\.apache\.hadoop\.hbase\..*KeyValue$', p[3]): kvn += int(p[1])
    return b, kvn

runs = {'c16m-a': 16777216, 'c1m-a': 1048576, 'def-a': 2097152, 'c4m-a': 4194304, 'fileset4m': 4194304,
        'c1m-b': 1048576, 'perscan4m': 4194304, 'c16m-b': 16777216, 'c4m-b': 4194304, 'def-b': 2097152}
keyline = {'c16m-a': '16777216', 'c1m-a': '1048576', 'def-a': '2097152', 'c4m-a': '4194304', 'fileset4m': '4194304',
           'c1m-b': '1048576', 'perscan4m': '2097152', 'c16m-b': '16777216', 'c4m-b': '4194304', 'def-b': '2097152'}
cc = 10344
nvals = {}
for name in list(runs):
    if os.path.exists(f'{cdir}/{name}-r.probe.out'):
        print(f'NOTE {name}: repeat {name}-r exists; both evaluated, the repeat replaces a drift failure')
for name, m in runs.items():
    for nm in [name, name + '-r']:
        po = f'{cdir}/{nm}.probe.out'
        if not os.path.exists(po): continue
        t = open(po).read()
        g = lambda k: (re.search(r'^' + k + r' (\S+)', t, re.M) or [None, None])[1]
        dbg = re.search(r'cache size (\d+) is greater than the maxCacheSize (\d+)', t)
        X, Y = (int(dbg.group(1)), int(dbg.group(2))) if dbg else (None, None)
        bb, kb = hist(f'{cdir}/{nm}.base.txt'); bs, ks = hist(f'{cdir}/{nm}.stall.txt'); be, _ = hist(f'{cdir}/{nm}.end.txt')
        n = ks - kb; dB = bs - bb; drift = be - bb
        chk(f'cl {nm} KEY/DEBUGENABLED/ROWS/CVAR', g('KEY') == keyline[name] and g('DEBUGENABLED') == 'true' and g('ROWS') == '10000' and t.count('CVAR 0') == 1 and g('C_PER_ROW') == str(cc),
            f"KEY {g('KEY')} DEBUG {g('DEBUGENABLED')} ROWS {g('ROWS')} C {g('C_PER_ROW')}")
        drift_ok = drift >= -2097152
        chk(f'cl {nm} drift >= -2 MiB', drift_ok, f'{drift}')
        if X is None:
            chk(f'cl {nm} DEBUG line', False, 'missing'); continue
        chk(f'cl {nm} Y = 2M', Y == 2 * m, f'{Y}')
        up = 1.02 * (3 * m + cc)
        chk(f'cl {nm} X in [2M, 1.02(3M+c)]', 2 * m <= X <= up, f'{X} in [{2*m}, {up:.0f}]')
        chk(f'cl {nm} n in [X/c-5, X/c+20]', X / cc - 5 <= n <= X / cc + 20, f'n={n} X/c={X/cc:.1f}')
        A = 2097152 + 0.02 * (X + m)
        lo = X * (cc - 32) / cc + 0.97 * m - A; hi = X * (cc - 32) / cc + 2.04 * m + 2 * cc + A
        if drift_ok or nm.endswith('-r'):
            chk(f'cl {nm} dB band', lo <= dB <= hi, f'dB={dB} in [{lo:.0f}, {hi:.0f}]  (dB - X*a/c = {dB - X*(cc-32)/cc:.0f}, /M = {(dB - X*(cc-32)/cc)/m:.3f})')
        else:
            print(f'INFO cl {nm} dB={dB} band [{lo:.0f}, {hi:.0f}] (drift failed; repeated)')
        ra, rb = int(g('RPCS_AT_STALL')), int(g('RPCS_AFTER_STALL'))
        chk(f'cl {nm} RPCs during stall <= 1', rb - ra <= 1, f'{ra}->{rb}')
        js = [l.split() for l in open(f'{cdir}/{nm}.jstat.txt') if l.strip() and not l.strip().startswith('S0C')]
        ou = [float(r[7]) for r in js]
        chk(f'cl {nm} old gen flat <= 1024 KB', max(ou) - min(ou) <= 1024, f'OU {min(ou)}..{max(ou)} KB ({len(ou)} samples)')
        nvals.setdefault(name, []).append(n)
for s in ('a', 'b'):
    r = nvals[f'c16m-{s}'][-1] / nvals[f'c1m-{s}'][-1]
    chk(f'cl scaling n(16M)/n(1M) pair {s} in [10, 25]', 10 <= r <= 25, f'{r:.2f}')
po = f'{cdir}/uncapped.probe.out'; t = open(po).read()
bb, kb = hist(f'{cdir}/uncapped.base.txt'); bs, ks = hist(f'{cdir}/uncapped.stall.txt'); be, _ = hist(f'{cdir}/uncapped.end.txt')
chk('cl uncapped no stop-prefetching line', 'stop prefetching' not in t, '')
chk('cl uncapped n in [9990, 10020]', 9990 <= ks - kb <= 10020, f'{ks-kb}')
chk('cl uncapped dB >= 90 MB', bs - bb >= 90e6, f'{bs-bb} (drift {be-bb})')
sm = re.search(r'^SUMHEAP (\d+) rows=(\d+)', t, re.M)
chk('cl uncapped SUMHEAP = 10000*c', sm and int(sm.group(1)) == 10000 * cc and sm.group(2) == '10000', sm.group(0) if sm else 'missing')
fails = [n for n, ok in checks if not ok]
print(f'\n{len(checks)} checks, {len(checks)-len(fails)} PASS, {len(fails)} FAIL')
for f in fails: print('  FAIL', f)
