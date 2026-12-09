#!/usr/bin/env python3
# B9: one JSON line per run from its folder (run.log, endpoint.txt, attacker.log, probe.log, jmx.jsonl, jstat.log,
# gc-rs.log, rs-vm.log, jstack.log, RS .log). Usage: summarize.py <run dir>...
import json, re, sys, glob, os

def rd(p):
    try: return open(p, errors='replace').read()
    except Exception: return ''
def g1(p):
    l = glob.glob(p); return rd(l[0]) if l else ''

for d in sys.argv[1:]:
    rl = rd(d + '/run.log'); at = rd(d + '/attacker.log')
    m = re.search(r'T_MULTI=(\d+)', rl); tm = int(m.group(1)) if m else None
    o = {'run': os.path.basename(d.rstrip('/'))}
    h = re.search(r'RUN=\S+ ARM=(\S+) HEAP=(\S+) CLIENT=(\S+) N=(\d+) K=(\d+) BUILD=(\S+)', rl)
    if h: o.update(dict(zip(['arm', 'heap', 'client', 'n', 'k', 'build'], h.groups())))
    g = re.search(r'RS process gone (?:\(seen at end\) )?at \+(\d+)ms', rl) or re.search(r'RS process gone \(seen at end\) \+(\d+)ms', rl)
    o['rs_gone_ms'] = int(g.group(1)) if g else None
    o['rs_alive_end'] = 'RS ALIVE' in rl
    vm = rd(d + '/logs/rs-vm.log')
    v = re.findall(r'java\.lang\.OutOfMemoryError: ([^\n<]*)', vm)
    o['vm_oom'] = v[:2]
    o['vm_kill'] = bool(re.search(r'Executing .*kill -9', vm))
    rslog = g1(d + '/logs/*regionserver*.log')
    fo = re.search(r'^(\S+) \S+ +\[([^\]]+)\][^\n]*\n(?:[^\n]*\n){0,2}?[^\n]*java\.lang\.OutOfMemoryError: ([^\n]*)', rslog, re.M)
    if fo: o['first_oom_log'] = {'time': fo.group(1), 'thread': fo.group(2), 'msg': fo.group(3)[:80]}
    o['fatal_halt'] = 'Run out of memory' in rslog
    o['zk_expired'] = bool(re.search(r'YouAreDeadException|session expired', rslog))
    o['large_batch_warn'] = len(re.findall(r'Large batch operation detected', rslog))
    o['large_batch_rows'] = sorted(set(re.findall(r'Requested Number of Rows: (\d+)', rslog)))[:5]
    rts = re.findall(r'\(responseTooLarge\).*?"processingtimems":(\d+).*?"responsesize":"(\d+)".*?for (\d+) action', rslog)
    o['responseTooLarge_n'] = len(rts)
    o['responseTooLarge_first'] = [{'ms': int(a), 'size': int(b), 'actions': int(c)} for a, b, c in rts[:3]]
    if rts:
        sz = [int(b) for _, b, _ in rts]; o['responseTooLarge_max'] = max(sz)
    o['odme'] = len(re.findall(r'OutOfDirectMemoryError', rslog))
    # attacker
    if o.get('client') == 'raw':
        calls = re.findall(r'frameTotal=(\d+) cellBlock=(\d+) ttfb_s=(\S+) done_s=(\S+) results=(\d+) exceptions=(\d+) (\{[^}]*\}) multiResponseBytes=(\d+) excValueLen first/min/max=(\S+) pbPerException=(\S+)', at)
        o['calls_ok'] = len(calls)
        if calls:
            o['resp_results'] = sorted(set(int(c[4]) for c in calls))[:3]; o['resp_exc'] = sorted(set(int(c[5]) for c in calls))[:3]
            o['resp_pb'] = sorted(set(int(c[7]) for c in calls))[:3]; o['resp_cellblock'] = sorted(set(int(c[1]) for c in calls))[:3]
            o['exc_value_len'] = calls[0][8]; o['pb_per_exc'] = calls[0][9]; o['excnames'] = calls[0][6][:100]
            o['done_s_max'] = max(float(c[3]) for c in calls)
        o['conn_errors'] = len(re.findall(r' ERROR ', at))
        e = re.search(r' ERROR (.*)', at); o['first_conn_error'] = e.group(1)[:120] if e else None
        rq = re.search(r'request frame bytes (\d+) \(([\d.]+) B per action\)', at)
        if rq: o['req_bytes'] = int(rq.group(1)); o['req_B_per_action'] = float(rq.group(2))
    else:
        r = re.search(r'(RETURNED|EXCEPTION) after ([\d.]+) s: (.*)', at)
        o['stock_result'] = (r.group(1) + ' ' + r.group(2) + 's ' + r.group(3)[:200]) if r else None
        hb = re.findall(r'clientHeapUsedMiB=(\d+)', at); o['stock_client_heap_max_MiB'] = max(map(int, hb)) if hb else None
    # probe
    ok_b = ok_a = er_b = er_a = 0; lat = []
    for line in rd(d + '/probe.log').splitlines():
        p = line.split()
        if len(p) < 3 or p[1] not in ('OK', 'ERR') or tm is None: continue
        t = int(p[0])
        if p[1] == 'OK':
            if t < tm: ok_b += 1
            else: ok_a += 1; lat.append(int(p[2]))
        else:
            if t < tm: er_b += 1
            else: er_a += 1
    lat.sort()
    o['probe'] = {'before_ok': ok_b, 'before_err': er_b, 'after_ok': ok_a, 'after_err': er_a,
                  'after_p50_ms': lat[len(lat) // 2] if lat else None, 'after_p99_ms': lat[int(0.99 * (len(lat) - 1))] if lat else None,
                  'after_max_ms': lat[-1] if lat else None}
    pk = {'heap_used': 0, 'rss': 0, 'nettyDM': 0, 'jdk_direct': 0}; mrtl = None; qmax = 0
    for line in rd(d + '/jmx.jsonl').splitlines():
        r = json.loads(line)
        if tm is None or r['t'] < tm: continue
        pk['rss'] = max(pk['rss'], r.get('rss') or 0)
        pk['heap_used'] = max(pk['heap_used'], (r.get('heap') or {}).get('used') or 0)
        pk['nettyDM'] = max(pk['nettyDM'], (r.get('ipc') or {}).get('nettyDirectMemoryUsage') or 0)
        pk['jdk_direct'] = max(pk['jdk_direct'], (r.get('direct') or {}).get('used') or 0)
        qmax = max(qmax, (r.get('ipc') or {}).get('queueSize') or 0)
        mrtl = (r.get('ipc') or {}).get('exceptions.multiResponseTooLarge', mrtl)
    o['peak_MiB'] = {k: round(v / 2**20, 1) for k, v in pk.items()}
    o['ipc_queueSize_max_MiB'] = round(qmax / 2**20, 1)
    o['multiResponseTooLarge'] = mrtl
    gc = rd(d + '/logs/gc-rs.log')
    full = [(int(a), int(b), int(c)) for a, b, c in re.findall(r'\] (\d+)K->(\d+)K\((\d+)K\), \[Metaspace', gc)]
    o['gc_full'] = len(full); o['gc_cmf'] = gc.count('concurrent mode failure')
    o['gc_max_live_after_full_MiB'] = round(max(x[1] for x in full) / 1024, 1) if full else None
    o['gc_heap_cap_MiB'] = round(full[0][2] / 1024, 1) if full else None
    st = [(float(t), float(s)) for t, s in re.findall(r': ([\d.]+): Total time for which application threads were stopped: ([\d.]+) seconds', gc)]
    worst = 0.0
    for i, (t0, _) in enumerate(st): worst = max(worst, sum(s for t, s in st[i:] if t - t0 <= 60))
    o['worst60s_stopped_s'] = round(worst, 1)
    # jstack: handler threads inside the refusal loop per dump
    js = rd(d + '/jstack.log'); dumps = js.split('### JSTACK ')[1:]
    best = (0, 0, 0, 0)
    for dmp in dumps:
        blocks = dmp.split('\n\n'); a = b = c = e = 0
        for bl in blocks:
            if 'FPBQ.Fifo.handler' not in bl.lstrip('\n').split('\n', 1)[0]: continue
            if 'doNonAtomicRegionMutation' in bl: a += 1
            if 'buildException' in bl or 'stringifyException' in bl: b += 1
            if 'createHeaderAndMessageBytes' in bl or 'setResponse' in bl: c += 1
            if 'RSRpcServices.multi' in bl: e += 1
        if (a, b, c, e) > best: best = (a, b, c, e)
    o['jstack'] = {'dumps': len(dumps), 'max_handlers_in_loop': best[0], 'in_buildException': best[1], 'in_setResponse': best[2], 'in_multi': best[3]}
    print(json.dumps(o))
