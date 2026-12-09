#!/usr/bin/env python3
"""Live known-answer test of measure-lib against KnownAnswer.java (run ON A NODE, under the node lock).

  python3 known_answer.py <JAVA_HOME> <workdir> [--port 47123]

Holds K x byte[S] on the heap, D bytes of direct ByteBuffer and U bytes of Unsafe memory, then checks that the
library reads exactly those amounts back. Writes <workdir>/known-answer.json and exits 0 only if every check passes.
"""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jvm

K, S, D, U = 1000, 100000, 64 << 20, 96 << 20
a8 = lambda x: (x + 7) // 8 * 8


def main():
    home, work = sys.argv[1], sys.argv[2]
    port = int(sys.argv[sys.argv.index('--port') + 1]) if '--port' in sys.argv else 47123
    os.makedirs(work, exist_ok=True)
    for f in ('go', 'exit'):
        if os.path.exists(os.path.join(work, f)):
            os.remove(os.path.join(work, f))
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'KnownAnswer.java')
    subprocess.run(['/usr/lib/jvm/java-8-openjdk-amd64/bin/javac', '-nowarn', '-d', work, src], check=True,
                   stderr=subprocess.DEVNULL)
    log = os.path.join(work, 'ka.log')
    p = subprocess.Popen([home + '/bin/java', '-Xms512m', '-Xmx512m', '-XX:NativeMemoryTracking=summary',
                          '-XX:MaxDirectMemorySize=1g', '-cp', work, 'KnownAnswer', work, str(K), str(S), str(D),
                          str(U), str(port)], stdout=open(log, 'w'), stderr=subprocess.STDOUT, start_new_session=True)
    checks, info = [], {}

    def check(name, ok, got, want):
        checks.append({'check': name, 'pass': bool(ok), 'got': got, 'want': want})

    try:
        jvm.wait_log(log, r'^PHASE0', 60)
        check('pids() finds the JVM', p.pid in jvm.pids(r'KnownAnswer'), jvm.pids(r'KnownAnswer'), p.pid)
        jvm.direct(p.pid)                                   # starts the local JMX agent BEFORE the baseline
        base = {'heap': jvm.live_heap(p.pid, classes=['KnownAnswer$Marker']), 'direct': jvm.direct(p.pid),
                'proc': jvm.proc(p.pid)}
        open(os.path.join(work, 'go'), 'w').close()
        t_port = jvm.wait_port('localhost', port, 60)
        jvm.wait_log(log, r'^PHASE1', 60)
        mx_used_no_gc = jvm.jmx(p.pid, 'java.lang:type=Memory', 'HeapMemoryUsage')['HeapMemoryUsage.used']
        held = {'heap': jvm.live_heap(p.pid, classes=['KnownAnswer$Marker']), 'direct': jvm.direct(p.pid),
                'proc': jvm.proc(p.pid)}
        # heap: K markers (16 B each, compressed oops) + K byte[S] (16 B header) + the ArrayList and its array
        want_heap = K * (16 + a8(16 + S)) + a8(16 + 4 * K) + 24
        dh = held['heap']['live_bytes'] - base['heap']['live_bytes']
        check('live heap delta = K*(S+32)+list (±512 KiB)', abs(dh - want_heap) <= 512 << 10, dh, want_heap)
        mk = held['heap']['classes']['KnownAnswer$Marker']['instances']
        check('Marker instances exactly K', mk == K, mk, K)
        bd = held['direct']['bufferpool_direct']['MemoryUsed'] - base['direct']['bufferpool_direct']['MemoryUsed']
        check('BufferPool direct MemoryUsed delta exactly D', bd == D, bd, D)
        bc = held['direct']['bufferpool_direct']['Count'] - base['direct']['bufferpool_direct']['Count']
        check('BufferPool direct Count delta 1', bc == 1, bc, 1)
        if held['direct']['nmt'] is None:
            raise RuntimeError('NMT not read although the JVM runs with -XX:NativeMemoryTracking=summary')
        cat = 'Internal' if held['direct']['nmt'].get('Internal', {}).get('committed', 0) > U else 'Other'
        nd = held['direct']['nmt'][cat]['committed'] - base['direct']['nmt'][cat]['committed']
        check('NMT %s delta in [D+U-64KiB, D+U+4MiB] (Unsafe seen)' % cat,
              D + U - (64 << 10) <= nd <= D + U + (4 << 20), nd, D + U)
        rd = held['proc']['RssAnon'] - base['proc']['RssAnon']
        check('RssAnon delta >= D+U-1MiB', rd >= D + U - (1 << 20), rd, '>= %d' % (D + U))
        check('wait_port waited for the 2 s listen delay', 1.5 <= t_port <= 30, t_port, '1.5-30 s')
        import io
        buf = io.StringIO()
        jvm.poll(p.pid, 500, 3, ['java.lang:type=Memory#HeapMemoryUsage.used'], out=buf)
        rows = [l for l in buf.getvalue().splitlines()[1:] if l.strip()]
        check('poll 500 ms x 3 s gives >= 5 samples', len(rows) >= 5, len(rows), '>= 5')
        lo = jvm.leftovers(ports=(port,))
        check('leftovers sees the running JVM and its port',
              (not lo['clean']) and any(x['pid'] == p.pid for x in lo['processes']) and port in lo['listening'],
              {'pids': [x['pid'] for x in lo['processes']], 'listening': lo['listening']}, 'pid and port present')
        self_used = int(open(log).read().split('SELF used-after-System.gc ')[1].split()[0])
        info = {'jdk': jvm.java_home(p.pid), 'library': jvm.version(),
                'TLAB/eden demo (not checked)': {
                    'histogram live bytes': held['heap']['live_bytes'],
                    'MemoryMXBean used right after System.gc (self)': self_used,
                    'MemoryMXBean used, no GC (JMX)': mx_used_no_gc,
                    'self minus histogram': self_used - held['heap']['live_bytes']},
                'histogram seconds': held['heap']['seconds']}
        open(os.path.join(work, 'exit'), 'w').close()
        t_exit = jvm.wait_exit(p.pid, 60)
        p.wait(10)
        check('wait_exit returns after the JVM exits', not os.path.exists('/proc/%d' % p.pid), t_exit, 'gone')
        lo2 = jvm.leftovers(ports=(port,))
        check('leftovers clean after exit (this test only)',
              not any('KnownAnswer' in x['args'] for x in lo2['processes']) and not lo2['listening'],
              lo2['processes'], [])
    finally:
        if p.poll() is None:
            p.kill(); p.wait()
    out = {'checks': checks, 'info': info}
    json.dump(out, open(os.path.join(work, 'known-answer.json'), 'w'), indent=1)
    for c in checks:
        print('%-4s %-55s got=%s want=%s' % ('PASS' if c['pass'] else 'FAIL', c['check'], c['got'], c['want']))
    print(json.dumps(info, indent=1))
    bad = sum(not c['pass'] for c in checks)
    print('known-answer (%s): %d/%d pass' % (home, len(checks) - bad, len(checks)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
