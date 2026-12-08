#!/usr/bin/env python3
"""Apply the frozen B2f/B3f bands (as amended A6/A11) to run-1 readings.
Usage: analyze.py <run-folder>   (expects unit/mtx-readings-rep*.txt and cluster/*.client.log, *.pre/post.{histo,heap})"""
import glob, os, re, sys
R = sys.argv[1]
LO, HI, AU, AC, E = 1228.8, 1638.4, 4 * 2**20, 8 * 2**20, 512
M = 200000
ok_all = True
def chk(name, cond, detail):
    global ok_all
    ok_all &= bool(cond)
    print(f"  [{'PASS' if cond else 'MISS'}] {name}: {detail}")

print("== UNIT ==")
reps = {}
for f in sorted(glob.glob(os.path.join(R, 'unit', 'mtx-readings-rep*.txt'))):
    rep = re.search(r'rep(\d+)', f).group(1)
    for line in open(f):
        d = dict(re.findall(r'(\w+)=(\S+)', line))
        if line.startswith('MTX-U1'):
            reps.setdefault(rep, {})[int(d['n'])] = d
        elif line.startswith('MTX-U2'):
            reps.setdefault(rep, {})['U2'] = d
        elif line.startswith('MTX-ENV'):
            reps.setdefault(rep, {})['ENV'] = line.strip()
for rep, r in sorted(reps.items()):
    print(f"rep {rep}: {r.get('ENV','')[:120]}")
    for n in (1000, 10000, 50000, 2147483647):
        d = r.get(n)
        if not d:
            chk(f"U1 n={n}", False, "missing"); continue
        acc, rej, buf, dh, s0 = (int(d[k]) for k in ('accepted', 'rejected', 'buffered', 'deltaHeap', 's0'))
        exp = min(n, M)
        chk(f"U1 n={n} counts", acc == exp and buf == acc and rej == M - exp and int(d['queued']) == acc and int(d['inflight']) == 0,
            f"accepted={acc} rejected={rej} buffered={buf} queued={d['queued']} inflight={d['inflight']} (expect {exp})")
        lo, hi = acc * LO - AU, acc * HI + AU
        chk(f"U1 n={n} deltaHeap band", lo <= dh <= hi, f"{dh} in [{lo:.0f}, {hi:.0f}]; perAccepted={dh/acc:.1f} B; s0={s0}")
        if n >= 10000:
            chk(f"U1 n={n} ratio", 0.8 * s0 <= dh / acc <= 2 * s0, f"{dh/acc:.1f} in [{0.8*s0:.1f}, {2*s0:.1f}]")
    if 50000 in r and 2147483647 in r:
        a, b = int(r[50000]['deltaHeap']), int(r[2147483647]['deltaHeap'])
        chk("U1 control >= 3x N=50000", b >= 3 * a, f"{b} vs 3x{a}={3*a} (ratio {b/a:.2f})")
    d = r.get('U2')
    if d:
        sc, dh = int(d['scheduled']), int(d['deltaHeap'])
        chk("U2 scheduled = retryInQueue = 20000", sc == 20000 and int(d['retryInQueue']) == 20000, f"scheduled={sc} retryInQueue={d['retryInQueue']} queued={d['queued']}")
        lo, hi = sc * LO - AU, sc * HI + AU
        chk("U2 deltaHeap band", lo <= dh <= hi, f"{dh} in [{lo:.0f}, {hi:.0f}]; per scheduled {dh/sc:.1f} B")
if len(reps) > 1:
    keys = lambda r: [(n, r[n]['accepted'], r[n]['buffered']) for n in sorted(k for k in r if isinstance(k, int))]
    chk("U1 counts identical across reps", len({str(keys(r)) for r in reps.values()}) == 1, f"{len(reps)} reps")

print("== CLUSTER ==")
def heapK(f):
    m = re.search(r'garbage-first heap\s+total \d+K, used (\d+)K', open(f).read())
    return int(m.group(1)) * 1024 if m else None
def histo(f, cls):
    if not os.path.exists(f) and os.path.exists(f + '.excerpt.txt'):
        f = f + '.excerpt.txt'  # run1/ keeps excerpts (head -30 plus the class lines used here)
    for line in open(f):
        p = line.split()
        if len(p) >= 4 and p[3] == cls:
            return int(p[1]), int(p[2])
    return 0, 0
PS, PUT, KV = 'org.apache.hadoop.hbase.client.HTableMultiplexer$PutStatus', 'org.apache.hadoop.hbase.client.Put', 'org.apache.hadoop.hbase.KeyValue'
res = {}
for log in sorted(glob.glob(os.path.join(R, 'cluster', '*.client.log'))):
    base = log[:-len('.client.log')]
    mode, n, m = os.path.basename(base).split('-')
    n, m = int(n), int(m)
    txt = open(log).read()
    L = dict(re.findall(r'(\w+)=(\S+)', re.search(r'LOADED.*', txt).group(0))) if 'LOADED' in txt else {}
    S = re.search(r'STATUS.*', txt); S = S.group(0) if S else ''
    Sd = dict(re.findall(r'(\w+)=(\d+)', S))
    F = re.search(r'FINAL.*', txt); F = F.group(0) if F else ''
    pre, post = heapK(base + '.pre.heap'), heapK(base + '.post.heap')
    dps = histo(base + '.post.histo', PS)[0] - histo(base + '.pre.histo', PS)[0]
    dput = histo(base + '.post.histo', PUT)[0] - histo(base + '.pre.histo', PUT)[0]
    dkv = histo(base + '.post.histo', KV)[0] - histo(base + '.pre.histo', KV)[0]
    dB = histo(base + '.post.histo', '[B')[1] - histo(base + '.pre.histo', '[B')[1]
    acc, rej = int(L.get('accepted', -1)), int(L.get('rejected', -1))
    k = int(Sd.get('inflight', 0)); q = int(Sd.get('queued', -1)); buf = int(Sd.get('buffered', -1)); failed = int(Sd.get('failed', -1))
    dh = post - pre if pre is not None and post is not None else None
    res[(mode, n, m)] = dict(acc=acc, dps=dps, dh=dh, k=k)
    print(f"{mode}/{n} M={m}: accepted={acc} rejected={rej} buffered={buf} queued={q} inflight={k} failed={failed} servers={Sd.get('servers')} "
          f"dPutStatus={dps} dPut={dput} dKV={dkv} d[B={dB} heapPre={pre} heapPost={post} heapD={dh} ms={L.get('ms')} s0={L.get('s0')}")
    print(f"   FINAL: {F[F.find('FINAL'):][:160]}")
    capped = n < m
    chk(f"{mode}/{n}/{m} accepted+rejected=M", acc + rej == m, f"{acc}+{rej}")
    chk(f"{mode}/{n}/{m} servers=1, failed=0", Sd.get('servers') == '1' and failed == 0, S[S.find('servers'):][:40])
    if mode == 'D':
        exp = min(n, m)
        chk(f"D/{n} accepted = live PutStatus = buffered = queued = N", acc == exp == dps == buf == q and k == 0, f"{acc}/{dps}/{buf}/{q}, inflight {k}")
    else:
        if capped:
            chk(f"S/{n}/{m} N <= accepted <= 2N, = PutStatus = buffered", n <= acc <= 2 * n and acc == dps == buf, f"{acc} in [{n},{2*n}]; dPS={dps} buf={buf}")
            chk(f"S/{n}/{m} split queued<=N, inflight<=N, sum=buffered", q <= n and k <= n and q + k == buf, f"queued={q} inflight={k}")
        else:
            chk(f"S/control accepted = PutStatus = buffered = M", acc == dps == buf == m, f"{acc}/{dps}/{buf}")
    chk(f"{mode}/{n}/{m} live Put, KeyValue = dPutStatus +-10", abs(dput - dps) <= 10 and abs(dkv - dps) <= 10, f"dPut={dput} dKV={dkv} dPS={dps}")
    if dh is not None:
        lo, hi = dps * LO - AC, dps * HI + k * E + AC
        chk(f"{mode}/{n}/{m} heap band", lo <= dh <= hi, f"{dh} in [{lo:.0f}, {hi:.0f}]; per PutStatus {dh/max(dps,1):.1f} B")
for mode in 'DS':
    a, c = res.get((mode, 50000, M)), res.get((mode, 2147483647, M))
    if a and c and a['dh'] and c['dh']:
        chk(f"{mode} control heap >= 2x N=50000", c['dh'] >= 2 * a['dh'], f"{c['dh']} vs {a['dh']} ({c['dh']/a['dh']:.2f}x)")
    seq = [res.get((mode, n, M), {}).get('dh') for n in (1000, 10000, 50000, 2147483647)]
    if None not in seq:
        chk(f"{mode} heap rises with N", seq[0] < seq[1] < seq[2] < seq[3], str(seq))
a, b = res.get(('S', 10000, M)), res.get(('S', 10000, 400000))
if a and b:
    chk("S/10000 M=400000 within S/10000 ranges (accepted in [N,2N], heap band checked above)", 10000 <= b['acc'] <= 20000, f"M=200000: acc {a['acc']} heap {a['dh']}; M=400000: acc {b['acc']} heap {b['dh']}")
print("ALL PASS" if ok_all else "SOME MISS")
