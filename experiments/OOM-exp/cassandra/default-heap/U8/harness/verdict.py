#!/usr/bin/env python3
"""U8 A11 (default heap) endpoint and category mapping (adapted from A17 U17's verdict.py; frozen with DESIGN.md §6).
  verdict.py run <out-dir>                      -> JSON for one run (reads the excerpt files run-arm.sh writes)
  verdict.py category <D-T json> <D-T json> <D-T json> <D-C json>   (files; a missing file counts as absent)
Per run, first rule that applies:
  INVALID       outcome starts with INVALID, or vm.flags lack MaxHeapSize=33285996544 / MaxDirectMemorySize=16642998272
  heap_OOM      'java.lang.OutOfMemoryError: Java heap space' (fixed string) in oom-excerpt.txt
  vm_limit      'Requested array size exceeds VM limit' and no heap-space line (recorded, NOT counted as heap OOM;
                owner ruling 2026-12-10)
  OOM_other     another 'java.lang.OutOfMemoryError: ' line (e.g. Direct buffer memory)
  dead_other    victim died without an OOM line
  service_loss  alive at the stop and gcwin.py's longest window with >= 90 % STW is >= 60 s
  none          alive at the stop otherwise
t_endpoint = OOM banner seconds after load start (oom.banner), else death seconds; oom_by_<m> = heap_OOM with
t <= m for m in 600/1200/1800 (stage 2's cap, 2x, this design's cap). service_loss_seen = gcwin window >= 60 s
whatever the endpoint (GC thrash before an OOM is recorded, not the endpoint).
Holder readings (not used by the mapping): max NTR threads in VectorType.toJSONString / in split (threads.csv);
per histogram java.nio.HeapByteBuffer instances and (n - base n) / D = whole split lists alive; the OOM thread's
frames from the dump (hprofstacks-oom.txt) and whether they include VectorType.toJSONString.
Category: D-T heap_OOM 3/3 and D-C not heap_OOM -> yes; D-T 0/3 heap_OOM with all 'none' (vm_limit counts as none
for the category but is listed) and D-C not heap_OOM -> no - survives; 0/3 with >= 1 service_loss and the rest
none/service_loss/vm_limit -> no - service loss only; fewer than 3 valid D-T or no valid D-C -> incomplete;
anything else -> mixed / conditional.
"""
import json, os, re, sys

HEAP_B, DIRECT_B = '33285996544', '16642998272'
D = 16000000


def rd(d, f):
    try:
        return open(os.path.join(d, f), errors='replace').read()
    except OSError:
        return None


def num_after(text, key):
    m = re.search(key + r'=([0-9.]+)', text or '')
    return float(m.group(1)) if m else None


def first_num(text):
    try:
        return float(text.split()[0])
    except (AttributeError, IndexError, ValueError):
        return None


def run(d):
    r = {'label': os.path.basename(os.path.normpath(d))}
    outcome = (rd(d, 'outcome') or '').strip()
    flags = rd(d, 'vm.flags') or ''
    r['outcome_line'] = outcome[:200]
    r['max_heap_b'] = (re.search(r'MaxHeapSize=(\d+)', flags) or [None, None])[1]
    r['max_direct_b'] = (re.search(r'MaxDirectMemorySize=(\d+)', flags) or [None, None])[1]
    oomx = rd(d, 'oom-excerpt.txt') or ''
    vml = rd(d, 'vmlimit.txt') or ''
    t_b = first_num(rd(d, 'oom.banner')); t_d = first_num(rd(d, 'death'))
    gw = rd(d, 'gcwin.txt') or ''
    r['gc_full'] = num_after(gw, 'full_gcs')
    m = re.search(r'max60=(\d+)%', gw); r['stw_max60_pct'] = int(m.group(1)) if m else None
    m = re.search(r'longest>=90%win=(\d+)s', gw); r['stw90_longest_s'] = int(m.group(1)) if m else None
    m = re.search(r'longest>=90%win=\d+s (\d+)-(\d+)s', gw); r['stw90_window_uptime_s'] = [int(m.group(1)), int(m.group(2))] if m else None
    r['service_loss_seen'] = r['stw90_longest_s'] is not None and r['stw90_longest_s'] >= 60
    try:
        r['gctrend'] = json.loads(rd(d, 'gctrend.txt') or 'null')
    except ValueError:
        r['gctrend'] = None
    thr = rd(d, 'threads.csv') or ''
    ir = [int(x) for x in re.findall(r'in_render=(\d+)', thr)]
    sp = [int(x) for x in re.findall(r'in_split=(\d+)', thr)]
    r['in_render_max'] = max(ir) if ir else None
    r['in_split_max'] = max(sp) if sp else None
    hs = rd(d, 'histsum.csv') or ''
    hb = re.findall(r'^hist,(\w+),\d+,el=(-?\d+),.*?java\.nio\.HeapByteBuffer=(\d+)/(\d+)', hs, re.M)
    base = [int(n) for t, e, n, b in hb if t == 'base']
    b0 = base[0] if base else 0
    r['histograms'] = [{'tag': t, 'el': int(e), 'HeapByteBuffer_n': int(n), 'HeapByteBuffer_b': int(b),
                        'lists_alive': round((int(n) - b0) / D, 2)} for t, e, n, b in hb]
    hso = rd(d, 'hprofstacks-oom.txt') or ''
    r['dump_oom_thread_in_toJSONString'] = ('OutOfMemoryError.<init>' in hso and 'VectorType.toJSONString' in hso) if hso else None
    hst = rd(d, 'hprofstacks.txt') or ''
    r['dump_threads_in_toJSONString'] = len(re.findall(r'^--- thread serial', hst, re.M)) if hst else None
    r['vm_limit_seen'] = bool(vml.strip())
    r['alive_at_600'] = rd(d, 'mark600') is not None
    r['alive_at_1200'] = rd(d, 'mark1200') is not None
    if outcome.startswith('INVALID') or r['max_heap_b'] != HEAP_B or r['max_direct_b'] != DIRECT_B:
        ep = 'INVALID'
    elif 'java.lang.OutOfMemoryError: Java heap space' in oomx:
        ep = 'heap_OOM'
    elif r['vm_limit_seen']:
        ep = 'vm_limit'
    elif 'java.lang.OutOfMemoryError: ' in oomx:
        ep = 'OOM_other'
    elif t_d is not None or outcome.startswith('DEAD'):
        ep = 'dead_other'
    elif r['service_loss_seen']:
        ep = 'service_loss'
    else:
        ep = 'none'
    r['endpoint'] = ep
    r['t_endpoint_s'] = t_b if t_b is not None else t_d
    r['t_death_s'] = t_d
    for mk in (600, 1200, 1800):
        r['oom_by_%d' % mk] = ep == 'heap_OOM' and r['t_endpoint_s'] is not None and r['t_endpoint_s'] <= mk
    return r


def category(dts, dc):
    valid = [x for x in dts if x and x.get('endpoint') != 'INVALID']
    if len(valid) < 3 or not dc or dc.get('endpoint') == 'INVALID':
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
    if sys.argv[1] == 'run':
        print(json.dumps(run(sys.argv[2]), indent=1))
    elif sys.argv[1] == 'category':
        js = [load(p) for p in sys.argv[2:6]]
        cat = category(js[:3], js[3])
        print(json.dumps({'category': cat, 'dt': [j and j.get('endpoint') for j in js[:3]],
                          'dc': js[3] and js[3].get('endpoint')}))
    else:
        sys.exit(2)
