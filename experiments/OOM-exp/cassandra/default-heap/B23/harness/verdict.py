#!/usr/bin/env python3
# B23 A17: per-run endpoint and the case category (DESIGN §6). Reads only raw run files.
#   verdict.py run <run dir> <arm T|C>        -> one JSON object (stdout)
#   verdict.py category <verdict.json>...      -> {"dt": "n/3 ...", "dc": ..., "category": ...}
# Endpoint (first rule that applies):
#   INVALID      DONE missing / not "alive=" (budget, nostart, busy, othernode, fail) / valid=0 / n1 VM.flags not
#                MaxHeapSize=33285996544 + MaxDirectMemorySize=16642998272 / T: n3 not DN before load / T: MaxHintsInProgress unread
#   heap_OOM     "java.lang.OutOfMemoryError: Java heap space" in n1 stdout.txt or system.log (dead or not: owner ruling B4G 2026-11-23)
#   OOM_other    another OutOfMemoryError banner on n1
#   hung         the hung rule fired
#   dead_other   n1 dead, no banner
#   storage_stop alive at the /dev/shm storage stop (not an endpoint)
#   service_loss alive, STW >= 90 % of some 60 s window after load start (GC log safepoint lines)
#   none         alive at the cap / stress done
# OOM time = "OOM banner in n1 stdout at L+s" (driver.log, 1 s polling); fallback: dump file first seen (dumpfile.log).
import sys, os, re, json, glob, datetime

WANT_HEAP, WANT_DIRECT = 33285996544, 16642998272

def rd(p):
    try: return open(p, errors='replace').read()
    except OSError: return None

def poll_rows(p):
    t = rd(p)
    if not t: return []
    L = t.split('\n'); h = L[0].split(); out = []
    for l in L[1:]:
        f = l.split()
        if len(f) == len(h) and f[0].isdigit():
            try: out.append(dict(zip(h, map(int, f))))
            except ValueError: pass
    return out

TS = re.compile(r'^\[(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})([+-]\d{4})\]')
STOP = re.compile(r'Total time for which application threads were stopped: ([0-9.]+) seconds')

def gc_stw(logdir, t0):
    """stopped intervals (end epoch, dur) from gc.log*; returns (max STW share over 60 s after t0, total stopped s after t0, n_full)"""
    ev = []; nfull = 0
    for f in glob.glob(os.path.join(logdir, 'gc.log*')):
        for l in open(f, errors='replace'):
            m = TS.match(l)
            if not m: continue
            if 'Pause Full' in l and 'ms' in l: nfull += 1
            s = STOP.search(l)
            if not s: continue
            dt = datetime.datetime.strptime(m.group(1) + m.group(2), '%Y-%m-%dT%H:%M:%S.%f%z')
            ev.append((dt.timestamp(), float(s.group(1))))
    if not ev: return None, None, nfull
    b = {}
    for end, d in ev:
        st = end - d
        if end <= t0: continue
        st = max(st, t0); x = st
        while x < end:
            sec = int(x); nx = min(end, sec + 1); b[sec] = b.get(sec, 0) + (nx - x); x = nx
    if not b: return 0.0, 0.0, nfull
    lo, hi = min(b), max(b); best = 0.0; win = 0.0
    for s in range(lo, hi + 1):
        win += b.get(s, 0)
        if s - 60 >= lo: win -= b.get(s - 60, 0)
        best = max(best, win / 60)
    return round(best, 3), round(sum(b.values()), 1), nfull

def run(d, arm):
    r = {'run': os.path.basename(d.rstrip('/')), 'arm': arm}
    done = rd(f'{d}/DONE'); drv = rd(f'{d}/logs/driver.log') or ''
    r['done'] = done.strip() if done else None
    inval = []
    if not done or not done.startswith('alive='): inval.append('DONE missing or ' + (done or '').strip()[:40])
    elif 'valid=0' in done: inval.append('valid=0 (n2 death)')
    vf = rd(f'{d}/logs/n1-vmflags.txt') or ''
    mh = re.search(r'MaxHeapSize=(\d+)', vf); md = re.search(r'MaxDirectMemorySize=(\d+)', vf)
    r['max_heap'] = int(mh.group(1)) if mh else None; r['max_direct'] = int(md.group(1)) if md else None
    if r['max_heap'] != WANT_HEAP or r['max_direct'] != WANT_DIRECT: inval.append('budget flags')
    mc = re.search(r'MaxHintsInProgress=(-?\d+)', drv); r['C'] = int(mc.group(1)) if mc else None
    if arm == 'T':
        if not re.search(r'^DN +127\.0\.0\.33', rd(f'{d}/logs/status-down.txt') or '', re.M): inval.append('n3 not DN')
        if not r['C'] or r['C'] <= 0: inval.append('MaxHintsInProgress unread')
    m = re.search(r'^(\d+\.\d+) .* load start', drv, re.M); L0 = float(m.group(1)) if m else None
    r['load_start_epoch'] = L0
    p = [x for x in poll_rows(f'{d}/logs/poll1.log') if L0 and x['epoch_ms'] / 1000 > L0]
    def mx(k):
        v = [x[k] for x in p if x.get(k, -1) >= 0]; return max(v) if v else None
    r['K_max'] = mx('K'); r['pending_max'] = mx('mut_pending')
    r['old_max_MiB'] = mx('old') and round(mx('old') / 2**20); r['old_after_gc_max_MiB'] = mx('old_coll') and round(mx('old_coll') / 2**20)
    r['direct_max_MiB'] = mx('direct') and round(mx('direct') / 2**20)
    first = next((x['epoch_ms'] / 1000 - L0 for x in p if r['C'] and x.get('K', -1) > r['C']), None)
    r['t_K_over_C'] = first and round(first, 1)
    base = [x for x in poll_rows(f'{d}/logs/poll1.log') if L0 and x['epoch_ms'] / 1000 <= L0]
    b0 = base[-1] if base else {}
    def dl(k):
        v = [x[k] for x in p if x.get(k, -1) >= 0]; return (v[-1] - b0.get(k, 0)) if v else None
    r['refusals_unavail'] = dl('unavail'); r['wr_done'] = dl('wr_done'); r['timeouts'] = dl('timeouts')
    r['U_over_C'] = round(r['K_max'] / r['C'], 1) if r['K_max'] is not None and r['C'] else None
    stw, stws, nfull = gc_stw(f'{d}/n1/logs', L0 or 0)
    r['stw60_max'] = stw; r['stw_total_s'] = stws; r['full_gcs'] = nfull
    hh = rd(f'{d}/logs/hprofhist.txt') or ''
    def hv(rx):
        q = re.search(rx, hh, re.M); return q and q.groups()
    g = hv(r'^org\.apache\.cassandra\.service\.StorageProxy\$7: (\d+)'); r['dump_StorageProxy7'] = int(g[0]) if g else None
    g = hv(r'^byte\[\] 64,000-64,500 B: (\d+) arrays, ([0-9.]+) MiB'); r['dump_64k_arrays'] = int(g[0]) if g else None; r['dump_64k_MiB'] = float(g[1]) if g else None
    g = hv(r'^total shallow (\d+) MiB'); r['dump_shallow_MiB'] = int(g[0]) if g else None
    r['dump_64k_share'] = round(r['dump_64k_MiB'] / r['dump_shallow_MiB'], 3) if r['dump_64k_MiB'] and r['dump_shallow_MiB'] else None
    oom = (rd(f'{d}/n1/logs/stdout.txt') or '') + (rd(f'{d}/n1/logs/system.log') or '')
    ob = re.search(r'L\+(\d+): ', next((l for l in drv.split('\n') if 'OOM banner in n1 stdout' in l), ''))
    df = [l.split() for l in (rd(f'{d}/logs/dumpfile.log') or '').split('\n') if len(l.split()) == 2 and l.split()[0].isdigit()]
    r['oom_at_s'] = int(ob.group(1)) if ob else (round(int(df[0][0]) - L0) if df and L0 else None)
    alive = done and 'alive=1' in done
    r['n1_alive_at_stop'] = bool(alive)
    if inval: r['endpoint'] = 'INVALID'; r['invalid'] = inval
    elif 'java.lang.OutOfMemoryError: Java heap space' in oom: r['endpoint'] = 'heap_OOM'
    elif 'java.lang.OutOfMemoryError' in oom: r['endpoint'] = 'OOM_other'
    elif done and 'why=hung' in done: r['endpoint'] = 'hung'
    elif not alive: r['endpoint'] = 'dead_other'
    elif 'storage stop' in done: r['endpoint'] = 'storage_stop'
    elif stw is not None and stw >= 0.9: r['endpoint'] = 'service_loss'
    else: r['endpoint'] = 'none'
    return r

def category(vs):
    dt = [v for v in vs if v['arm'] == 'T' and v['endpoint'] != 'INVALID']
    dc = [v for v in vs if v['arm'] == 'C' and v['endpoint'] != 'INVALID']
    noom = sum(v['endpoint'] == 'heap_OOM' for v in dt)
    c_oom = any(v['endpoint'] in ('heap_OOM', 'OOM_other') for v in dc)
    if len(dt) < 3 or len(dc) < 1: cat = 'incomplete'
    elif noom == 3 and not c_oom: cat = 'yes'
    elif noom == 0 and not c_oom and all(v['endpoint'] in ('none', 'storage_stop') for v in dt): cat = 'no – survives'
    elif noom == 0 and not c_oom and any(v['endpoint'] == 'service_loss' for v in dt) and all(v['endpoint'] in ('none', 'storage_stop', 'service_loss') for v in dt): cat = 'no – service loss only'
    else: cat = 'mixed / conditional'
    ts = sorted(v['oom_at_s'] for v in dt if v['endpoint'] == 'heap_OOM' and v['oom_at_s'] is not None)
    return {'dt': f"{noom}/{len(dt)} heap OOM" + (f" at L+{ts[0]}–{ts[-1]} s" if ts else ''),
            'dc': ', '.join(f"{v['run']}: {v['endpoint']}" for v in dc) or 'none valid', 'category': cat}

if __name__ == '__main__':
    if sys.argv[1] == 'run': print(json.dumps(run(sys.argv[2], sys.argv[3]), indent=1, ensure_ascii=False))
    elif sys.argv[1] == 'category': print(json.dumps(category([json.load(open(f)) for f in sys.argv[2:]]), indent=1, ensure_ascii=False))
