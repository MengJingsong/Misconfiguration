#!/usr/bin/env python3
"""U3 A11 endpoint / category (frozen with DESIGN.md §6). Pure Python, run with python3 -I.

usage: verdict.py run <run logs dir> <cap-s> [expected MaxHeapSize] [expected MaxDirectMemorySize]
       verdict.py category <D-T-1.json> <D-T-2.json> <D-T-3.json> <D-C-1.json>

run: reads summary-raw.txt (CLIENTS start epoch, DAEMON DIED, OOMSEEN, HPROF birth), vm-flags.txt, node.out, system.log,
gc-pauses.log (unrotated -Xlog:gc, time+uptime), memory.txt, clients/r.*, histo-end.txt; prints one JSON object.
Rules, first that applies:
  INVALID   flags missing or not the expected budget (default 33285996544 / 16642998272); clients never started;
            workload did not run (a client with no read line); cgroup oom_kill > 0 before the first OutOfMemoryError
            (or with none); daemon died without an OutOfMemoryError line (stage 2: any other death is invalid)
  heap_OOM  'java.lang.OutOfMemoryError: Java heap space' with t_oom <= cap (t_oom = first of hprof creation, banner poll; else death)
  vm_limit  'Requested array size exceeds VM limit' (no heap-space line): recorded, NOT counted (owner 2026-12-10)
  OOM_other another java.lang.OutOfMemoryError (e.g. Direct buffer memory) with t_oom <= cap
  service_loss  no OOM endpoint by the cap and some 60 s window (ending at a pause end) has >= 90 % of wall time in STW pauses
  none      otherwise
"""
import glob, json, os, re, subprocess, sys

HEAP_EXP = 33285996544
DIRECT_EXP = 16642998272
RX = re.compile(r'\[([^\]]+)\]\[([\d.]+)s\].*?GC\(\d+\) (Pause [^(]*\([^)]*\)(?: \([^)]*\))?).*?(\d+)M->(\d+)M\((\d+)M\) ([\d.]+)ms')


def rd(path):
    try:
        return open(path, errors='replace').read()
    except OSError:
        return ''


def num(pat, text, cast=float):
    m = re.search(pat, text, re.M)
    try:
        return cast(m.group(1)) if m else None
    except (ValueError, TypeError):
        return None


def birth(path):
    try:
        b = float(subprocess.check_output(['stat', '-c', '%W', path]).decode().strip())
        return b if b > 0 else None
    except Exception:
        return None


def gc_stats(L, t_cl, cap_s):
    from datetime import datetime
    pauses = []
    for ln in rd(os.path.join(L, 'gc-pauses.log')).splitlines():
        m = RX.search(ln)
        if not m:
            continue
        ts, up, kind, b, a, capm, ms = m.groups()
        try:
            wall = datetime.strptime(ts[:23], '%Y-%m-%dT%H:%M:%S.%f').timestamp()
            pauses.append((float(up), float(ms) / 1000.0, kind, int(b), int(a), int(capm), wall))
        except ValueError:
            continue
    res = {'n_pauses': len(pauses), 'n_full': sum(1 for p in pauses if 'Full' in p[2])}
    if not pauses:
        res.update(max60=None, sl_first_end_t=None, sl_last_end_t=None, sl_total_s=0.0, first_full_t=None,
                   last_full_after_MB=None, capacity_MB=None, headroom_MB=None, peak_after_MB=None)
        return res
    # only pauses up to the cap, and not the instruments' own forced GCs (snapshot, histogram, jcmd heap dump)
    instr = ('Diagnostic Command', 'Heap Inspection Initiated GC', 'Heap Dump Initiated GC', 'System.gc()')
    res['n_instrument_gcs'] = sum(1 for p in pauses if any(x in p[2] for x in instr))
    pauses = [p for p in pauses if not any(x in p[2] for x in instr) and (t_cl is None or p[6] <= t_cl + cap_s)]
    res['n_pauses'] = len(pauses); res['n_full'] = sum(1 for p in pauses if 'Full' in p[2])
    if not pauses:
        res.update(max60=None, sl_first_end_t=None, sl_last_end_t=None, sl_total_s=0.0, first_full_t=None,
                   last_full_after_MB=None, capacity_MB=None, headroom_MB=None, peak_after_MB=None)
        return res
    off = pauses[0][6] - pauses[0][0]          # wall = uptime + off
    rel = lambda up: None if t_cl is None else round(up + off - t_cl, 1)
    fr = []
    for up, d, *_ in pauses:
        lo = up - 60.0
        s = sum(min(dd, uu - lo) for uu, dd, *_x in pauses if lo < uu <= up)
        fr.append((up, s / 60.0))
    mx = max(f for _, f in fr)
    sl = [(up - 60.0, up) for up, f in fr if f >= 0.90 and up >= 60.0]
    tot = 0.0; cur = None
    for lo, hi in sorted(sl):
        if cur is None or lo > cur[1]:
            if cur:
                tot += cur[1] - cur[0]
            cur = [lo, hi]
        else:
            cur[1] = max(cur[1], hi)
    if cur:
        tot += cur[1] - cur[0]
    fulls = [p for p in pauses if 'Full' in p[2] and (t_cl is None or p[6] >= t_cl)]
    after_cl = [p for p in pauses if t_cl is None or p[6] >= t_cl]
    capm = pauses[-1][5]
    res.update(max60=round(mx, 3), sl_first_end_t=rel(sl[0][1]) if sl else None, sl_last_end_t=rel(sl[-1][1]) if sl else None,
               sl_total_s=round(tot, 1), first_full_t=rel(fulls[0][0]) if fulls else None,
               last_full_after_MB=fulls[-1][4] if fulls else None, last_full_t=rel(fulls[-1][0]) if fulls else None,
               last_full_ms=round(fulls[-1][1] * 1000) if fulls else None, capacity_MB=capm,
               headroom_MB=(capm - fulls[-1][4]) if fulls else None,
               peak_after_MB=max((p[4] for p in after_cl), default=None))
    return res


def run(L, cap_s, heap_exp=HEAP_EXP, direct_exp=DIRECT_EXP):
    summ = rd(os.path.join(L, 'summary-raw.txt'))
    out = {'run': os.path.basename(os.path.dirname(os.path.abspath(L))), 'cap_s': cap_s}
    flags = rd(os.path.join(L, 'vm-flags.txt'))
    mh = num(r'-XX:MaxHeapSize=(\d+)', flags, int); md = num(r'-XX:MaxDirectMemorySize=(\d+)', flags, int)
    out['budget'] = {'MaxHeapSize': mh, 'MaxDirectMemorySize': md,
                     'ParallelGCThreads': num(r'-XX:ParallelGCThreads=(\d+)', flags, int),
                     'G1': '-XX:+UseG1GC' in flags}
    t_cl = num(r'CLIENTS start epoch=([\d.]+)', summ)
    t_dd = num(r'DAEMON DIED at epoch=([\d.]+)', summ)
    out['t_death'] = round(t_dd - t_cl, 1) if (t_dd and t_cl) else None
    # OOM instant
    cands = []
    for h in glob.glob(os.path.join(L, '*.hprof')):
        b = birth(h)
        if b:
            cands.append(b)
    for m in re.finditer(r'HPROF \S+ \d+ birth=(\d+)', summ):
        if int(m.group(1)) > 0:
            cands.append(float(m.group(1)))
    seen = num(r'^([\d.]+) ', rd(os.path.join(L, 'oomseen.txt')))
    if seen:
        cands.append(seen)
    t_oom_ep = min(cands) if cands else None
    out['t_oom'] = round(t_oom_ep - t_cl, 1) if (t_oom_ep and t_cl) else None
    text = rd(os.path.join(L, 'node.out')) + '\n' + rd(os.path.join(L, 'system.log'))
    msgs = re.findall(r'java\.lang\.OutOfMemoryError: ([^\n]*)', text)
    heap_line = any(x.startswith('Java heap space') for x in msgs)
    vml = 'Requested array size exceeds VM limit' in text
    other = sorted(set(x.strip()[:80] for x in msgs if not x.startswith('Java heap space')
                       and 'Requested array size exceeds VM limit' not in x))
    out['oom_lines'] = {'heap_space': heap_line, 'vm_limit': vml, 'other': other, 'n': len(msgs)}
    out['t_oom_source'] = 'hprof/banner' if t_oom_ep else None
    if t_oom_ep is None and msgs and t_dd:          # no hprof, no banner poll: fall back to the death time
        t_oom_ep = t_dd; out['t_oom'] = out['t_death']; out['t_oom_source'] = 'death'
    # memory / cgroup
    ook_first = None; max_rss = 0; max_cur = 0
    for ln in rd(os.path.join(L, 'memory.txt')).splitlines():
        p = ln.split()
        try:
            ep = int(p[0]) / 1000.0
            if p[1] == 'end':
                k = int(p[2]) if len(p) > 2 and p[2].isdigit() else 0
            else:
                k = int(p[2]) if p[2].isdigit() else 0
                max_cur = max(max_cur, int(p[1])); max_rss = max(max_rss, int(p[3]) if len(p) > 3 else 0)
            if k > 0 and ook_first is None:
                ook_first = ep
        except (ValueError, IndexError):
            continue
    out['mem'] = {'max_RssAnon_GiB': round(max_rss / 2**20, 2), 'max_memory_current_GiB': round(max_cur / 2**30, 2),
                  'oom_kill_first_t': round(ook_first - t_cl, 1) if (ook_first and t_cl) else None}
    # clients
    per = {}; ok = 0; nrec = 0; errs = {}
    for fn in glob.glob(os.path.join(L, 'clients', 'r.*')):
        for ln in rd(fn).splitlines():
            p = ln.split()
            if len(p) < 8:
                continue
            try:
                i = int(p[0])
            except ValueError:
                continue
            nrec += 1; per[i] = per.get(i, 0) + 1
            if p[4] == 'ok':
                ok += 1
            else:
                errs[p[7]] = errs.get(p[7], 0) + 1
    c = num(r' c=(\d+)', summ, int) or 0
    out['clients'] = {'c': c, 'reads_issued': nrec, 'reads_ok': ok, 'clients_with_reads': len(per), 'errors': errs}
    out['gc'] = gc_stats(L, t_cl, cap_s)
    h = rd(os.path.join(L, 'histo-end.txt'))
    out['histo_end'] = {'total_B': num(r'^Total\s+\d+\s+(\d+)', h, int),
                        'ArrayCell': num(r'^\s*\d+:\s+(\d+)\s+\d+\s+org\.apache\.cassandra\.db\.rows\.ArrayCell\s*$', h, int)} \
        if h else None
    # rules
    inv = None
    if mh != heap_exp or md != direct_exp:
        inv = 'budget flags %s/%s, expected %s/%s' % (mh, md, heap_exp, direct_exp)
    elif t_cl is None:
        inv = 'clients never started'
    elif c == 0 or len(per) < c:
        inv = 'workload did not run (%d of %d clients issued a read)' % (len(per), c)
    elif ook_first is not None and (t_oom_ep is None or ook_first < t_oom_ep):
        inv = 'cgroup oom_kill before any OutOfMemoryError'
    elif t_dd is not None and not msgs:
        inv = 'daemon died without OutOfMemoryError'
    in_cap = out['t_oom'] is not None and out['t_oom'] <= cap_s
    out['oom_after_cap'] = bool(msgs) and out['t_oom'] is not None and out['t_oom'] > cap_s
    for mark in (180, 2790, cap_s):
        out['oom_by_%d' % mark] = bool(heap_line and out['t_oom'] is not None and out['t_oom'] <= mark)
    mx = out['gc']['max60']
    if inv:
        ep = 'INVALID'
    elif heap_line and in_cap:
        ep = 'heap_OOM'
    elif vml and not heap_line and in_cap:
        ep = 'vm_limit'
    elif other and in_cap:
        ep = 'OOM_other'
    elif mx is not None and mx >= 0.90:
        ep = 'service_loss'
    else:
        ep = 'none'
    out['endpoint'] = ep; out['invalid_reason'] = inv
    return out


def category(dts, dc):
    if len(dts) != 3 or any(d['endpoint'] == 'INVALID' for d in dts) or dc is None or dc['endpoint'] == 'INVALID':
        return 'incomplete'
    e = [d['endpoint'] for d in dts]
    dc_oom = dc['endpoint'] == 'heap_OOM'
    if e.count('heap_OOM') == 3 and not dc_oom:
        return 'yes'
    norm = ['none' if x == 'vm_limit' else x for x in e]
    if not dc_oom and all(x == 'none' for x in norm):
        return 'no – survives'
    if not dc_oom and all(x in ('none', 'service_loss') for x in norm) and 'service_loss' in norm:
        return 'no – service loss only'
    return 'mixed / conditional'


if __name__ == '__main__':
    if sys.argv[1] == 'run':
        a = sys.argv[2:]
        r = run(a[0], float(a[1]), int(a[2]) if len(a) > 2 else HEAP_EXP, int(a[3]) if len(a) > 3 else DIRECT_EXP)
        print(json.dumps(r, sort_keys=True))
    elif sys.argv[1] == 'category':
        js = [json.load(open(p)) for p in sys.argv[2:]]
        print(json.dumps({'dt': [j['endpoint'] for j in js[:3]], 'dc': js[3]['endpoint'] if len(js) > 3 else None,
                          'category': category(js[:3], js[3] if len(js) > 3 else None)}, ensure_ascii=False))
    else:
        raise SystemExit(__doc__)
