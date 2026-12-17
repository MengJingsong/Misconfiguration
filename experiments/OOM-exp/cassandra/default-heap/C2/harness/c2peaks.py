#!/usr/bin/env python3
"""A11 C2 per-run readings (frozen with DESIGN.md).  c2peaks.py <run-dir>  -> prints JSON, writes <run-dir>/readings.json
Inputs (all optional; a missing or garbled file gives NA, never a crash): args.txt, V-flags.txt, logs/system.log,
stdout.log, samples.csv (C2Sampler, 1 s), nmt.csv (2 s), client.csv (slowread.py), gcwin.txt, oom-detect.txt,
hist-at-oom.txt, oomkill.txt.
Endpoint class of the FIRST OOM line in system.log (JVM-argument lines excluded; stdout.log only if system.log has none):
  NETTY-ENC   io.netty...OutOfDirectMemoryError with Message.encode in the 25 lines after it  (claimed endpoint)
  NETTY-OTHER OutOfDirectMemoryError elsewhere (same Netty counter; counts, reported separately)
  COMPETING:NIO  'Direct buffer memory' (JDK Bits counter) | COMPETING:HEAP 'Java heap space'/'GC overhead limit exceeded'
  COMPETING:VMLIMIT 'Requested array size exceeds VM limit' (recorded, never counted) | COMPETING:OTHER-OOM any other
  COMPETING:KILL  no OOM line but a kernel oom-kill of the JVM pid | NONE no OOM line
Log clock: offset (whole hours) = listening_epoch - the 'Starting listening for CQL clients' line read as UTC."""
import csv, json, os, re, statistics, sys
from datetime import datetime, timezone

EXP_HEAP, EXP_DIRECT = 33285996544, 16642998272
D = sys.argv[1]
def p(f): return os.path.join(D, f)
def txt(f):
    try: return open(p(f), errors='replace').read()
    except OSError: return ''
def fnum(x):
    try: return float(x)
    except (TypeError, ValueError): return None

args = {}
for l in txt('args.txt').splitlines():
    if '=' in l:
        k, v = l.split('=', 1); args[k.strip()] = v.strip()
out = {'run': os.path.basename(os.path.normpath(D)), 'steps': args.get('steps'), 'cap': args.get('cap')}

# budget from the running JVM
fl = txt('V-flags.txt')
mh = re.search(r'\bMaxHeapSize\s+=\s+(\d+)', fl); md = re.search(r'\bMaxDirectMemorySize\s+=\s+(\d+)', fl)
out['flag_heap'] = int(mh.group(1)) if mh else None
out['flag_direct'] = int(md.group(1)) if md else None
out['budget_ok'] = out['flag_heap'] == EXP_HEAP and out['flag_direct'] == EXP_DIRECT
out['g1'] = bool(re.search(r'\bUseG1GC\s+=\s+true', fl))

load_start = fnum(args.get('load_start')); out['load_start'] = load_start
TS = re.compile(r'^(ERROR|WARN|INFO|DEBUG)\s+\[([^\]]+)\]\s+(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d),(\d{3})')
def naive(m): return datetime.strptime(m.group(3), '%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc).timestamp() + int(m.group(4)) / 1000

sl = txt('logs/system.log').splitlines()
off = None
le = fnum(args.get('listening_epoch'))
for i, l in enumerate(sl):
    if 'Starting listening for CQL clients' in l:
        m = TS.match(l)
        if m and le: off = round((le - naive(m)) / 3600) * 3600
        break
out['log_tz_offset_h'] = None if off is None else off / 3600

EXCL = re.compile(r'JVM Arguments|CompileCommand|OnOutOfMemoryError|HeapDumpOnOutOfMemoryError')
OOM = re.compile(r'OutOfDirectMemoryError|java\.lang\.OutOfMemoryError')
def classify(lines, i):
    l = lines[i]; ex = '\n'.join(lines[i:i + 26])
    if 'OutOfDirectMemoryError' in l: c = 'NETTY-ENC' if 'Message.encode' in ex else 'NETTY-OTHER'
    elif 'Direct buffer memory' in l: c = 'COMPETING:NIO'
    elif 'Java heap space' in l or 'GC overhead limit exceeded' in l: c = 'COMPETING:HEAP'
    elif 'Requested array size exceeds VM limit' in l: c = 'COMPETING:VMLIMIT'
    else: c = 'COMPETING:OTHER-OOM'
    return c, ex
cls, first, oom_epoch, thread, src = 'NONE', None, None, None, None
for name, lines in (('system.log', sl), ('stdout.log', txt('stdout.log').splitlines())):
    for i, l in enumerate(lines):
        if OOM.search(l) and not EXCL.search(l):
            cls, ex = classify(lines, i); first = l.strip()[:400]; src = name
            for j in range(i, max(-1, i - 6), -1):
                m = TS.match(lines[j])
                if m:
                    thread = m.group(2)
                    if off is not None: oom_epoch = naive(m) + off
                    break
            break
    if first: break
if first and oom_epoch is None:   # no timestamped header: fall back to the watcher's detection time
    od = txt('oom-detect.txt').split()
    if od and od[0].isdigit(): oom_epoch = int(od[0]) / 1000
out.update({'class': cls, 'first_oom_line': first, 'first_oom_file': src, 'first_oom_thread': thread,
            'oom_epoch': oom_epoch, 'oom_at_s': round(oom_epoch - load_start, 1) if oom_epoch and load_start else None})
m = re.search(r'used: (\d+), max: (\d+)', first or '')
out['netty_used'], out['netty_max'] = (int(m.group(1)), int(m.group(2))) if m else (None, None)
out['n_oom_lines'] = sum(1 for l in sl if OOM.search(l) and not EXCL.search(l))
out['forced_heap_oom'] = any('Force heap space OutOfMemoryError' in l for l in sl)
out['vm_limit_line'] = any('Requested array size exceeds VM limit' in l for l in sl + txt('stdout.log').splitlines())
dd = fnum(args.get('dead_detected'))
out['dead_detected_after_oom_s'] = round(dd - oom_epoch, 1) if dd and oom_epoch else None
out['jvm_dead_detected'] = dd is not None
out['kernel_oomkill'] = bool(txt('oomkill.txt').strip())
if cls == 'NONE' and out['kernel_oomkill']: out['class'] = cls = 'COMPETING:KILL'
end = oom_epoch if oom_epoch else float('inf')   # 'before the endpoint' window

# JMX samples (stage-2 C2Sampler)
rows = []
try:
    for r in csv.DictReader(open(p('samples.csv'), errors='replace')):
        try: rows.append({k: float(r[k]) for k in ('t_ms', 'heap_used', 'old_postgc', 'ntr_active', 'ntr_pending', 'ntr_completed', 'direct_used')})
        except (TypeError, ValueError, KeyError): pass
except (OSError, csv.Error): pass
rows = [r for r in rows if r['ntr_active'] >= 0]
out['samples_valid'] = len(rows)
pre = [r for r in rows if load_start and load_start - 15 <= r['t_ms'] / 1000 < load_start]
win = [r for r in rows if load_start and load_start <= r['t_ms'] / 1000 < end]
if win:
    c0 = pre[-1]['ntr_completed'] if pre else win[0]['ntr_completed']
    out['ntr_completed_in_window'] = int(win[-1]['ntr_completed'] - c0)
    out['ntr_active_max'] = int(max(r['ntr_active'] for r in win)); out['ntr_pending_max'] = int(max(r['ntr_pending'] for r in win))
    out['heap_used_max_mib'] = round(max(r['heap_used'] for r in win) / 2**20)
    out['old_postgc_max_mib'] = round(max(r['old_postgc'] for r in win) / 2**20)
    out['jdk_direct_max_mib'] = round(max(r['direct_used'] for r in win) / 2**20, 1)
    out['last_sample_before_end_s'] = round(win[-1]['t_ms'] / 1000 - load_start, 1)
    # production rate over the first 5 s with NTR active = 128 (server-side read+encode throughput)
    sat = [r for r in win if r['ntr_active'] >= 128]
    if len(sat) >= 6: out['ntr_completed_per_s_saturated'] = round((sat[5]['ntr_completed'] - sat[0]['ntr_completed']) / ((sat[5]['t_ms'] - sat[0]['t_ms']) / 1000), 1)

# NMT Other (committed): Netty no-cleaner chunks + JDK direct + other
nm = []
try:
    for r in csv.DictReader(open(p('nmt.csv'), errors='replace')):
        t, o = fnum(r.get('t_ms')), fnum(r.get('nmt_other_kb'))
        if t is not None and o is not None: nm.append((t / 1000, o / 1024))
except (OSError, csv.Error): pass
b = [o for t, o in nm if load_start and load_start - 12 <= t < load_start]
w = [(t, o) for t, o in nm if load_start and load_start <= t < end]
out['nmt_other_base_mib'] = round(statistics.median(b), 1) if b else None
out['nmt_other_peak_mib'] = round(max(o for t, o in w), 1) if w else None
out['nmt_other_peak_at_s'] = round(max(w, key=lambda x: x[1])[0] - load_start, 1) if w else None
out['dU_nmt_mib'] = round(out['nmt_other_peak_mib'] - out['nmt_other_base_mib'], 1) if b and w else None
tail = [o for t, o in w if load_start and t - load_start >= 0.5 * (w[-1][0] - load_start)] if w else []
out['nmt_other_second_half_min_max_mib'] = [round(min(tail), 1), round(max(tail), 1)] if tail else None

# client (stage-2 slowread.py): t,outstanding,responses,errors,MBps,lastErr,step_perconn
cl = []
for l in txt('client.csv').splitlines():
    f = l.split(',')
    if len(f) >= 7 and f[0].isdigit():
        try: cl.append((int(f[0]) / 1000, int(f[1]), int(f[2]), int(f[3]), float(f[4]), f[5]))
        except ValueError: pass
out['load_sent'] = any(c[1] > 0 for c in cl)
cw = [c for c in cl if c[0] < end]
out['client_outstanding_max'] = max((c[1] for c in cl), default=None)
out['client_responses_before_end'] = cw[-1][2] if cw else None
out['client_errors_before_end'] = cw[-1][3] if cw else None
out['client_errors_total'] = cl[-1][3] if cl else None
out['client_timeout_err_seen'] = any('timed out before it could start' in c[5] for c in cl)
sm = re.search(r'SUMMARY secs=(\d+) responses=(\d+) errors=(\d+) MB=(\d+)', txt('client.csv'))
out['client_summary'] = sm.group(0) if sm else None
if win and cw and out.get('ntr_completed_in_window') is not None:
    # NTR completions in the window also count the 64 connections' STARTUP messages (instcheck IC-1: 768 = 704 + 64)
    held = out['ntr_completed_in_window'] - int(args.get('conns', 64)) - cw[-1][2] - cw[-1][3]
    out['held_responses_est'] = held
    if out.get('dU_nmt_mib') and held > 0: out['dU_nmt_per_held_mib'] = round(out['dU_nmt_mib'] / held, 2)

# GC windows (stage-2 gcwin.py output)
g = txt('gcwin.txt')
m60 = re.search(r'max60=(\d+)%', g); out['stw_max60_pct'] = int(m60.group(1)) if m60 else None
out['service_loss'] = 'service_loss(all STW)=MET' in g

# class histogram at failure: in-JVM (HeapUtils via -Dcassandra.printHeapHistogramOnOutOfMemoryError) first, else watcher
HR = re.compile(r'\s+\d+:\s+(\d+)\s+(\d+)\s+(\S+)')
def hist(lines):
    h = {}
    for l in lines:
        m = HR.search(l)
        if m and m.group(3) not in h: h[m.group(3)] = (int(m.group(1)), int(m.group(2)))
    return h
src_h, h = None, {}
i0 = next((i for i, l in enumerate(sl) if 'Trying to log the heap histogram' in l), None)
if i0 is not None:
    h = hist(sl[i0:i0 + 4000]); src_h = 'system.log (HeapUtils)' if h else None
if not h:
    h = hist(txt('hist-at-oom.txt').splitlines()); src_h = 'hist-at-oom.txt (watcher)' if h else None
out['hist_source'] = src_h
for k, cn in (('PoolChunk', 'io.netty.buffer.PoolChunk'), ('OutboundEntry', 'io.netty.channel.ChannelOutboundBuffer$Entry'),
              ('PooledUnsafeDirectByteBuf', 'io.netty.buffer.PooledUnsafeDirectByteBuf')):
    out['hist_' + k] = h[cn][0] if cn in h else None
json.dump(out, open(p('readings.json'), 'w'), indent=1) if os.path.isdir(D) else None
print(json.dumps(out, indent=1))
