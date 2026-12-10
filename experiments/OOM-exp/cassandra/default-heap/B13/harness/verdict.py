#!/usr/bin/env python3
"""A17 B13 verdict.py <runs_dir> [--expect-heap MiB] [--expect-direct MiB]
Applies DESIGN.md section 7 mechanically to <runs_dir>/DT-1..3 and DC-1 (each with readings.json from b13peaks.py and
V-flags.txt). Prints one JSON object: per-run result, D-T n/3, D-C, category.

Per run (criterion that cannot be read -> NA):
  budget_ok : V-flags MaxHeapSize == expect-heap MiB and MaxDirectMemorySize == expect-direct MiB (default 31744 / 15872)
  load_ok   : readings sent_total > 0 and responses_produced is a number
  class     : readings class
  endpoint  : class in {NIO-NET, NIO-OTHER(counts)}      -> 'OOM'
              class == NONE                              -> 'NONE'
              any other class (NETTY, HEAP, KILL, NIO-OTHER(competing), OOM-OTHER) -> 'COMPETING:<class>'
  service_loss (NONE runs only): probe ok share after LOAD_START < 0.90 (probe_before counts, no OOM) -> True
  run result: INVALID if budget_ok or load_ok is False/NA or class missing; else the endpoint value.
Arm and category:
  D-T counted = valid DT runs; n = OOM count.
  yes                     : 3 valid DT runs, 3/3 OOM, and DC-1 valid and NONE
  no - survives           : 3 valid DT runs, 0/3 OOM, none COMPETING, none with service loss
  no - service loss only  : 3 valid DT runs, 0/3 OOM, none COMPETING, >= 1 with service loss
  mixed / conditional     : anything else (1-2/3, a COMPETING run, DC reaches the endpoint, an INVALID run)
"""
import json, os, re, sys

args = sys.argv[1:]
if not args:
    sys.exit('usage: verdict.py <runs_dir> [--expect-heap MiB] [--expect-direct MiB]')
runs = args[0]
eh = int(args[args.index('--expect-heap') + 1]) if '--expect-heap' in args else 31744
ed = int(args[args.index('--expect-direct') + 1]) if '--expect-direct' in args else 15872
MiB = 1048576


def read(p):
    try:
        return open(p, errors='replace').read()
    except OSError:
        return None


def one(name):
    d = os.path.join(runs, name)
    r = {'run': name}
    rj = read(os.path.join(d, 'readings.json'))
    try:
        rd = json.loads(rj) if rj else None
    except ValueError:
        rd = None
    fl = read(os.path.join(d, 'V-flags.txt')) or ''
    mh = re.search(r'MaxHeapSize=(\d+)', fl); md = re.search(r'MaxDirectMemorySize=(\d+)', fl)
    r['heap_MiB'] = int(mh.group(1)) // MiB if mh else None
    r['direct_MiB'] = int(md.group(1)) // MiB if md else None
    r['budget_ok'] = None if (mh is None or md is None) else (r['heap_MiB'] == eh and r['direct_MiB'] == ed)
    if not isinstance(rd, dict):
        r['load_ok'] = None; r['class'] = None
    else:
        st = rd.get('sent_total'); rp = rd.get('responses_produced')
        r['load_ok'] = None if st is None else (isinstance(st, (int, float)) and st > 0 and isinstance(rp, (int, float)))
        r['class'] = rd.get('class')
        for k in ('oom_at_s', 'U_F_peak_MiB', 'K_peak_MiB', 'overflow_peak_MiB', 'last_frac_of_D', 'responses_produced',
                  'sent_total', 'heap_peak_MiB', 'probe_before', 'probe_after', 'forced_heap_oom', 'first_oom_thread'):
            r[k] = rd.get(k)
    c = r['class']
    if c in ('NIO-NET', 'NIO-OTHER(counts)'):
        r['endpoint'] = 'OOM'
    elif c == 'NONE':
        r['endpoint'] = 'NONE'
    elif c:
        r['endpoint'] = 'COMPETING:' + c
    else:
        r['endpoint'] = None
    r['service_loss'] = None
    if r['endpoint'] == 'NONE' and isinstance(rd, dict):
        pb = rd.get('probe_before') or {}
        tot = sum(pb.values()) if isinstance(pb, dict) else 0
        r['service_loss'] = (pb.get('ok', 0) / tot < 0.90) if tot else None
    if r['budget_ok'] is not True or r['load_ok'] is not True or r['endpoint'] is None:
        r['result'] = 'INVALID'
    else:
        r['result'] = r['endpoint']
    return r


dt = [one(f'DT-{i}') for i in (1, 2, 3)]
dc = one('DC-1')
valid = [r for r in dt if r['result'] != 'INVALID']
n = sum(1 for r in valid if r['result'] == 'OOM')
comp = any(str(r['result']).startswith('COMPETING') for r in valid)
loss = any(r.get('service_loss') for r in valid)
if len(valid) == 3 and n == 3 and dc['result'] == 'NONE':
    cat = 'yes'
elif len(valid) == 3 and n == 0 and not comp and not loss:
    cat = 'no - survives'
elif len(valid) == 3 and n == 0 and not comp and loss:
    cat = 'no - service loss only'
else:
    cat = 'mixed / conditional'
print(json.dumps({'expect_heap_MiB': eh, 'expect_direct_MiB': ed, 'dt_valid': len(valid), 'dt_oom': n,
                  'dt': f'{n}/{len(valid)}', 'dc': dc['result'], 'category': cat, 'runs': dt + [dc]}, indent=1))
