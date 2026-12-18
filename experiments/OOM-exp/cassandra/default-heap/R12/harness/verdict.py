#!/usr/bin/env python3
"""A11 R12 verdict (frozen with DESIGN.md).

  verdict.py run <run dir> <T|C> <cap_s>      -> JSON on stdout (endpoint, times, readings, attribution)
  verdict.py category <verdict.json>...       -> JSON on stdout (category over D-T x3 + D-C x1; arm from each file)

Endpoint per run (first rule that applies):
  INVALID          DONE is budget|nostart|busy|resources|monitor; VM.flags not MaxHeapSize=33285996544 and
                   MaxDirectMemorySize=16642998272 (default arms); client established < 13 at its step; no client step
  heap_OOM         first OutOfMemoryError line in stdout.txt is 'java.lang.OutOfMemoryError: Java heap space'
  OOM_vmlimit      first OOM line is 'Requested array size exceeds VM limit', or the bare 'java.lang.OutOfMemoryError[: null]'
                   that AbstractStringBuilder.hugeCapacity throws for a builder past 2^31 (owner 2026-12-10: NOT a heap OOM)
  (OOM rules apply only if the daemon died while the client ran; an OOM line after the hold end is recorded as
   oom_after_hold_end and the run is read as alive at the cap)
  OOM_direct       first OOM line names direct buffer memory / OutOfDirectMemoryError
  OOM_other        any other first OutOfMemoryError line
  OOM_forced       (checked before the first-line rules) 'Force heap space OutOfMemoryError in the presence of' in stdout,
                   system.log or the debug excerpt: Cassandra turned a non-heap OOM into a heap one; NOT counted as a heap OOM
  diskguard        DISKGUARD file (not an OOM)
  dead_other       daemon gone while the client ran, no OOM line
  service_loss     alive at the cap, and stop-the-world >= 90 % of some 60 s window after L (gc.log pauses)
  none             alive at the cap otherwise
Times are seconds after L = client start epoch + the client's '# step ... at <ms>' (all 13 connections established).
OOM time: the heap-dump file's first appearance (dumpwatch.txt); else the last client completion line (stage 2's t).
Attribution of a heap_OOM (stage 2's frozen B1 per-run test, plus a no-dump fallback):
  dump:   holders.py H_M >= 60 % with >= 10 name-length arrays in M, or the OOME-initiating thread's stack has MonitoringTask
  nodump: (only if no dump analysis exists) ScheduledTasks in popOperations in >= 50 % of Thread.print samples of the last
          60 s before the endpoint and humongous regions after GC >= 90 % of the heap's regions in that minute
"""
import glob, json, os, re, statistics, sys
from datetime import datetime

REGIONS = 1984          # 31,744 MiB / 16 MiB
INVALID_DONE = {'budget', 'nostart', 'busy', 'resources', 'monitor'}


def rd(R, n):
    try:
        return open(os.path.join(R, n), errors='replace').read()
    except OSError:
        return ''


def ts_epoch(s):
    # '2026-12-17T21:03:04.123-0500'
    try:
        return datetime.strptime(s, '%Y-%m-%dT%H:%M:%S.%f%z').timestamp()
    except ValueError:
        return None


def gc_text(R):
    parts = []
    for f in sorted(glob.glob(os.path.join(R, 'gcarch', '[0-9]*-gc.log.*'))):
        parts.append(open(f, errors='replace').read())
    for f in sorted(glob.glob(os.path.join(R, 'gc.log*'))):
        if re.search(r'gc\.log(\.\d+)?$', f) and not re.search(r'gc\.log\.\d+$', f):
            parts.append(open(f, errors='replace').read())   # the active gc.log last
    return '\n'.join(parts)


PAUSE = re.compile(r'^\[([0-9T:.\-+]+)\]\[(\d+\.\d+)s\]\[[^\]]*\]\[[^\]]*\]\[[^\]]*\]\s*GC\((\d+)\) (Pause [^\n]*?) (\d+\.\d+)ms$', re.M)
HUM = re.compile(r'^\[([0-9T:.\-+]+)\]\[(\d+\.\d+)s\][^\n]*GC\((\d+)\) Humongous regions: (\d+)->(\d+)', re.M)


def gc_read(R, L, tend):
    g = gc_text(R)
    pauses = {}
    for m in PAUSE.finditer(g):
        e = ts_epoch(m.group(1))
        if e is None:
            continue
        pauses[(int(m.group(3)), m.group(4)[:40])] = (e, float(m.group(5)), m.group(4))
    pl = sorted(pauses.values())
    hum = {}
    for m in HUM.finditer(g):
        e = ts_epoch(m.group(1))
        if e is not None:
            hum[int(m.group(3))] = (e, int(m.group(4)), int(m.group(5)))
    hl = sorted(hum.values())
    w = [p for p in pl if L is not None and p[0] >= L and (tend is None or p[0] <= tend + 1)]
    stw60 = 0.0
    j = 0
    for i, p in enumerate(w):
        while w[j][0] < p[0] - 60:
            j += 1
        s = sum(q[1] for q in w[j:i + 1]) / 1000.0
        stw60 = max(stw60, min(s / 60.0, 1.0))
    full = sum(1 for p in w if p[2].startswith('Pause Full'))
    hw = [h for h in hl if L is not None and h[0] >= L]
    LIVE = re.compile(r'^\[([0-9T:.\-+]+)\]\[[^\n]*GC\(\d+\) Pause (Full|Remark)[^\n]*? (\d+)M->(\d+)M\((\d+)M\)', re.M)
    lv = []
    for m in LIVE.finditer(g):
        e = ts_epoch(m.group(1))
        if e is not None and L is not None and e >= L and (tend is None or e <= tend + 1):
            lv.append((e, m.group(2), int(m.group(4))))
    return {'gc_pauses_in_W': len(w), 'full_gcs_in_W': full, 'stw60_max': round(stw60, 3),
            'stw_whole_W': round(sum(p[1] for p in w) / 1000.0 / max(1.0, (tend or (w[-1][0] if w else 0)) - (L or 0)), 3) if w else 0.0,
            'hum_after_max': max(h[2] for h in hw) if hw else None,
            'heap_after_full_or_remark_max_MiB': max(x[2] for x in lv) if lv else None,
            'heap_after_full_or_remark_last_MiB': lv[-1][2] if lv else None,
            'heap_after_full_or_remark_series': [(round(x[0] - L, 1), x[1][0], x[2]) for x in lv][::max(1, len(lv) // 40)] if lv else [],
            'hum_after_last': hw[-1][2] if hw else None,
            'hum_after_last60': [h[2] for h in hw if tend is not None and h[0] >= tend - 60][-12:],
            'hum_series_rel': [(round(h[0] - L, 1), h[2]) for h in hw][::max(1, len(hw) // 60)] if hw else []}


def run(R, arm, cap):
    out = {'run': os.path.basename(R.rstrip('/')), 'arm': arm, 'cap_s': cap}
    done = rd(R, 'DONE').strip()
    drv = rd(R, 'driver.txt')
    out['done'] = done
    inval = []
    if done.split(' ')[0] in INVALID_DONE:
        inval.append('DONE ' + done)
    vf = rd(R, 'vm-flags.txt')
    if 'heap=default' in drv:
        if 'MaxHeapSize=33285996544' not in vf or 'MaxDirectMemorySize=16642998272' not in vf:
            inval.append('budget flags')
    out['budget'] = {'MaxHeapSize': (re.search(r'MaxHeapSize=(\d+)', vf) or [None, None])[1],
                     'MaxDirectMemorySize': (re.search(r'MaxDirectMemorySize=(\d+)', vf) or [None, None])[1],
                     'G1': '+UseG1GC' in vf}
    cs = re.search(r'^\S+ (\d+\.\d+) client start', drv, re.M)
    cl = rd(R, 'client.txt')
    st = re.search(r'# step \d+ N=(\d+) established=(\d+) at (\d+) ms', cl)
    L = None
    if not st:
        inval.append('no client step')
    else:
        out['N'] = int(st.group(1)); out['established'] = int(st.group(2))
        if int(st.group(2)) < int(st.group(1)):
            inval.append('established %s < %s' % (st.group(2), st.group(1)))
        if cs:
            L = float(cs.group(1)) + int(st.group(3)) / 1000.0
    out['L_epoch'] = L
    so = rd(R, 'stdout.txt')
    ooms = [l.strip() for l in so.splitlines() if 'java.lang.OutOfMemoryError' in l]
    first = ooms[0] if ooms else None
    out['first_oom_line'] = first[:200] if first else None
    allerr = so + rd(R, 'debug-excerpt.txt') + ''.join(rd(R, os.path.basename(f)) for f in glob.glob(os.path.join(R, 'system.log*')) if not f.endswith('.zip'))
    out['vm_limit_line_anywhere'] = 'Requested array size exceeds VM limit' in allerr
    end = re.search(r' END (.*)', drv)
    endtxt = end.group(1) if end else ''
    dw = rd(R, 'dumpwatch.txt')
    fs = re.search(r'first_seen (\d+\.\d+)', dw)
    comp = [c for c in (l.split() for l in rd(R, 'completions.txt').splitlines()) if len(c) >= 4 and c[0].isdigit() and c[2].lstrip('-').isdigit()]
    t_last = None
    if comp and cs:
        t_last = float(cs.group(1)) + max(int(c[0]) for c in comp) / 1000.0
    ep = None
    if os.path.exists(os.path.join(R, 'DISKGUARD')):
        ep = 'diskguard'
    elif 'Force heap space OutOfMemoryError in the presence of' in allerr:
        ep = 'OOM_forced'   # Cassandra forced a heap OOM after a non-heap OOM (JVMStabilityInspector): not a heap OOM
    elif first and not endtxt.startswith('daemon-exit'):
        out['oom_after_hold_end'] = first[:200]   # e.g. during the stop after the cap (stage 2 TB12-1): outside the budget
    elif first:
        if 'Java heap space' in first:
            ep = 'heap_OOM'
        elif 'Requested array size exceeds VM limit' in first or first.rstrip() in ('java.lang.OutOfMemoryError', 'java.lang.OutOfMemoryError: null'):
            ep = 'OOM_vmlimit'   # incl. the bare OOM of AbstractStringBuilder.hugeCapacity (builder past 2^31): same flavour
        elif 'irect buffer memory' in first or 'OutOfDirectMemory' in first:
            ep = 'OOM_direct'
        else:
            ep = 'OOM_other'
    elif endtxt.startswith('daemon-exit'):
        ep = 'dead_other'
    t_ep = None
    if ep and (ep.startswith('OOM') or ep == 'heap_OOM'):
        te = float(fs.group(1)) if fs else t_last
        out['oom_time_basis'] = 'dump file' if fs else 'last completion'
        t_ep = te
    hold_end = re.search(r'^\S+ (\d+\.\d+) client ended; daemon alive', drv, re.M)
    tend = t_ep or (float(hold_end.group(1)) if hold_end else t_last)
    g = gc_read(R, L, tend)
    out.update(g)
    if ep is None:
        ep = 'service_loss' if g['stw60_max'] >= 0.9 else 'none'
    out['endpoint'] = 'INVALID' if inval else ep
    out['invalid_reasons'] = inval
    out['t_endpoint_s'] = round(tend - L, 1) if (tend and L) else None
    out['t_last_completion_s'] = round(t_last - L, 1) if (t_last and L) else None
    # drains, threads, Q
    dr = rd(R, 'drains.txt').strip().splitlines()
    slow = [l for l in dr if ' were_slow ' in l]
    out['slow_drain_messages'] = len(slow)
    out['slow_drain_max_names'] = max([int(m.group(1)) for m in (re.search(r'names=(\d+)', l) for l in slow) if m] or [0])
    out['drains_total_line'] = dr[-1] if dr else None
    de = rd(R, 'debug-excerpt.txt')
    out['query_cancelled_lines'] = de.count('Query cancelled')
    th = [l.split() for l in rd(R, 'threads.txt').splitlines()]
    th = [t for t in th if len(t) >= 9 and re.match(r'^\d+(\.\d+)?$', t[0])]
    out['threads_samples'] = len(th)
    out['st_pop_share'] = round(sum(1 for t in th if t[7].startswith('pop')) / len(th), 3) if th else None
    last60 = [t for t in th if tend and float(t[0]) >= tend - 60 and float(t[0]) <= tend]
    out['st_pop_share_last60'] = round(sum(1 for t in last60 if t[7].startswith('pop')) / len(last60), 3) if last60 else None
    ok = [c for c in comp if c[3] == 'ok' and L and float(cs.group(1)) + int(c[0]) / 1000.0 >= L]
    out['ok_after_L'] = len(ok)
    lat = sorted(int(c[2]) for c in ok)
    out['median_latency_ms'] = lat[len(lat) // 2] if lat else None
    out['errors'] = sum(1 for c in comp if c[3] != 'ok')
    out['ok_last60_before_end'] = sum(1 for c in ok if tend and float(cs.group(1)) + int(c[0]) / 1000.0 >= tend - 60)
    # attribution
    if out['endpoint'] == 'heap_OOM':
        h = rd(R, 'dump-holders.txt'); o = rd(R, 'dump-oome-thread.txt')
        hm = re.search(r'H_M\s+([\d.]+) MiB\s+([\d.]+)%', h)
        nm = re.search(r"name-length byte\[\] \(32,000,003\.\.32,000,400\) by category: \{([^}]*)\}", h)
        names_m = 0
        if nm:
            mm = re.search(r"'M': (\d+)", nm.group(1))
            names_m = int(mm.group(1)) if mm else 0
        oome_mon = 'MonitoringTask' in o
        if hm or o.strip():
            out['H_M_pct'] = float(hm.group(2)) if hm else None
            out['names_in_M'] = names_m
            out['oome_thread_in_MonitoringTask'] = oome_mon
            out['attributed'] = bool((hm and float(hm.group(2)) >= 60 and names_m >= 10) or oome_mon)
            out['attribution_basis'] = 'dump'
        else:
            l60 = g['hum_after_last60']
            ok_h = bool(l60) and max(l60) >= 0.9 * REGIONS
            ok_t = out['st_pop_share_last60'] is not None and out['st_pop_share_last60'] >= 0.5
            out['attributed'] = ok_h and ok_t
            out['attribution_basis'] = 'nodump'
    return out


def category(vs):
    T = [v for v in vs if v['arm'] == 'T' and v['endpoint'] != 'INVALID']
    C = [v for v in vs if v['arm'] == 'C' and v['endpoint'] != 'INVALID']
    res = {'dt_valid': len(T), 'dc_valid': len(C),
           'dt': [(v['run'], v['endpoint'], v.get('t_endpoint_s'), v.get('attributed')) for v in T],
           'dc': [(v['run'], v['endpoint'], v.get('t_endpoint_s')) for v in C]}
    if len(T) < 3 or len(C) < 1:
        res['category'] = 'incomplete'; return res
    T = T[:3]
    oom = [v for v in T if v['endpoint'] == 'heap_OOM']
    att = [v for v in oom if v.get('attributed')]
    c_oom = any(v['endpoint'] == 'heap_OOM' for v in C)
    res['dt_heap_oom'] = '%d/3' % len(oom); res['dt_attributed'] = '%d/%d' % (len(att), len(oom))
    if len(oom) == 3 and att and not c_oom:
        res['category'] = 'yes'
    elif not oom and all(v['endpoint'] == 'none' for v in T) and not c_oom:
        res['category'] = 'no – survives'
    elif not oom and all(v['endpoint'] in ('none', 'service_loss') for v in T) and any(v['endpoint'] == 'service_loss' for v in T) and not c_oom:
        res['category'] = 'no – service loss only'
    else:
        res['category'] = 'mixed / conditional'
    return res


if __name__ == '__main__':
    if sys.argv[1] == 'run':
        print(json.dumps(run(sys.argv[2], sys.argv[3], int(sys.argv[4])), indent=1, ensure_ascii=False))
    elif sys.argv[1] == 'category':
        print(json.dumps(category([json.load(open(f)) for f in sys.argv[2:]]), indent=1, ensure_ascii=False))
