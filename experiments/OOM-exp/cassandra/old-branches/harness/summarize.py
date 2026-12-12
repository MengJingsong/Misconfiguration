#!/usr/bin/env python3
"""Mechanical per-run outcome (old-branches, README design §6). usage: summarize.py <run_dir> <kind>
Writes <run_dir>/readings.json and prints one summary line."""
import csv, gzip, json, os, re, sys, datetime as dt
R, KIND = sys.argv[1], sys.argv[2]
def rd(p):
    try: return open(os.path.join(R, p), errors='replace').read()
    except Exception: return ''
ev = {}
for l in rd('events.txt').splitlines():
    t, _, m = l.partition(' ')
    for k in ('ATTACK_START', 'OOM line seen', 'V process gone', 'client exited', 'window end'):
        if m.startswith(k) and k not in ev: ev[k] = int(t)
att = ev.get('ATTACK_START')
EXCL = re.compile(r'JVM Arguments|CompileCommand|CompilerOracle|Classpath|OnOutOfMemoryError=')
TS = re.compile(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3})')
def ts_ms(line):
    m = TS.search(line)
    if not m: return None
    d = dt.datetime.strptime(m.group(1), '%Y-%m-%d %H:%M:%S,%f').replace(tzinfo=dt.timezone.utc)
    return int(d.timestamp() * 1000)
# Amendment A1 (2026-12-12): system.log rolls over (50 MB) under the error flood and the archives are not kept, so the
# first-OOM source is the shipped STDOUT console appender (same INFO threshold and pattern; complete), captured in
# launch.log; system.log only if launch.log is missing.
def _rdlog(name):
    for p in (name, name + '.gz'):
        fp = os.path.join(R, 'V-logs', p)
        if os.path.exists(fp):
            return (gzip.open(fp, 'rt', errors='replace') if p.endswith('.gz') else open(fp, errors='replace'))
    return None
_f = _rdlog('launch.log'); LOGSRC = 'launch.log'
if _f is None: _f = _rdlog('system.log'); LOGSRC = 'system.log'
sysl = [l.rstrip('\n') for l in _f] if _f else []
first = None; first_hdr = None; cur_hdr = None
for l in sysl:
    if TS.search(l): cur_hdr = l
    if EXCL.search(l): continue
    if 'OutOfMemoryError' in l or 'OutOfDirectMemoryError' in l:
        first = l.strip(); first_hdr = cur_hdr; break
def klass(l):
    if l is None: return 'NONE'
    if 'OutOfDirectMemoryError' in l: return 'NETTY-ODM'
    if 'Direct buffer memory' in l: return 'NIO-DIRECT'
    if 'Java heap space' in l: return 'HEAP'
    return 'OTHER'
cls = klass(first)
# a stack-only first line (no timestamp): use the preceding log header's time
t_first = ts_ms(first_hdr) if first_hdr else None
force = [l for l in sysl if 'Force heap space OutOfMemoryError' in l]
killed_line = [l for l in sysl if 'kill -9' in l and 'Executing' in l]
gone = ev.get('V process gone')
out = dict(kind=KIND, log_source=LOGSRC, first_oom_class=cls, first_oom_line=(first or '')[:400], first_oom_header=(first_hdr or '')[:300],
           t_first_oom_s=None if (t_first is None or att is None) else round((t_first - att) / 1000, 1),
           t_process_gone_s=None if (gone is None or att is None) else round((gone - att) / 1000, 1),
           force_heap_oom_lines=len(force), oom_kill9_executed=bool(killed_line),
           system_log_oom_lines=sum(1 for l in sysl if not EXCL.search(l) and ('OutOfMemoryError' in l or 'OutOfDirectMemoryError' in l)))
# client
co = rd('client.out').splitlines()
if KIND in ('u2', 'u2ctl'):
    oks = [int(l.split()[2]) for l in co if l.startswith('conn ') and l.endswith(' ok')]
    out['client_ok_total'] = len(oks)
    out['client_attempted'] = sum(1 for l in co if l.startswith('conn '))
    out['client_ok_before_first_oom'] = None if t_first is None else sum(1 for t in oks if t <= t_first)
    out['client_holding_line'] = next((l for l in co if l.startswith('holding')), '')
    out['client_alive_line'] = next((l for l in co if l.startswith('alive')), '')
elif KIND == 'b9':
    ps = []
    for l in co:
        m = re.match(r'(\d+) \+[\d.]+ sending (\{.*\})', l)
        if m:
            n = re.search(r"'partial_sent': (\d+)", m.group(2)); ps.append((int(m.group(1)), int(n.group(1)) if n else 0, m.group(2)))
    out['client_partial_sent_max'] = max((p[1] for p in ps), default=0)
    out['client_partial_sent_at_first_oom'] = None if t_first is None else max((p[1] for p in ps if p[0] <= t_first + 999), default=0)
    out['client_last_sending_line'] = ps[-1][2][:300] if ps else ''
    out['client_hold_line'] = next((l for l in co if l.startswith('HOLD_START')), '')[:300]
    out['client_final_line'] = next((l for l in co if l.startswith('FINAL')), '')
# probe
pr = []
try:
    for r in csv.DictReader(open(os.path.join(R, 'probe.csv'))): pr.append((int(r['epoch_ms']), int(r['ok'])))
except Exception: pass
def frac(a, b):
    s = [ok for t, ok in pr if (a is None or t >= a) and (b is None or t < b)]
    return '%d/%d' % (sum(s), len(s)) if s else '-'
cut = t_first if t_first else None
out['probe_before'] = frac(None, att)
out['probe_attack_to_first_oom'] = frac(att, cut) if cut else frac(att, None)
out['probe_after_first_oom'] = frac(cut, None) if cut else '-'
# samples
hm = []; du = []
try:
    for r in csv.DictReader(gzip.open(os.path.join(R, 'samples.csv.gz'), 'rt') if os.path.exists(os.path.join(R, 'samples.csv.gz')) else open(os.path.join(R, 'samples.csv'))):
        if r['heap_max'] not in ('NA', '-1'): hm.append(int(r['heap_max']))
        if r['direct_used'] not in ('NA', '-1'): du.append((int(r['epoch_ms']), int(r['direct_used'])))
except Exception: pass
out['heap_max_bytes_jmx'] = hm[0] if hm else None
out['jdk_direct_used_idle_mib'] = round(du[0][1] / 2**20, 1) if du else None
out['jdk_direct_used_peak_mib'] = round(max(d for _, d in du) / 2**20, 1) if du else None
rs = []
try:
    for r in csv.DictReader(open(os.path.join(R, 'cg.csv'))):
        if r['rss_anon_kb']: rs.append((int(r['epoch_ms']), int(r['rss_anon_kb'])))
except Exception: pass
if rs and att:
    base = [v for t, v in rs if t <= att]; b0 = base[-1] if base else rs[0][1]
    out['rss_anon_growth_mib'] = round((max(v for _, v in rs) - b0) / 1024, 1)
m = re.search(r'max: (\d+)\)', first or '')
out['netty_max_in_error'] = int(m.group(1)) if m else None
hp = rd('hprof.txt').split()
out['heap_dump_bytes'] = int(hp[0]) if hp else None
dead = 'V state at window end: DEAD' in rd('events.txt')
out['process_dead_at_window_end'] = dead
direct = cls in ('NETTY-ODM', 'NIO-DIRECT')
if KIND in ('u2', 'b9'):
    if direct and dead: oc = 'REPRODUCED'
    elif cls == 'NONE' and not dead: oc = 'SURVIVED'
    else: oc = 'PARTIAL'
elif KIND == 'u2ctl':
    m = re.match(r'alive (\d+) closed (\d+)', out.get('client_alive_line', ''))
    held = int(m.group(1)) if m else -1
    oc = 'CONTROL_OK' if (cls == 'NONE' and not dead and held == 50) else 'CONTROL_FAIL'
else:
    oc = 'PILOT'
out['outcome'] = oc
json.dump(out, open(os.path.join(R, 'readings.json'), 'w'), indent=1)
print('%s first=%s t_first=%s gone=%s force=%d kill9=%s probe=%s/%s/%s %s' % (
    oc, cls, out['t_first_oom_s'], out['t_process_gone_s'], out['force_heap_oom_lines'], out['oom_kill9_executed'],
    out['probe_before'], out['probe_attack_to_first_oom'], out['probe_after_first_oom'],
    {k: out.get(k) for k in ('client_ok_before_first_oom', 'client_ok_total', 'client_partial_sent_at_first_oom', 'client_alive_line', 'netty_max_in_error') if k in out}))
