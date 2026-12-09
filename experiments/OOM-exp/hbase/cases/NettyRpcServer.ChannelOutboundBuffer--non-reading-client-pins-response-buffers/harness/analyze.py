#!/usr/bin/env python3
"""U5 stage-2 per-run summary. Usage: analyze.py <run dir>. Prints readable lines and a final JSON line."""
import datetime, glob, json, os, re, sys
R = sys.argv[1]; S = R + '/samples'
out = {'run': os.path.basename(R)}
meta = dict(l.strip().split('=', 1) for l in open(R + '/meta.txt') if '=' in l)
out.update({k: meta.get(k) for k in ('arm', 'heap', 'wm', 'row', 'rate', 'n', 'mode')})
def rd(p):
    try: return open(p).read()
    except Exception: return ''
# client logs
cl = {}
for f in sorted(glob.glob(R + '/client-*.log')):
    L = f.split('client-')[1][:-4]; t = rd(f); c = {}
    m = re.search(r'^(\d+) SEND-START', t, re.M); c['start'] = int(m.group(1)) / 1000 if m else None
    m = re.search(r'^(\d+) SEND-DONE sent=(\d+)', t, re.M)
    if m: c['done'] = int(m.group(1)) / 1000; c['sent'] = int(m.group(2))
    m = re.search(r'^(\d+) WRITE-ERROR after sent=(\d+).*?: (.*)$', t, re.M)
    if m: c['write_error'] = m.group(3)[:100]; c['sent'] = int(m.group(2)); c['err_at'] = int(m.group(1)) / 1000
    if 'sent' not in c:
        ss_ = re.findall(r'^\d+ SENT (\d+)', t, re.M); c['sent'] = int(ss_[-1]) if ss_ else 0
    m = re.search(r'READ-DONE (\d+) bytes=(\d+) exceptions=(\d+)', t)
    if m: c['read'] = int(m.group(1)); c['read_bytes'] = int(m.group(2)); c['exc'] = int(m.group(3))
    m = re.search(r'FIRST-RESPONSE (.*)$', t, re.M); c['first'] = m.group(1) if m else None
    m = re.search(r'FRAME-SIZE call1=(\d+)', t); c['frame'] = int(m.group(1)) if m else None
    m = re.search(r'CONNECTED .* rcvbuf=(\d+) sndbuf=(\d+)', t); c['rcvbuf'] = m.group(1) if m else None
    m = re.search(r'local=\S*:(\d+)', t); c['port'] = m.group(1) if m else None
    m = re.search(r'^(\d+) CLOSED', t, re.M); c['closed'] = int(m.group(1)) / 1000 if m else None
    cl[L] = c
out['client'] = cl
main = cl.get('m') or cl.get('b') or {}
t0 = main.get('start')
# endpoint
eo = rd(R + '/endpoint-out.txt'); el = rd(R + '/endpoint-log.txt')
m = re.search(r'(java\.lang\.OutOfMemoryError[^\n]*)', eo); out['oom_out'] = m.group(1)[:120] if m else None
out['kill9'] = 'kill -9' in eo
m = re.search(r'(OutOfDirectMemoryError[^\n]{0,160})', el); out['direct_oom_log'] = m.group(1) if m else None
out['direct_oom_lines'] = el.count('OutOfDirectMemoryError')
for k in ('endpoint_m', 'endpoint_b', 'endpoint_m_at', 'endpoint_b_at', 'exit_m_at', 'exit_b_at', 'rs_alive_end', 'k0_b0', 'n_b'):
    if k in meta: out[k] = meta[k]
ep_at = float(meta.get('endpoint_m_at') or meta.get('endpoint_b_at') or 0) or None
if ep_at and t0: out['endpoint_s_after_first_frame'] = round(ep_at - t0, 1)
# jmx
J = [json.loads(l) for l in open(S + '/jmx.jsonl')] if os.path.exists(S + '/jmx.jsonl') else []
def series(k): return [(r['epoch'], r.get(k)) for r in J if r.get(k) is not None]
def mx(k):
    v = [x for _, x in series(k)]; return max(v) if v else None
def before(k, t):
    v = [x for e, x in series(k) if t is None or e < t]; return v[-1] if v else None
def last(k):
    v = [x for _, x in series(k)]; return v[-1] if v else None
for k in ('IPC.nettyTotalPendingOutboundBytes', 'IPC.nettyMaxPendingOutboundBytes', 'IPC.nettyDirectMemoryUsage', 'IPC.numOpenConnections',
          'Server.ByteBuffAllocatorUsedBufferCount', 'Direct.MemoryUsed', 'Mem.HeapMemoryUsage', 'IPC.sentBytes', 'IPC.receivedBytes',
          'IPC.queueSize', 'IPC.numCallsInGeneralQueue'):
    out['max_' + k.split('.')[1]] = mx(k)
out['callQueueTooBig_delta'] = (last('IPC.exceptions.callQueueTooBig') or 0) - (before('IPC.exceptions.callQueueTooBig', t0) or 0)
out['sentBytes_delta'] = (last('IPC.sentBytes') or 0) - (before('IPC.sentBytes', t0) or 0)
out['receivedBytes_delta'] = (last('IPC.receivedBytes') or 0) - (before('IPC.receivedBytes', t0) or 0)
out['nettyDM_base'] = before('IPC.nettyDirectMemoryUsage', t0); out['nettyDM_last'] = last('IPC.nettyDirectMemoryUsage')
out['pending_last'] = last('IPC.nettyTotalPendingOutboundBytes'); out['poolused_last'] = last('Server.ByteBuffAllocatorUsedBufferCount')
# histo (sampler, non-forced): last block
H = rd(S + '/histo.txt').split('### ')[1:]
def hparse(block):
    d = {}
    for l in block.splitlines():
        f = l.split()
        if len(f) >= 4 and f[0].endswith(':'):
            if f[3] == '[B': d['B_count'] = int(f[1]); d['B_bytes'] = int(f[2])
            elif f[3].endswith('NettyServerCall'): d['calls'] = int(f[1])
            elif f[3].endswith('ChannelOutboundBuffer$Entry'): d['entries'] = int(f[1])
        if l.startswith('Total'): d['total'] = int(f[2])
    return d
if H:
    out['histo_last'] = hparse(H[-1]); out['histo_last_epoch'] = float(H[-1].split()[0])
    out['histo_max_calls'] = max(hparse(b).get('calls', 0) for b in H)
def fh(name):
    t = rd(R + '/' + name)
    return hparse(t) if t else None
for n in ('hist-baseline.txt', 'hist-pause-10000.txt', 'hist-pause-20000.txt', 'hist-after-last-60.txt', 'hist-holdend.txt',
          'hist-after-close-30.txt', 'hist-after-close.txt', 'hist-after-b0-close.txt'):
    v = fh(n)
    if v: out[n[5:-4]] = v
# ss: max server Send-Q / client Recv-Q of the attacker connection
port = main.get('port'); sq = rq = 0
if port:
    for l in rd(S + '/ss.txt').splitlines():
        f = l.split()
        if len(f) >= 5 and f[3].endswith(':16020') and f[4].endswith(':' + port): sq = max(sq, int(f[2]))
        if len(f) >= 5 and f[3].endswith(':' + port) and f[4].endswith(':16020'): rq = max(rq, int(f[1]))
out['max_server_sendq'] = sq; out['max_client_recvq'] = rq
# proc
P = [json.loads(l) for l in open(S + '/proc.jsonl')] if os.path.exists(S + '/proc.jsonl') else []
out['max_rss_kB'] = max((int(p.get('VmRSS', 0)) for p in P), default=None); out['max_swap_kB'] = max((int(p.get('VmSwap', 0)) for p in P), default=None)
# GC: worst 60 s stopped share, full GCs
stops = []
for l in rd(R + '/rs-gc.log').splitlines():
    m = re.match(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+)([+-]\d{4}).*Total time for which application threads were stopped: ([\d.]+) seconds', l)
    if m:
        e = datetime.datetime.strptime(m.group(1) + m.group(2), '%Y-%m-%dT%H:%M:%S.%f%z').timestamp(); stops.append((e, float(m.group(3))))
best = 0.0; j = 0; acc = 0.0
for i in range(len(stops)):
    acc += stops[i][1]
    while stops[i][0] - stops[j][0] > 60: acc -= stops[j][1]; j += 1
    best = max(best, acc)
out['worst60_stw_s'] = round(best, 1)
out['full_gcs'] = len(re.findall(r'\[Full GC|CMS-initial-mark', rd(R + '/rs-gc.log')))
out['cms_cmf'] = rd(R + '/rs-gc.log').count('concurrent mode failure')
# probe: warm / cold success by phase
pr = []
for l in rd(R + '/probe.log').splitlines():
    f = l.split(None, 3)
    if len(f) >= 4: pr.append((int(f[0]) / 1000, f[1], int(f[2]), f[3]))
tend = None
for k in ('close_m', 'close_b'):
    if k in meta: tend = float(meta[k])
if ep_at and meta.get('endpoint_m', meta.get('endpoint_b')) == 'exit': tend = ep_at
ex_at = float(meta.get('exit_m_at') or meta.get('exit_b_at') or 0) or None
if ex_at and t0: out['exit_s_after_first_frame'] = round(ex_at - t0, 1)
ws = float(meta['window_start']) if 'window_start' in meta else None
def ph(t):
    if t0 is None or t < t0: return 'base'
    if ws is None or t < ws: return 'attack'
    return 'after'
pt = {}
for t, kind, lat, res in pr:
    k = kind + '_' + ph(t); a = pt.setdefault(k, [0, 0, []]); a[1] += 1; a[2].append(lat)
    if res.startswith('OK'): a[0] += 1
out['probe'] = {k: '%d/%d p99=%dms' % (v[0], v[1], sorted(v[2])[int(0.99 * (len(v[2]) - 1))]) for k, v in sorted(pt.items())}
# first probe failure after t0, and failure share in [t, t+60] windows after the endpoint (or the last frame)
fails = [(t, kind, res[:60]) for t, kind, lat, res in pr if t0 and t >= t0 and not res.startswith('OK')]
out['probe_first_fail'] = ('%+.1f s %s %s' % (fails[0][0] - t0, fails[0][1], fails[0][2])) if fails else None
def share(kind, a, b):
    v = [r for t, k, lat, r in pr if k == kind and a <= t < b]
    return '%d/%d' % (sum(1 for r in v if r.startswith('OK')), len(v))
if t0:
    hs = float(meta.get('last_frame_m') or 0) or None
    out['probe_hold_warm'] = share('warm', ep_at or hs or t0, ws or 1e18)
    out['probe_hold_cold'] = share('cold', ep_at or hs or t0, ws or 1e18)
cats = {}
for t, kind, lat, res in pr:
    if not res.startswith('OK') and t0 and t >= t0: c = kind + ':' + res.split()[0]; cats[c] = cats.get(c, 0) + 1
out['probe_fail_classes'] = cats
for k, v in out.items():
    if k not in ('client',): print('%-30s %s' % (k, v))
for L, c in cl.items(): print('client-%s %s' % (L, c))
print(json.dumps(out, default=str))
