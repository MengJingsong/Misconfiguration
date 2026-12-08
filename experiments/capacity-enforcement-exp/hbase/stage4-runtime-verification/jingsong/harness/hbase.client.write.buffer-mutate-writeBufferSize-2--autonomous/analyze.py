#!/usr/bin/env python3
"""Readings summary for the cluster tier (B3f/B3g as amended by A8/A9). Run with python3 -I analyze.py <out-dir>.
Re-parses the raw files (<id>.stdout, <id>.client.log, <id>.puts, <id>.jmx, <id>.rs.log) independently of cluster-run.log."""
import math, os, re, sys

OUT = sys.argv[1]
MiB = 1 << 20
RUNS = {  # id: (W, T, k, rate, flushEvery)
    'P1': (MiB, 1 << 30, 1, 16 * MiB, 0), 'P8': (8 * MiB, 1 << 30, 1, 16 * MiB, 0),
    'P64': (64 * MiB, 1 << 30, 1, 16 * MiB, 0), 'BIG': (8 * MiB, 512 * MiB, 25000, 16 * MiB, 0),
    'CTRL': (1 << 30, 1 << 30, 1, 16 * MiB, 128 * MiB), 'U8': (8 * MiB, 2 << 30, 1, 0, 0),
    'P8r8': (8 * MiB, 1 << 30, 1, 8 * MiB, 0)}  # A9 repeat at 8 MiB/s (supporting reading)
res = {}
for rid, (W, T, k, rate, fe) in RUNS.items():
    so = os.path.join(OUT, rid + '.stdout')
    if not os.path.exists(so):
        continue
    txt = open(so).read()
    m = re.search(r'CONFIG wb=(\d+) heapPerPut=(\d+) serializedCell=(\d+) putsPerCall=(\d+) callHeap=(\d+)', txt)
    d = re.search(r'DONE puts=(\d+) ok=(\d+) failed=(\d+) elapsedMs=(\d+)', txt)
    wb, h, ser, kk, hcall = map(int, m.groups()) if m else (None,) * 5
    cl = os.path.join(OUT, rid + '.client.log')
    trace = sum('Flushing because write buffer size' in l for l in open(cl)) if os.path.exists(cl) else None
    puts = [l.split() for l in open(os.path.join(OUT, rid + '.puts'))] if os.path.exists(os.path.join(OUT, rid + '.puts')) else []
    pmax_n = max((int(p[1]) for p in puts if len(p) == 2), default=0)
    jmx = [l.split() for l in open(os.path.join(OUT, rid + '.jmx'))] if os.path.exists(os.path.join(OUT, rid + '.jmx')) else []
    jmx = [j for j in jmx if len(j) == 6]
    rsmax = max((int(j[1]) for j in jmx), default=None)
    ops = [int(j[2]) for j in jmx]
    pmax_call = max((int(j[4]) for j in jmx), default=None)
    qmax_call = max((int(j[5]) for j in jmx), default=None)
    nonzero = sum(1 for j in jmx if int(j[1]) > 0)
    rs = open(os.path.join(OUT, rid + '.rs.log')).read() if os.path.exists(os.path.join(OUT, rid + '.rs.log')) else ''
    r = dict(W=W, wb=wb, h=h, ser=ser, hcall=hcall, done=d.groups() if d else None, trace=trace,
             pmax_n=pmax_n, pmax=pmax_n * h if h else None, rsmax=rsmax, jmx_samples=len(jmx), jmx_nonzero=nonzero,
             num_ops_sum=sum(ops), proc_max=pmax_call, queue_max=qmax_call, puts_samples=len(puts),
             tooBusy=rs.count('RegionTooBusy'), largeBatch=rs.count('Large batch operation'))
    if h:
        if rid in ('P1', 'P8', 'P64', 'U8', 'P8r8'):
            n = math.ceil(W / h); C = math.ceil(T / h)
            r['pred_trace'] = C // n; r['batch_heap'] = n * h
            r['rs_band'] = (0.6 * W, W + h)
            r['pmax_band'] = (0.5 * W, 2 * (W + h)) if rid != 'P1' else (0, 4 * MiB)
        elif rid == 'BIG':
            r['pred_trace'] = math.ceil(T / hcall); r['batch_heap'] = hcall
            r['rs_band'] = (0.6 * hcall, hcall); r['pmax_band'] = (0, 3 * hcall)
        elif rid == 'CTRL':
            F = math.ceil(128 * MiB / h) * h
            r['pred_trace'] = 0; r['batch_heap'] = F
            r['rs_band'] = (0.6 * F, min(F + h, 256 * MiB)); r['pmax_band'] = (64 * MiB, 2 * F + 2 * h)
        r['fill_ms'] = (W / rate * 1000) if rate else None
    res[rid] = r

def inb(x, b):
    return x is not None and b[0] <= x <= b[1]

print('# Cluster readings (analyze.py)')
for rid, r in res.items():
    print(f"\n## {rid}")
    for kk in ('W', 'wb', 'h', 'ser', 'hcall', 'done', 'trace', 'pred_trace', 'batch_heap', 'rsmax', 'rs_band',
               'jmx_samples', 'jmx_nonzero', 'num_ops_sum', 'pmax_n', 'pmax', 'pmax_band', 'proc_max', 'queue_max',
               'fill_ms', 'puts_samples', 'tooBusy', 'largeBatch'):
        if kk in r:
            print(f"{kk} = {r[kk]}")
    if 'rs_band' in r:
        print(f"CHECK wb==W: {r['wb'] == r['W']}")
        print(f"CHECK rsmax in band: {inb(r['rsmax'], r['rs_band'])}  (rsmax/W = {r['rsmax'] / r['W'] if r['rsmax'] else None:.4f}"
              f", rsmax/batch_heap = {r['rsmax'] / r['batch_heap'] if r['rsmax'] else 0:.4f})")
        print(f"CHECK trace == pred: {r['trace'] == r['pred_trace']}  ({r['trace']} vs {r['pred_trace']})")
        print(f"CHECK pmax in band: {inb(r['pmax'], r['pmax_band'])}  (pmax/W = {r['pmax'] / r['W']:.3f})")
        print(f"CHECK failed==0: {r['done'] is not None and r['done'][2] == '0'}")
p = {k: res[k]['rsmax'] for k in ('P1', 'P8', 'P64') if k in res and res[k]['rsmax']}
if len(p) == 3:
    print(f"\nRATIO rsmax P8/P1 = {p['P8'] / p['P1']:.3f}  P64/P8 = {p['P64'] / p['P8']:.3f}  P64/P1 = {p['P64'] / p['P1']:.3f}  (frozen: 8 +/- 20%)")
q = {k: res[k]['pmax'] for k in ('P1', 'P8', 'P64') if k in res}
if len(q) == 3:
    print(f"ORDER Pmax P64 > P8 > P1: {q['P64'] > q['P8'] > q['P1']}  ({q['P64']}, {q['P8']}, {q['P1']})")
# Pmax timeline: top samples with seconds since the first sample, and the client's STAT outstanding count
for rid in res:
    pts = [l.split() for l in open(os.path.join(OUT, rid + '.puts'))]
    t0 = float(pts[0][0]); top = sorted(pts, key=lambda p: int(p[1]))[-3:]
    stat = re.findall(r'STAT ms=(\d+) issued=(\d+) outstanding=(\d+)', open(os.path.join(OUT, rid + '.stdout')).read())
    so = max((int(x[2]) for x in stat), default=None)
    first = [(int(x[0]), int(x[2])) for x in stat[:3]]
    print(f"TIMELINE {rid}: top Put samples (s, count) {[(round(float(p[0]) - t0, 1), int(p[1])) for p in top]}; "
          f"STAT max outstanding {so}; first STAT (ms, outstanding) {first}")
