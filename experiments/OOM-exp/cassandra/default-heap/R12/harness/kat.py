#!/usr/bin/env python3
"""kat.py <workdir> — synthetic known answers for verdict.py (run and category). Prints one line per fixture and a total;
exit 1 on any mismatch. Fixture times: client start epoch E0 = 1800000000.000, step at 2,000 ms -> L = E0 + 2.0."""
import json, os, shutil, subprocess, sys, time
from datetime import datetime, timezone, timedelta

H = os.path.dirname(os.path.abspath(__file__))
WD = sys.argv[1]
E0 = 1800000000.0
L = E0 + 2.0
TZ = timezone(timedelta(hours=-5))
FLAGS_OK = '-XX:MaxHeapSize=33285996544 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC\n'
FLAGS_15G = '-XX:MaxHeapSize=16642998272 -XX:MaxDirectMemorySize=8321499136 -XX:+UseG1GC\n'


def iso(e):
    return datetime.fromtimestamp(e, TZ).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + '-0500'


def gcline(e, up, gid, txt):
    return '[%s][%.3fs][100][200][info] GC(%d) %s\n' % (iso(e), up, gid, txt)


def mk(name, arm='T', flags=FLAGS_OK, est=13, oom=None, dump_at=None, last_compl=None, alive_until=None, gc=None,
       threads=None, holders=None, oome=None, done=None, dead=False, diskguard=False, junk=False, nogc=False):
    R = os.path.join(WD, name)
    shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
    w = lambda n, t: open(os.path.join(R, n), 'w').write(t)
    drv = '2027-01-15T03:00:00.000 %.3f run %s heap=default values=distinct\n' % (E0 - 60, name)
    drv += '2027-01-15T03:01:00.000 %.3f client start --k 3\n' % E0
    if alive_until:
        drv += '2027-01-15T03:40:00.000 %.3f client ended; daemon alive (hold end)\n' % (L + alive_until)
        drv += 'x 0 END hold\n'
    elif oom or dead:
        drv += 'x 0 daemon gone while client running\nx 0 END daemon-exit\n'
    w('driver.txt', drv)
    w('vm-flags.txt', flags)
    w('client.txt', '# start x\n1000 13 13 0 0 0 0\n# step 0 N=13 established=%d at 2000 ms\n' % est)
    if oom:
        w('stdout.txt', 'INFO ...\n%s\nDumping heap to /dev/shm/x ...\nHeap dump file created [1 bytes in 30 secs]\n' % oom)
    else:
        w('stdout.txt', 'INFO ...\n')
    if dump_at:
        w('dumpwatch.txt', 'first_seen %.3f java_pid1.hprof size 0\nsize %.3f 5\n' % (L + dump_at, L + dump_at + 1))
    lc = last_compl or alive_until or 100
    comp = ''.join('%d %d %d ok\n' % (2000 + int(t * 1000), t % 13, 900) for t in range(1, int(lc)))
    comp += '%d 3 950 ok\n' % (2000 + int(lc * 1000))
    if junk:
        comp += 'garbage line\n-1 x\n12 3 -1 connect_error:x\n'
    w('completions.txt', comp)
    if not nogc:
        g = gc or []
        w('gc.log', ''.join(g))
    if threads:
        w('threads.txt', threads)
    if holders:
        w('dump-holders.txt', holders)
    if oome:
        w('dump-oome-thread.txt', oome)
    w('DONE', done or ('daemon-exit' if (oom or dead) else 'hold'))
    if diskguard:
        w('DISKGUARD', 'x')
    w('drains.txt', 'TOTAL slow drains 0 (queue full=queued>=50: 0; dropped>0: 0; max names 0; max queued 0); failed drains 0 (max queued 0)\n')
    return R


def gc_quiet(n=50, until=600):
    out = []
    for i in range(n):
        t = L + i * until / n
        out.append(gcline(t, 60 + i, i, 'Pause Young (Normal) (G1 Evacuation Pause) 5000M->3000M(31744M) 50.000ms'))
        out.append(gcline(t, 60 + i, i, 'Humongous regions: %d->%d' % (100 + i * 30, 100 + i * 30)))
        out.append(gcline(t + 0.1, 60 + i, 5000 + i, 'Pause Remark %dM->%dM(31744M) 5.000ms' % (3000 + i * 10, 2000 + i * 10)))
    return out


def gc_thrash(start, n=62):
    out = gc_quiet(20, start)
    for i in range(n):
        t = L + start + i
        out.append(gcline(t, 900 + i, 1000 + i, 'Pause Full (G1 Evacuation Pause) 31700M->31600M(31744M) 950.000ms'))
        out.append(gcline(t, 900 + i, 1000 + i, 'Humongous regions: 1960->1955'))
    return out


def threads_pop(t_end, share_pop=0.8):
    lines = ''
    for i in range(0, int(t_end), 5):
        ph = 'pop-hex' if (i // 5) % 10 < share_pop * 10 else 'idle'
        lines += '%.3f 13 0 0 0 0 0 %s idle\n' % (L + i, ph)
    lines += 'bad line\n'
    return lines


HOLD_OK = ("H_M   25000.0 MiB   85.0%\nname-length byte[] (32,000,003..32,000,400) by category: {'M': 300}\n")
HOLD_LOW = ("H_M   500.0 MiB   30.0%\nname-length byte[] (32,000,003..32,000,400) by category: {'M': 2}\n")
OOME_MON = 'OOME-initiating thread\n    at org.apache.cassandra.db.monitoring.MonitoringTask$OperationsQueue.popOperations(MonitoringTask.java:243)\n'
OOME_Q = 'OOME-initiating thread\n    at org.apache.cassandra.db.ReadCommand$QueryCancelledException.<init>(QueryCancelledException.java:26)\n'

fx = []  # (name, arm, kwargs, expect dict)
fx.append(('T_oom_dump', 'T', dict(oom='java.lang.OutOfMemoryError: Java heap space', dump_at=480.0, last_compl=470, gc=gc_quiet(), holders=HOLD_OK, oome=OOME_Q),
           {'endpoint': 'heap_OOM', 't_endpoint_s': 480.0, 'attributed': True, 'attribution_basis': 'dump'}))
fx.append(('T_oom_nodump', 'T', dict(oom='java.lang.OutOfMemoryError: Java heap space', last_compl=470.5, gc=gc_thrash(400, 60), threads=threads_pop(480, 0.8)),
           {'endpoint': 'heap_OOM', 't_endpoint_s': 470.5, 'attributed': True, 'attribution_basis': 'nodump'}))
fx.append(('T_oom_notattr', 'T', dict(oom='java.lang.OutOfMemoryError: Java heap space', dump_at=30.0, last_compl=29, gc=gc_quiet(5, 30), holders=HOLD_LOW, oome=OOME_Q),
           {'endpoint': 'heap_OOM', 't_endpoint_s': 30.0, 'attributed': False}))
fx.append(('T_oom_thread', 'T', dict(oom='java.lang.OutOfMemoryError: Java heap space', dump_at=500.0, gc=gc_quiet(), holders=HOLD_LOW, oome=OOME_MON),
           {'endpoint': 'heap_OOM', 'attributed': True}))
fx.append(('T_alive', 'T', dict(alive_until=2325, gc=gc_quiet(100, 2300)), {'endpoint': 'none', 't_endpoint_s': 2325.0, 'heap_after_full_or_remark_max_MiB': 2990}))
# window [t-60, t] holds 61 pauses of 950 ms: 61 x 0.95 / 60 = 0.966
fx.append(('T_sl', 'T', dict(alive_until=2325, gc=gc_thrash(2200, 62)), {'endpoint': 'service_loss', 'stw60_max': 0.966}))
fx.append(('T_vmlimit', 'T', dict(oom='java.lang.OutOfMemoryError: Requested array size exceeds VM limit', dump_at=700.0, gc=gc_quiet()),
           {'endpoint': 'OOM_vmlimit', 'vm_limit_line_anywhere': True}))
fx.append(('T_forced', 'T', dict(oom='ERROR [ScheduledTasks:1] Force heap space OutOfMemoryError in the presence of\njava.lang.OutOfMemoryError: Java heap space', dump_at=650.0, gc=gc_quiet(), holders=HOLD_OK, oome=OOME_MON),
           {'endpoint': 'OOM_forced'}))
fx.append(('T_bare', 'T', dict(oom='java.lang.OutOfMemoryError: null', last_compl=300, gc=gc_quiet()), {'endpoint': 'OOM_vmlimit'}))
fx.append(('T_oom_after_hold', 'T', dict(alive_until=2325, gc=gc_quiet(100, 2300), oom='java.lang.OutOfMemoryError: null'),
           {'endpoint': 'none', 'oom_after_hold_end': 'java.lang.OutOfMemoryError: null'}))
fx.append(('T_direct', 'T', dict(oom='java.lang.OutOfMemoryError: Direct buffer memory', gc=gc_quiet()), {'endpoint': 'OOM_direct'}))
fx.append(('T_flags15g', 'T', dict(flags=FLAGS_15G, oom='java.lang.OutOfMemoryError: Java heap space', dump_at=400.0), {'endpoint': 'INVALID'}))
fx.append(('T_est12', 'T', dict(est=12, alive_until=2325), {'endpoint': 'INVALID'}))
fx.append(('T_budget', 'T', dict(done='budget'), {'endpoint': 'INVALID'}))
fx.append(('T_dead', 'T', dict(dead=True, gc=gc_quiet()), {'endpoint': 'dead_other'}))
fx.append(('T_junk_nogc', 'T', dict(alive_until=2325, junk=True, nogc=True, threads='x\n1 2\n'), {'endpoint': 'none', 'gc_pauses_in_W': 0}))
fx.append(('T_disk', 'T', dict(diskguard=True, dead=True), {'endpoint': 'diskguard'}))
fx.append(('C_alive', 'C', dict(alive_until=2325, gc=gc_quiet(100, 2300)), {'endpoint': 'none'}))

os.makedirs(WD, exist_ok=True)
bad = 0; res = {}
for name, arm, kw, exp in fx:
    R = mk(name, arm, **kw)
    p = subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), 'run', R, arm, '2325'], capture_output=True, text=True)
    if p.returncode != 0:
        print('FAIL %s rc=%d %s' % (name, p.returncode, p.stderr[-300:])); bad += 1; continue
    v = json.loads(p.stdout); res[name] = v
    open(os.path.join(R, 'verdict.json'), 'w').write(p.stdout)
    mis = {k: (v.get(k), e) for k, e in exp.items() if v.get(k) != e}
    print('%s %-14s expect %s -> %s' % ('ok  ' if not mis else 'FAIL', name, exp, {k: v.get(k) for k in exp}))
    bad += bool(mis)


def cat(names, exp):
    global bad
    fs = [os.path.join(WD, n, 'verdict.json') for n in names]
    p = subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), 'category'] + fs, capture_output=True, text=True)
    c = json.loads(p.stdout)['category'] if p.returncode == 0 else 'rc%d' % p.returncode
    print('%s category %-50s expect %-24s -> %s' % ('ok  ' if c == exp else 'FAIL', '+'.join(names), exp, c)); bad += c != exp


# copies for 3-of-a-kind sets
for src, n in (('T_oom_dump', 3), ('T_alive', 3), ('T_oom_notattr', 3)):
    for i in range(2, n + 1):
        d = os.path.join(WD, '%s_%d' % (src, i)); shutil.rmtree(d, ignore_errors=True); shutil.copytree(os.path.join(WD, src), d)
        v = json.load(open(os.path.join(d, 'verdict.json'))); v['run'] += '_%d' % i; json.dump(v, open(os.path.join(d, 'verdict.json'), 'w'))
cO = os.path.join(WD, 'C_oom'); shutil.rmtree(cO, ignore_errors=True); shutil.copytree(os.path.join(WD, 'T_oom_dump'), cO)
v = json.load(open(os.path.join(cO, 'verdict.json'))); v['arm'] = 'C'; v['run'] = 'C_oom'; json.dump(v, open(os.path.join(cO, 'verdict.json'), 'w'))
cat(['T_oom_dump', 'T_oom_dump_2', 'T_oom_dump_3', 'C_alive'], 'yes')
cat(['T_oom_dump', 'T_oom_notattr', 'T_oom_notattr_2', 'C_alive'], 'yes')
cat(['T_alive', 'T_alive_2', 'T_alive_3', 'C_alive'], 'no – survives')
cat(['T_alive', 'T_sl', 'T_alive_2', 'C_alive'], 'no – service loss only')
cat(['T_oom_dump', 'T_alive', 'T_alive_2', 'C_alive'], 'mixed / conditional')
cat(['T_oom_notattr', 'T_oom_notattr_2', 'T_oom_notattr_3', 'C_alive'], 'mixed / conditional')
cat(['T_oom_dump', 'T_oom_dump_2', 'T_oom_dump_3', 'C_oom'], 'mixed / conditional')
cat(['T_vmlimit', 'T_alive', 'T_alive_2', 'C_alive'], 'mixed / conditional')
cat(['T_oom_dump', 'T_oom_dump_2', 'T_flags15g', 'C_alive'], 'incomplete')
cat(['T_oom_dump', 'T_oom_dump_2', 'T_oom_dump_3'], 'incomplete')
print('TOTAL %d mismatches of %d' % (bad, len(fx) + 10))
sys.exit(1 if bad else 0)
