#!/usr/bin/env python3
"""U7 A11 endpoint and category mapping (adapted from U17 A17 verdict.py; frozen with DESIGN.md §6).
  verdict.py run <run-dir>                                   -> JSON for one run (files run.sh writes)
  verdict.py category <D-T json> <D-T json> <D-T json> <D-C json>   (a missing/unreadable file counts as absent)
Per run, first rule that applies:
  INVALID       driver.txt has an 'INVALID:' line, or vm-flags.txt lacks MaxHeapSize=33285996544 /
                MaxDirectMemorySize=16642998272
  heap_OOM      'java.lang.OutOfMemoryError: Java heap space' (fixed string) in stdout.txt or system.log (any thread;
                the thread is recorded)
  vm_limit      'Requested array size exceeds VM limit' and no heap-space line (recorded, NOT counted as a heap OOM;
                owner ruling 2026-12-10)
  OOM_other     another 'java.lang.OutOfMemoryError: ' line
  dead_other    victim died (death file) without an OOM line
  service_loss  alive at the stop and gcwin.txt's longest window with >= 90 % STW is >= 60 s (protocol default)
  none          otherwise
t_endpoint_s = oom.banner seconds after load.t0, else death seconds. oom_by_1500 / oom_by_3600: heap_OOM with
t_endpoint_s <= 1,500 (stage 2's cap for this budget) / 3,600 (this design's cap).
Holder readings: from every histogram file (class-histo.txt = stage 2's forced at-75 % one; histo-*.txt = -all ones):
BTreeRow, BufferCell, Object[] instances/bytes and Total bytes; rows = BTreeRow instances; r = (the three classes'
bytes) / rows.
Category: D-T heap_OOM 3/3 and D-C not heap_OOM -> yes; D-T 0/3 heap_OOM, all none/vm_limit and D-C not heap_OOM ->
no – survives; 0/3 with >= 1 service_loss, the rest none/vm_limit/service_loss, D-C not heap_OOM -> no – service loss
only; fewer than 3 valid D-T or no valid D-C -> incomplete; anything else -> mixed / conditional.
"""
import glob, json, os, re, sys

HEAP_B, DIRECT_B = '33285996544', '16642998272'
HEAPOOM = 'java.lang.OutOfMemoryError: Java heap space'
CLS = {'BTreeRow': 'org.apache.cassandra.db.rows.BTreeRow', 'BufferCell': 'org.apache.cassandra.db.rows.BufferCell',
       'ObjArr': '[Ljava.lang.Object;'}


def rd(d, f):
    try:
        return open(os.path.join(d, f), errors='replace').read()
    except OSError:
        return None


def first_num(text):
    if not text or not text.split():
        return None
    try:
        return float(text.split()[0])
    except ValueError:
        return None


def histo(path):
    txt = open(path, errors='replace').read()
    h = {'file': os.path.basename(path), 'head': (txt.splitlines() or [''])[0][:120]}
    for k, c in CLS.items():
        m = re.search(r'^\s*\d+:\s+(\d+)\s+(\d+)\s+' + re.escape(c) + r'(\s|$)', txt, re.M)
        h[k] = [int(m.group(1)), int(m.group(2))] if m else None
    m = re.search(r'^Total\s+(\d+)\s+(\d+)', txt, re.M)
    h['total_b'] = int(m.group(2)) if m else None
    if h['BTreeRow'] and h['BufferCell'] and h['ObjArr'] and h['BTreeRow'][0] > 0:
        h['rows'] = h['BTreeRow'][0]
        h['r_B_per_row'] = round((h['BTreeRow'][1] + h['BufferCell'][1] + h['ObjArr'][1]) / h['rows'], 1)
    else:
        h['rows'] = h['r_B_per_row'] = None
    return h


def oom_thread(sysl, out):
    """Thread and top frames of the first OOM in system.log (Cassandra logs 'ERROR [thread] ...' then the trace),
    else stdout's 'Exception in thread "x"'."""
    lines = (sysl or '').splitlines()
    for i, l in enumerate(lines):
        if 'java.lang.OutOfMemoryError' in l:
            th = None
            for j in range(i, max(-1, i - 3), -1):
                m = re.match(r'^(?:ERROR|WARN|INFO)\s+\[([^\]]+)\]', lines[j])
                if m:
                    th = m.group(1); break
            fr = [x.strip()[3:] for x in lines[i + 1:i + 40] if x.strip().startswith('at ')][:8]
            return th, fr
    m = re.search(r'Exception in thread "([^"]+)" java\.lang\.OutOfMemoryError', out or '')
    return (m.group(1) if m else None), []


def run(d):
    r = {'label': os.path.basename(os.path.normpath(d))}
    drv = rd(d, 'driver.txt') or ''
    flags = rd(d, 'vm-flags.txt') or ''
    out = rd(d, 'stdout.txt') or ''
    sysl = ''.join(open(f, errors='replace').read() for f in sorted(glob.glob(os.path.join(d, 'system.log*')))
                   if not f.endswith('.gz'))
    m = re.search(r'^\S+ END (.*)$', drv, re.M); r['end_line'] = m.group(1)[:200] if m else None
    r['max_heap_b'] = (re.search(r'MaxHeapSize=(\d+)', flags) or [None, None])[1]
    r['max_direct_b'] = (re.search(r'MaxDirectMemorySize=(\d+)', flags) or [None, None])[1]
    t_b, t_d = first_num(rd(d, 'oom.banner')), first_num(rd(d, 'death'))
    gw = rd(d, 'gcwin.txt') or ''
    m = re.search(r'full_gcs=(\d+)', gw); r['gc_full'] = int(m.group(1)) if m else None
    m = re.search(r'max60=(\d+)%', gw); r['stw_max60_pct'] = int(m.group(1)) if m else None
    m = re.search(r'longest>=90%win=(\d+)s', gw); r['stw90_longest_s'] = int(m.group(1)) if m else None
    try:
        r['gctrend'] = json.loads(rd(d, 'gctrend.txt') or 'null')
    except ValueError:
        r['gctrend'] = None
    hs = []
    for f in ['class-histo.txt'] + sorted(glob.glob(os.path.join(d, 'histo-*.txt'))):
        p = f if os.path.isabs(f) else os.path.join(d, f)
        if os.path.exists(p):
            try:
                hs.append(histo(p))
            except Exception as e:  # malformed histogram: recorded, never fatal
                hs.append({'file': os.path.basename(p), 'error': type(e).__name__})
    r['histograms'] = hs
    r['client'] = [l[:220] for l in (rd(d, 'client.txt') or '').splitlines() if l.startswith(('end ', 'count '))]
    both = out + '\n' + sysl
    r['vm_limit_seen'] = 'Requested array size exceeds VM limit' in both
    r['oom_lines'] = sorted(set(re.findall(r'java\.lang\.OutOfMemoryError: [A-Za-z ]+', both)))[:5]
    if re.search(r'^\S+ INVALID:', drv, re.M) or r['max_heap_b'] != HEAP_B or r['max_direct_b'] != DIRECT_B:
        ep = 'INVALID'
    elif HEAPOOM in both:
        ep = 'heap_OOM'
    elif r['vm_limit_seen']:
        ep = 'vm_limit'
    elif 'java.lang.OutOfMemoryError: ' in both:
        ep = 'OOM_other'
    elif t_d is not None:
        ep = 'dead_other'
    elif r['stw90_longest_s'] is not None and r['stw90_longest_s'] >= 60:
        ep = 'service_loss'
    else:
        ep = 'none'
    r['endpoint'] = ep
    r['service_loss_criterion_met'] = r['stw90_longest_s'] is not None and r['stw90_longest_s'] >= 60
    r['oom_thread'], r['oom_frames'] = oom_thread(sysl, out) if ep in ('heap_OOM', 'OOM_other', 'vm_limit') else (None, [])
    r['t_endpoint_s'] = t_b if t_b is not None else t_d
    r['alive_at_1500'] = rd(d, 'mark1500') is not None
    for mk in (1500, 3600):
        r['oom_by_%d' % mk] = ep == 'heap_OOM' and r['t_endpoint_s'] is not None and r['t_endpoint_s'] <= mk
    return r


def category(dts, dc):
    valid = [x for x in dts if x and x.get('endpoint') not in (None, 'INVALID')]
    if len(valid) < 3 or not dc or dc.get('endpoint') in (None, 'INVALID'):
        return 'incomplete'
    eps = [x['endpoint'] for x in valid[:3]]
    c_ok = dc['endpoint'] != 'heap_OOM'
    n_oom = eps.count('heap_OOM')
    if n_oom == 3 and c_ok:
        return 'yes'
    if n_oom == 0 and c_ok and all(e in ('none', 'vm_limit') for e in eps):
        return 'no – survives'
    if n_oom == 0 and c_ok and 'service_loss' in eps and all(e in ('none', 'vm_limit', 'service_loss') for e in eps):
        return 'no – service loss only'
    return 'mixed / conditional'


def load(p):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return None


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'run':
        print(json.dumps(run(sys.argv[2]), indent=1))
    elif len(sys.argv) > 1 and sys.argv[1] == 'category':
        js = [load(p) for p in (sys.argv[2:6] + [''] * 4)[:4]]
        print(json.dumps({'category': category(js[:3], js[3]), 'dt': [j and j.get('endpoint') for j in js[:3]],
                          'dc': js[3] and js[3].get('endpoint')}))
    else:
        sys.exit(2)
