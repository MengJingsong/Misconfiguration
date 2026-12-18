#!/usr/bin/env python3
"""B12 A11 known-answer tests for verdict.py (run / category / histo). Usage: python3 -I kat.py <verdict.py dir>
Builds synthetic run folders in a temp dir; prints one line per check and a total; exit 1 on any failure."""
import json, os, subprocess, sys, tempfile, datetime

VD = os.path.join(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__)), 'verdict.py')
TZ = datetime.timezone(datetime.timedelta(hours=-7))
T0 = 1797580000  # client start epoch (integer seconds)
OKSET = "paxos_cache_size = None\npaxos_variant = 'v1'\n"
FLAGS_DEF = '-XX:MaxHeapSize=33285996544 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC\n'
FLAGS_16 = '-XX:MaxHeapSize=16642998272 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC\n'


def iso(t):
    return datetime.datetime.fromtimestamp(t, TZ).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + '-0700'


def gcl(t, n, kind, a, b, ms):
    return '[%s][%.3fs][1][2][info ] GC(%d) %s %dM->%dM(31744M) %.3fms\n' % (iso(t), t - T0 + 50, n, kind, a, b, ms)


def mk(base, name, done='alive', flags=FLAGS_DEF, settings=OKSET, metrics='casread=500000 casprepare=500000', gc='',
       pauses=None, stdout='', syslog='', end_ms=4000000, exit_epoch=None, plateau=True, client=True):
    R = os.path.join(base, name); os.makedirs(R)
    w = lambda n, s: open(os.path.join(R, n), 'w').write(s)
    if done is not None: w('DONE', done + '\n')
    w('vm-flags.txt', flags); w('settings.txt', settings)
    if metrics is not None: w('metrics.txt', '%d.0 %s\n' % (T0 + 30, metrics))
    w('gc.log', gc)
    if pauses is not None: w('gc.log.pauses', pauses)
    w('stdout.txt', stdout); w('system.log', syslog)
    if client:
        st = datetime.datetime.fromtimestamp(T0, TZ).strftime('%Y-%m-%dT%H:%M:%S%z')
        c = '# start %s cl=SERIAL K=65535 nmax=1638400 m=102400 conns=32\n1000 100 90 0 10 32\n' % st
        if plateau: c += '# plateau ok=409600 at 300000 ms (load 290 s)\n'
        c += '# end plateau+hold at %d ms (load 3890 s) issued=900000 ok=899000 err=1000 out=0\n' % end_ms
        w('client.txt', c)
    if exit_epoch: w('daemon-exit-epoch', '%.3f\n' % exit_epoch)
    return R


def V(*a):
    return subprocess.run([sys.executable, '-I', VD] + list(a), capture_output=True, text=True)


def main():
    base = tempfile.mkdtemp(prefix='b12kat-'); res = []
    young = ''.join(gcl(T0 + 10 + 5 * i, i, 'Pause Young (Normal) (G1 Evacuation Pause)', 9000, 2000, 50) for i in range(20))
    full60 = ''.join(gcl(T0 + 1000 + i, 100 + i, 'Pause Full (G1 Evacuation Pause)', 31700, 31600, 980) for i in range(61))
    cases = [
        ('alive_young', dict(gc=young), 'SERIAL', 'none'),
        ('alive_sl', dict(gc=young + full60), 'SERIAL', 'service_loss'),
        ('oom_nodump', dict(done='daemon-exit', gc=young + gcl(T0 + 420.5, 30, 'Pause Full (G1 Evacuation Pause)', 31700, 31650, 3000),
                            stdout='java.lang.OutOfMemoryError: Java heap space\n', exit_epoch=T0 + 421.2), 'SERIAL', 'heap_OOM'),
        ('oom_dump', dict(done='daemon-exit', gc=young + '[%s][1.0s][1][2][info ] Entering safepoint region: HeapDumper\n' % iso(T0 + 425.0)
                          + gcl(T0 + 430, 40, 'Pause Young (Normal) (G1 Evacuation Pause)', 100, 50, 1),
                          stdout='java.lang.OutOfMemoryError: Java heap space\nDumping heap to /dev/shm/x.hprof ...\n', exit_epoch=T0 + 500), 'SERIAL', 'heap_OOM'),
        ('sl_then_oom', dict(done='daemon-exit', gc=young + full60, syslog='ERROR java.lang.OutOfMemoryError: Java heap space\n',
                             exit_epoch=T0 + 1070), 'SERIAL', 'heap_OOM'),
        ('vmlimit', dict(done='daemon-exit', gc=young, stdout='java.lang.OutOfMemoryError: Requested array size exceeds VM limit\n',
                         exit_epoch=T0 + 200), 'SERIAL', 'OOM_other:vmlimit'),
        ('direct', dict(done='daemon-exit', gc=young, syslog='java.lang.OutOfMemoryError: Direct buffer memory\n', exit_epoch=T0 + 200),
         'SERIAL', 'OOM_other:direct'),
        ('dead', dict(done='daemon-exit', gc=young, exit_epoch=T0 + 300), 'SERIAL', 'dead_other'),
        ('flags16', dict(gc=young, flags=FLAGS_16), 'SERIAL', 'INVALID'),
        ('nodone', dict(done=None, gc=young), 'SERIAL', 'INVALID'),
        ('budget', dict(done='budget', gc=young), 'SERIAL', 'INVALID'),
        ('guard', dict(done='alive guard', gc=young), 'SERIAL', 'none'),
        ('v2', dict(gc=young, settings="paxos_cache_size = None\npaxos_variant = 'v2'\n"), 'SERIAL', 'INVALID'),
        ('nopath', dict(gc=young, metrics='casread=0 read=5 casprepare=0 caspropose=0'), 'SERIAL', 'INVALID'),
        ('ctl_cas', dict(gc=young, metrics='casread=5 read=5 casprepare=5 caspropose=5'), 'ONE', 'INVALID'),
        ('malformed_na', dict(gc='garbage line\n[notatime][x] GC(1) Pause Full\n\x00\x01binary\n' + young, metrics=None), 'SERIAL', 'none'),
        ('pauses_only', dict(gc='', pauses=full60), 'SERIAL', 'service_loss'),
        ('ctl_ok', dict(gc=young, metrics='casread=0 read=900000 casprepare=0 caspropose=0'), 'ONE', 'none'),
    ]
    out = {}
    for name, kw, arm, exp in cases:
        R = mk(base, name, **kw)
        p = V('run', R, arm, 'default')
        try:
            o = json.loads(p.stdout)
        except ValueError:
            o = {'label': 'CRASH ' + p.stderr[-200:]}
        out[name] = o
        extra = True; why = ''
        if name == 'alive_sl': extra = o.get('stw60_max', 0) >= 0.95 and o.get('sl_first_at_rel') is not None; why = 'stw60 %s' % o.get('stw60_max')
        if name == 'oom_nodump': extra = o.get('t_oom_rel') == 420.5 and o.get('t_exit_rel') == 421.2 and o.get('t_oom_basis') == 'last gc.log line'; why = '%s %s' % (o.get('t_oom_rel'), o.get('t_exit_rel'))
        if name == 'oom_dump': extra = o.get('t_oom_rel') == 425.0 and o.get('t_oom_basis') == 'HeapDumper safepoint'; why = str(o.get('t_oom_rel'))
        if name == 'sl_then_oom': extra = any('service-loss' in n for n in o.get('notes', [])); why = str(o.get('notes'))
        if name == 'malformed_na': extra = any('NA' in n for n in o.get('notes', [])); why = str(o.get('notes'))
        if name == 'guard': extra = any('guard' in n for n in o.get('notes', [])); why = str(o.get('notes'))
        if name == 'alive_young': extra = o.get('stw60_max') is not None and o['stw60_max'] < 0.1 and o.get('plateau_load_s') == 290; why = 'stw60 %s' % o.get('stw60_max')
        ok = o.get('label') == exp and extra
        res.append(ok); print('%s run %-14s expected %-18s got %-18s %s' % ('PASS' if ok else 'FAIL', name, exp, o.get('label'), why))
    # category
    def J(name, label):
        f = os.path.join(base, name + '.json'); json.dump({'run': name, 'label': label}, open(f, 'w')); return f
    cats = [
        (['heap_OOM'] * 3, ['none'], 'yes'), (['none'] * 3, ['none'], 'no – survives'),
        (['service_loss', 'service_loss', 'none'], ['none'], 'no – service loss only'),
        (['heap_OOM', 'service_loss', 'service_loss'], ['none'], 'mixed / conditional'),
        (['heap_OOM'] * 3, ['heap_OOM'], 'mixed / conditional'), (['heap_OOM'] * 3, ['service_loss'], 'mixed / conditional'),
        (['heap_OOM'] * 3, [], 'incomplete'), (['heap_OOM', 'heap_OOM', 'INVALID'], ['none'], 'incomplete'),
        (['OOM_other:vmlimit'] * 3, ['none'], 'mixed / conditional'),
    ]
    for i, (dt, dc, exp) in enumerate(cats):
        fs = [J('D-T-%d-%d' % (i, j), l) for j, l in enumerate(dt)] + [J('D-C-%d-%d' % (i, j), l) for j, l in enumerate(dc)]
        got = V('category', *fs).stdout.strip()
        ok = got == exp; res.append(ok); print('%s category %-40s expected %-24s got %s' % ('PASS' if ok else 'FAIL', '+'.join(dt) + ' | ' + '+'.join(dc), exp, got))
    # histo
    hdr = ' num     #instances         #bytes  class name (module)\n-------------------------------------------------------\n'
    good = hdr + ('   1:        409600    26849689600  [B (java.base@11.0.33.1)\n'
                  '   2:        409600       13107200  org.apache.cassandra.service.paxos.PaxosState$Snapshot\n'
                  '   3:        409600        9830400  org.apache.cassandra.service.paxos.PaxosState$Key\n'
                  '   4:       5000000      300000000  java.lang.Object\n'
                  'Total      12000000    28000000000\n')
    other = hdr + '   1:   100   9000000000  java.lang.String (java.base@11.0.33.1)\n   2:  3  300  org.apache.cassandra.service.paxos.PaxosState$Key\nTotal  103  9000000300\n'
    hcases = [('good', good, True, 'RECENT keys', 0.9589), ('cut', good.rsplit('Total', 1)[0], False, None, None),
              ('empty', '', False, None, None), ('attach', '644245:\ncom.sun.tools.attach.AttachNotSupportedException: Unable to open socket file\n', False, None, None),
              ('other', other, True, 'other', 0.0), ('junk', 'junk\n\x00\x02\n' + good + 'trailing junk\n', True, 'RECENT keys', 0.9589)]
    for name, txt, valid, holder, share in hcases:
        f = os.path.join(base, 'histo-%s.txt' % name); open(f, 'w').write(txt)
        o = json.loads(V('histo', f).stdout)
        ok = o.get('valid') == valid and (not valid or (o.get('holder') == holder and abs(o.get('keyshare') - share) < 1e-3))
        res.append(ok); print('%s histo %-8s expected valid=%s holder=%s share=%s got valid=%s holder=%s share=%s' % ('PASS' if ok else 'FAIL', name, valid, holder, share, o.get('valid'), o.get('holder'), o.get('keyshare')))
    print('KAT total %d/%d' % (sum(res), len(res)))
    return 0 if all(res) else 1


if __name__ == '__main__':
    sys.exit(main())
