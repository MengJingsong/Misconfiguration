#!/usr/bin/env python3
"""A17 R20 (new, 2026-12-10): endpoint of one run and the A11 category of the series (DESIGN section 6).

  verdict.py run <run dir>        -> JSON: endpoint, OOM time offsets, wave, OOM banner lines, budget, STW, reason
  verdict.py category <runs dir>  -> JSON: D-T n/3, D-C, category

Endpoint of a run (first rule that applies):
  INVALID       driver has no 'END' line, or 'END INVALID <why>'; VM.flags not MaxHeapSize=33285996544 and
                MaxDirectMemorySize=16642998272; trigger.txt without load_start; a wave-2 pre-send error; the load
                ended before the wave-1 trigger was sent while the node was alive (no endpoint reached)
  heap_OOM      a 'java.lang.OutOfMemoryError: Java heap space' line in stdout.txt and the daemon gone
  OOM_vmlimit   only 'Requested array size exceeds VM limit' banners (owner ruling 2026-12-10: NOT a heap OOM)
  OOM_other     another OutOfMemoryError banner (direct buffer, native thread, metaspace ...)
  dead_other    daemon gone without an OutOfMemoryError banner
  service_loss  alive at the hold end, max 60-s STW share (stw.py, client interval) >= 90 %
  none          alive at the hold end, STW share below 90 %
OOM time = the driver's first 'OOM line seen' (1-s polling). wave = pre-trigger | wave1 | wave2 by OOM time vs t_trig1
and t_trig2 from trigger.txt.

Category (series; D-T = runs D-T-1..3, D-C = D-C-1):
  yes                       D-T heap_OOM 3/3 and D-C valid, not heap_OOM
  no – survives             D-T heap_OOM 0/3, every D-T none, D-C valid, not heap_OOM
  no – service loss only    D-T heap_OOM 0/3, >= 1 D-T service_loss, the rest none/service_loss, D-C valid, not heap_OOM
  mixed / conditional       any other combination of 3 valid D-T and a valid D-C (incl. D-T 1-2/3, D-C heap_OOM,
                            OOM_vmlimit / OOM_other / dead_other in D-T)
  incomplete                fewer than 3 valid D-T or no valid D-C
"""
import datetime as dt, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WANT_HEAP, WANT_DIRECT = 33285996544, 16642998272


def rd(R, n):
    try:
        return open(os.path.join(R, n), errors='replace').read()
    except OSError:
        return ''


def drv_time(drv, pat):
    m = re.search(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+)([+-]\d{4}) ' + pat, drv)
    if not m:
        return None
    z = m.group(2)
    return dt.datetime.fromisoformat(m.group(1) + z[:3] + ':' + z[3:]).timestamp()


def run(R):
    drv = rd(R, 'driver.txt'); out = rd(R, 'stdout.txt'); tt = rd(R, 'trigger.txt'); fl = rd(R, 'vm-flags.txt')
    res = {'run': os.path.basename(os.path.normpath(R))}
    m = re.search(r' arm=(\S+) N=(\d+) k=(\d+) .* k2=(\d+)', drv)
    if m:
        res.update(arm=m.group(1), N=int(m.group(2)), k1=int(m.group(3)), k2=int(m.group(4)))
    mh = re.search(r'MaxHeapSize=(\d+)', fl); md = re.search(r'MaxDirectMemorySize=(\d+)', fl)
    res['MaxHeapSize'] = int(mh.group(1)) if mh else None
    res['MaxDirectMemorySize'] = int(md.group(1)) if md else None
    banners = [l.strip() for l in out.splitlines() if 'java.lang.OutOfMemoryError' in l and not l.lstrip().startswith('#')]
    res['oom_banners'] = banners[:5]
    res['vm_limit_seen'] = any('Requested array size exceeds VM limit' in b for b in banners)
    def ms(p):
        mm = re.search(p, tt, re.M); return int(mm.group(1)) / 1000 if mm else None
    t_load = ms(r'^load_start (\d+)'); t1 = ms(r'^t_trig (\d{10,})'); t2 = ms(r'^t_trig2 (\d{10,})')
    t_oom = drv_time(drv, 'OOM line seen')
    res['t_trig1'] = round(t1 - t_load, 1) if (t1 and t_load) else None
    res['t_trig2'] = round(t2 - t_load, 1) if (t2 and t_load) else None
    res['t_oom'] = round(t_oom - t_load, 1) if (t_oom and t_load) else None
    res['t_oom_minus_trig1'] = round(t_oom - t1, 1) if (t_oom and t1) else None
    res['t_oom_minus_trig2'] = round(t_oom - t2, 1) if (t_oom and t2) else None
    res['wave'] = None
    if t_oom and t_load:
        res['wave'] = 'pre-trigger' if (t1 is None or t_oom < t1) else ('wave2' if (t2 and t_oom >= t2) else 'wave1')
    gone = ('daemon gone' in drv) or ('END daemon-exit' in drv)
    alive_end = 'client ended; daemon alive' in drv
    st = ''
    if os.path.exists(os.path.join(R, 'driver.txt')) and ('baseline done' in drv):
        try:
            st = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'stw.py'), R], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, universal_newlines=True, timeout=600).stdout.strip()
        except Exception as e:
            st = 'stw error %s' % e
    ms_ = re.search(r'max 60-s STW share (\d+)%', st)
    res['stw_max_60s_pct'] = int(ms_.group(1)) if ms_ else None
    res['stw'] = st[:300]
    oome = rd(R, 'oome-thread.txt').splitlines()
    res['oome_thread_top'] = [l.strip() for l in oome if l.strip().startswith('at ')][:6]

    def done(ep, why=''):
        res['endpoint'] = ep
        if why: res['reason'] = why
        return res
    mend = re.search(r' END (.*)', drv)
    if not mend:
        return done('INVALID', 'no END line in driver.txt')
    if mend.group(1).startswith('INVALID'):
        return done('INVALID', mend.group(1))
    if res['MaxHeapSize'] != WANT_HEAP or res['MaxDirectMemorySize'] != WANT_DIRECT:
        return done('INVALID', 'budget %s / %s' % (res['MaxHeapSize'], res['MaxDirectMemorySize']))
    if t_load is None:
        return done('INVALID', 'no load_start in trigger.txt')
    if 'presend_error' in tt:
        return done('INVALID', 'wave-2 pre-send error')
    if banners:
        if any('Java heap space' in b for b in banners):
            return done('heap_OOM' if gone else 'INVALID', '' if gone else 'heap OOM banner but daemon not gone')
        if all('Requested array size exceeds VM limit' in b for b in banners):
            return done('OOM_vmlimit', 'VM-limit error: recorded, not counted as a heap OOM (owner ruling 2026-12-10)')
        return done('OOM_other', banners[0][:160])
    if gone:
        return done('dead_other', 'daemon gone without an OutOfMemoryError banner')
    if res.get('k1', 0) and '# trigger not sent' in tt:
        return done('INVALID', 'load connections ended before the wave-1 trigger, node alive')
    if not alive_end:
        return done('INVALID', 'neither hold end nor daemon exit recorded')
    if res['stw_max_60s_pct'] is not None and res['stw_max_60s_pct'] >= 90:
        return done('service_loss')
    return done('none')


def category(D):
    out = {}
    for rid in ('D-T-1', 'D-T-2', 'D-T-3', 'D-C-1'):
        p = os.path.join(D, rid)
        if os.path.isdir(p):
            out[rid] = run(p)['endpoint']
    dt_ = [out.get(r) for r in ('D-T-1', 'D-T-2', 'D-T-3')]
    dc = out.get('D-C-1')
    valid_t = [e for e in dt_ if e and e != 'INVALID']
    n_oom = sum(e == 'heap_OOM' for e in valid_t)
    res = {'runs': out, 'dt_heap_oom': '%d/%d' % (n_oom, len(valid_t)), 'dc': dc}
    if len(valid_t) < 3 or not dc or dc == 'INVALID':
        res['category'] = 'incomplete'
    elif dc == 'heap_OOM':
        res['category'] = 'mixed / conditional'
    elif n_oom == 3:
        res['category'] = 'yes'
    elif n_oom == 0 and all(e == 'none' for e in valid_t):
        res['category'] = 'no – survives'
    elif n_oom == 0 and all(e in ('none', 'service_loss') for e in valid_t):
        res['category'] = 'no – service loss only'
    else:
        res['category'] = 'mixed / conditional'
    return res


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'run':
        print(json.dumps(run(sys.argv[2]), indent=1, ensure_ascii=False))
    elif len(sys.argv) == 3 and sys.argv[1] == 'category':
        print(json.dumps(category(sys.argv[2]), indent=1, ensure_ascii=False))
    else:
        sys.exit(__doc__)
