#!/usr/bin/env python3
# U32 per-run summary (one JSON line): endpoint, k, bytes sent, OOMs by thread, heap after full GC, probe by phase.
# Usage: summarize.py <run dir> [...]
import sys, os, re, json, glob, statistics

def load_jsonl(p):
    out = []
    if os.path.exists(p):
        for l in open(p, errors='replace'):
            try: out.append(json.loads(l))
            except Exception: pass
    return out

def pct(v, q):
    if not v: return None
    v = sorted(v); return v[min(len(v) - 1, int(len(v) * q))]

def summarize(R):
    s = {'run': os.path.basename(R)}
    for l in open(os.path.join(R, 'run.log'), errors='replace'):
        m = re.search(r'RUN=\S+ ARM=(\S+) HEAP=(\S+) MODE=(\S+) CAP=(\S+) X=(\S+)', l)
        if m: s.update(arm=m.group(1), heap=m.group(2), mode=m.group(3), cap=int(m.group(4)), x=int(m.group(5)))
    ev = load_jsonl(os.path.join(R, 'att.jsonl'))
    opens = [e for e in ev if e.get('ev') == 'open']
    port2i = {e['port']: e['i'] for e in opens}
    for e in ev:
        if e.get('ev') in ('server_close', 'fill_error') and 'port' in e: port2i.setdefault(e['port'], e['i'])
    ph = {e['ev']: e for e in ev if e.get('ev') in ('start', 'phaseA_end', 'phaseP_end', 'hold_end', 'phaseR_closed', 'end')}
    if 'phaseA_end' in ph:
        a = ph['phaseA_end']; s.update(stop=a['stop'], opened_A=a['opened'], held_open_A=a['held_open'], first_closed=a['first_closed'],
                                       first_closed_sent=a['first_closed_sent'], bytes_A=a['bytes_total'])
    rates = [e['MBps'] for e in opens if e.get('phase') == 'A' and e.get('sent', 0) > 10_000_000]
    if rates: s['fill_MBps_min_med'] = [min(rates), statistics.median(rates)]
    closes = [e for e in ev if e.get('ev') == 'server_close']
    s['server_closes'] = len(closes)
    s['server_closes_A'] = sum(1 for e in closes if e['t'] <= ph.get('phaseA_end', {'t': 1e18})['t'])
    s['held_closed_before_endpoint'] = sum(1 for e in closes if e.get('held') and e['t'] <= ph.get('phaseA_end', {'t': 1e18})['t'])
    pend = ph.get('phaseP_end') or ph.get('hold_end')
    if pend: s['held_open_end'] = pend['held_open']; s['bytes_total'] = pend['bytes_total']
    s['P_opened'] = sum(1 for e in opens if e.get('phase') == 'P')
    s['P_held'] = sum(1 for e in opens if e.get('phase') == 'P' and e.get('held'))
    s['P_closed_during_fill'] = sum(1 for e in ev if e.get('ev') in ('fill_error',) and e.get('phase') == 'P')
    # DataNode log: OOMs and their threads
    L = glob.glob(os.path.join(R, 'logs', 'hadoop-*-datanode-*.log'))
    ooms = []; others = []; markers = {}
    if L:
        lines = open(L[0], errors='replace').read().splitlines()
        for n, l in enumerate(lines):
            if 'OutOfMemoryError' in l and l.startswith('java.lang.OutOfMemoryError'):
                prev = lines[n - 1] if n else ''
                top = lines[n + 1].strip() if n + 1 < len(lines) else ''
                ts = prev[:23]
                m = re.search(r'DataXceiver error processing (\S+) operation\s+src: /[0-9.]+:(\d+)', prev)
                if m:
                    port = int(m.group(2))
                    ooms.append({'t': ts, 'type': l.split(': ', 1)[-1], 'op': m.group(1), 'port': port, 'conn': port2i.get(port), 'top': top[:140]})
                else:
                    others.append({'t': ts, 'type': l.split(': ', 1)[-1], 'prev': prev[:200], 'top': top[:140]})
        for k in ['DataNode is out of memory', 'Ending block pool service', 'Exiting Datanode', 'Unexpected exception in block pool',
                  'Likely the client has stopped reading', 'exceeds cap 65536', 'ReplicaNotFoundException', 'InvalidProtocolBufferException']:
            markers[k] = sum(1 for l in lines if k in l)
        lg = [l for l in lines if 'U32-I1 largest vintPrefixed length so far' in l]
        if lg: s['i1_largest_len'] = int(lg[-1].split(':')[-1])
    O = glob.glob(os.path.join(R, 'logs', 'hadoop-*-datanode-*.out'))
    if O:
        s['out_exception_in_thread'] = [l.strip()[:200] for l in open(O[0], errors='replace') if 'Exception in thread' in l][:10]
    s['oom_attacker_n'] = len(ooms); s['oom_other_n'] = len(others)
    s['oom_first'] = ooms[0] if ooms else None
    s['k'] = ooms[0]['conn'] if ooms else None
    # k = the connection that was filling (not yet held) when the first OOM burst hit; held ones that threw are listed apart
    burst = [o for o in ooms if ooms and o['t'][:19] == ooms[0]['t'][:19]]
    heldset = {e['i'] for e in ev if e.get('ev') == 'open' and e.get('held')}
    fill = [o['conn'] for o in burst if o['conn'] is not None and o['conn'] not in heldset]
    s['k_filling'] = fill[0] if fill else None
    s['first_burst_held_conns_oom'] = sorted(o['conn'] for o in burst if o['conn'] in heldset)
    kk = s['k_filling'] or s['k']
    if kk:
        s['bytes_sent_k'] = next((e.get('sent') for e in ev if e.get('ev') == 'server_close' and e['i'] == kk), None)
    s['oom_types'] = {}
    for o in ooms + others: s['oom_types'][o['type']] = s['oom_types'].get(o['type'], 0) + 1
    s['oom_others'] = others[:8]
    s['markers'] = markers
    # gc.log: old gen after the last full GC before the first OOM, and the largest old/heap after full GC
    G = os.path.join(R, 'gc.log')
    if os.path.exists(G):
        fulls = []
        for l in open(G, errors='replace'):
            m = re.search(r'^(\S+): \S+: \[Full GC \(([^)]*)\) \[PSYoungGen: (\d+)K->(\d+)K\((\d+)K\)\] \[ParOldGen: (\d+)K->(\d+)K\((\d+)K\)\]', l)
            if m: fulls.append((m.group(1), m.group(2), int(m.group(4)), int(m.group(5)), int(m.group(7)), int(m.group(8))))
        if fulls:
            s['full_gcs'] = len(fulls)
            mx = max(fulls, key=lambda f: f[2] + f[4])
            s['max_live_after_fullgc_MiB'] = round((mx[2] + mx[4]) / 1024, 1)
            s['old_cap_MiB'] = round(mx[5] / 1024, 1); s['young_cap_MiB'] = round(mx[3] / 1024, 1)
    # probe by phase
    P = os.path.join(R, 'probe.log')
    if os.path.exists(P) and 'start' in ph:
        bounds = [('base', 0, ph['start']['t']), ('A', ph['start']['t'], ph.get('phaseA_end', ph['start'])['t']),
                  ('P/hold', ph.get('phaseA_end', ph['start'])['t'], (pend or ph.get('phaseA_end', ph['start']))['t']),
                  ('R', (pend or ph.get('phaseA_end', ph['start']))['t'], 1e18)]
        rows = []
        for l in open(P, errors='replace'):
            f = l.split()
            if len(f) >= 4 and f[0].isdigit(): rows.append((int(f[0]) / 1000, f[2], int(f[3])))
        pr = {}
        for name, a, b in bounds:
            r = [x for x in rows if a <= x[0] < b]
            ok = [x[2] for x in r if x[1] == 'OK']
            pr[name] = {'n': len(r), 'ok': len(ok), 'err': sum(1 for x in r if x[1] == 'ERR'), 'timeout': sum(1 for x in r if x[1] == 'TIMEOUT'),
                        'p50': pct(ok, 0.5), 'p99': pct(ok, 0.99), 'max': max(ok) if ok else None}
        s['probe'] = pr
        fail = [x for x in rows if x[1] != 'OK']
        s['probe_first_fail'] = fail[0][0] if fail else None
    for f in sorted(glob.glob(os.path.join(R, 'heapinfo-*.txt'))):
        t = open(f).read()
        y = re.search(r'PSYoungGen\s+total (\d+)K, used (\d+)K', t); o = re.search(r'ParOldGen\s+total (\d+)K, used (\d+)K', t)
        if y and o: s.setdefault('heapinfo_used_MiB', {})[os.path.basename(f)[9:-4]] = [round(int(y.group(2)) / 1024, 1), round(int(o.group(2)) / 1024, 1)]
    for f in sorted(glob.glob(os.path.join(R, 'histo-*.txt'))):
        t = open(f).read(); m = re.search(r'Total\s+(\d+)\s+(\d+)', t); b = re.search(r'^\s*\d+:\s+(\d+)\s+(\d+)\s+\[B\s*$', t, re.M)
        if m: s.setdefault('histo_total_MB', {})[os.path.basename(f)[6:-4]] = [round(int(m.group(2)) / 1e6, 2), int(b.group(1)) if b else None, round(int(b.group(2)) / 1e6, 2) if b else None]
    s['victim'] = 'alive' if 'victim alive at end' in open(os.path.join(R, 'run.log')).read() else 'exited'
    return s

for R in sys.argv[1:]:
    try: print(json.dumps(summarize(R)))
    except Exception as e: print(json.dumps({'run': R, 'error': repr(e)}))
