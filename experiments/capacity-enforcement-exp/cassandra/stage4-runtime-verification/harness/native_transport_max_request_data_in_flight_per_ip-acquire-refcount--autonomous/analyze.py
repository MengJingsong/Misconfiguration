#!/usr/bin/env python3
"""Summarise each B3 run directory (run1/b3/<run>/) into one table row. Usage: analyze.py <b3-dir>"""
import os, re, sys, glob
MSG = 1048638
D = sys.argv[1]
def kb(s): return int(s) * 1024
rows = []
for R in sorted(glob.glob(os.path.join(D, 'r*'))):
    name = os.path.basename(R)
    cmd = open(os.path.join(R, 'command.log'), errors='replace').read()
    L = re.search(r'NativeTransportMaxConcurrentRequestsInBytesPerIp=(\d+)', cmd); L = int(L.group(1)) if L else None
    G = re.search(r'NativeTransportMaxConcurrentRequestsInBytes=(\d+)', cmd); G = int(G.group(1)) if G else None
    sjk = re.search(r'sjk RequestsSize=(\S+)', cmd)
    sched = open(os.path.join(R, 'schedule.txt')).read()
    T0 = int(re.search(r'T0 (\d+)', sched).group(1))
    poll = [l.split('\t') for l in open(os.path.join(R, 'poll.tsv')) if l[0].isdigit()]
    poll = [(int(p[0]), int(p[1]) if p[1] != 'NA' else None, float(p[2]) if p[2] != 'NA' else None, int(p[3]) if p[3] != 'NA' else None, int(p[4]) if p[4] != 'NA' else None, int(p[5]) if p[5] != 'NA' else None) for p in poll]
    run = [p for p in poll if p[0] >= T0]
    pre = [p for p in poll if p[0] < T0]
    rs_peak = max((p[1] for p in run if p[1] is not None), default=None)
    rs_peak_t = next(p[0] for p in run if p[1] == rs_peak) - T0
    ip_peak = max((p[2] for p in run if p[2] is not None), default=None)
    rs_pre = max((p[1] for p in pre if p[1] is not None), default=None)
    conn_pre = [p[3] for p in pre][-1] if pre else None
    dir_base = pre[-1][5] if pre else None; dir_peak = max(p[5] for p in run if p[5] is not None)
    # NMT
    nmt = []; t = None
    for l in open(os.path.join(R, 'nmt.txt'), errors='replace'):
        m = re.match(r'T (\d+)', l)
        if m: t = int(m.group(1)); continue
        m = re.search(r'Other \(reserved=(\d+)KB, committed=(\d+)KB', l)
        if m and t: nmt.append((t, kb(m.group(2))))
    bn = re.search(r'Other \(reserved=(\d+)KB, committed=(\d+)KB', open(os.path.join(R, 'baseline-nmt.txt')).read())
    nmt_base = kb(bn.group(2))
    nmt_run = [v for (tt, v) in nmt if tt >= T0]
    nmt_peak = max(nmt_run) if nmt_run else None
    nmt_n = len(nmt_run)
    bh = re.search(r'heap\s+total \d+K, used (\d+)K', open(os.path.join(R, 'baseline-heap.txt')).read())
    ph = re.search(r'heap\s+total \d+K, used (\d+)K', open(os.path.join(R, 'peak-heap.txt')).read())
    heap_base = kb(bh.group(1)); heap_peak = kb(ph.group(1))
    pk = open(os.path.join(R, 'peak-heap.txt')).read().splitlines()[0]
    rs_at_gc = int(pk.split('poll: ')[1].split('\t')[1])
    # gens
    gens = []
    for gl in sorted(glob.glob(os.path.join(R, 'gen[0-9].log'))):
        g = int(re.search(r'gen(\d)\.log', gl).group(1))
        lines = open(gl, errors='replace').read().splitlines()
        last = [l for l in lines if ' ok=' in l]
        ok = int(re.search(r'ok=(\d+)', last[-1]).group(1)) if last else 0
        err = int(re.search(r'err=(\d+)', last[-1]).group(1)) if last else 0
        sent = any('sent 80' in l for l in lines)
        gens.append((g, 80 - err, ok, err, sent))
    closed = re.findall(r'gen(\d) closed-seen \d+ conn=(\S+)', sched)
    rows.append(dict(name=name, L=L, G=G, sjk=sjk.group(1) if sjk else None, rs_pre=rs_pre, conn_pre=conn_pre, rs_peak=rs_peak, rs_peak_t=rs_peak_t,
                     ip_peak=ip_peak, nmt_base=nmt_base, nmt_peak=nmt_peak, nmt_n=nmt_n, heap_base=heap_base, heap_peak=heap_peak, rs_at_gc=rs_at_gc,
                     dir_base=dir_base, dir_peak=dir_peak, gens=gens, closed=closed))
MiB = 1048576
for r in rows:
    L = r['L']
    print(f"== {r['name']}: L={L} ({L/MiB:.2f} MiB) G={r['G']} ({r['G']/MiB:.0f} MiB) sjk_RequestsSize_baseline={r['sjk']} poll_pre_max={r['rs_pre']} conn_pre={r['conn_pre']}")
    print(f"   RequestsSize peak={r['rs_peak']} B = {r['rs_peak']/MSG:.1f} msg = {r['rs_peak']/MiB:.1f} MiB = {r['rs_peak']/L:.3f} L  at T0+{r['rs_peak_t']/1000:.2f}s;  ByIp.Max peak={r['ip_peak']:.0f} = {r['ip_peak']/L:.3f} L")
    dn = r['nmt_peak'] - r['nmt_base'] if r['nmt_peak'] is not None else None
    dh = r['heap_peak'] - r['heap_base']
    print(f"   NMT Other: base={r['nmt_base']/MiB:.1f} MiB peak={r['nmt_peak']/MiB:.1f} MiB delta={dn/MiB:.1f} MiB ({dn/r['rs_peak']:.2f} x RS peak; n={r['nmt_n']} samples)")
    print(f"   heap after GC: base={r['heap_base']/MiB:.1f} MiB atpeak={r['heap_peak']/MiB:.1f} MiB delta={dh/MiB:.1f} MiB ({dh/r['rs_peak']:.2f} x RS peak; RS at GC={r['rs_at_gc']/MiB:.1f} MiB)")
    print(f"   direct pool (extra): base={r['dir_base']/MiB:.1f} peak={r['dir_peak']/MiB:.1f} MiB")
    for g in r['gens']:
        print(f"   gen{g[0]}: admitted(80-err)={g[1]} ok={g[2]} err={g[3]} sent80={g[4]}")
    print(f"   conn after kills: {r['closed']}")
