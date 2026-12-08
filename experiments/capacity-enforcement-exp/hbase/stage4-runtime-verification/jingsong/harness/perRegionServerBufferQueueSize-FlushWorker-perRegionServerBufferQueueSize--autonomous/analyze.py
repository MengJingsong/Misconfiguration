#!/usr/bin/env python3
"""Applies the frozen A4/A5/A10 checks (case-amended.FROZEN.md) to the run-1 readings. Written after the freeze;
it changes no frozen number (they are copied from predict.py / the frozen file).
Usage: analyze.py <run1-dir>   (expects unit/U1/readings.txt, unit/U2/readings.txt, cluster/*.out, cluster/*-hist*.txt)"""
import re, sys, os, glob
R = sys.argv[1]; MiB = 1 << 20; ok_all = True
def kv(line): return dict(re.findall(r'(\w+)=(\S+)', line))
def chk(name, cond, detail):
    global ok_all; ok_all &= bool(cond); print(f"  [{'PASS' if cond else 'FAIL'}] {name}: {detail}")
def eps(m): return 8 * MiB + 0.02 * m
print("UNIT U1")
b_u = 8584; N = 20000; hd = {}
for line in open(f"{R}/unit/U1/readings.txt"):
    if not line.startswith("RESULT"): continue
    d = kv(line); lab = d['label']
    if lab == 'cap0': chk("cap0", d['threw'] == 'java.lang.IllegalArgumentException', d['threw']); continue
    C = int(d['cap']); two = d['two'] == 'true'
    nA, nB = ((N + 1) // 2, N // 2) if two else (N, 0)
    eA, eB = min(nA, C), min(nB, C); acc = eA + eB
    chk(f"{lab} counts", int(d['acceptedA']) == eA and int(d['acceptedB']) == eB and int(d['rejected']) == N - acc
        and int(d['qA']) == eA and (not two or int(d['qB']) == eB) and int(d['buffered']) == acc,
        f"A={d['acceptedA']} B={d['acceptedB']} rej={d['rejected']} qA={d['qA']} qB={d['qB']} buffered={d['buffered']} (exp {eA}/{eB}/{N-acc})")
    m = acc * b_u; e = eps(m); h = int(d['heapDelta']); hd[lab] = h
    chk(f"{lab} heapDelta band", m - e <= h <= m + e, f"{h} in [{m-e:.0f}, {m+e:.0f}] (model {m}, diff {h-m:+d})")
    if acc < N: chk(f"{lab} not 'Refuted if'", h <= m + 0.5 * (N - acc) * b_u, f"{h} <= {m + 0.5*(N-acc)*b_u:.0f}")
chk("cap10000 < control - 8 MiB", hd['cap10000'] < hd['control'] - 8 * MiB, f"{hd['cap10000']} < {hd['control'] - 8*MiB}")
print("UNIT U2")
for line in open(f"{R}/unit/U2/readings.txt"):
    d = kv(line)
    if line.startswith("RESULT"):
        C = int(d['cap']); acc = int(d['accepted']); k = int(d['inFlight_k']); last = (C, acc)
        chk(f"U2 C={C}", acc == int(d['buffered']) == k + C and int(d['queue']) == C and 1 <= k <= C and acc <= 2 * C,
            f"accepted={acc} buffered={d['buffered']} queue={d['queue']} k={k}")
    if line.startswith("AFTER"):
        chk(f"U2 C={d['cap']} after", int(d['rows']) == last[1] and int(d['failed']) == 0, f"rows={d['rows']} failed={d['failed']}")
print("CLUSTER")
b_c = 10632; h_c = 10592; N = 100000; dEnd = {}
def hist(f):
    r = {}
    for l in open(f):
        p = l.split()
        if len(p) >= 4 and p[0].endswith(':'): r[p[3]] = (int(p[1]), int(p[2]))
    return r
PUT = 'org.apache.hadoop.hbase.client.Put'; PS = 'org.apache.hadoop.hbase.client.HTableMultiplexer$PutStatus'
for ph in ('A', 'B'):
    for C in ((1000, 10000, 50000, 1000000) if ph == 'A' else (1000, 10000, 1000000)):
        f = f"{R}/cluster/{ph}-{C}.out"
        if not os.path.exists(f): chk(f"{ph}-{C}", False, "missing"); continue
        L = {l.split()[0]: kv(l) for l in open(f) if re.match(r'^[A-Z-]+ ', l)}
        M = L.get('MEASURE'); 
        if not M: chk(f"{ph}-{C}", False, "no MEASURE"); continue
        acc = int(M['accepted']); q = int(M['queue']); buf = int(M['buffered']); k = int(M['inFlight_k'])
        h0, h1 = hist(f"{R}/cluster/{ph}-{C}-hist0.txt"), hist(f"{R}/cluster/{ph}-{C}-hist1.txt")
        dput = h1.get(PUT, (0,))[0] - h0.get(PUT, (0,))[0]; dps = h1.get(PS, (0,))[0] - h0.get(PS, (0,))[0]
        if ph == 'A':
            ea = min(N, C)
            chk(f"A-{C} counts", acc == ea and int(M['rejected']) == N - ea and q == buf == ea and k == 0,
                f"accepted={acc} rejected={M['rejected']} queue={q} buffered={buf} k={k}")
            chk(f"A-{C} census", dps == ea and ea <= dput <= ea + 1, f"dPutStatus={dps} dPut={dput}")
            E = L.get('END'); de = int(E['dEnd']); dEnd[C] = de; m = ea * b_c; e = eps(m)
            chk(f"A-{C} dEnd band", m - e <= de <= m + e, f"{de} in [{m-e:.0f}, {m+e:.0f}] (model {m}, diff {de-m:+d}); d0={M['d0']} (no band)")
        else:
            W = min(C, 10000)
            if C < N:
                chk(f"B-{C} counts", acc == buf == k + C and q == C and 1 <= k <= W and acc <= 2 * C,
                    f"accepted={acc} buffered={buf} queue={q} k={k} wave1={M['acceptedWave1']}")
            else:
                chk(f"B-{C} counts", acc == buf == N and q == N - k and 1 <= k <= W, f"accepted={acc} buffered={buf} queue={q} k={k}")
            chk(f"B-{C} census", dps == acc and acc <= dput <= acc + 1, f"dPutStatus={dps} dPut={dput}")
            d0 = int(M['d0']); lo = acc * b_c - 24 * MiB; hi = acc * b_c + k * (h_c + 1024) + 16 * MiB
            chk(f"B-{C} d0 band", lo <= d0 <= hi, f"{d0} in [{lo}, {hi}] (acc*b_c {acc*b_c}, diff {d0-acc*b_c:+d})")
            if C < N:
                A = L.get('AFTER', {}); cnt = open(f"{R}/cluster/B-{C}.count.out").read() if os.path.exists(f"{R}/cluster/B-{C}.count.out") else ''
                rows = re.findall(r'(\d+) row\(s\)', cnt)
                chk(f"B-{C} after", A.get('buffered') == '0' and A.get('failed') == '0' and rows and int(rows[-1]) == acc + 1,
                    f"buffered={A.get('buffered')} failed={A.get('failed')} rows={rows[-1] if rows else None} (exp {acc+1})")
for C in (10000, 50000):
    if C in dEnd and 1000000 in dEnd: chk(f"A dEnd({C}) < control - 8 MiB", dEnd[C] < dEnd[1000000] - 8 * MiB, f"{dEnd[C]} < {dEnd[1000000] - 8*MiB}")
print("ALL FROZEN CHECKS PASS" if ok_all else "SOME FROZEN CHECK FAILED")
