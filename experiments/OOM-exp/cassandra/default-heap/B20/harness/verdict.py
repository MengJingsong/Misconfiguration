#!/usr/bin/env python3
"""A11 B20 endpoint and category mapping (frozen with DESIGN §6).
  verdict.py run <run dir>                      -> JSON: endpoint, seconds, holder, flags
  verdict.py category <D-T dir> <D-T dir> <D-T dir> <D-C dir>   -> JSON: per-run endpoints + category
Per run (first rule that applies):
  INVALID      no result.txt/outcome; outcome START_FAILED or BUDGET_MISMATCH; budget line not OK; trigger rc != 0;
               a compaction of ks.t active at the trigger
  heap_OOM     first OutOfMemoryError line is 'java.lang.OutOfMemoryError: Java heap space'
  vm_limit     first OutOfMemoryError line is 'Requested array size exceeds VM limit' (recorded, never counted as a heap OOM)
  OOM_other    any other first OutOfMemoryError line (kind recorded)
  dead_other   the JVM died without an OutOfMemoryError line
  service_loss alive at the end (cap or build complete) and gcwin.py 'service_loss(all STW)=MET'
  completed    'Index build of t_ck complete' (build finished; no service loss)
  none         alive at the cap, no service loss
Holder (heap_OOM only): confirmed if the dump's A11 byte[R] arrays x R >= 0.6 x H, else (no parsed dump) if the last
class histogram's byte[] bytes >= 0.6 x H; 'not_confirmed' otherwise; 'NA' if neither exists. H = 33,285,996,544 B.
A heap_OOM counts toward the category unless its holder is 'not_confirmed'.
Category: D-T heap_OOM (counted) 3/3 and D-C not an OOM -> 'yes'; D-T 0/3 OOM of any kind and >= 1 service_loss ->
'no – service loss only'; D-T 0/3 OOM, no service loss -> 'no – survives'; any other valid set -> 'mixed / conditional';
fewer than 3 valid D-T or no valid D-C -> 'incomplete'."""
import json, os, re, sys
H = 33285996544; R = 7340032
def rd_file(d, n):
    p = os.path.join(d, n)
    return open(p, errors='replace').read() if os.path.exists(p) else None
def run(d):
    o = {'run': os.path.basename(d.rstrip('/'))}
    res = rd_file(d, 'result.txt')
    if not res or not re.search(r'^outcome=', res, re.M):
        o.update(endpoint='INVALID', why='no result/outcome'); return o
    kv = dict(re.findall(r'^(\w+)=(\S+)', res, re.M))
    out = kv['outcome']; o['outcome'] = out
    o['seconds'] = float(kv['endpoint_seconds']) if 'endpoint_seconds' in kv else None
    gw = rd_file(d, 'gcwin.txt') or ''
    o['service_loss_window'] = 'service_loss(all STW)=MET' in gw
    m = re.search(r'max60=(\d+)%', gw); o['max60_pct'] = int(m.group(1)) if m else None
    m = re.search(r'longest>=90%win=(\d+)s', gw); o['longest90_s'] = int(m.group(1)) if m else None
    if out in ('START_FAILED', 'BUDGET_MISMATCH'):
        o.update(endpoint='INVALID', why=out); return o
    if kv.get('budget') != 'OK':
        o.update(endpoint='INVALID', why='budget not OK'); return o
    m = re.search(r'^trigger: .*rc=(\d+)', res, re.M)
    if not m or m.group(1) != '0':
        o.update(endpoint='INVALID', why='trigger rc not 0'); return o
    m = re.search(r'^pre_compactionstats: .* active=(\d+)', res, re.M)
    if not m or int(m.group(1)) != 0:
        o.update(endpoint='INVALID', why='compaction active at trigger or not checked'); return o
    m = re.search(r'^first_oom: .*?(java\.lang\.OutOfMemoryError: ?(.*))$', res, re.M)
    if m:
        kind = m.group(2).strip()
        o['oom_line'] = m.group(1).strip()
        if kind.startswith('Java heap space'): o['endpoint'] = 'heap_OOM'
        elif 'Requested array size exceeds VM limit' in kind: o['endpoint'] = 'vm_limit'
        else: o['endpoint'] = 'OOM_other'; o['oom_kind'] = kind
    elif out == 'OOM':
        o.update(endpoint='INVALID', why='outcome OOM without first_oom line'); return o
    elif out == 'DIED':
        o['endpoint'] = 'dead_other'
    elif o['service_loss_window']:
        o['endpoint'] = 'service_loss'
    elif out == 'COMPLETED':
        o['endpoint'] = 'completed'
    elif out == 'TIMEOUT':
        o['endpoint'] = 'none'
    else:
        o.update(endpoint='INVALID', why='unknown outcome ' + out); return o
    m = re.search(r'^useful_ck1: .*"rows": \[\["(\d+)"\]\]', res, re.M)
    if m: o['useful_ck1'] = int(m.group(1))
    m = re.search(r'^trace: .*Calculated page size (\d+)', res, re.M)
    if m: o['K_trace'] = int(m.group(1))
    if o['endpoint'] == 'heap_OOM':
        hh = rd_file(d, 'hprofhist.txt'); ch = rd_file(d, 'classhisto-last.txt')
        m = re.search(r'^A11 byte\[(\d+)\]: (\d+) arrays', hh or '', re.M)
        if m:
            n = int(m.group(2)); o['holder_arrays'] = n; o['holder_source'] = 'hprof'
            o['holder'] = 'confirmed' if n * int(m.group(1)) >= 0.6 * H else 'not_confirmed'
        else:
            m = re.search(r'byte\[\]_MiB=(\d+)', ch or '')
            if m:
                o['holder_source'] = 'classhisto'; o['holder_byte_MiB'] = int(m.group(1))
                o['holder'] = 'confirmed' if int(m.group(1)) * 2**20 >= 0.6 * H else 'not_confirmed'
            else:
                o['holder'] = 'NA'
    return o
def category(dts, dc):
    T = [run(d) for d in dts]; C = run(dc)
    valid = [t for t in T if t['endpoint'] != 'INVALID']
    if len(valid) < 3 or C['endpoint'] == 'INVALID':
        cat = 'incomplete'
    else:
        heap = sum(1 for t in T if t['endpoint'] == 'heap_OOM' and t.get('holder') != 'not_confirmed')
        anyoom = sum(1 for t in T if t['endpoint'] in ('heap_OOM', 'OOM_other'))
        c_oom = C['endpoint'] in ('heap_OOM', 'OOM_other')
        if heap == 3 and not c_oom: cat = 'yes'
        elif anyoom == 0 and any(t['endpoint'] == 'service_loss' for t in T): cat = 'no – service loss only'
        elif anyoom == 0 and all(t['endpoint'] in ('none', 'completed', 'vm_limit') for t in T): cat = 'no – survives'
        else: cat = 'mixed / conditional'
    return {'D-T': T, 'D-C': C, 'category': cat}
if __name__ == '__main__':
    if sys.argv[1] == 'run': print(json.dumps(run(sys.argv[2]), ensure_ascii=False))
    else: print(json.dumps(category(sys.argv[2:5], sys.argv[5]), ensure_ascii=False, indent=1))
