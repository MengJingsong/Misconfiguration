#!/usr/bin/env python3
"""Known-answer tests for verdict.py (and analyze.py / a2.py on the same fixtures). usage: kat.py <scratch dir>
Builds synthetic run log dirs, runs verdict.run / verdict.category, compares with expected answers, prints PASS/FAIL."""
import json, os, shutil, subprocess, sys, time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verdict  # noqa: E402

S = sys.argv[1]
shutil.rmtree(S, ignore_errors=True); os.makedirs(S)
T0 = 1_800_000_000.0           # JVM start epoch (fixture)
TCL = T0 + 100.0               # clients start
GOOD = '-XX:MaxHeapSize=33285996544 -XX:MaxDirectMemorySize=16642998272 -XX:ParallelGCThreads=23 -XX:+UseG1GC'


def ts(ep):
    return datetime.fromtimestamp(ep).strftime('%Y-%m-%dT%H:%M:%S.%f')[:23] + '-0500'


def mk(name, flags=GOOD, gc=(), node_out='', died_at=None, oomseen=None, mem_oomk_at=None, clients=16, client_lines=True,
       garbage=False, no_clients_line=False, histo=None):
    L = os.path.join(S, name, 'logs'); os.makedirs(os.path.join(L, 'clients'))
    sm = ['RUN %s heap=unset guard=64G table=s16m mode=set c=16 golden=golden extra=- window=3600 start_epoch=%d' % (name, T0)]
    if not no_clients_line:
        sm.append('CLIENTS start epoch=%.3f table=s16m mode=set c=16' % TCL)
    if died_at is not None:
        sm.append('DAEMON DIED at epoch=%.3f t=%ds' % (TCL + died_at, died_at))
        sm.append('OUTCOME-RAW died')
    else:
        sm.append('OUTCOME-RAW survived')
    open(os.path.join(L, 'summary-raw.txt'), 'w').write('\n'.join(sm) + '\n')
    if flags is not None:
        open(os.path.join(L, 'vm-flags.txt'), 'w').write('12345:\n' + flags + '\n')
    lines = []
    for (t, kind, b, a, ms) in gc:      # t = s after clients start at pause end
        up = TCL + t - T0
        lines.append('[%s][%.3fs] GC(%d) %s %dM->%dM(31744M) %.3fms' % (ts(T0 + up), up, len(lines), kind, b, a, ms))
    if garbage:
        lines += ['[garbage][x] GC(1) Pause Full nonsense', 'not a gc line', '[%s][abc] GC(2) Pause Young' % ts(T0)]
    open(os.path.join(L, 'gc-pauses.log'), 'w').write('\n'.join(lines) + '\n')
    open(os.path.join(L, 'node.out'), 'w').write(node_out)
    if oomseen is not None:
        open(os.path.join(L, 'oomseen.txt'), 'w').write('%.3f java.lang.OutOfMemoryError: x\n' % (TCL + oomseen))
    mem = []
    for k in range(0, 200, 10):
        ok = 1 if (mem_oomk_at is not None and k >= mem_oomk_at) else 0
        mem.append('%d %d %d %d' % ((TCL + k) * 1000, 34 * 2**30, ok, 33 * 2**20))
    if garbage:
        mem.append('garbage line'); mem.append('NA NA NA')
    open(os.path.join(L, 'memory.txt'), 'w').write('\n'.join(mem) + '\n')
    if client_lines:
        for i in range(clients):
            open(os.path.join(L, 'clients', 'r.%03d' % i), 'w').write(
                '%d %d %.3f %.3f error -1 -1 OperationTimedOut\n' % (i, i % 8, TCL + 0.1, TCL + 60.1))
    if histo:
        open(os.path.join(L, 'histo-end.txt'), 'w').write(histo)
    return L


def thrash(t_from, t_to, step=4.0, ms=3900.0):
    out = []; t = t_from
    while t <= t_to:
        out.append((t, 'Pause Full (G1 Evacuation Pause)', 31740, 31720, ms)); t += step
    return out


LIGHT = [(t, 'Pause Young (Normal) (G1 Evacuation Pause)', 2000, 300, 40.0) for t in range(5, 3600, 30)]
HEAPOOM = 'java.lang.OutOfMemoryError: Java heap space\nDumping heap to /x/java_pid1.hprof ...\n'
cases = [
    # name, kwargs, expected endpoint, extra checks
    ('oom_1350_after_thrash', dict(gc=thrash(40, 1340), node_out=HEAPOOM, oomseen=1350, died_at=1700),
     'heap_OOM', {'t_oom': 1350.0, 'oom_by_180': False, 'oom_by_2790': True}),
    ('oom_150', dict(gc=LIGHT[:5], node_out=HEAPOOM, oomseen=150, died_at=400), 'heap_OOM', {'oom_by_180': True}),
    ('oom_line_death_only', dict(gc=LIGHT[:3], node_out=HEAPOOM, died_at=700), 'heap_OOM', {'t_oom': 700.0}),
    ('oom_after_cap', dict(gc=thrash(40, 3600), node_out=HEAPOOM, oomseen=3700), 'service_loss', {'oom_after_cap': True}),
    ('alive_thrash', dict(gc=thrash(40, 3600)), 'service_loss', {'sl_total_min': 3400}),
    ('alive_light', dict(gc=LIGHT), 'none', {}),
    ('instrument_gc_ignored', dict(gc=LIGHT + [(3590, 'Pause Full (Heap Inspection Initiated GC)', 31000, 30000, 59000.0), (3700, 'Pause Full (G1 Evacuation Pause)', 31000, 30000, 59000.0)]), 'none', {}),
    ('thrash_40s_only', dict(gc=thrash(100, 140)), 'none', {}),
    ('flags_15872', dict(flags='-XX:MaxHeapSize=16642998272 -XX:MaxDirectMemorySize=16642998272', gc=LIGHT), 'INVALID', {}),
    ('no_vmflags', dict(flags=None, gc=LIGHT), 'INVALID', {}),
    ('no_clients_start', dict(gc=LIGHT, no_clients_line=True), 'INVALID', {}),
    ('workload_not_run', dict(gc=LIGHT, client_lines=False), 'INVALID', {}),
    ('cgroup_kill', dict(gc=LIGHT, died_at=120, mem_oomk_at=110), 'INVALID', {}),
    ('cgroup_kill_after_oome', dict(gc=LIGHT, node_out=HEAPOOM, oomseen=100, died_at=200, mem_oomk_at=150), 'heap_OOM', {}),
    ('vm_limit_only', dict(gc=LIGHT, node_out='java.lang.OutOfMemoryError: Requested array size exceeds VM limit\n', oomseen=90, died_at=300), 'vm_limit', {}),
    ('vm_limit_and_heap', dict(gc=LIGHT, node_out='java.lang.OutOfMemoryError: Requested array size exceeds VM limit\n' + HEAPOOM, oomseen=90, died_at=300), 'heap_OOM', {}),
    ('direct_oom', dict(gc=LIGHT, node_out='java.lang.OutOfMemoryError: Direct buffer memory\n', oomseen=90, died_at=300), 'OOM_other', {}),
    ('compilecommand_only', dict(gc=LIGHT, node_out='CompileCommand: exclude Ljava/lang/OutOfMemoryError;\n'), 'none', {}),
    ('dead_no_oom', dict(gc=LIGHT, died_at=300), 'INVALID', {}),
    ('malformed_na', dict(gc=(), garbage=True, histo='garbage\nno total\n'), 'none', {'max60': None}),
    ('histo_parse', dict(gc=LIGHT, histo=' num     #instances         #bytes  class name (module)\n'
                                      '   1:     232000000     7424000000  org.apache.cassandra.db.rows.ArrayCell\n'
                                      'Total     900000000    31000000000\n'), 'none', {'ArrayCell': 232000000, 'total_B': 31000000000}),
]
npass = nfail = 0
res = {}
for name, kw, exp, chk in cases:
    L = mk(name, **kw)
    r = verdict.run(L, 3600.0)
    res[name] = r
    ok = r['endpoint'] == exp
    notes = []
    for k, v in chk.items():
        if k == 'sl_total_min':
            good = r['gc']['sl_total_s'] >= v
        elif k == 'max60':
            good = r['gc']['max60'] == v
        elif k in ('ArrayCell', 'total_B'):
            good = (r['histo_end'] or {}).get(k) == v
        else:
            good = r.get(k) == v
        ok = ok and good
        if not good:
            notes.append('%s=%r' % (k, r.get(k)))
    print('%s run %-26s expected %-12s got %-12s %s %s' % ('PASS' if ok else 'FAIL', name, exp, r['endpoint'],
                                                          r.get('invalid_reason') or '', ' '.join(notes)))
    npass += ok; nfail += not ok
E = lambda e: {'endpoint': e}
cat_cases = [
    ([E('heap_OOM')] * 3, E('none'), 'yes'),
    ([E('none')] * 3, E('none'), 'no – survives'),
    ([E('service_loss'), E('service_loss'), E('none')], E('none'), 'no – service loss only'),
    ([E('service_loss')] * 3, E('service_loss'), 'no – service loss only'),
    ([E('service_loss'), E('vm_limit'), E('service_loss')], E('none'), 'no – service loss only'),
    ([E('heap_OOM'), E('service_loss'), E('service_loss')], E('none'), 'mixed / conditional'),
    ([E('heap_OOM')] * 3, E('heap_OOM'), 'mixed / conditional'),
    ([E('heap_OOM'), E('OOM_other'), E('heap_OOM')], E('none'), 'mixed / conditional'),
    ([E('heap_OOM'), E('heap_OOM'), E('INVALID')], E('none'), 'incomplete'),
    ([E('heap_OOM')] * 3, None, 'incomplete'),
    ([E('heap_OOM')] * 3, E('INVALID'), 'incomplete'),
]
for dts, dc, exp in cat_cases:
    got = verdict.category(dts, dc)
    ok = got == exp
    print('%s category %s + %s expected %s got %s' % ('PASS' if ok else 'FAIL', [d['endpoint'] for d in dts],
                                                       dc and dc['endpoint'], exp, got))
    npass += ok; nfail += not ok
# stage-2 analyze.py / a2.py must at least run on the fixtures (they are stage 2's instruments, unchanged)
for name in ('oom_1350_after_thrash', 'alive_thrash', 'malformed_na'):
    L = os.path.join(S, name, 'logs')
    a = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'analyze.py'), L], capture_output=True, text=True)
    ok = a.returncode == 0 and a.stdout.startswith('RUN ')
    print('%s analyze.py on %s rc=%d %s' % ('PASS' if ok else 'FAIL', name, a.returncode, (a.stdout.splitlines() or [''])[1][:90] if ok else a.stderr[-200:]))
    npass += ok; nfail += not ok
print('KAT total pass=%d fail=%d' % (npass, nfail))
json.dump(res, open(os.path.join(S, 'kat-results.json'), 'w'), indent=1, sort_keys=True)
sys.exit(1 if nfail else 0)
