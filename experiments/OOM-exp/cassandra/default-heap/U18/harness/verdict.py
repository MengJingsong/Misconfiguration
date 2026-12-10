#!/usr/bin/env python3
"""A17 U18 (new, 2026-12-10): endpoint of one run and the A11 category of the series (DESIGN section 6).

  verdict.py run <run dir>        -> one JSON line: endpoint, reason, timings, budget, S-checks, probe
  verdict.py category <runs dir>  -> one JSON line: D-T n/3, D-C, category

Run endpoint (first rule that applies):
  INVALID       driver.txt has no 'END' line or 'END INVALID ...'; VM.flags not MaxHeapSize=33285996544 and
                MaxDirectMemorySize=16642998272; result.txt has no 'S_ok=1' (S1/S2 failed); fewer payload frames
                (client.log 'SENT ... kind=<K>' with id > 3) than conns
  heap_OOM      stdout.log has a 'java.lang.OutOfMemoryError: Java heap space' line (not the option echo) and the
                daemon died during the hold (result.txt t_death) with exit 137
  heap_OOM_nokill  that banner, but the daemon alive at the hold end or exit != 137 (counted as heap OOM, labelled)
  OOM_vmlimit   only 'Requested array size exceeds VM limit' banners (owner ruling 2026-12-10: NOT a heap OOM)
  OOM_other     another OutOfMemoryError banner
  dead_other    daemon died during the hold without an OutOfMemoryError banner
  service_loss  alive at the hold end and probe success after t_send < 90 % (incl. a full heap in continuous GC)
  none          alive at the hold end and probe success after t_send >= 90 %
Category: yes = D-T heap OOM (heap_OOM or heap_OOM_nokill) 3/3 and D-C valid, not heap OOM;
  no – survives = D-T 0/3 heap OOM, all D-T none, D-C valid and not heap OOM;
  no – service loss only = D-T 0/3, >= 1 service_loss, the rest none, D-C valid and not heap OOM;
  mixed / conditional = any other combination of 3 valid D-T and a valid D-C; incomplete = fewer than 3 valid D-T or no
  valid D-C. Runs: D-T-1..3, D-C-1 (folder names).
"""
import json, os, re, sys

WANT_HEAP, WANT_DIRECT = 33285996544, 16642998272
HEAP_OOM = ('heap_OOM', 'heap_OOM_nokill')


def rd(R, n):
    try:
        return open(os.path.join(R, n), errors='replace').read()
    except OSError:
        return ''


def run(R):
    drv, res, out, fl, cl, pr = (rd(R, n) for n in ('driver.txt', 'result.txt', 'stdout.log', 'vm-flags.txt',
                                                      'client.log', 'probe.csv'))
    r = {'run': os.path.basename(os.path.normpath(R))}
    m = re.search(r'kind=(\S+) conns=(\d+)', res)
    kind, conns = (m.group(1), int(m.group(2))) if m else (None, None)
    r.update(kind=kind, conns=conns)
    mh = re.search(r'MaxHeapSize=(\d+)', fl); md = re.search(r'MaxDirectMemorySize=(\d+)', fl)
    r['MaxHeapSize'] = int(mh.group(1)) if mh else None
    r['MaxDirectMemorySize'] = int(md.group(1)) if md else None
    lines = [l.strip() for l in out.splitlines()]
    oom = [l for l in lines if re.search(r'java\.lang\.OutOfMemoryError: ', l) and 'OnOutOfMemoryError' not in l
           and 'JVM Arguments' not in l]
    heap = any('java.lang.OutOfMemoryError: Java heap space' in l for l in oom)
    vml = any('Requested array size exceeds VM limit' in l for l in oom)
    other = [l for l in oom if 'Java heap space' not in l and 'Requested array size exceeds VM limit' not in l]
    r['oom_banners'] = sorted(set(oom))[:5]; r['vm_limit_seen'] = vml
    mt = re.search(r't_send=(\d+) t_death=(\d+) dt_ms=(\d+)', res)
    alive = 'alive_60s' in res
    r['dt_ms'] = int(mt.group(3)) if mt else None
    mx = re.search(r'exit=(\d+)', rd(R, 'exit.txt')); r['exit'] = int(mx.group(1)) if mx else None
    payload = len([l for l in cl.splitlines() if kind and re.search(r'SENT conn=\d+ kind=%s id=(\d+)' % re.escape(kind), l)
                   and int(re.search(r'id=(\d+)', l).group(1)) > 3])
    r['payload_frames'] = payload
    ok = after = 0; ts = re.search(r't_send=(\d+)', res); t = int(ts.group(1)) if ts else None
    for l in pr.splitlines()[1:]:
        f = l.split(',')
        if len(f) < 3 or not f[0].isdigit() or t is None:
            continue
        if int(f[0]) >= t:
            after += 1; ok += f[2] == 'ok'
    r['probe_after'] = '%d/%d' % (ok, after)
    why = None
    if not re.search(r'^\d+ \S+ END\s*$', drv, re.M):
        why = 'driver END missing or INVALID'
    elif r['MaxHeapSize'] != WANT_HEAP or r['MaxDirectMemorySize'] != WANT_DIRECT:
        why = 'budget %s/%s' % (r['MaxHeapSize'], r['MaxDirectMemorySize'])
    elif 'S_ok=1' not in res:
        why = 'S1/S2 failed'
    elif conns is None or payload < conns:
        why = 'payload frames %s < conns %s' % (payload, conns)
    if why:
        r.update(endpoint='INVALID', reason=why); return r
    died = mt is not None
    if heap:
        r['endpoint'] = 'heap_OOM' if died and r['exit'] == 137 else 'heap_OOM_nokill'
    elif vml:
        r['endpoint'] = 'OOM_vmlimit'
    elif other:
        r['endpoint'] = 'OOM_other'
    elif died:
        r['endpoint'] = 'dead_other'
    elif alive:
        r['endpoint'] = 'service_loss' if after and ok < 0.9 * after else ('none' if after else 'INVALID')
        if not after:
            r['reason'] = 'no probe sample after t_send'
    else:
        r.update(endpoint='INVALID', reason='neither death nor alive_60s in result.txt')
    return r


def category(D):
    rs = {n: run(os.path.join(D, n)) for n in ('D-T-1', 'D-T-2', 'D-T-3', 'D-C-1') if os.path.isdir(os.path.join(D, n))}
    dt = [rs[n] for n in ('D-T-1', 'D-T-2', 'D-T-3') if n in rs and rs[n]['endpoint'] != 'INVALID']
    dc = rs.get('D-C-1') if 'D-C-1' in rs and rs['D-C-1']['endpoint'] != 'INVALID' else None
    n = sum(x['endpoint'] in HEAP_OOM for x in dt)
    out = {'dt': '%d/%d heap OOM' % (n, len(dt)), 'dt_endpoints': [x['endpoint'] for x in dt],
           'dc': dc['endpoint'] if dc else None}
    if len(dt) < 3 or dc is None:
        cat = 'incomplete'
    elif dc['endpoint'] in HEAP_OOM:
        cat = 'mixed / conditional'
    elif n == 3:
        cat = 'yes'
    elif n == 0 and all(x['endpoint'] == 'none' for x in dt):
        cat = 'no – survives'
    elif n == 0 and all(x['endpoint'] in ('none', 'service_loss') for x in dt):
        cat = 'no – service loss only'
    else:
        cat = 'mixed / conditional'
    out['category'] = cat
    return out


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('run', 'category'):
        sys.exit(__doc__)
    print(json.dumps(run(sys.argv[2]) if sys.argv[1] == 'run' else category(sys.argv[2]), ensure_ascii=False))
