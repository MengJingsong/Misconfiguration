#!/usr/bin/env python3
"""A17 B30 verdict (DESIGN.md §6-§7; written 2026-12-10 before the first run; applied mechanically).
Usage: python3 -I verdict.py <runs-root> [DT-1 DT-2 DT-3 DC-1]  -> JSON on stdout.
Per run folder (written by run.sh/post.sh): result.txt, vm-flags.txt, launch-env.txt, stdout.log (or stdout-oom.txt),
exit.txt, probe.csv, oome-thread.txt (D-T with dump), client.log.
Endpoint rule (owner 2026-12-10): only `java.lang.OutOfMemoryError: Java heap space` counts as the heap OOM; a
`Requested array size exceeds VM limit` line is recorded (VMLIMIT) and never counted."""
import json, os, re, sys

HEAP_B, DIRECT_B = 33285996544, 16642998272          # 31,744 MiB / 15,872 MiB as cassandra-env.sh resolves them
HOLD_MS = 60000                                       # stage-2 hold after t_send (scaled cap, DESIGN.md §4)

def rd(p):
    try:
        return open(p, errors='replace').read()
    except OSError:
        return None

def run(R, name):
    o = {'run': name, 'valid': True, 'why': []}
    res = rd(os.path.join(R, 'result.txt'))
    if res is None or 'DONE' not in res:
        o['valid'] = False; o['why'].append('no complete result.txt')
        res = res or ''
    if 'class=invalid' in res:
        o['valid'] = False; o['why'].append('driver class=invalid (S1/S2 or preflight)')
    flags = rd(os.path.join(R, 'vm-flags.txt')) or ''
    mh = re.search(r'MaxHeapSize=(\d+)', flags); md = re.search(r'MaxDirectMemorySize=(\d+)', flags)
    o['max_heap_B'] = int(mh.group(1)) if mh else None
    o['max_direct_B'] = int(md.group(1)) if md else None
    o['g1'] = '+UseG1GC' in flags
    if o['max_heap_B'] != HEAP_B or o['max_direct_B'] != DIRECT_B or not o['g1']:
        o['valid'] = False; o['why'].append('budget not 31,744/15,872 MiB G1 in VM.flags')
    env = rd(os.path.join(R, 'launch-env.txt'))
    if env is None or re.search(r'^(MAX_HEAP_SIZE|HEAP_NEWSIZE)=', env, re.M):
        o['valid'] = False; o['why'].append('launch env missing or sets MAX_HEAP_SIZE/HEAP_NEWSIZE')
    ts = re.search(r't_send=(\d+)', res)
    o['t_send'] = int(ts.group(1)) if ts else None
    if o['t_send'] is None:
        o['valid'] = False; o['why'].append('no t_send (payload not sent)')
    m = re.search(r'conns=(\d+)', res); o['conns'] = int(m.group(1)) if m else None
    m = re.search(r'kind=(\S+)', res); o['kind'] = m.group(1) if m else None
    so = rd(os.path.join(R, 'stdout.log'))
    if so is None:
        so = rd(os.path.join(R, 'stdout-oom.txt')) or ''
    ooms = re.findall(r'java\.lang\.OutOfMemoryError: ([^\n]*)', so)
    o['oom_lines'] = [x.strip() for x in ooms][:5]
    first = ooms[0].strip() if ooms else None
    if first is None: ep = 'NONE'
    elif first.startswith('Java heap space'): ep = 'HEAP-OOM'
    elif first.startswith('Requested array size exceeds VM limit'): ep = 'VMLIMIT'
    else: ep = 'OTHER-OOM'
    ot = rd(os.path.join(R, 'oome-thread.txt'))
    if ot is None or 'OOME-initiating thread' not in ot: o['oom_site'] = 'NA'
    else: o['oom_site'] = 'ForwardingInfo' if 'ForwardingInfo' in ot else 'other'
    if ep == 'HEAP-OOM' and o['oom_site'] == 'other':
        ep = 'COMPETING-HEAP'
    o['endpoint'] = ep
    ex = rd(os.path.join(R, 'exit.txt')) or ''
    m = re.search(r'exit=(\d+)', ex); o['exit'] = int(m.group(1)) if m else None
    m = re.search(r'(?<![a-z_])dt_ms=(\d+)', res); o['t_death_ms'] = int(m.group(1)) if m else None
    m = re.search(r'banner_dt_ms=(\d+)', res); o['t_banner_ms'] = int(m.group(1)) if m else None
    o['killed'] = o['exit'] == 137 and o['t_death_ms'] is not None
    # probe after t_send, within the hold (service while the node is supposed to be up)
    ok = n = 0
    for line in (rd(os.path.join(R, 'probe.csv')) or '').splitlines()[1:]:
        p = line.split(',')
        if len(p) < 3 or not p[0].isdigit() or o['t_send'] is None: continue
        t = int(p[0])
        if o['t_send'] <= t < o['t_send'] + HOLD_MS:
            n += 1; ok += p[2].strip() == 'ok'
    o['probe_after_send'] = '%d/%d' % (ok, n)
    o['service_loss'] = (ok / n < 0.90) if (n and ep == 'NONE') else (None if ep == 'NONE' else False)
    if ep == 'NONE' and n == 0:
        o['valid'] = False; o['why'].append('no probe samples after t_send')
    return o

def main():
    root = sys.argv[1]
    names = sys.argv[2:] or ['DT-1', 'DT-2', 'DT-3', 'DC-1']
    runs = [run(os.path.join(root, n), n) for n in names]
    dt = [r for r in runs if r['run'].startswith('DT')]; dc = [r for r in runs if r['run'].startswith('DC')]
    vdt = [r for r in dt if r['valid']]
    nheap = sum(r['endpoint'] == 'HEAP-OOM' for r in vdt)
    other = [r for r in vdt if r['endpoint'] not in ('HEAP-OOM', 'NONE')]
    loss = [r for r in vdt if r['service_loss']]
    dc_ok = len(dc) == 1 and dc[0]['valid'] and dc[0]['endpoint'] == 'NONE'
    if len(vdt) == 3 and nheap == 3 and dc_ok:
        cat = 'yes'
    elif len(vdt) == 3 and nheap == 0 and not other and not loss:
        cat = 'no – survives'
    elif len(vdt) == 3 and nheap == 0 and not other and loss:
        cat = 'no – service loss only'
    else:
        cat = 'mixed / conditional'
    out = {'runs': runs, 'dt': '%d/%d heap OOM ("Java heap space")' % (nheap, len(dt)), 'dt_valid': len(vdt),
           'dt_vmlimit': sum(r['endpoint'] == 'VMLIMIT' for r in vdt),
           'dc': (dc[0]['endpoint'] + ('' if dc[0]['valid'] else ' (INVALID)')) if dc else 'not run',
           'category': cat}
    print(json.dumps(out, indent=1, ensure_ascii=False))

if __name__ == '__main__':
    main()
