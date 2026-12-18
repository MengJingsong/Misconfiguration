#!/usr/bin/env python3
"""A11 B27 at the shipped default (2026-12-17): classify ONE run folder (DESIGN.md §6). Read-only; prints JSON.

usage: b27class.py <run dir>

Inputs (all optional; a missing or garbled file gives NA, never a crash): V-flags.txt, run.json, oom-watch.json, stdout.txt,
system.log, gc.log*, cg-poll.csv, dmesg-oom.txt, hprof-histo.txt.

Endpoint = the first OutOfMemoryError line (stdout.txt, else system.log; lines that only echo the launch options excluded):
  'Requested array size exceeds VM limit'          -> VMLIMIT     (recorded, never counted: owner ruling 2026-12-10)
  'Java heap space'                                -> HEAP-OOM    (the claimed endpoint)
  'Direct buffer memory' / 'OutOfDirectMemoryError' -> DIRECT-OOM  (competing)
  any other OutOfMemoryError                       -> OTHER-OOM   (competing)
no OOM line: victim killed by the kernel (scope oom_kill > 0, or dmesg names the pid) -> KILL; node gone otherwise -> DIED;
alive -> NONE.
GC service loss (only for NONE): >= 90 % stop-the-world in some 60-s window of [t0, end of load], pause intervals from gc.log
'Pause ... <ms>ms' lines; instrument pauses ('Heap Inspection Initiated GC', i.e. our jcmd histograms) EXCLUDED for the rule
(max60_excl); the all-pause figure is reported beside it (max60_all), and stage 2's 'last 60 s before the endpoint' too.
INVALID: budget flags not 33,285,996,544 / 16,642,998,272 / G1; no run.json; connected < 0.95 x N; scope oom_kill > 0; scope
memory.events max > 0 at a sample before the first OOM (after it, the shipped dump's page cache may fill the scope).
"""
import datetime, glob, json, os, re, sys

HEAP_B, DIRECT_B = 33285996544, 16642998272
INSTR = 'Heap Inspection Initiated GC'


def rd(p):
    try:
        return open(p, errors='replace').read()
    except OSError:
        return ''


def oom_line_ok(l):
    # amendment before the freeze (IC-1 on pc75): CompileCommand lines name OutOfMemoryError in a method signature
    return 'OutOfMemoryError' in l and 'OnOutOfMemoryError' not in l and 'HeapDumpOnOutOfMemory' not in l \
        and 'JVM Arguments' not in l and 'CompileCommand' not in l


def classify_line(l):
    if 'Requested array size exceeds VM limit' in l:
        return 'VMLIMIT'
    if 'Java heap space' in l:
        return 'HEAP-OOM'
    if 'Direct buffer memory' in l or 'OutOfDirectMemoryError' in l:
        return 'DIRECT-OOM'
    return 'OTHER-OOM'


def pauses(d):
    out = []
    for f in sorted(glob.glob(d + '/gc.log*')):
        for l in rd(f).splitlines():
            if 'Pause' not in l:
                continue
            m2 = re.search(r'(\d+\.\d+)ms\s*$', l)
            m = re.match(r'^\[(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})([+-]\d{4})\]', l)
            if not (m and m2):
                continue
            try:
                end = datetime.datetime.strptime(m.group(1) + m.group(2), '%Y-%m-%dT%H:%M:%S.%f%z').timestamp() * 1000
            except ValueError:
                continue
            dur = float(m2.group(1))
            out.append((end - dur, end, INSTR in l, l.strip()[-160:]))
    return sorted(out)


def stw_frac(ps, a, b):
    s = 0.0
    for (x, y, _, _) in ps:
        lo, hi = max(x, a), min(y, b)
        if hi > lo:
            s += hi - lo
    return s / (b - a) if b > a else 0.0


def max60(ps, a, b, step=1000):
    if b - a < 60000:
        return stw_frac(ps, a, b) if b > a else None, None
    best, at = 0.0, None
    t = a
    while t + 60000 <= b:
        f = stw_frac(ps, t, t + 60000)
        if f > best:
            best, at = f, t
        t += step
    return best, at


def flags(d):
    fl = rd(d + '/V-flags.txt')
    def g(n):
        m = re.search(rf'\b{n}\s*=\s*(\S+)', fl)
        return m.group(1) if m else None
    return dict(MaxHeapSize=g('MaxHeapSize'), MaxDirectMemorySize=g('MaxDirectMemorySize'), UseG1GC=g('UseG1GC'))


def main(d):
    r = dict(run=os.path.basename(d.rstrip('/')))
    try:
        rj = json.load(open(d + '/run.json'))
    except (OSError, ValueError):
        rj = None
    try:
        ow = json.load(open(d + '/oom-watch.json'))
    except (OSError, ValueError):
        ow = {}
    f = flags(d)
    r['flags'] = f
    r['budget_ok'] = f['MaxHeapSize'] == str(HEAP_B) and f['MaxDirectMemorySize'] == str(DIRECT_B) and f['UseG1GC'] == 'true'
    first = None
    for src in ('stdout.txt', 'system.log'):
        for l in rd(f'{d}/{src}').splitlines():
            if oom_line_ok(l):
                first = (src, l.strip()[:300]); break
        if first:
            break
    r['first_oom'] = first
    r['vm_limit_seen'] = any('Requested array size exceeds VM limit' in rd(f'{d}/{s}') for s in ('stdout.txt', 'system.log'))
    t0 = rj.get('t0') if rj else None
    death = rj.get('death_ms') if rj else None
    end_ms = rj.get('end_ms') if rj else None
    # scope events
    oomk, max_before, max_any = 0, 0, 0
    first_ms = ow.get('first_oom_ms')
    for l in rd(d + '/cg-poll.csv').splitlines()[1:]:
        p = l.split(',')
        if len(p) < 4:
            continue
        try:
            ms, k, mx = int(p[0]), int(p[2]), int(p[3])
        except ValueError:
            continue
        oomk = max(oomk, k); max_any = max(max_any, mx)
        if first_ms is None or ms < first_ms:
            max_before = max(max_before, mx)
    r['scope'] = dict(oom_kill=oomk, max_events_before_oom=max_before, max_events_any=max_any)
    pid_killed = bool(re.search(r'[Kk]illed process', rd(d + '/dmesg-oom.txt'))) and rj is not None and \
        any(str(x) in rd(d + '/dmesg-oom.txt') for x in [rj.get('pid', 'nopid')])
    if first:
        cls = classify_line(first[1])
    elif oomk > 0 or pid_killed:
        cls = 'KILL'
    elif death is not None:
        cls = 'DIED'
    else:
        cls = 'NONE'
    r['class'] = cls
    r['t_endpoint_s'] = round((first_ms - t0) / 1000, 1) if (first_ms and t0) else None
    r['t_node_gone_s'] = round((death - t0) / 1000, 1) if (death and t0) else None
    # GC
    ps = pauses(d)
    r['gc_pauses'] = len(ps)
    r['gc_instrument_pauses'] = sum(1 for p in ps if p[2])
    if t0:
        b = first_ms or death or end_ms or (ps[-1][1] if ps else t0)
        excl = [p for p in ps if not p[2]]
        m_all, at_all = max60(ps, t0, b)
        m_ex, at_ex = max60(excl, t0, b)
        r['max60_all'] = round(m_all, 3) if m_all is not None else None
        r['max60_excl'] = round(m_ex, 3) if m_ex is not None else None
        r['max60_excl_at_s'] = round((at_ex - t0) / 1000, 1) if at_ex else None
        r['last60_all'] = round(stw_frac(ps, b - 60000, b), 3)
        r['longest_pause_ms'] = round(max([p[1] - p[0] for p in ps if t0 <= p[1] <= b] or [0]), 1)
        r['full_gcs_non_instrument'] = sum(1 for p in excl if 'Pause Full' in p[3] and t0 <= p[1] <= b)
    else:
        r['max60_all'] = r['max60_excl'] = r['last60_all'] = None
    r['service_loss'] = bool(cls == 'NONE' and (r.get('max60_excl') or 0) >= 0.90)
    # post-GC heap (MB) from the last Full/Young pause lines before b
    post = []
    for p in ps:
        m = re.search(r'(\d+)M->(\d+)M\((\d+)M\)', p[3])
        if m and not p[2]:
            post.append(int(m.group(2)))
    r['post_gc_last5_MB'] = post[-5:]
    # hprof
    hh = rd(d + '/hprof-histo.txt')
    r['hprof_present'] = bool(hh.strip())
    m1 = re.search(r'shallow_bytes (\d+)', hh)
    m2 = re.search(r'byte\[125000\] count (\d+) bytes (\d+)', hh)
    m3 = re.search(r'class org\.apache\.cassandra\.transport\.messages\.QueryMessage count (\d+)', hh)
    m4 = re.search(r'Dispatcher\$RequestProcessor count (\d+)', hh)
    if m1 and m2:
        r['hprof'] = dict(shallow_bytes=int(m1.group(1)), values=int(m2.group(1)), value_bytes=int(m2.group(2)),
                          value_share=round(int(m2.group(2)) / int(m1.group(1)), 4) if int(m1.group(1)) else None,
                          query_messages=int(m3.group(1)) if m3 else None,
                          request_processors=int(m4.group(1)) if m4 else None)
    else:
        r['hprof'] = None
    # invalid
    why = []
    if not rj:
        why.append('no run.json')
    if not r['budget_ok']:
        why.append('budget flags')
    if rj:
        n = rj.get('N') or 0
        conn = (rj.get('client') or {}).get('connected', 0)
        r['connected'] = conn
        r['N'] = n
        if n and conn < 0.95 * n:
            why.append(f'connected {conn} < 0.95 x N {n}')
    if oomk > 0:
        why.append('scope oom_kill')
    if max_before > 0:
        why.append('scope memory.events max before the endpoint')
    r['invalid'] = why
    r['outcome'] = 'INVALID' if why else cls + (' + service loss' if r['service_loss'] else '')
    return r


if __name__ == '__main__':
    print(json.dumps(main(sys.argv[1]), indent=1))
