#!/usr/bin/env python3
"""A11 B27: known-answer tests of b27class.py and verdict.py on synthetic run folders (DESIGN.md §8).
usage: ka_test.py <empty scratch dir>     prints one line per check and 'KA PASS n/n' (exit 0) or 'KA FAIL' (exit 1)
"""
import datetime, json, os, subprocess, sys

H = os.path.dirname(os.path.abspath(__file__))
TZ = datetime.timezone(datetime.timedelta(hours=-5))
T0 = 1797560000000
FLAGS_OK = ('     uintx MaxHeapSize                              = 33285996544                               {product} {ergonomic}\n'
            '     uint64_t MaxDirectMemorySize                   = 16642998272                               {product} {command line}\n'
            '     bool UseG1GC                                  = true                                      {product} {command line}\n')
FLAGS_2G = FLAGS_OK.replace('33285996544', '2147483648')
JVMARGS = ('CompileCommand: exclude org/apache/cassandra/utils/JVMStabilityInspector.forceHeapSpaceOomMaybe(Ljava/lang/OutOfMemoryError;)V\n'
           'INFO  [main] 2026-12-17 20:50:00,000 CassandraDaemon.java:600 - JVM Arguments: [-XX:+HeapDumpOnOutOfMemoryError, '
           '-XX:OnOutOfMemoryError=kill -9 %p, -Xmx31744M]\n')
HPROF = ('file x.hprof id_size 8 objects 9000000 shallow_bytes 33000000000\n'
         'byte[125000] count 250000 bytes 31254000000\n'
         'class org.apache.cassandra.transport.messages.QueryMessage count 249900 bytes 1\n'
         'class org.apache.cassandra.transport.Dispatcher$RequestProcessor count 249800 bytes 1\n')


def gcline(ms, dur, kind='Pause Young (Normal) (G1 Evacuation Pause)', a=20000, b=15000):
    ts = datetime.datetime.fromtimestamp(ms / 1000, TZ).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + '-0500'
    return f'[{ts}][100.000s][1][2][info] GC(1) {kind} {a}M->{b}M(31744M) {dur:.3f}ms\n'


def mk(d, name, flags=FLAGS_OK, stdout='', syslog='', run=None, ow=None, gc='', cg=None, hprof='', dmesg=''):
    p = os.path.join(d, name)
    os.makedirs(p, exist_ok=True)
    if flags is not None:
        open(p + '/V-flags.txt', 'w').write(flags)
    open(p + '/stdout.txt', 'w').write(JVMARGS + stdout)
    open(p + '/system.log', 'w').write(JVMARGS + syslog)
    if run is not False:
        r = dict(t0=T0, death_ms=None, end_ms=T0 + 600000, N=100, pid=4242, client=dict(connected=100))
        if isinstance(run, dict):
            r.update(run)
        open(p + '/run.json', 'w').write(json.dumps(r) if run != 'garbled' else '{garbled')
    if ow:
        open(p + '/oom-watch.json', 'w').write(json.dumps(ow))
    open(p + '/gc.log', 'w').write(gc)
    open(p + '/cg-poll.csv', 'w').write('ms,memory_current,oom_kill,max_events,server_conns\n' +
                                        ''.join(f'{a},1,{b},{c},100\n' for a, b, c in (cg or [(T0 + 1000, 0, 0)])))
    open(p + '/hprof-histo.txt', 'w').write(hprof)
    open(p + '/dmesg-oom.txt', 'w').write(dmesg)
    return p


def cls(p):
    out = subprocess.run([sys.executable, H + '/b27class.py', p], capture_output=True, text=True)
    open(p + '/class.json', 'w').write(out.stdout)
    return json.loads(out.stdout)


def main(d):
    checks = []
    low_gc = ''.join(gcline(T0 + 10000 * i, 50) for i in range(1, 50))
    # A heap OOM at t0 + 80 s; max events only after the OOM (dump page cache): valid
    a = cls(mk(d, 'A', stdout='java.lang.OutOfMemoryError: Java heap space\nDumping heap to x.hprof ...\n',
               run=dict(death_ms=T0 + 200000), ow=dict(first_oom_ms=T0 + 80000), gc=low_gc,
               cg=[(T0 + 1000, 0, 0), (T0 + 79000, 0, 0), (T0 + 120000, 0, 3)], hprof=HPROF))
    checks.append(('A heap OOM', (a['class'], a['t_endpoint_s'], a['invalid'], a['hprof']['values'], a['hprof']['value_share']),
                   ('HEAP-OOM', 80.0, [], 250000, 0.9471)))
    b = cls(mk(d, 'B', gc=low_gc))
    checks.append(('B none, low GC', (b['class'], b['service_loss'], b['invalid'], b['outcome']), ('NONE', False, [], 'NONE')))
    # C: 95 % STW from t0+100 s to t0+180 s (non-instrument Full GCs of 9.5 s every 10 s)
    sl_gc = low_gc + ''.join(gcline(T0 + 100000 + 10000 * i, 9500, 'Pause Full (G1 Compaction Pause)') for i in range(1, 9))
    c = cls(mk(d, 'C', gc=sl_gc))
    checks.append(('C service loss', (c['class'], c['service_loss'], c['max60_excl'] >= 0.9, c['outcome']),
                   ('NONE', True, True, 'NONE + service loss')))
    ins_gc = low_gc + ''.join(gcline(T0 + 100000 + 10000 * i, 9500, 'Pause Full (Heap Inspection Initiated GC)') for i in range(1, 9))
    c2 = cls(mk(d, 'C2', gc=ins_gc))
    checks.append(('C2 instrument pauses excluded', (c2['service_loss'], c2['max60_all'] >= 0.9, c2['max60_excl'] < 0.1),
                   (False, True, True)))
    dd = cls(mk(d, 'D', stdout='java.lang.OutOfMemoryError: Requested array size exceeds VM limit\n',
                run=dict(death_ms=T0 + 50000), ow=dict(first_oom_ms=T0 + 40000)))
    checks.append(('D VM limit', (dd['class'], dd['vm_limit_seen']), ('VMLIMIT', True)))
    e = cls(mk(d, 'E', stdout='java.lang.OutOfMemoryError: Direct buffer memory\n', run=dict(death_ms=T0 + 50000),
               ow=dict(first_oom_ms=T0 + 40000)))
    checks.append(('E direct OOM', e['class'], 'DIRECT-OOM'))
    e2 = cls(mk(d, 'E2', syslog='io.netty.util.internal.OutOfDirectMemoryError: failed to allocate\n'
                'java.lang.OutOfMemoryError: x\n', run=dict(death_ms=T0 + 50000)))
    checks.append(('E2 other OOM from system.log', e2['first_oom'][0], 'system.log'))
    f = cls(mk(d, 'F', flags=FLAGS_2G, gc=low_gc))
    checks.append(('F 2 GiB flags', (f['budget_ok'], 'budget flags' in f['invalid'], f['outcome']), (False, True, 'INVALID')))
    g = cls(mk(d, 'G', run=dict(client=dict(connected=50))))
    checks.append(('G connected < 0.95 N', any('connected' in w for w in g['invalid']), True))
    h = cls(mk(d, 'H', run='garbled', flags=None))
    checks.append(('H garbled run.json, no flags', (h['outcome'], 'no run.json' in h['invalid'], h['budget_ok']),
                   ('INVALID', True, False)))
    os.makedirs(d + '/H2', exist_ok=True)
    h2 = cls(d + '/H2')
    checks.append(('H2 empty folder', (h2['outcome'], h2['class']), ('INVALID', 'NONE')))
    i = cls(mk(d, 'I', run=dict(death_ms=T0 + 50000), cg=[(T0 + 1000, 0, 0), (T0 + 48000, 1, 1)]))
    checks.append(('I scope kill', (i['class'], 'scope oom_kill' in i['invalid']), ('KILL', True)))
    j = cls(mk(d, 'J', stdout='java.lang.OutOfMemoryError: Java heap space\n', run=dict(death_ms=T0 + 90000),
               ow=dict(first_oom_ms=T0 + 80000), cg=[(T0 + 1000, 0, 0), (T0 + 60000, 0, 2)]))
    checks.append(('J max before OOM', any('before the endpoint' in w for w in j['invalid']), True))
    k = cls(mk(d, 'K', run=dict(death_ms=T0 + 30000)))
    checks.append(('K died, no OOM line', k['class'], 'DIED'))
    gb = cls(mk(d, 'GB', gc='[garbage line Pause\nPause Young 12.0ms\n' + low_gc[:200]))
    checks.append(('GB garbled gc.log', gb['class'], 'NONE'))
    # verdicts

    def v(*pairs):
        out = subprocess.run([sys.executable, H + '/verdict.py'] + [f'{a}={d}/{b}/class.json' for a, b in pairs],
                             capture_output=True, text=True)
        return json.loads(out.stdout)['category']
    checks.append(('V1 3 OOM + DC none', v(('DT-1', 'A'), ('DT-2', 'A'), ('DT-3', 'A'), ('DC-1', 'B')), 'yes'))
    checks.append(('V2 3 none', v(('DT-1', 'B'), ('DT-2', 'B'), ('DT-3', 'B'), ('DC-1', 'B')), 'no – survives'))
    checks.append(('V3 service loss', v(('DT-1', 'C'), ('DT-2', 'B'), ('DT-3', 'C'), ('DC-1', 'B')), 'no – service loss only'))
    checks.append(('V4 2/3', v(('DT-1', 'A'), ('DT-2', 'B'), ('DT-3', 'A'), ('DC-1', 'B')), 'mixed / conditional'))
    checks.append(('V5 DC OOM', v(('DT-1', 'A'), ('DT-2', 'A'), ('DT-3', 'A'), ('DC-1', 'A')), 'mixed / conditional'))
    checks.append(('V6 VM limit not counted', v(('DT-1', 'A'), ('DT-2', 'D'), ('DT-3', 'A'), ('DC-1', 'B')), 'mixed / conditional'))
    checks.append(('V7 invalid run', v(('DT-1', 'A'), ('DT-2', 'F'), ('DT-3', 'A'), ('DC-1', 'B')), 'mixed / conditional'))
    checks.append(('V8 DC service loss', v(('DT-1', 'A'), ('DT-2', 'A'), ('DT-3', 'A'), ('DC-1', 'C')), 'mixed / conditional'))
    out = subprocess.run([sys.executable, H + '/verdict.py', f'DT-1={d}/A/class.json', f'DT-2={d}/nofile.json'],
                         capture_output=True, text=True)
    checks.append(('V9 missing files', json.loads(out.stdout)['category'], 'mixed / conditional'))
    npass = 0
    for name, got, want in checks:
        ok = got == want
        npass += ok
        print(f'{"PASS" if ok else "FAIL"} {name}: got {got} want {want}')
    print(f'KA {"PASS" if npass == len(checks) else "FAIL"} {npass}/{len(checks)}')
    return npass == len(checks)


if __name__ == '__main__':
    sys.exit(0 if main(sys.argv[1]) else 1)
