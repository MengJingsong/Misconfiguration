#!/usr/bin/env python3
"""U17 A17 known-answer tests for verdict.py, gctrend.py and stage 2's gcwin.py (synthetic excerpt dirs).
  kat.py <harness-dir> <scratch-dir>      prints one line per check and 'KAT n/m'; exit 1 on any failure
"""
import json, os, shutil, subprocess, sys
from datetime import datetime, timezone, timedelta

H, S = sys.argv[1], sys.argv[2]
T0 = 1797000000  # load start (epoch s)
TZ = timezone(timedelta(hours=-7))
FLAGS_OK = '-XX:MaxHeapSize=33285996544 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC'
FLAGS_15 = '-XX:MaxHeapSize=16642998272 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC'
COMPILE = 'CompileCommand: dontinline java/nio/Bits.reserveMemory (JJ)V; (Ljava/lang/OutOfMemoryError;)V'
HEAPOOM = 'java.lang.OutOfMemoryError: Java heap space\nDumping heap disabled\n# -XX:OnOutOfMemoryError="kill -9 %p"'


def gcline(t_rel, up, kind, before, after, cap, ms):
    w = datetime.fromtimestamp(T0 + t_rel, TZ).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + '-0700'
    return f'[{w}][{up:.3f}s][info][gc             ] GC(1) Pause {kind} (G1 Evacuation Pause) {before}M->{after}M({cap}M) {ms:.3f}ms\n'


def thrash(start, end, a0, slope, cap=31744, ms=3300.0):
    """Full GC back to back from start to end (rel s), after-Full = a0 + slope*(t-start); young pauses between."""
    out = []; t = start; up0 = 60.0
    while t < end:
        a = int(a0 + slope * (t - start))
        out.append(gcline(t, up0 + t, 'Full', min(cap, a + 80), a, cap, ms))
        t += ms / 1000 + 0.05
        out.append(gcline(t, up0 + t, 'Young (Normal)', a + 60, a + 60, cap, 25.0))
        t += 0.03
    return out


def mk(name, outcome, flags=FLAGS_OK, oom=None, banner=None, death=None, gc=None, vml=None, mark=False, extra=None):
    d = os.path.join(S, name)
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    w = lambda f, s: open(os.path.join(d, f), 'w').write(s)
    w('outcome', outcome + '\n'); w('load.t0', f'{T0}\n')
    if flags is not None: w('vm.flags', flags + '\n')
    if oom is not None: w('oom-excerpt.txt', oom + '\n')
    if banner is not None: w('oom.banner', f'{banner} {T0 + banner}\n')
    if death is not None: w('death', f'{death} {T0 + death}\n')
    if vml is not None: w('vmlimit.txt', vml + '\n')
    if mark: w('mark1200', 'alive_at_1200 el=1200\n')
    if gc is not None: w('gc.log', ''.join(gc))
    w('threads.csv', 't+0,1,ntr=32,in_parse_prepare=32\nt+10,2,ntr=32,in_parse_prepare=31\n')
    w('histsum.csv', 'hist,at85,1797000040000,el=40,org.antlr.runtime.CommonToken=255798692/12278337216;Total=1/2\n')
    for f, s in (extra or {}).items(): w(f, s)
    gw = subprocess.run([sys.executable, os.path.join(H, 'gcwin.py'), d], capture_output=True, text=True).stdout
    if 'gcwin.txt' not in (extra or {}): w('gcwin.txt', gw)
    gt = subprocess.run([sys.executable, '-I', os.path.join(H, 'gctrend.py'), d], capture_output=True, text=True).stdout
    if 'gctrend.txt' not in (extra or {}): w('gctrend.txt', gt)
    v = subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), 'run', d], capture_output=True, text=True)
    open(os.path.join(d, 'verdict.json'), 'w').write(v.stdout)
    return json.loads(v.stdout), d


ok = 0; n = 0


def check(name, cond, info):
    global ok, n
    n += 1; ok += bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name + ' :: ' + info)


light = [gcline(t, 60 + t, 'Young (Normal)', 9000, 300, 31744, 40.0) for t in range(0, 1800, 20)]
th = thrash(40, 1800, 31334, 0.30)

v, d1 = mk('oom1350', 'OOM type="java.lang.OutOfMemoryError: Java heap space" at+1352s', oom=HEAPOOM, banner=1350,
           death=1352, gc=thrash(40, 1350, 31334, 0.30), mark=True)
check('heap OOM at 1350', v['endpoint'] == 'heap_OOM' and v['t_endpoint_s'] == 1350 and not v['oom_by_1200']
      and v['alive_at_1200'] and v['in_parse_max'] == 32 and v['histograms'][0]['CommonToken_n'] == 255798692, json.dumps({k: v[k] for k in ('endpoint', 't_endpoint_s', 'oom_by_1200', 'in_parse_max')}))
v, _ = mk('oom900', 'OOM type="java.lang.OutOfMemoryError: Java heap space" at+901s', oom=HEAPOOM, banner=900,
          death=901, gc=thrash(40, 900, 31334, 0.30))
check('heap OOM at 900', v['endpoint'] == 'heap_OOM' and v['oom_by_1200'], f"{v['endpoint']} {v['t_endpoint_s']}")
v, _ = mk('oomdeathonly', 'OOM type="java.lang.OutOfMemoryError: Java heap space" at+700s', oom=HEAPOOM, death=700, gc=light)
check('heap OOM, no banner file (death time)', v['endpoint'] == 'heap_OOM' and v['t_endpoint_s'] == 700, str(v['t_endpoint_s']))
v, d4 = mk('thrash', 'SURVIVED completed=0 errors=0 codes=[ 480 timeout, ] wall=1800s', gc=th, mark=True)
g = v['gctrend']
check('service loss (thrash 40-1800 s)', v['endpoint'] == 'service_loss' and v['stw90_longest_s'] >= 1700
      and v['stw_max60_pct'] >= 95, f"{v['endpoint']} longest={v['stw90_longest_s']} max60={v['stw_max60_pct']}")
check('gctrend slope 0.30 MiB/s, after@600 ~ 31334+0.3*560', g and abs(g['slope_last600_mib_s'] - 0.30) < 0.01
      and abs(g['after_at']['600'] - (31334 + 0.3 * 560)) <= 2 and g['capacity_mib'] == 31744
      and abs(g['first_full_s'] - 40) < 0.5, json.dumps(g))
v, _ = mk('alive', 'SURVIVED completed=0 errors=0 codes=[] wall=1800s', gc=light)
check('alive, light GC -> none', v['endpoint'] == 'none' and v['stw_max60_pct'] <= 5, f"{v['endpoint']} {v['stw_max60_pct']}")
v, _ = mk('short-thrash', 'SURVIVED wall=1800s', gc=light[:10] + thrash(300, 340, 31000, 0.3))
check('40 s of thrash only -> none', v['endpoint'] == 'none', f"{v['endpoint']} longest={v['stw90_longest_s']}")
v, _ = mk('flags15', 'SURVIVED wall=1800s', flags=FLAGS_15, gc=light)
check('15,872 MiB heap flags -> INVALID', v['endpoint'] == 'INVALID', v['endpoint'])
v, _ = mk('noflags', 'SURVIVED wall=1800s', flags=None, gc=light)
check('no vm.flags -> INVALID', v['endpoint'] == 'INVALID', v['endpoint'])
v, _ = mk('notready', 'INVALID not-ready', gc=None)
check('INVALID not-ready', v['endpoint'] == 'INVALID' and v['gctrend']['n_full'] == 0, json.dumps(v['gctrend']))
v, _ = mk('budgetgate', 'INVALID budget heap=16642998272 direct=8321499136', gc=light)
check('INVALID budget outcome', v['endpoint'] == 'INVALID', v['endpoint'])
v, _ = mk('vmlimit', 'DEAD-noOOM at+30s', vml='java.lang.OutOfMemoryError: Requested array size exceeds VM limit',
          oom='java.lang.OutOfMemoryError: Requested array size exceeds VM limit', death=30, gc=light)
check('VM-limit only -> vm_limit (not heap OOM)', v['endpoint'] == 'vm_limit' and v['vm_limit_seen'], v['endpoint'])
v, _ = mk('vmlimit+heap', 'OOM', vml='java.lang.OutOfMemoryError: Requested array size exceeds VM limit',
          oom='java.lang.OutOfMemoryError: Requested array size exceeds VM limit\n' + HEAPOOM, banner=500, death=501, gc=light)
check('VM-limit and heap space -> heap_OOM', v['endpoint'] == 'heap_OOM' and v['vm_limit_seen'], v['endpoint'])
v, _ = mk('direct', 'OOM type="java.lang.OutOfMemoryError: Direct buffer memory"',
          oom='java.lang.OutOfMemoryError: Direct buffer memory', banner=200, death=201, gc=light)
check('direct OOM -> OOM_other', v['endpoint'] == 'OOM_other', v['endpoint'])
v, _ = mk('compilecmd', 'SURVIVED wall=1800s', oom=COMPILE, gc=light)
check('CompileCommand line is not an OOM', v['endpoint'] == 'none', v['endpoint'])
v, _ = mk('deadno', 'DEAD-noOOM at+400s (scope: oom_kill 1)', death=400, gc=light)
check('dead without OOM -> dead_other', v['endpoint'] == 'dead_other', v['endpoint'])
v, _ = mk('malformed', 'SURVIVED wall=1800s', gc=['garbage line\n', '[x][y] Pause Full NA\n'],
          extra={'gcwin.txt': 'Traceback NA', 'threads.csv': 'NA,NA\n', 'histsum.csv': 'hist,at85,NA\n'})
check('malformed/NA inputs -> none with nulls', v['endpoint'] == 'none' and v['stw90_longest_s'] is None
      and v['in_parse_max'] is None and v['histograms'] == [] and v['gctrend']['n_full'] == 0, json.dumps(v)[:200])
v, _ = mk('nogc', 'SURVIVED wall=1800s', gc=None)
check('no gc.log -> none, n_full 0', v['endpoint'] == 'none' and v['gctrend']['n_full'] == 0, v['endpoint'])


def cat(*names):
    ps = [os.path.join(S, x, 'verdict.json') if x else '/nonexistent' for x in names]
    r = subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), 'category'] + ps, capture_output=True, text=True)
    return json.loads(r.stdout)['category']


for names, want in [
    (('oom1350', 'oom900', 'oomdeathonly', 'alive'), 'yes'),
    (('alive', 'alive', 'alive', 'alive'), 'no – survives'),
    (('thrash', 'thrash', 'alive', 'alive'), 'no – service loss only'),
    (('thrash', 'thrash', 'thrash', 'thrash'), 'no – service loss only'),
    (('thrash', 'vmlimit', 'thrash', 'alive'), 'no – service loss only'),
    (('oom1350', 'thrash', 'thrash', 'alive'), 'mixed / conditional'),
    (('oom1350', 'oom900', 'oom900', 'oom900'), 'mixed / conditional'),
    (('thrash', 'deadno', 'thrash', 'alive'), 'mixed / conditional'),
    (('oom1350', 'oom900', 'flags15', 'alive'), 'incomplete'),
    (('oom1350', 'oom900', 'oom900', None), 'incomplete'),
    (('oom1350', 'oom900', 'oom900', 'notready'), 'incomplete'),
]:
    got = cat(*names)
    check('category ' + '+'.join(x or '-' for x in names), got == want, f'{got} (want {want})')
print(f'KAT {ok}/{n}')
sys.exit(0 if ok == n else 1)
