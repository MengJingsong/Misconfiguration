#!/usr/bin/env python3
# B6: one JSON line per run from its folder (run.log, endpoint.txt, attacker.log, probe.log, jmx.jsonl, gc-rs.log, nmt.log).
# Usage: summarize.py <run dir>...
import json, re, sys, glob, os

def rd(p):
    try: return open(p, errors='replace').read()
    except Exception: return ''

for d in sys.argv[1:]:
    rl = rd(d + '/run.log'); ep = rd(d + '/endpoint.txt'); at = rd(d + '/attacker.log')
    m = re.search(r'T_MULTI=(\d+)', rl); tm = int(m.group(1)) if m else None
    o = {'run': os.path.basename(d.rstrip('/'))}
    h = re.search(r'RUN=\S+ ARM=(\S+) HEAP=(\S+) VI=(\S+) N=(\d+) K=(\d+) M=(\d+) BUILD=(\S+)', rl)
    if h: o.update(dict(zip(['arm', 'heap', 'vi', 'n', 'k', 'm', 'build'], h.groups())))
    g = re.search(r'RS process gone at \+(\d+)ms', rl); o['rs_gone_ms'] = int(g.group(1)) if g else None
    o['rs_alive_end'] = 'RS ALIVE' in rl
    o['oom_out'] = len(re.findall(r'java.lang.OutOfMemoryError', rd(glob.glob(d + '/logs/*regionserver*.out')[0]) if glob.glob(d + '/logs/*regionserver*.out') else ''))
    rslog = rd(glob.glob(d + '/logs/*regionserver*.log')[0]) if glob.glob(d + '/logs/*regionserver*.log') else ''
    f = re.search(r'^(\S+) .*?\[([^\]]+)\].*java.lang.OutOfMemoryError: ([^\n]*)', rslog, re.M)
    if f: o['first_oom_log'] = {'time': f.group(1), 'thread': f.group(2), 'msg': f.group(3)[:80]}
    o['fatal_halt'] = 'Run out of memory' in rslog
    rt = re.search(r'\(responseTooLarge\).*?"responsesize":"(\d+)"', rslog)
    o['responseTooLarge_size'] = int(rt.group(1)) if rt else None
    o['odme'] = len(re.findall(r'OutOfDirectMemoryError', rslog))
    calls = re.findall(r'call \d+ callId=\d+ frameTotal=(\d+) cellBlock=(\d+) ttfb_s=(\S+) done_s=(\S+) results=(\d+) exceptions=(\d+) (\{[^}]*\})', at)
    o['calls_ok'] = len(calls)
    if calls:
        o['resp_cellblock'] = sorted(set(int(c[1]) for c in calls))[:3]
        o['resp_results'] = sorted(set(int(c[4]) for c in calls))[:3]
        o['resp_exc'] = sorted(set(int(c[5]) for c in calls))[:3]
        o['resp_excnames'] = calls[0][6][:120]
        o['done_s_max'] = max(float(c[3]) for c in calls)
    o['conn_errors'] = len(re.findall(r' ERROR ', at))
    e = re.search(r' ERROR (.*)', at); o['first_conn_error'] = e.group(1)[:120] if e else None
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
                  'after_p99_ms': lat[int(0.99 * (len(lat) - 1))] if lat else None}
    # jmx peaks after the multi
    pk = {'heap_used': 0, 'rss': 0, 'nettyDM': 0, 'jdk_direct': 0}; mrtl = None
    for line in rd(d + '/jmx.jsonl').splitlines():
        r = json.loads(line)
        if tm is None or r['t'] < tm: continue
        pk['rss'] = max(pk['rss'], r.get('rss') or 0)
        pk['heap_used'] = max(pk['heap_used'], (r.get('heap') or {}).get('used') or 0)
        pk['nettyDM'] = max(pk['nettyDM'], (r.get('ipc') or {}).get('nettyDirectMemoryUsage') or 0)
        pk['jdk_direct'] = max(pk['jdk_direct'], (r.get('direct') or {}).get('used') or 0)
        mrtl = (r.get('ipc') or {}).get('exceptions.multiResponseTooLarge', mrtl)
    o['peak_MiB'] = {k: round(v / 2**20, 1) for k, v in pk.items()}
    o['multiResponseTooLarge'] = mrtl
    # GC log: old-gen occupancy after the last CMS/Full GC, and max heap after any GC (KB)
    gc = rd(d + '/logs/gc-rs.log')
    after = [int(x) for x in re.findall(r'->(\d+)K\(\d+K\), [\d.]+ secs\]', gc)]
    o['gc_max_heap_after_gc_MiB'] = round(max(after) / 1024, 1) if after else None
    o['gc_full'] = len(re.findall(r'Full GC', gc)); o['gc_cmf'] = len(re.findall(r'concurrent mode failure', gc))
    print(json.dumps(o))
