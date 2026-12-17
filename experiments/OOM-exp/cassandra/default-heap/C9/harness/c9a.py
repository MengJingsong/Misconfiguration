#!/usr/bin/env python3
"""C9 A11 per-run analysis (DESIGN.md §6-§8). usage: c9a.py <rundir>  -> JSON on stdout (also written to <rundir>/c9a.json).
Reads only files the harness writes: notes.txt, vmflags.txt, t_up.txt, t_load.txt, samples.csv, client/w*.csv,
client/client.txt, system.log (debug.log as fallback), gc.log*, kernel-oom-grep.txt. Never raises on a missing or
malformed file: the field is null and the run's 'problems' list says why."""
import csv, glob, json, os, re, sys
from datetime import datetime, timezone

MiB = 2 ** 20
HEAP_OK = 33285996544      # 31,744 MiB (cassandra-env.sh, G1, RAM/2 > 31,744)
DIRECT_OK = 16642998272    # 15,872 MiB
STACK_CLAIM = ('ThreadLocalReadAheadBuffer.getBlock', 'PartitionRangeReadCommand.queryStorage')
SL_FRAC, SL_WIN = 0.90, 60.0


def rd(p):
    try:
        return open(p, errors='replace').read()
    except OSError:
        return None


def ival(s):
    try:
        return int(str(s).strip())
    except (TypeError, ValueError):
        return None


def parse_log_ts(s):
    # Cassandra logback: 2026-12-17T14:37:15,777 (zone not printed)
    try:
        return datetime.strptime(s, '%Y-%m-%dT%H:%M:%S,%f').replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


def analyse(d):
    r = {'run': os.path.basename(d.rstrip('/')), 'problems': []}
    notes = rd(d + '/notes.txt') or ''
    r['notes_head'] = notes.splitlines()[0] if notes else None
    m = re.search(r'arm=(\w+)', notes); r['arm'] = m.group(1) if m else None
    m = re.search(r'\bN=(\d+)', notes); n_expect = int(m.group(1)) if m else None
    m = re.search(r'\bD=(\d+)', notes); r['cap_s'] = int(m.group(1)) if m else None
    m = re.search(r'\bC=(\d+)', notes); r['C'] = int(m.group(1)) if m else None
    # ---- budget from the running JVM
    fl = rd(d + '/vmflags.txt') or ''
    mh = re.search(r'-XX:MaxHeapSize=(\d+)', fl); md = re.search(r'-XX:MaxDirectMemorySize=(\d+)', fl)
    r['heap_bytes'] = int(mh.group(1)) if mh else None
    r['direct_bytes'] = int(md.group(1)) if md else None
    r['g1'] = '+UseG1GC' in fl
    r['budget_ok'] = r['heap_bytes'] == HEAP_OK and r['direct_bytes'] == DIRECT_OK and r['g1']
    if not r['budget_ok']:
        r['problems'].append('budget flags not 31,744 / 15,872 MiB G1')
    D = r['direct_bytes'] or DIRECT_OK
    # ---- gate
    m = re.search(r'LiveSSTableCount=(-?\d+) pending_compactions=(-?\d+) table_pending=(-?\d+)', notes)
    r['live_sstables_start'] = int(m.group(1)) if m else None
    r['pending_compactions_start'] = int(m.group(2)) if m else None
    r['gate_ok'] = bool(m) and n_expect is not None and int(m.group(1)) == n_expect and int(m.group(3)) == 0
    if not r['gate_ok']:
        r['problems'].append('validity gate (sstable count / pending compactions) not met')
    m = re.search(r'NODE GONE at load\+([\d.]+)s', notes); r['node_gone_s'] = float(m.group(1)) if m else None
    m = re.search(r'node_alive=(\w+)', notes); r['node_alive_at_end'] = (m.group(1) == 'True') if m else None
    t_load = ival(rd(d + '/t_load.txt')); t_up = ival(rd(d + '/t_up.txt'))
    r['t_load_ms'] = t_load
    # ---- samples
    rows = []
    try:
        for x in csv.DictReader(open(d + '/samples.csv')):
            try:
                rows.append({k: int(v) for k, v in x.items()})
            except (ValueError, TypeError, AttributeError):
                pass
    except OSError:
        r['problems'].append('no samples.csv')
    rows = [x for x in rows if x.get('direct_count', -1) >= 0]
    r['samples'] = len(rows)
    b0 = [x for x in rows if t_load and t_load - 10000 <= x['ms'] < t_load]
    ld = [x for x in rows if t_load and x['ms'] >= t_load]
    if b0 and ld:
        bu = min(x['direct_used'] for x in b0); bc = min(x['direct_count'] for x in b0); bcc = b0[-1]['cc_size']
        r['b0_direct_mib'] = round(bu / MiB, 1); r['b0_count'] = bc; r['b0_cc_mib'] = round(bcc / MiB, 1)
        pk = max(ld, key=lambda x: x['direct_used'])
        last = ld[-1]
        r['peak_direct_mib'] = round(pk['direct_used'] / MiB, 1)
        r['peak_frac_of_D'] = round(pk['direct_used'] / D, 4)
        r['peak_at_s'] = round((pk['ms'] - t_load) / 1000, 1)
        r['peak_dcount'] = pk['direct_count'] - bc
        r['peak_D1_mib'] = round((pk['direct_used'] - bu - (pk['cc_size'] - bcc)) / MiB, 1)
        r['peak_D1_buffers'] = round((pk['direct_used'] - bu - (pk['cc_size'] - bcc)) / 262144)
        r['peak_A'] = pk['read_active']; r['peak_pending'] = pk['read_pending']
        r['last_at_s'] = round((last['ms'] - t_load) / 1000, 1)
        r['last_direct_mib'] = round(last['direct_used'] / MiB, 1)
        r['last_D1_frac_of_D'] = round((last['direct_used'] - bu - (last['cc_size'] - bcc)) / D, 4)
        r['A_max'] = max(x['read_active'] for x in ld)
        r['per_cmd_buffers_at_peak'] = round(r['peak_dcount'] / pk['read_active']) if pk['read_active'] > 0 else None
        r['heap_used_max_mib'] = round(max(x['heap_used'] for x in ld) / MiB)
        r['live_sstables_min_load'] = min(x['live_sstables'] for x in ld if x['live_sstables'] >= 0) if any(x['live_sstables'] >= 0 for x in ld) else None
    else:
        r['problems'].append('no idle or load samples')
    # ---- client
    cl = {}
    for l in (rd(d + '/client/client.txt') or '').splitlines():
        k, _, v = l.partition('='); cl[k] = v
    nw = ival(cl.get('streams'))
    files = sorted(glob.glob(d + '/client/w*.csv'))
    pages = 0; errs = {}; wrows = 0; perw_any = 0
    for f in files:
        n_any = 0
        try:
            for x in csv.DictReader(open(f)):
                n_any += 1
                if x.get('err'):
                    k = x['err'].split(':')[0]; errs[k] = errs.get(k, 0) + 1
                elif x.get('rows') not in (None, ''):
                    pages += 1
        except (OSError, csv.Error):
            pass
        wrows += n_any; perw_any += 1 if n_any > 0 else 0
    r['client'] = {'workers': nw, 'worker_files': len(files), 'workers_with_a_row': perw_any, 'pages_ok': pages, 'errors': errs}
    r['load_ok'] = bool(nw) and len(files) == nw and perw_any == nw
    if not r['load_ok']:
        r['problems'].append('load not sent by every worker (client files/rows)')
    # ---- first OOM in system.log
    sl = rd(d + '/system.log') or rd(d + '/debug.log') or ''
    lines = sl.splitlines()
    oi = next((i for i, l in enumerate(lines) if re.match(r'\s*(Caused by: )?java\.lang\.OutOfMemoryError', l)), None)
    r['first_oom_line'] = lines[oi].strip() if oi is not None else None
    stack = '\n'.join(lines[oi:oi + 40]) if oi is not None else ''
    r['stack_claimed'] = all(s in stack for s in STACK_CLAIM) if oi is not None else False
    r['first_oom_thread'] = None; r['first_oom_s'] = None
    if oi is not None:
        for j in range(oi, max(-1, oi - 3), -1):
            mm = re.search(r'^(?:ERROR|WARN|INFO)\s+\[([^\]]+)\]\s+(\S+)', lines[j])
            if mm:
                r['first_oom_thread'] = mm.group(1)
                ts = parse_log_ts(mm.group(2))
                # calibrate the log clock (no zone printed) against t_up from the startup line
                off = None
                su = next((l for l in lines if 'Starting listening for CQL clients' in l or 'Startup complete' in l), None)
                if su and t_up:
                    t_su = parse_log_ts(su.split()[2]) if len(su.split()) > 2 else None
                    if t_su is not None:
                        off = round((t_su - t_up / 1000) / 1800) * 1800
                if ts is not None and off is not None and t_load:
                    r['first_oom_s'] = round(ts - off - t_load / 1000, 1)
                break
    r['vm_limit_seen'] = 'Requested array size exceeds VM limit' in sl
    hist = {}
    for l in lines:
        mm = re.match(r'^\s*\d+:\s+(\d+)\s+(\d+)\s+(java\.nio\.DirectByteBuffer|org\.apache\.cassandra\.io\.sstable\.format\.big\.BigTableScanner|org\.apache\.cassandra\.io\.util\.ThreadLocalReadAheadBuffer\$Block)(\s|$)', l)
        if mm and mm.group(3) not in hist:
            hist[mm.group(3).split('.')[-1]] = int(mm.group(1))
    r['histogram_at_oom'] = hist or None
    kern = (rd(d + '/kernel-oom-grep.txt') or '').strip()
    r['kernel_oom_kill'] = bool(re.search(r'oom-kill|Killed process', kern))
    # ---- class
    fo = r['first_oom_line'] or ''
    if r['kernel_oom_kill']:
        cls = 'KILL'
    elif not fo:
        cls = 'NONE'
    elif 'Direct buffer memory' in fo:
        if r['stack_claimed']:
            cls = 'NIO-RAB'
        else:
            cls = 'NIO-OTHER(counts)' if (r.get('last_D1_frac_of_D') or 0) >= 0.8 else 'NIO-OTHER(competing)'
    elif 'Requested array size exceeds VM limit' in fo:
        cls = 'VMLIMIT'
    elif 'Java heap space' in fo or 'GC overhead limit exceeded' in fo:
        cls = 'HEAP'
    else:
        cls = 'OTHER'
    r['endpoint_class'] = cls
    # ---- GC: stop-the-world share, heap after GC
    pauses = []
    for f in sorted(glob.glob(d + '/gc.log*')):
        for l in open(f, errors='replace'):
            mm = re.match(r'\[(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})([+-]\d{4})\].*\bGC\(\d+\) (Pause [A-Za-z ]+(?:\([^)]*\)\s*)*)\s*(?:(\d+)M->(\d+)M\((\d+)M\)\s+)?([\d.]+)ms', l)
            if mm:
                try:
                    te = datetime.strptime(mm.group(1) + mm.group(2), '%Y-%m-%dT%H:%M:%S.%f%z').timestamp()
                except ValueError:
                    continue
                dur = float(mm.group(7)) / 1000
                pauses.append((te - dur, te, mm.group(3).strip(), ival(mm.group(5))))
    pauses.sort()
    r['gc_pauses_total'] = len(pauses)
    if t_load and pauses:
        if r['first_oom_s'] is not None:
            t_end = t_load / 1000 + r['first_oom_s']
        elif r['node_gone_s'] is not None:
            t_end = t_load / 1000 + r['node_gone_s']
        else:
            t_end = t_load / 1000 + (r['last_at_s'] or 0)
        win = [p for p in pauses if p[1] >= t_load / 1000 and p[0] <= t_end]
        r['gc_pauses_in_load'] = len(win)
        r['gc_full_in_load'] = sum(1 for p in win if 'Full' in p[2])
        after = [p[3] for p in win if p[3] is not None]
        r['heap_after_gc_max_mib'] = max(after) if after else None
        r['heap_after_gc_last_mib'] = after[-1] if after else None
        best = 0.0
        span = t_end - t_load / 1000
        if span >= SL_WIN:
            starts = [t_load / 1000] + [p[0] for p in win if p[0] + SL_WIN <= t_end]
            for s in starts:
                e = s + SL_WIN
                tot = sum(max(0.0, min(p[1], e) - max(p[0], s)) for p in win)
                best = max(best, tot / SL_WIN)
            r['stw_max_frac_60s'] = round(best, 4)
        else:
            r['stw_max_frac_60s'] = None
        r['stw_total_s_in_load'] = round(sum(p[1] - p[0] for p in win), 2)
    else:
        r['gc_pauses_in_load'] = None; r['stw_max_frac_60s'] = None; r['heap_after_gc_max_mib'] = None
    r['service_loss'] = bool(r.get('stw_max_frac_60s') is not None and r['stw_max_frac_60s'] >= SL_FRAC)
    # ---- outcome
    if not (r['budget_ok'] and r['gate_ok'] and r['load_ok']):
        out = 'INVALID'
    elif cls in ('NIO-RAB', 'NIO-OTHER(counts)'):
        out = 'OOM'
    elif cls == 'NONE':
        out = 'NONE'
    else:
        out = 'COMPETING:' + cls
    r['outcome'] = out
    return r


if __name__ == '__main__':
    d = sys.argv[1]
    res = analyse(d)
    s = json.dumps(res, indent=1, sort_keys=True)
    try:
        open(os.path.join(d, 'c9a.json'), 'w').write(s + '\n')
    except OSError:
        pass
    print(s)
