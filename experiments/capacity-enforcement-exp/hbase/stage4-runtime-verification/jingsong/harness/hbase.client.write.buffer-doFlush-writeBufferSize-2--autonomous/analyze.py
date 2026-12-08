#!/usr/bin/env python3
"""Re-parse the raw files of run 1 against the frozen predictions (A2, A7). Usage: analyze.py <run1-dir>"""
import re, sys, os
D = sys.argv[1]
N4M = 4194304
def pred(W, m, N, cap_rows=2048):
    s = min(N4M // m, cap_rows); c = W // m + 1
    if c > N: return dict(c=c, s=s, maxret=N*m, flushes=0, final=N*m, restcnt=N)
    sp = min(s, c)
    rest = c - sp + (N - c) % sp
    return dict(c=c, s=s, sp=sp, maxret=(c-1)*m, flushes=1 + (N-c)//sp, final=rest*m, restcnt=rest)
print("== unit ==")
u = os.path.join(D, 'unit', 'BMCAP-lines.txt')
if os.path.exists(u):
    for line in open(u):
        mm = re.search(r'BMCAP single W=(-?\d+) m=(\d+) N=(\d+) maxAfterReturn=(\d+) flushes=(\d+) final=(\d+)', line)
        if mm:
            W, m, N, mx, fl, fin = map(int, mm.groups())
            p = pred(W, m, N) if W < 2**62 else dict(maxret=N*m, flushes=0, final=N*m)
            ok = (mx, fl, fin) == (p['maxret'], p['flushes'], p['final'])
            band = (W - m < mx <= W) if W < 2**62 and W > 0 else None
            print(f"W={W} m={m} max={mx} (pred {p['maxret']}) flushes={fl} (pred {p['flushes']}) final={fin} (pred {p['final']}) exact={ok} band(W-m,W]={band}")
        elif 'threads' in line or 'ENV' in line:
            print(line.strip())
print("== cluster ==")
C = os.path.join(D, 'cluster')
def histmax(f):
    mx, n = 0, 0
    if not os.path.exists(f): return None, 0
    for line in open(f):
        t = line.split()
        if len(t) >= 4 and t[3] == 'org.apache.hadoop.hbase.client.Put':
            mx = max(mx, int(t[1])); n += 1
    return mx, n
def restvals(f):
    put = kv = tot = None
    if not os.path.exists(f): return None, None, None
    for line in open(f):
        t = line.split()
        if line.startswith('again'): t = t[1:]
        if len(t) >= 4 and t[3] == 'org.apache.hadoop.hbase.client.Put' and put is None: put = int(t[1])
        if len(t) >= 4 and t[3] == 'org.apache.hadoop.hbase.KeyValue' and kv is None: kv = int(t[1])
        if t and t[0] == 'Total' and tot is None: tot = int(t[2])
    return put, kv, tot
tot = {}
for W in (4194304, 33554432, 134217728, 1099511627776):
    o = os.path.join(C, f'client-H-{W}.out')
    if not os.path.exists(o): continue
    txt = open(o).read()
    r = re.search(r'READY impl=(\S+) W=(\d+) m=(\d+)', txt)
    w = re.search(r'WRITTEN n=(\d+) maxBufAfterReturn=(\d+) bufAtRest=(\d+) ms=(\d+)', txt)
    m = int(r.group(3)); p = pred(W, m, 6000)
    hm, hn = histmax(os.path.join(C, f'hist-H-{W}.txt'))
    bm, _ = histmax(os.path.join(C, f'base-H-{W}.txt'))
    put, kv, t = restvals(os.path.join(C, f'rest-H-{W}.txt')); tot[W] = t
    print(f"H W={W} impl={r.group(1)} Wp={r.group(2)} m={m} maxRet={w.group(2)} (pred {p['maxret']}) bufAtRest={w.group(3)} (pred {p['final']}) ms={w.group(4)}")
    print(f"   baselinePut={bm} samples={hn} maxSamplePut={hm} (c={p['c']}, c+s={p['c']+p['s']}) restPut={put} restKV={kv} (pred {p['restcnt']}; bufAtRest/m={int(w.group(3))//m}) restTotal={t}")
if 134217728 in tot and 33554432 in tot and tot[134217728] and tot[33554432]:
    d = tot[134217728] - tot[33554432]
    print(f"Total(128M)-Total(32M) = {d} band [87006384, 120540816] -> {87006384 <= d <= 120540816}")
if 1099511627776 in tot and 134217728 in tot and tot[1099511627776]:
    print(f"Total(ctrl)-Total(128M) = {tot[1099511627776]-tot[134217728]} (expected near 261509472, unbanded)")
for W in (4194304, 33554432, 134217728, 1099511627776):
    o = os.path.join(C, f'client-O-{W}.out')
    if not os.path.exists(o): continue
    txt = open(o).read()
    print(f"O W={W} WRITTEN={'WRITTEN' in txt} CLOSED={'CLOSED' in txt} OOM={'java.lang.OutOfMemoryError' in txt}")
