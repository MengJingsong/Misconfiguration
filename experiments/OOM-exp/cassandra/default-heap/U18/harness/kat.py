#!/usr/bin/env python3
"""A17 U18 (new, 2026-12-10): known-answer tests of verdict.py and gcsum.py on synthetic run folders.
Usage: python3 -I kat.py <scratch dir>   (prints one line per check and 'KAT n/m'; exit 1 on any failure)."""
import json, os, shutil, subprocess, sys

H = os.path.dirname(os.path.abspath(__file__))
S = sys.argv[1]; shutil.rmtree(S, ignore_errors=True); os.makedirs(S)
FL_OK = 'uintx MaxHeapSize=33285996544\nuint64_t MaxDirectMemorySize=16642998272\n'
FL_16G = 'uintx MaxHeapSize=16642998272\nuint64_t MaxDirectMemorySize=16642998272\n'
OPT = ('INFO JVM Arguments: [-XX:OnOutOfMemoryError=kill -9 %p, -XX:+HeapDumpOnOutOfMemoryError]\n'
       'CompileCommand: exclude org/apache/cassandra/utils/JVMStabilityInspector.forceHeapSpaceOomMaybe(Ljava/lang/OutOfMemoryError;)V\n')


def client(kind, k, payload=True):
    l = []
    for c in range(k):
        l.append('HANDSHAKE_OK conn=%d use=12 max=12 t=1000' % c)
        for i in (1, 2, 3):
            l.append('SENT conn=%d kind=W id=%d L=16 bytes=38 total=1 t=1100' % (c, i))
    l.append('PRE_W_DONE conns=%d t=1200' % k)
    if payload:
        for c in range(k):
            l.append('SENT conn=%d kind=%s id=4 L=2040109465 bytes=26 total=1 t=2000' % (c, kind))
    return '\n'.join(l) + '\n'


def probe(n_after, ok_after):
    l = ['epoch_ms,latency_ms,outcome'] + ['1500,2,ok'] * 5
    l += ['%d,2,%s' % (3000 + i, 'ok' if i < ok_after else 'err:conn') for i in range(n_after)]
    return '\n'.join(l) + '\n'


def mk(name, kind='HEAP', k=17, flags=FL_OK, stdout=OPT, died=True, exitc=137, s_ok=1, end='END', payload=True,
       pa=31, pok=0, alive=None):
    R = os.path.join(S, name); os.makedirs(R)
    res = 'run=%s kind=%s conns=%d jfr=0\nS1=%d/%d S2=x\n' % (name, kind, k, k, k)
    if died:
        res += 't_send=2000 t_death=7400 dt_ms=5400\n'
    elif alive is not False:
        res += 't_send=2000 alive_60s\n'
    else:
        res += 't_send=2000\n'
    res += 'banner_vm=0 banner_heap=0 exit=%s kill9=1 dump=0 S_ok=%d\nDONE\n' % (exitc, s_ok)
    files = {'result.txt': res, 'stdout.log': stdout, 'vm-flags.txt': flags, 'client.log': client(kind, k, payload),
             'probe.csv': probe(pa, pok), 'driver.txt': '1 00:00:00 run\n2 00:00:01 %s\n' % end if end else '1 00:00:00 run\n'}
    if exitc is not None:
        files['exit.txt'] = 'exit=%s 7400\n' % exitc
    for f, c in files.items():
        open(os.path.join(R, f), 'w').write(c)
    return R


HEAPB = OPT + 'java.lang.OutOfMemoryError: Java heap space\nDumping heap to x.hprof ...\n# java.lang.OutOfMemoryError: Java heap space\n'
VMB = OPT + '# java.lang.OutOfMemoryError: Requested array size exceeds VM limit\n'
DIRB = OPT + 'java.lang.OutOfMemoryError: Direct buffer memory\n'
cases = [
    ('heap', dict(stdout=HEAPB), 'heap_OOM'),
    ('alive_ok', dict(died=False, exitc=143, pa=120, pok=120, kind='C768'), 'none'),
    ('alive_gc_loss', dict(died=False, exitc=143, pa=120, pok=40), 'service_loss'),
    ('vmlimit', dict(stdout=VMB), 'OOM_vmlimit'),
    ('direct', dict(stdout=DIRB), 'OOM_other'),
    ('dead_nobanner', dict(), 'dead_other'),
    ('heap_alive', dict(stdout=HEAPB, died=False, exitc=143, pa=10, pok=10), 'heap_OOM_nokill'),
    ('budget16g', dict(stdout=HEAPB, flags=FL_16G), 'INVALID'),
    ('s_fail', dict(stdout=HEAPB, s_ok=0), 'INVALID'),
    ('no_end', dict(stdout=HEAPB, end=None), 'INVALID'),
    ('end_invalid', dict(stdout=HEAPB, end='END INVALID start'), 'INVALID'),
    ('no_payload', dict(stdout=HEAPB, payload=False), 'INVALID'),
    ('malformed', dict(stdout='', flags='garbage', exitc=None, end='END', died=False, alive=False), 'INVALID'),
]
n = ok = 0
for name, kw, want in cases:
    got = json.loads(subprocess.check_output([sys.executable, '-I', os.path.join(H, 'verdict.py'), 'run', mk(name, **kw)]))
    n += 1; ok += got['endpoint'] == want
    print('%-4s run %-14s want %-16s got %-16s %s' % ('OK' if got['endpoint'] == want else 'FAIL', name, want,
                                                      got['endpoint'], got.get('reason', '')))


def series(name, dts, dc):
    D = os.path.join(S, 'series-' + name); os.makedirs(D)
    for i, kw in enumerate(dts, 1):
        os.rename(mk('tmp', **kw), os.path.join(D, 'D-T-%d' % i))
    if dc is not None:
        os.rename(mk('tmp', **dc), os.path.join(D, 'D-C-1'))
    return D


H3 = dict(stdout=HEAPB); C0 = dict(died=False, exitc=143, pa=120, pok=120, kind='C768')
NONE = dict(died=False, exitc=143, pa=120, pok=120); SL = dict(died=False, exitc=143, pa=120, pok=10)
sc = [
    ('yes', [H3, H3, H3], C0, 'yes'),
    ('survives', [NONE, NONE, NONE], C0, 'no – survives'),
    ('sl', [SL, NONE, SL], C0, 'no – service loss only'),
    ('mixed2of3', [H3, H3, NONE], C0, 'mixed / conditional'),
    ('dc_oom', [H3, H3, H3], H3, 'mixed / conditional'),
    ('vml', [dict(stdout=VMB), NONE, NONE], C0, 'mixed / conditional'),
    ('no_dc', [H3, H3, H3], None, 'incomplete'),
    ('one_invalid', [H3, H3, dict(stdout=HEAPB, s_ok=0)], C0, 'incomplete'),
]
for name, dts, dc, want in sc:
    got = json.loads(subprocess.check_output([sys.executable, '-I', os.path.join(H, 'verdict.py'), 'category',
                                              series(name, dts, dc)]))
    n += 1; ok += got['category'] == want
    print('%-4s category %-12s want %-24s got %-24s %s' % ('OK' if got['category'] == want else 'FAIL', name, want,
                                                            got['category'], got['dt']))
# gcsum.py: two pauses of 0.5 s and 4.5 s within 10 s -> STW share 0.5; humongous max 1952; malformed -> NA
G = os.path.join(S, 'gc.log')
open(G, 'w').write(
    '[2026-12-10T00:00:00.000-0700][100.000s][1][2][info ] GC(9) Humongous regions: 1952->1952\n'
    '[2026-12-10T00:00:00.000-0700][100.000s][1][2][info ] GC(9) Pause Full (G1 Humongous Allocation) 31292M->31292M(31744M) 500.000ms\n'
    '[2026-12-10T00:00:00.000-0700][105.000s][1][2][info ] GC(10) Pause Young (Normal) (G1 Evacuation Pause) 300M->100M(31744M) 4500.000ms\n'
    'garbage line\n')
o = subprocess.check_output([sys.executable, '-I', os.path.join(H, 'gcsum.py'), G]).decode()
good = 'humongous_regions_max 1952' in o and 'max_stw_share_10s 0.500' in o and "'Pause Full (G1 Humongous Allocation)': 1" in o
n += 1; ok += good; print('%-4s gcsum fixture: %s' % ('OK' if good else 'FAIL', ' | '.join(o.splitlines())))
B = os.path.join(S, 'bad.log'); open(B, 'w').write('nothing here\n')
o = subprocess.check_output([sys.executable, '-I', os.path.join(H, 'gcsum.py'), B]).decode()
good = 'max_stw_share_10s NA' in o and 'humongous_regions_max NA' in o
n += 1; ok += good; print('%-4s gcsum malformed: %s' % ('OK' if good else 'FAIL', ' | '.join(o.splitlines())))
print('KAT %d/%d' % (ok, n))
sys.exit(0 if ok == n else 1)
