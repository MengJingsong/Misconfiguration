#!/usr/bin/env python3
# C7 per-run summary: endpoint (RS exit after the latch), first OOM line, Gets (ok/err, cells), responseTooLarge count,
# RowTooBig count, probe OK/ERR after the latch, peaks from jmx (heap used, blockCacheSize, ByteBuffAllocator heap bytes,
# active handlers, netty direct), jstat (old gen used, whole heap used), proc (RSS, min MemAvailable), GC log (Full GCs,
# max live after a Full GC, worst 60-s stopped time), B0 proxy (min jmx heap used and jstat OU in the 60 s before the
# probe). One JSON line per run. Usage: summarize.py <run dir>...
import glob, json, re, sys, os

def M(x): return None if x is None else round(x / 2**20, 1)

for d in sys.argv[1:]:
    d = d.rstrip('/'); o = {"run": os.path.basename(d)}
    rl = open(d + '/run.log').read()
    m = re.search(r'RUN=\S+ ARM=(\S+) HEAP=(\S+) CONF=(\S+) ROWS=(\S+) THEN=(\S*) M=(\d)', rl)
    if m: o.update(arm=m.group(1), heap=m.group(2), conf=m.group(3), k=len(m.group(4).split(',')), then=m.group(5), m=int(m.group(6)))
    lat = [int(x) for x in re.findall(r'client main \(\S+\) latch at (\d+)', rl)]
    tl = lat[0] if lat else None
    ex = re.search(r'RS process gone \(epoch ms (\d+)\)', rl)
    o["rs_exit_s"] = round((int(ex.group(1)) - tl) / 1000, 1) if ex and tl else None
    o["rs_alive_end"] = "RS ALIVE 120 s" in rl
    gets = []
    for f in sorted(glob.glob(d + '/client-*.log')):
        tag = f.split('client-')[1][:-4]
        for l in open(f, errors='replace'):
            g = re.match(r'\d+ GET (\S+) start (\d+) end (\d+) dt_ms (\d+) cells (\d+) valueBytes (\d+)', l)
            e = re.match(r'\d+ ERR (\S+) start (\d+) end (\d+) dt_ms (\d+) (.*)', l)
            if g: gets.append((tag, g.group(1), 'ok', int(g.group(5)), int(g.group(4)) / 1000))
            if e: gets.append((tag, e.group(1), e.group(5).split(':')[0][-60:], None, int(e.group(4)) / 1000))
    o["gets"] = {}
    for tag, row, st, cells, dt in gets:
        key = tag + ':' + st + ('/%d cells' % cells if cells is not None else '')
        o["gets"][key] = o["gets"].get(key, 0) + 1
    o["get_dt_max_s"] = max([g[4] for g in gets], default=None)
    ep = open(d + '/endpoint.txt', errors='replace').read() if os.path.exists(d + '/endpoint.txt') else ''
    vm = ''.join(open(f, errors='replace').read() for f in glob.glob(d + '/logs/rs-vm-*.log'))
    oom = re.findall(r'(java\.lang\.OutOfMemoryError: [^\n<]*)', vm) or re.findall(r'(java\.lang\.OutOfMemoryError: [^\n]*)', ep)
    o["oom"] = oom[0].strip() if oom else None
    th = re.search(r'Exception in thread "([^"]+)" java.lang.OutOfMemoryError', vm + ep)
    o["oom_thread_vm"] = th.group(1) if th else None
    rslog = (glob.glob(d + '/logs/hbase-*-regionserver-*.log') or [None])[0]
    if rslog:
        L = open(rslog, errors='replace').read()
        o["responseTooLarge"] = L.count('responseTooLarge')
        o["late_gets"] = sum(1 for x in re.findall(r'responseTooLarge.*?"starttimems":"(\d+)"', L) if tl and int(x) - tl > 5000)
        o["respsizes"] = sorted(set(int(x) for x in re.findall(r'"responsesize":"(\d+)"', '\n'.join(x for x in L.split('\n') if 'responseTooLarge' in x))))[:6]
        o["rowTooBigWarn"] = L.count('Max row size allowed')
        o["log_oom"] = bool(re.search(r'java.lang.OutOfMemoryError', L))
        o["fatal_oome"] = 'Run out of memory' in L
    pr = os.path.exists(d + '/probe.log') and open(d + '/probe.log').read().split('\n') or []
    if tl:
        ok = sum(1 for l in pr if ' OK ' in l and int(l.split()[0]) >= tl); er = sum(1 for l in pr if ' ERR ' in l and int(l.split()[0]) >= tl)
        okb = sum(1 for l in pr if ' OK ' in l and int(l.split()[0]) < tl); erb = sum(1 for l in pr if ' ERR ' in l and int(l.split()[0]) < tl)
        o["probe"] = "before %d/%d ok, after %d/%d ok" % (okb, okb + erb, ok, ok + er)
    hu = bc = bba = ah = nd = None; b0 = None
    for l in open(d + '/jmx.jsonl'):
        r = json.loads(l)
        h = r.get('heap', {}).get('used'); s = r.get('srv', {}); i = r.get('ipc', {})
        if h is not None: hu = max(hu or 0, h)
        if tl and h is not None and tl - 60000 <= r['t'] < tl - 30000: b0 = min(b0 or 1 << 62, h)
        for k, v in (('bc', s.get('blockCacheSize')), ('bba', s.get('ByteBuffAllocatorHeapAllocationBytes')),
                     ('ah', i.get('numActiveHandler')), ('nd', i.get('nettyDirectMemoryUsage'))):
            if v is not None:
                if k == 'bc': bc = max(bc or 0, v)
                if k == 'bba': bba = max(bba or 0, v)
                if k == 'ah': ah = max(ah or 0, v)
                if k == 'nd': nd = max(nd or 0, v)
    o.update(peak_heap_used_MiB=M(hu), peak_blockCache_MiB=M(bc), bba_heap_alloc_MiB=M(bba), max_active_handlers=ah,
             peak_netty_direct_MiB=M(nd), b0_jmx_min_heap_MiB=M(b0))
    rss = None; ma = None
    for l in open(d + '/proc.jsonl'):
        r = json.loads(l)
        if r.get('rss'): rss = max(rss or 0, r['rss'])
        if r.get('memavail'): ma = min(ma or 1 << 62, r['memavail'])
    o.update(peak_rss_MiB=M(rss), min_memavail_GiB=round(ma / 2**30, 1) if ma else None)
    ou = tot = None
    try:
        for l in open(d + '/jstat.log'):
            p = l.split()
            if len(p) < 17 or not re.match(r'[\d.]+$', p[0]): continue
            s0u, s1u, eu, ouv = float(p[3]), float(p[4]), float(p[6]), float(p[8])
            ou = max(ou or 0, ouv); tot = max(tot or 0, s0u + s1u + eu + ouv)
    except Exception: pass
    o.update(peak_old_used_MiB=round(ou / 1024, 1) if ou else None, peak_heap_jstat_MiB=round(tot / 1024, 1) if tot else None)
    gl = glob.glob(d + '/logs/gc-rs-*.log')
    gl = [g for g in gl if os.path.getsize(g) > 10000] or gl
    if gl:
        g = open(max(gl, key=os.path.getsize), errors='replace').read()
        full = [(int(a), int(b), int(c)) for a, b, c in re.findall(r'\] (\d+)K->(\d+)K\((\d+)K\), \[Metaspace', g)]
        st = [(float(t), float(s)) for t, s in re.findall(r': ([\d.]+): Total time for which application threads were stopped: ([\d.]+) seconds', g)]
        worst = 0.0; j = 0
        for i, (t0, _) in enumerate(st):
            worst = max(worst, sum(s for t, s in st[i:] if t - t0 <= 60))
        o.update(full_gcs=len(full), cmf=g.count('concurrent mode failure'),
                 max_live_after_full_MiB=round(max(full, key=lambda x: x[1])[1] / 1024, 1) if full else None,
                 heap_cap_MiB=round(full[0][2] / 1024, 1) if full else None, worst60s_stopped_s=round(worst, 1))
    print(json.dumps(o))
