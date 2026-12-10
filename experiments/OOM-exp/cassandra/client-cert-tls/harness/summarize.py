#!/usr/bin/env python3
"""Readings and outcome of one client-cert-tls run folder (README design §6 reading rules, applied mechanically).
  summarize.py <run-dir>   -> <run-dir>/readings.json and one summary line on stdout.
Inputs: args.txt (case, arm), events.txt, probe.csv, samples.csv(.gz), cg.csv, ss.csv, client.out, V-logs/system.log,
hprof.txt. Log timestamps are UTC (ctl.sh launches with TZ=UTC)."""
import csv, gzip, json, os, re, statistics, sys
from datetime import datetime, timezone

R = sys.argv[1]
J = lambda n: os.path.join(R, n)
args = open(J('args.txt')).read()
case = re.search(r'case=(\w+)', args).group(1); arm = re.search(r'arm=(\w+)', args).group(1)
ev = {}
for ln in open(J('events.txt')) if os.path.exists(J('events.txt')) else []:
    t, msg = ln.split(' ', 1); ev.setdefault(msg.strip(), int(t))
ATT = ev.get('ATTACK_START')
GONE = ev.get('V process gone')
WEND = next((v for k, v in ev.items() if k.startswith('window end')), None)
out = {'run': os.path.basename(R), 'case': case, 'arm': arm, 'attack_start_ms': ATT}

# ---- first OOM line in system.log (filtered as arm.sh) ----
oom_ms = None; oom_line = None; oom_class = 'NONE'; excerpt = []
sl = J('V-logs/system.log')
if os.path.exists(sl):
    lines = open(sl, errors='replace').read().splitlines()
    for i, ln in enumerate(lines):
        if re.search(r'JVM Arguments|CompileCommand|Classpath', ln):
            continue
        if 'OutOfMemoryError' in ln or 'OutOfDirectMemoryError' in ln:
            # the log line carrying the timestamp is this one or the nearest earlier header line
            j = i
            while j >= 0 and not re.match(r'^(INFO|WARN|ERROR|DEBUG)\s', lines[j]):
                j -= 1
            hdr = lines[j] if j >= 0 else ln
            m = re.search(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d),(\d{3})', hdr)
            if m:
                oom_ms = int(datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc).timestamp()
                             * 1000) + int(m.group(2))
            oom_line = (hdr.strip() + ' || ' + ln.strip()) if j != i else ln.strip()
            excerpt = lines[i:i + 40]
            ex = '\n'.join(excerpt)
            if 'OutOfDirectMemoryError' in ln:
                oom_class = 'NETTY-ODM'
            elif 'Direct buffer memory' in ln:
                oom_class = 'NIO-DIRECT' + ('(BufferPool)' if 'BufferPool.allocate' in ex else '')
            elif 'Java heap space' in ln or 'GC overhead' in ln:
                oom_class = 'HEAP'
            else:
                oom_class = 'OTHER'
            break
out.update(first_oom_ms=oom_ms, first_oom_class=oom_class, first_oom_line=oom_line,
           t_first_error_s=round((oom_ms - ATT) / 1000, 1) if oom_ms and ATT else None,
           t_process_gone_s=round((GONE - ATT) / 1000, 1) if GONE and ATT else None,
           first_oom_top_frames=[l.strip() for l in excerpt[1:12] if l.strip().startswith('at ')][:8])

# ---- probe windows ----
pr = []
if os.path.exists(J('probe.csv')):
    for row in csv.DictReader(open(J('probe.csv'))):
        try:
            pr.append((int(row['start_ms']), row['result'] == 'ok', row['stage'], float(row['latency_ms']), row['error']))
        except (ValueError, KeyError, TypeError):
            pass
end_ms = WEND or (pr[-1][0] if pr else 0)


def win(a, b):
    xs = [p for p in pr if a is not None and b is not None and a <= p[0] < b]
    n = len(xs); k = sum(1 for p in xs if p[1])
    lat = sorted(p[3] for p in xs if p[1])
    errs = {}
    for p in xs:
        if not p[1]:
            key = p[2] + ':' + re.sub(r'\d+', 'N', p[4])[:60]
            errs[key] = errs.get(key, 0) + 1
    return {'n': n, 'ok': k, 'rate': round(k / n, 4) if n else None,
            'p50_ms': lat[len(lat) // 2] if lat else None, 'p99_ms': lat[int(len(lat) * 0.99)] if lat else None,
            'fail_kinds': dict(sorted(errs.items(), key=lambda x: -x[1])[:4])}


first_pr = pr[0][0] if pr else None
out['probe'] = {
    'before': win(first_pr, ATT),
    'attack_to_first_oom': win(ATT, oom_ms or end_ms),
    'first_oom_to_end': win(oom_ms, end_ms) if oom_ms else None,
    'first_oom_to_gone': win(oom_ms, GONE) if oom_ms and GONE else None,
    'after_gone': win(GONE, end_ms) if GONE else None,
}

# ---- JMX samples ----
sp = J('samples.csv') if os.path.exists(J('samples.csv')) else J('samples.csv.gz')
S = []
if os.path.exists(sp):
    f = gzip.open(sp, 'rt') if sp.endswith('.gz') else open(sp)
    for row in csv.DictReader(f):
        try:
            S.append({k: (float(v) if v not in ('NA', '', None) else None) for k, v in row.items()})
        except ValueError:
            pass
MiB = 1048576.0


def col(name, a=None, b=None):
    return [s[name] for s in S if s.get(name) is not None and s[name] >= 0 and
            (a is None or s['epoch_ms'] >= a) and (b is None or s['epoch_ms'] < b)]


pre_end = oom_ms or end_ms
idle_d = col('direct_used', ATT - 30000 if ATT else None, ATT)
d_peak = col('direct_used', ATT, pre_end)
h_pre = col('heap_used', ATT, pre_end)
ov = col('net_overflow', ATT, pre_end)
out['jmx'] = {
    'samples': len(S),
    'direct_idle_mib': round(statistics.median(idle_d) / MiB, 1) if idle_d else None,
    'direct_peak_before_oom_mib': round(max(d_peak) / MiB, 1) if d_peak else None,
    'direct_peak_minus_idle_mib': round((max(d_peak) - statistics.median(idle_d)) / MiB, 1) if d_peak and idle_d else None,
    'net_overflow_peak_mib': round(max(ov) / MiB, 1) if ov else None,
    'heap_used_peak_before_oom_mib': round(max(h_pre) / MiB, 1) if h_pre else None,
    'last_sample_before_oom': {k: S_[k] for S_ in [max((s for s in S if s['epoch_ms'] < pre_end and s.get('direct_used') not in (None, -1)),
                                                     key=lambda s: s['epoch_ms'], default={})] for k in ('epoch_ms', 'direct_used', 'net_size', 'net_overflow', 'heap_used') if k in S_},
}

# ---- process memory / sockets ----
C = []
if os.path.exists(J('cg.csv')):
    for row in csv.DictReader(open(J('cg.csv'))):
        try:
            C.append((int(row['epoch_ms']), int(row['rss_anon_kb']), int(row['oom_kill'] or 0)))
        except (ValueError, TypeError):
            pass
ri = [c[1] for c in C if ATT and ATT - 30000 <= c[0] < ATT]
rp = [c[1] for c in C if ATT and c[0] >= ATT and c[0] < pre_end]
out['rss'] = {'rss_anon_idle_mib': round(statistics.median(ri) / 1024, 1) if ri else None,
              'rss_anon_peak_before_oom_mib': round(max(rp) / 1024, 1) if rp else None,
              'rss_anon_growth_mib': round((max(rp) - statistics.median(ri)) / 1024, 1) if rp and ri else None,
              'oom_kill': max((c[2] for c in C), default=None)}
SS = []
if os.path.exists(J('ss.csv')):
    for row in csv.DictReader(open(J('ss.csv'))):
        try:
            SS.append((int(row['epoch_ms']), int(row['srv_conns']), int(row['srv_sendq_sum']), int(row['srv_recvq_sum'])))
        except (ValueError, TypeError):
            pass
sa = [x for x in SS if ATT and x[0] >= ATT and x[0] < pre_end]
out['ss'] = {'srv_conns_max_attack': max((x[1] for x in sa), default=None),
             'srv_sendq_sum_max_mib': round(max((x[2] for x in sa), default=0) / MiB, 1)}

# ---- client ----
co = open(J('client.out'), errors='replace').read() if os.path.exists(J('client.out')) else ''
cl = {}
if case == 'b13' and arm == 'cn':
    m = re.search(r'^READY .*$', co, re.M); cl['ready'] = m.group(0)[:200] if m else None
    w = re.findall(r'^WAVE (\d+) (\d+)', co, re.M)
    cl['last_wave_sent_total'] = int(w[-1][1]) if w else 0
    if w and oom_ms:
        before = [int(x[1]) for x in w if int(x[0]) <= oom_ms]
        cl['sent_by_first_oom'] = before[-1] if before else 0
    m = re.search(r'^(SENT_ALL|DURATION|SEND_ERROR.*?) (\d+) (\d+)$', co, re.M); cl['end'] = m.group(0)[:200] if m else None
elif case == 'b13':
    m = re.search(r'TOTALS (.*)', co); cl['totals'] = m.group(1) if m else None
    att = re.findall(r'^ATTEMPT \d+ \d+ (\w+) (\d+) (.*)$', co, re.M)
    kinds = {}
    for st, rb, er in att:
        k = st + ':' + re.sub(r'\(_ssl.c:\d+\)', '', er)[:90]; kinds[k] = kinds.get(k, 0) + 1
    cl['attempts'] = len(att); cl['attempts_with_reply_bytes'] = sum(1 for a in att if int(a[1]) > 0)
    cl['outcome_kinds'] = dict(sorted(kinds.items(), key=lambda x: -x[1])[:5])
else:
    conns = re.findall(r'^conn (\d+) (\d+) (ok|err)(.*)$', co, re.M)
    cl['attempted'] = len(conns); cl['ok'] = sum(1 for c in conns if c[2] == 'ok')
    if oom_ms:
        cl['ok_before_first_oom'] = sum(1 for c in conns if c[2] == 'ok' and int(c[1]) <= oom_ms)
    kinds = {}
    for c in conns:
        if c[2] == 'err':
            k = re.sub(r'sent=\d+', 'sent=N', re.sub(r'\(_ssl.c:\d+\)', '', c[3].strip()))[:100]; kinds[k] = kinds.get(k, 0) + 1
    cl['err_kinds'] = dict(sorted(kinds.items(), key=lambda x: -x[1])[:5])
    sent_err = [int(x) for x in re.findall(r'err stage=\w+ sent=(\d+)', co)]
    cl['max_bytes_sent_on_failed_conn'] = max(sent_err, default=0)
    for key in ('tls', 'holding', 'alive', 'stop'):
        m = re.search(r'^%s .*$' % key, co, re.M); cl[key] = m.group(0) if m else None
out['client'] = cl
hp = open(J('hprof.txt')).read().split() if os.path.exists(J('hprof.txt')) else []
out['hprof_bytes'] = [int(x) for x in hp[0::2]] if hp else []

# ---- outcome (design §6) ----
p_post = out['probe']['first_oom_to_end']; p_att = out['probe']['attack_to_first_oom']
direct_class = oom_class in ('NETTY-ODM',) or oom_class.startswith('NIO-DIRECT')
if arm == 'cn':
    if direct_class and p_post and p_post['rate'] is not None and p_post['rate'] < 0.10:
        oc = 'REPRODUCED'
    elif oom_class == 'NONE' and p_att['rate'] is not None and p_att['rate'] >= 0.90:
        oc = 'NOT_REPRODUCED'
    else:
        oc = 'PARTIAL'
else:
    no_reply = (cl.get('attempts_with_reply_bytes') == 0) if case == 'b13' else (cl.get('ok') == 0)
    healthy = (oom_class == 'NONE' and p_att['rate'] is not None and p_att['rate'] >= 0.95 and
               (out['rss']['rss_anon_growth_mib'] or 0) <= 1024 and (out['jmx']['direct_peak_minus_idle_mib'] or 0) <= 256)
    oc = 'REFUSED_HEALTHY' if (no_reply and healthy) else ('NOT_REFUSED' if not no_reply else 'REFUSED_NOT_HEALTHY')
out['outcome'] = oc
json.dump(out, open(J('readings.json'), 'w'), indent=1)
pp = lambda w: ('%d/%d' % (w['ok'], w['n'])) if w else '-'
print('outcome=%s class=%s t_first_error=%ss t_gone=%ss probe before=%s attack=%s post_oom=%s | direct_idle=%s peak=%s MiB '
      'heap_peak=%s MiB rss_growth=%s MiB | client=%s' % (
          oc, oom_class, out['t_first_error_s'], out['t_process_gone_s'], pp(out['probe']['before']), pp(p_att),
          pp(p_post), out['jmx']['direct_idle_mib'], out['jmx']['direct_peak_before_oom_mib'],
          out['jmx']['heap_used_peak_before_oom_mib'], out['rss']['rss_anon_growth_mib'],
          json.dumps({k: v for k, v in cl.items() if k in ('ok', 'ok_before_first_oom', 'attempted', 'attempts',
                                                            'attempts_with_reply_bytes', 'sent_by_first_oom', 'end', 'holding', 'alive')})))
