#!/usr/bin/env python3
"""U17 A17 endpoint and category mapping (new; frozen with DESIGN.md §6).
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
t_endpoint = OOM banner seconds after load start (oom.banner), else death seconds; oom_by_<m> = heap_OOM with t <= m for m in 600/1200/1800/2400
(the stage-2 cap, the sibling 2x cap, ..., this design's cap).
Category: D-T heap_OOM 3/3 and D-C not heap_OOM -> yes; D-T 0/3 heap_OOM with all 'none' (vm_limit counts as none
for the category but is listed) and D-C not heap_OOM -> no - survives; 0/3 with >= 1 service_loss and the rest
none/service_loss/vm_limit -> no - service loss only; fewer than 3 valid D-T or no valid D-C -> incomplete;
anything else -> mixed / conditional.
"""
import json, os, re, sys

HEAP_B, DIRECT_B = '33285996544', '16642998272'


def rd(d, f):
    try:
        return open(os.path.join(d, f), errors='replace').read()
    except OSError:
        return None


def num_after(text, key):
    m = re.search(key + r'=([0-9.]+)', text or '')
    return float(m.group(1)) if m else None


def run(d):
    r = {'label': os.path.basename(os.path.normpath(d))}
    outcome = (rd(d, 'outcome') or '').strip()
    flags = rd(d, 'vm.flags') or ''
    r['outcome_line'] = outcome[:200]
    r['max_heap_b'] = (re.search(r'MaxHeapSize=(\d+)', flags) or [None, None])[1]
    r['max_direct_b'] = (re.search(r'MaxDirectMemorySize=(\d+)', flags) or [None, None])[1]
    oomx = rd(d, 'oom-excerpt.txt') or ''
    vml = rd(d, 'vmlimit.txt') or ''
    banner = rd(d, 'oom.banner'); death = rd(d, 'death')
    t_b = float(banner.split()[0]) if banner and banner.split() else None
    t_d = float(death.split()[0]) if death and death.split() else None
    gw = rd(d, 'gcwin.txt') or ''
    r['gc_full'] = num_after(gw, 'full_gcs')
    m = re.search(r'max60=(\d+)%', gw); r['stw_max60_pct'] = int(m.group(1)) if m else None
    m = re.search(r'longest>=90%win=(\d+)s', gw); r['stw90_longest_s'] = int(m.group(1)) if m else None
    try:
        r['gctrend'] = json.loads(rd(d, 'gctrend.txt') or 'null')
    except ValueError:
        r['gctrend'] = None
    thr = rd(d, 'threads.csv') or ''
    ip = [int(x) for x in re.findall(r'in_parse_prepare=(\d+)', thr)]
    r['in_parse_max'] = max(ip) if ip else None
    hs = rd(d, 'histsum.csv') or ''
    tok = re.findall(r'^hist,(\w+),\d+,el=(\d+),.*?org\.antlr\.runtime\.CommonToken=(\d+)/(\d+)', hs, re.M)
    r['histograms'] = [{'tag': t, 'el': int(e), 'CommonToken_n': int(n), 'CommonToken_b': int(b)} for t, e, n, b in tok]
    r['vm_limit_seen'] = bool(vml.strip())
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
    elif r['stw90_longest_s'] is not None and r['stw90_longest_s'] >= 60:
        ep = 'service_loss'
    else:
        ep = 'none'
    r['endpoint'] = ep
    r['t_endpoint_s'] = t_b if t_b is not None else t_d
    for mk in (600, 1200, 1800, 2400):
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
