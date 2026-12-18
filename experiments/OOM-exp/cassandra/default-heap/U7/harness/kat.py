#!/usr/bin/env python3
"""U7 A11 known-answer tests for verdict.py, gctrend.py and gcwin.py (adapted from U17 A17 kat.py).
  kat.py <harness-dir> <scratch-dir> [<stage-2 logs dir>]
Synthetic run dirs (pass / fail / malformed / NA) plus, if the stage-2 logs dir is given, real stage-2 inputs: B16's
gc-tail.txt (gctrend, gcwin) and B16's class-histo.txt (histogram parse). Prints one line per check and 'KAT n/m';
exit 1 on any failure.
"""
import json, os, shutil, subprocess, sys
from datetime import datetime, timezone, timedelta

H, S = sys.argv[1], sys.argv[2]
LOGS = sys.argv[3] if len(sys.argv) > 3 else None
T0 = 1797000000
TZ = timezone(timedelta(hours=-7))
FLAGS_OK = '-XX:MaxHeapSize=33285996544 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC'
FLAGS_15 = '-XX:MaxHeapSize=16642998272 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC'
COMPILE = 'CompileCommand: dontinline java/nio/Bits.reserveMemory (JJ)V; (Ljava/lang/OutOfMemoryError;)V'
SYS_OOM = ('INFO  [main] 2026-12-17 23:00:00,000 Server.java:123 - Starting listening for CQL clients\n'
           'ERROR [Native-Transport-Requests-1] 2026-12-17 23:31:40,000 JVMStabilityInspector.java:196 - '
           'OutOfMemory error letting the JVM handle the error:\n'
           'java.lang.OutOfMemoryError: Java heap space\n'
           '\tat org.apache.cassandra.db.rows.BTreeRow$Builder.build(BTreeRow.java:930)\n'
           '\tat org.apache.cassandra.cql3.UpdateParameters.buildRow(UpdateParameters.java:230)\n'
           '\tat org.apache.cassandra.cql3.statements.UpdateStatement.addUpdateForKey(UpdateStatement.java:94)\n')
HISTO = ('histogram -all at +1800s 1797001800\n num     #instances         #bytes  class name (module)\n'
         '-------------------------------------------------------\n'
         '   1:     280000000    11200000000  org.apache.cassandra.db.rows.BufferCell\n'
         '   2:     280000000    11200000000  org.apache.cassandra.db.rows.BTreeRow\n'
         '   3:     280100000     8568000000  [Ljava.lang.Object; (java.base@11.0.33)\n'
         'Total     845000000    31500000000\n')


def gcline(t_rel, up, kind, before, after, cap, ms):
    w = datetime.fromtimestamp(T0 + t_rel, TZ).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + '-0700'
    return f'[{w}][{up:.3f}s][info][gc             ] GC(1) Pause {kind} (G1 Evacuation Pause) {before}M->{after}M({cap}M) {ms:.3f}ms\n'


def thrash(start, end, a0, slope, cap=31744, ms=12000.0):
    out = []; t = start; up0 = 60.0
    while t < end:
        a = int(a0 + slope * (t - start))
        out.append(gcline(t, up0 + t, 'Full', min(cap, a + 40), a, cap, ms))
        t += ms / 1000 + 0.05
        out.append(gcline(t, up0 + t, 'Young (Normal)', a + 30, a + 30, cap, 40.0))
        t += 0.05
    return out


def light(start, end):
    return [gcline(t, 60.0 + t, 'Young (Normal)', 1800, 120, 31744, 30.0) for t in range(start, end, 20)]


def mk(name, drv_end='END cap', flags=FLAGS_OK, out='', sysl='', banner=None, death=None, gc=None, extra=None,
       invalid=False, mark=False):
    d = os.path.join(S, name)
    shutil.rmtree(d, ignore_errors=True); os.makedirs(os.path.join(d, 'gcA'))
    w = lambda f, s: open(os.path.join(d, f), 'w').write(s)
    w('driver.txt', ('2026-12-17T23:00:00-0700 INVALID: budget heap=1 direct=2\n' if invalid else '') +
      f'2026-12-17T23:59:00-0700 {drv_end}\n')
    w('load.t0', f'{T0}\n'); w('gcA/load.t0', f'{T0}\n')
    if flags is not None: w('vm-flags.txt', flags + '\n')
    w('stdout.txt', out); w('system.log', sysl)
    if banner is not None: w('oom.banner', f'{banner} {T0 + banner}\n')
    if death is not None: w('death', f'{death} {T0 + death}\n')
    if mark: w('mark1500', f'1500 {T0 + 1500}\n')
    if gc is not None: w('gcA/gc.log', ''.join(gc))
    w('client.txt', 'send kind=update p=32103 q=20000 k0=0\nend kind=update p=32103 q=20000 k0=0 t_end=1 latency_ms=1 outcome=ERR NoHostAvailable: x\n')
    for f, s in (extra or {}).items(): w(f, s)
    if 'gcwin.txt' not in (extra or {}):
        w('gcwin.txt', subprocess.run([sys.executable, '-I', os.path.join(H, 'gcwin.py'), os.path.join(d, 'gcA')],
                                      capture_output=True, text=True).stdout)
    if 'gctrend.txt' not in (extra or {}):
        w('gctrend.txt', subprocess.run([sys.executable, '-I', os.path.join(H, 'gctrend.py'), os.path.join(d, 'gcA')],
                                        capture_output=True, text=True).stdout)
    v = subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), 'run', d], capture_output=True, text=True)
    open(os.path.join(d, 'verdict.json'), 'w').write(v.stdout)
    return json.loads(v.stdout), d


ok = n = 0


def check(name, cond, detail=''):
    global ok, n
    n += 1; ok += bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name + (' | ' + detail if detail else ''))


HOOM = 'java.lang.OutOfMemoryError: Java heap space\nDumping heap disabled\n'
# 1 heap OOM at 1,900 s after thrash from 600 s; NTR thread; at-75 % and periodic histograms
r, d1 = mk('oom1900', 'END OOM(oom) oom:java.lang.OutOfMemoryError: Java heap space', out=HOOM, sysl=SYS_OOM,
           banner=1900, gc=light(0, 600) + thrash(600, 1900, 31600, 0.05), mark=True,
           extra={'class-histo.txt': HISTO.replace('-all at +1800s', 'class histogram at 1797000300'), 'histo-p1800.txt': HISTO})
check('heap_OOM 1900', r['endpoint'] == 'heap_OOM' and r['t_endpoint_s'] == 1900 and not r['oom_by_1500'] and r['oom_by_3600']
      and r['oom_thread'] == 'Native-Transport-Requests-1' and 'UpdateStatement.addUpdateForKey' in ' '.join(r['oom_frames'])
      and r['histograms'][1]['rows'] == 280000000 and r['histograms'][1]['r_B_per_row'] == 110.6 and r['alive_at_1500'],
      f"{r['endpoint']} t={r['t_endpoint_s']} thr={r['oom_thread']} rows={r['histograms'][1]['rows']} r={r['histograms'][1]['r_B_per_row']}")
check('service-loss criterion recorded with the OOM', r['service_loss_criterion_met'] and r['stw90_longest_s'] >= 1200, str(r['stw90_longest_s']))
r, _ = mk('oom900', out=HOOM, sysl=SYS_OOM, banner=900, gc=thrash(300, 900, 31600, 0.1))
check('heap_OOM 900 (by 1500)', r['endpoint'] == 'heap_OOM' and r['oom_by_1500'], str(r['t_endpoint_s']))
# 3 heap OOM on a bystander thread (stage 2 B4: RMI) - counted, thread recorded; stdout form only
r, _ = mk('oom_rmi', out='Exception in thread "RMI TCP Connection(4)-127.0.0.1" ' + HOOM, banner=700, gc=thrash(300, 700, 31600, 0.1))
check('heap_OOM bystander thread', r['endpoint'] == 'heap_OOM' and r['oom_thread'] == 'RMI TCP Connection(4)-127.0.0.1', str(r['oom_thread']))
# 4 alive in continuous Full GC 600-3600 s
r, _ = mk('thrash', gc=light(0, 600) + thrash(600, 3600, 31600, 0.03))
g = r['gctrend']
check('service_loss', r['endpoint'] == 'service_loss' and r['stw90_longest_s'] >= 2900 and r['stw_max60_pct'] >= 95
      and g['n_full'] > 200 and g['after_at']['3600'] is not None and g['capacity_mib'] == 31744,
      f"{r['endpoint']} longest={r['stw90_longest_s']} max60={r['stw_max60_pct']} nfull={g['n_full']} at3600={g['after_at']['3600']}")
check('gctrend slope ~0.03', abs(g['slope_last600_mib_s'] - 0.03) < 0.01 and g['first_full_s'] == 600.0, f"{g['slope_last600_mib_s']} {g['first_full_s']}")
r, _ = mk('light', gc=light(0, 3600))
check('none (light GC)', r['endpoint'] == 'none' and r['gctrend']['n_full'] == 0, r['endpoint'])
r, _ = mk('short', gc=light(0, 600) + thrash(600, 640, 31600, 0.0) + light(660, 3600))
check('none (40 s of thrash only)', r['endpoint'] == 'none' and not r['service_loss_criterion_met'], f"{r['endpoint']} {r['stw90_longest_s']}")
r, _ = mk('flags15', flags=FLAGS_15, gc=light(0, 60))
check('INVALID 15,872 MiB heap flags', r['endpoint'] == 'INVALID', r['endpoint'])
r, _ = mk('noflags', flags=None, gc=light(0, 60))
check('INVALID no vm-flags', r['endpoint'] == 'INVALID', r['endpoint'])
r, _ = mk('drvinvalid', invalid=True, out=HOOM, gc=light(0, 60))
check('INVALID driver line beats OOM', r['endpoint'] == 'INVALID', r['endpoint'])
r, _ = mk('vmlimit', out='java.lang.OutOfMemoryError: Requested array size exceeds VM limit\n', banner=100, gc=light(0, 200))
check('vm_limit only', r['endpoint'] == 'vm_limit' and not r['oom_by_3600'], r['endpoint'])
r, _ = mk('vmlimit_heap', out='java.lang.OutOfMemoryError: Requested array size exceeds VM limit\n' + HOOM, banner=100, gc=light(0, 200))
check('vm_limit + heap space -> heap_OOM', r['endpoint'] == 'heap_OOM', r['endpoint'])
r, _ = mk('direct', out='java.lang.OutOfMemoryError: Direct buffer memory\n', banner=100, gc=light(0, 200))
check('OOM_other (direct)', r['endpoint'] == 'OOM_other', r['endpoint'])
r, _ = mk('compilecmd', out=COMPILE + '\n', gc=light(0, 200))
check('CompileCommand line only -> none', r['endpoint'] == 'none', r['endpoint'])
r, _ = mk('dead', death=800, gc=light(0, 800))
check('dead_other', r['endpoint'] == 'dead_other' and r['t_endpoint_s'] == 800, r['endpoint'])
r, _ = mk('malformed', gc=['garbage line\n', '[x][y] Pause Full nonsense\n'],
          extra={'gcwin.txt': 'garbage NA\n', 'gctrend.txt': 'not json', 'class-histo.txt': 'NA\n', 'histo-end.txt': '1: x y z\n',
                 'oom.banner': '', 'death': 'NA\n'})
check('malformed/NA -> none with nulls', r['endpoint'] == 'none' and r['stw90_longest_s'] is None and r['gctrend'] is None
      and r['histograms'][0]['rows'] is None and r['t_endpoint_s'] is None, json.dumps({k: r[k] for k in ('endpoint', 'stw90_longest_s', 't_endpoint_s')}))
r, _ = mk('nogc')
check('no GC log -> none', r['endpoint'] == 'none' and r['gctrend']['n_full'] == 0, r['endpoint'])

# category
def cat(*eps):
    fs = []
    for i, e in enumerate(eps):
        p = os.path.join(S, f'cat{i}.json')
        if e is None:
            p = os.path.join(S, 'absent.json')
        else:
            json.dump({'endpoint': e}, open(p, 'w'))
        fs.append(p)
    return json.loads(subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), 'category'] + fs,
                                     capture_output=True, text=True).stdout)['category']


for eps, want in [(('heap_OOM',) * 3 + ('none',), 'yes'), (('none',) * 4, 'no – survives'),
                  (('service_loss', 'service_loss', 'none', 'none'), 'no – service loss only'),
                  (('service_loss',) * 4, 'no – service loss only'),
                  (('service_loss', 'vm_limit', 'service_loss', 'none'), 'no – service loss only'),
                  (('heap_OOM', 'service_loss', 'service_loss', 'none'), 'mixed / conditional'),
                  (('heap_OOM',) * 4, 'mixed / conditional'), (('service_loss', 'dead_other', 'service_loss', 'none'), 'mixed / conditional'),
                  (('heap_OOM', 'heap_OOM', 'INVALID', 'none'), 'incomplete'), (('heap_OOM',) * 3 + (None,), 'incomplete'),
                  (('heap_OOM',) * 3 + ('INVALID',), 'incomplete')]:
    got = cat(*eps)
    check('category ' + ','.join(str(e) for e in eps), got == want, got)

if LOGS:
    d = os.path.join(S, 'real_B16'); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    shutil.copy(os.path.join(LOGS, 'B16', 'gc-tail.txt'), os.path.join(d, 'gc.log'))
    g = json.loads(subprocess.run([sys.executable, '-I', os.path.join(H, 'gctrend.py'), d], capture_output=True, text=True).stdout)
    check('real B16 gc-tail gctrend: 12 Full, last after 16353, cap 16384, headroom 31',
          g['n_full'] == 12 and g['max_after_mib'] == 16353 and g['capacity_mib'] == 16384 and g['min_headroom_mib'] == 31, json.dumps(g))
    gw = subprocess.run([sys.executable, '-I', os.path.join(H, 'gcwin.py'), d], capture_output=True, text=True).stdout.strip()
    import re
    m = re.search(r'longest>=90%win=(\d+)s', gw)
    check('real B16 gc-tail gcwin: MET, window ~1124-1412 s (>= 280 s)', 'MET' in gw and m and int(m.group(1)) >= 280, gw)
    sys.path.insert(0, H)
    import verdict
    h = verdict.histo(os.path.join(LOGS, 'B16', 'class-histo.txt'))
    check('real B16 class-histo: rows 85,216,401, r 110.6 B', h['rows'] == 85216401 and h['r_B_per_row'] == 110.6, json.dumps(h))
print(f'KAT {ok}/{n}')
sys.exit(0 if ok == n else 1)
