#!/usr/bin/env python3
"""R22 A17 per-run endpoint and category (frozen with DESIGN.md §6). New for A17; reads only raw run files plus the
analysis JSON that stage 2's analyze.py (unchanged) writes for the same run.
  verdict.py run <run dir> <arm T|C> <analysis.json>   -> one JSON object (endpoint, validity, readings)
  verdict.py category <verdict.json> ...               -> {"category": ..., "dt": n/N, ...}
Endpoint per run (first rule that applies):
  INVALID  : DONE missing or one of budget/nostart/fillfail/resources/othernode/busy; VM.flags not MaxHeapSize
             33285996544 and MaxDirectMemorySize 16642998272; fill reported an error or a switch; arm T: entry check at
             W+40 not (active >= 30 and pending >= 100); arm T: an r22.rt flush with Reason MEMTABLE_LIMIT (K0 wrong)
  heap_OOM : 'java.lang.OutOfMemoryError: Java heap space' in stdout.txt/system.log and the node dead (DONE alive=0)
  OOM_other: another OutOfMemoryError banner and the node dead
  hung     : the run's hung rule fired
  dead_other: node dead, no OOM banner
  protective_flush: alive, no OOM, an r22.rt flush with Reason COMMITLOG_DIRTY during W (T stops 60 s later)
  service_loss: alive, no OOM, STW share >= 0.90 over some 60 s window of W (protocol default criterion)
  none     : alive at the run's cap (wmax) or at a storage stop (recorded)
OOM time = 'dump file appeared at W+s' (driver.log, 1 s polling) else the start of the LAST >= 10 s GC-log gap (analyze.py; the heap dump is a safepoint at the end)."""
import json, re, sys, os

WANT_HEAP, WANT_DIRECT = 33285996544, 16642998272
BAD_DONE = ('budget', 'nostart', 'fillfail', 'resources', 'othernode', 'busy')


def rd(p):
    try:
        return open(p, errors='replace').read()
    except Exception:
        return None


def run(d, arm, ajson):
    L = os.path.join(d, 'logs')
    out = {'run': os.path.basename(d.rstrip('/')), 'arm': arm, 'invalid': []}
    try:
        a = json.load(open(ajson))
    except Exception:
        a = {}
        out['invalid'].append('no analysis json')
    done = rd(os.path.join(d, 'DONE'))
    if done is None:
        out['invalid'].append('no DONE')
        done = ''
    done = done.strip()
    out['done'] = done
    if done.split(' ')[0] in BAD_DONE:
        out['invalid'].append('DONE=' + done)
    vf = rd(os.path.join(L, 'vmflags.txt')) or ''
    mh = re.search(r'MaxHeapSize=(\d+)', vf)
    md = re.search(r'MaxDirectMemorySize=(\d+)', vf)
    out['MaxHeapSize'] = int(mh.group(1)) if mh else None
    out['MaxDirectMemorySize'] = int(md.group(1)) if md else None
    if out['MaxHeapSize'] != WANT_HEAP or out['MaxDirectMemorySize'] != WANT_DIRECT:
        out['invalid'].append('budget flags %s/%s' % (out['MaxHeapSize'], out['MaxDirectMemorySize']))
    try:
        f = json.load(open(os.path.join(L, 'fill.json')))
        out['fill'] = {k: f.get(k) for k in ('tombstones', 'partitions', 'K_after', 'K_per_tombstone', 'switch', 'seconds')}
        if f.get('error') or f.get('switch'):
            out['invalid'].append('fill error/switch')
    except Exception:
        out['invalid'].append('no fill.json')
    drv = rd(os.path.join(L, 'driver.log')) or ''
    m = re.search(r'entry check W\+40: active=(-?\d*) pending=(-?\d*)', drv)
    out['entry'] = [int(m.group(1)) if m and m.group(1) not in ('', '-') else None, int(m.group(2)) if m and m.group(2) not in ('', '-') else None]
    if arm == 'T' and not (out['entry'][0] is not None and out['entry'][1] is not None and out['entry'][0] >= 30 and out['entry'][1] >= 100):
        out['invalid'].append('no thrash entry %s' % out['entry'])
    fl = rd(os.path.join(L, 'flushes.txt')) or ''
    rt = re.findall(r'flush of r22\.rt, Reason: (\w+)', fl)
    out['rt_flush_reasons'] = rt
    if arm == 'T' and 'MEMTABLE_LIMIT' in rt:
        out['invalid'].append('r22.rt MEMTABLE_LIMIT flush')
    m = re.search(r'dump file appeared at W\+(\d+)', drv)
    dump_at = int(m.group(1)) if m else None
    so = (rd(os.path.join(L, 'stdout.txt')) or '') + (rd(os.path.join(L, 'system.log')) or '')
    heap_oom = 'java.lang.OutOfMemoryError: Java heap space' in so
    other_oom = bool(re.search(r'java\.lang\.OutOfMemoryError: (?!Java heap space)\S', so))
    alive = re.search(r'alive=(\d)', done)
    alive = int(alive.group(1)) if alive else None
    out['alive'] = alive
    stw = (a.get('gc_W') or {}).get('stw_frac_max60')
    out['stw_frac_max60'] = stw
    why = re.search(r'why=(.*?) switch_at=', done)
    out['stop'] = why.group(1) if why else None
    if out['invalid']:
        ep = 'INVALID'
    elif heap_oom and alive == 0:
        ep = 'heap_OOM'
    elif other_oom and alive == 0:
        ep = 'OOM_other'
    elif out['stop'] == 'hung':
        ep = 'hung'
    elif alive == 0:
        ep = 'dead_other'
    elif 'COMMITLOG_DIRTY' in rt:
        ep = 'protective_flush'
    elif stw is not None and stw >= 0.90:
        ep = 'service_loss'
    else:
        ep = 'none'
    out['endpoint'] = ep
    gaps = a.get('gc_gap_ge10s') or []
    out['oom_at_W_s'] = dump_at if ep in ('heap_OOM', 'OOM_other') and dump_at is not None else (gaps[-1]['at_W_s'] if ep in ('heap_OOM', 'OOM_other') and gaps else None)
    out['oom_time_source'] = ('dump file' if dump_at is not None else ('gc gap' if gaps else None)) if ep in ('heap_OOM', 'OOM_other') else None
    p = a.get('poll_W') or {}
    b = a.get('backlog') or {}
    g = a.get('gc_W') or {}
    out['readings'] = {'W_s': a.get('W_s'), 'mu_h_per_s': p.get('mu_h_per_s'), 'blob_applied_per_s': p.get('blob_applied_per_s'),
                       'active_mean_after_W30': p.get('after_W30_active_mean'), 'cl_max_MiB': p.get('cl_size_max_MiB'),
                       'poll_last_sample_s': p.get('last_sample_s'), 'backlog_peak': b.get('blob_peak'),
                       'backlog_slope_first180_MiB_s': b.get('blob_slope_first180_regions_MiB_s'),
                       'backlog_at_60s_steps': b.get('blob_at_60s_steps'), 'full_after_MiB_last5': g.get('full_after_MiB_last5'),
                       'gc_after_max_MiB': g.get('after_max_MiB'), 'humongous_regions_max': a.get('humongous_regions_max'),
                       'stw_frac_W': g.get('stw_frac_W'), 'rssanon_max_MiB': a.get('rssanon_max_MiB'), 'issued_W': a.get('issued_W')}
    return out


def category(vs):
    dt = [v for v in vs if v['arm'] == 'T' and v['endpoint'] != 'INVALID']
    dc = [v for v in vs if v['arm'] == 'C' and v['endpoint'] != 'INVALID']
    n = sum(1 for v in dt if v['endpoint'] == 'heap_OOM')
    c_oom = sum(1 for v in dc if v['endpoint'] in ('heap_OOM', 'OOM_other'))
    sl = sum(1 for v in dt if v['endpoint'] == 'service_loss')
    if len(dt) < 3 or len(dc) < 1:
        cat = 'incomplete'
    elif n == len(dt) and c_oom == 0:
        cat = 'yes'
    elif n == 0 and c_oom == 0 and sl == 0 and all(v['endpoint'] in ('none', 'protective_flush') for v in dt):
        cat = 'no – survives'
    elif n == 0 and c_oom == 0 and sl > 0 and all(v['endpoint'] in ('none', 'protective_flush', 'service_loss') for v in dt):
        cat = 'no – service loss only'
    else:
        cat = 'mixed / conditional'
    return {'category': cat, 'dt': '%d/%d heap_OOM' % (n, len(dt)), 'dt_endpoints': [v['endpoint'] for v in dt],
            'dc': [v['endpoint'] for v in dc], 'dc_oom': c_oom}


if __name__ == '__main__':
    if sys.argv[1] == 'run':
        print(json.dumps(run(sys.argv[2], sys.argv[3], sys.argv[4]), ensure_ascii=False))
    else:
        print(json.dumps(category([json.load(open(p)) for p in sys.argv[2:]]), ensure_ascii=False))
