#!/usr/bin/env python3
"""A17 B19 frozen verdict rule (one arm folder -> one JSON line; --category <runsdir> -> the case category).

  python3 -I verdict.py <armdir> <role>        role: DT (expects L=2040109465, reps 1) | DC (L=67108864, reps 50) | IC (L=67108864, reps 1)
  python3 -I verdict.py --category <runsdir>   reads <runsdir>/D-T-1..3, D-C-1 (verdict.json in each) -> category JSON

Per arm (all from raw files: V-flags.txt, client.log, args.txt, samples.csv, V-logs/stdout.log, V-logs/gc.log*, cg.csv):
  valid      budget: MaxHeapSize == 33285996544 (31,744 MiB) and MaxDirectMemorySize == 16642998272 (15,872 MiB);
             trigger: client BODY line has the role's L and reps, and one BOGUS line per rep;
             instruments: stdout.log present, >= 10 live JMX samples before the flood start.
             Any failure -> endpoint "INVALID" with reasons.
  endpoint   heap_OOM      : HotSpot banner 'java.lang.OutOfMemoryError: Java heap space' in stdout.log AND the JVM
                             gone (a NA sample after the flood start with no later live sample) AND cgroup oom_kill 0
             OOM_other     : any other OutOfMemoryError banner with the JVM gone (e.g. 'Requested array size exceeds VM
                             limit': not budget exhaustion), or a cgroup oom_kill > 0 (kernel kill)
             service_loss  : JVM alive, no banner, STW GC pauses >= 90 % of some 60 s window after the flood start
             alive         : JVM alive to the end, no banner, below the service-loss criterion
             other         : JVM gone without a banner
Category (D-T-1..3 valid, D-C-1 valid):
  D-T heap_OOM 3/3 and D-C not OOM          -> "yes"
  D-T heap_OOM 0/3, no service_loss          -> "no – survives"
  D-T heap_OOM 0/3, >= 1 service_loss        -> "no – service loss only"
  anything else (1-2/3, D-C OOM, OOM_other)  -> "mixed / conditional"
  fewer than 3 valid D-T or no valid D-C     -> "incomplete"
"""
import sys, os, re, csv, glob, json, datetime

HEAP = 33285996544; DIRECT = 16642998272
ROLE = {'DT': (2040109465, 1), 'DC': (67108864, 50), 'IC': (67108864, 1)}


def rd(p):
    return open(p, errors='replace').read() if os.path.exists(p) else None


def arm(R, role):
    out = {'arm': os.path.basename(R.rstrip('/')), 'role': role, 'reasons': []}
    bad = out['reasons']
    fl = rd(os.path.join(R, 'V-flags.txt')) or ''
    mh = re.search(r'MaxHeapSize=(\d+)', fl); md = re.search(r'MaxDirectMemorySize=(\d+)', fl)
    out['MaxHeapSize'] = int(mh.group(1)) if mh else None
    out['MaxDirectMemorySize'] = int(md.group(1)) if md else None
    if out['MaxHeapSize'] != HEAP: bad.append('budget: MaxHeapSize %s != %d' % (out['MaxHeapSize'], HEAP))
    if out['MaxDirectMemorySize'] != DIRECT: bad.append('budget: MaxDirectMemorySize %s != %d' % (out['MaxDirectMemorySize'], DIRECT))
    cl = rd(os.path.join(R, 'client.log'))
    L, reps = ROLE[role]
    t0 = None
    if cl is None:
        bad.append('trigger: no client.log')
    else:
        mb = re.search(r'BODY kind=bogus L=(\d+) body=13 frame=22 reps=(\d+)', cl)
        if not mb or int(mb.group(1)) != L or int(mb.group(2)) != reps:
            bad.append('trigger: BODY line %s does not match L=%d reps=%d' % (mb.group(0) if mb else None, L, reps))
        nb = len(re.findall(r'^BOGUS i=\d+ ', cl, re.M))
        out['frames'] = nb
        if nb != reps: bad.append('trigger: %d BOGUS lines, expected %d' % (nb, reps))
        mt = re.search(r'FLOOD_START (\d+)', cl)
        if mt: t0 = int(mt.group(1))
        res = re.search(r'FINAL ms=\d+ results=(.*)', cl)
        out['client_results'] = res.group(1).strip() if res else None
        fb = re.search(r'^BOGUS i=0 ms=(\d+) dt=(\d+)', cl, re.M)
        if fb: out['frame0_response_ms'] = int(fb.group(2))
    if t0 is None:
        bad.append('trigger: no FLOOD_START')
    so = rd(os.path.join(R, 'V-logs', 'stdout.log'))
    if so is None: bad.append('instrument: no stdout.log')
    rows = []
    try:
        rows = list(csv.DictReader(open(os.path.join(R, 'samples.csv'))))
    except Exception as e:
        bad.append('instrument: samples.csv unreadable (%s)' % type(e).__name__)
    def live(r):
        try: return float(r['heap_used']) >= 0
        except Exception: return False
    pre = [r for r in rows if t0 and int(r['epoch_ms']) < t0 and live(r)]
    if len(pre) < 10: bad.append('instrument: %d live samples before the flood start (< 10)' % len(pre))
    after = [r for r in rows if t0 and int(r['epoch_ms']) >= t0]
    lastlive = max((int(r['epoch_ms']) for r in after if live(r)), default=None)
    na_after = [int(r['epoch_ms']) for r in after if not live(r) and (lastlive is None or int(r['epoch_ms']) > lastlive)]
    gone = bool(na_after)
    out['jvm_gone'] = gone
    if gone and t0: out['gone_after_s'] = round((na_after[0] - t0) / 1000.0, 1)
    if after and any(live(r) for r in after):
        out['heap_used_max_MiB'] = round(max(float(r['heap_used']) for r in after if live(r)) / 1048576, 1)
        try: out['direct_used_max_MiB'] = round(max(float(r['direct_used']) for r in after if live(r)) / 1048576, 2)
        except Exception: out['direct_used_max_MiB'] = None
    if pre: out['baseline_heap_MiB'] = round(sorted(float(r['heap_used']) for r in pre)[len(pre) // 2] / 1048576, 1)
    win = [float(r['heap_used']) for r in after if live(r) and int(r['epoch_ms']) <= t0 + 5000]
    if pre and win:   # U reading: heap used step in the 5 s after the first frame vs. the last pre-frame sample
        out['heap_jump_5s_MiB'] = round((max(win) - float(pre[-1]['heap_used'])) / 1048576, 1)
    banner = None
    if so:
        m = re.search(r'^#?\s*java\.lang\.OutOfMemoryError: ([^\n]*)', so, re.M)
        banner = m.group(1).strip() if m else None
    out['banner'] = banner
    ok = None
    cg = rd(os.path.join(R, 'cg.csv'))
    if cg:
        v = [l.split(',')[3].strip() for l in cg.strip().splitlines()[1:] if len(l.split(',')) > 3 and l.split(',')[3].strip()]
        ok = int(v[-1]) if v and v[-1].isdigit() else None
    out['oom_kill'] = ok
    # GC log after t0: post-GC occupancy and STW share
    post, pauses, hum = [], [], 0
    for g in sorted(glob.glob(os.path.join(R, 'V-logs', 'gc.log*')), key=os.path.getmtime):
        for l in open(g, errors='replace'):
            mt = re.match(r'\[(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})([+-]\d{4})\]', l)
            mp = re.search(r'GC\(\d+\) (Pause .*?) (\d+)M->(\d+)M\((\d+)M\) ([0-9.]+)ms', l)
            if not (mt and mp): continue
            ts = datetime.datetime.strptime(mt.group(1) + mt.group(2), '%Y-%m-%dT%H:%M:%S.%f%z').timestamp() * 1000
            if t0 and ts >= t0:
                post.append(int(mp.group(3))); pauses.append((ts, float(mp.group(5))))
                if 'Humongous' in mp.group(1): hum += 1
    best = 0.0
    for a, _ in pauses:
        best = max(best, sum(d for ts, d in pauses if a <= ts < a + 60000) / 60000.0)
    out['stw_frac_max60s'] = round(best, 4); out['gc_pauses_after'] = len(pauses); out['humongous_pauses_after'] = hum
    if post: out['postgc_max_MiB'] = max(post); out['postgc_last_MiB'] = post[-1]
    syslog = (rd(os.path.join(R, 'V-logs', 'system.log')) or '') + (rd(os.path.join(R, 'V-logs', 'debug.log')) or '')
    out['lz4_malformed_lines'] = len(re.findall(r'LZ4Exception|Malformed input', syslog))
    if bad:
        out['endpoint'] = 'INVALID'
    elif banner and gone and 'Java heap space' in banner and ok in (0, None):
        out['endpoint'] = 'heap_OOM'
        if ok is None: out['reasons'].append('note: oom_kill unreadable')
    elif (banner and gone) or (ok or 0) > 0:
        out['endpoint'] = 'OOM_other'
    elif not gone and not banner:
        out['endpoint'] = 'service_loss' if best >= 0.9 else 'alive'
    else:
        out['endpoint'] = 'other'
    return out


def category(runs):
    v = {}
    for a in ['D-T-1', 'D-T-2', 'D-T-3', 'D-C-1']:
        p = os.path.join(runs, a, 'verdict.json')
        v[a] = json.load(open(p)) if os.path.exists(p) else {'endpoint': 'NA'}
    dt = [v[a]['endpoint'] for a in ['D-T-1', 'D-T-2', 'D-T-3']]
    dc = v['D-C-1']['endpoint']
    valid_dt = [e for e in dt if e not in ('INVALID', 'NA')]
    n = sum(e == 'heap_OOM' for e in valid_dt)
    if len(valid_dt) < 3 or dc in ('INVALID', 'NA'):
        cat = 'incomplete'
    elif n == 3 and dc not in ('heap_OOM', 'OOM_other'):
        cat = 'yes'
    elif n == 0 and all(e == 'alive' for e in valid_dt):
        cat = 'no – survives'
    elif n == 0 and all(e in ('alive', 'service_loss') for e in valid_dt):
        cat = 'no – service loss only'
    else:
        cat = 'mixed / conditional'
    return {'dt': dt, 'dt_heap_oom': '%d/%d' % (n, len(valid_dt)), 'dc': dc, 'category': cat}


if __name__ == '__main__':
    if sys.argv[1] == '--category':
        print(json.dumps(category(sys.argv[2]), ensure_ascii=False))
    else:
        print(json.dumps(arm(sys.argv[1], sys.argv[2]), ensure_ascii=False))
