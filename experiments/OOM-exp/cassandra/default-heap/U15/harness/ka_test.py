#!/usr/bin/env python3
"""A17 U15 known-answer test of analyze.py and verdict.py on synthetic run folders (DESIGN.md §8).
usage: python3 -I ka_test.py <harness dir>   -> 'KA PASS n/n' or 'KA FAIL ...' (exit 1)
Sets: P (pass: 3 x heap OOM at W+700 after a stall at W+166, log zone UTC; D-C NONE), F (fail: 3 x no OOM, stall standing to the
cap -> write loss), N (no stall, no OOM -> invalid-T), M (malformed / NA: garbled poll and system.log, missing client files,
driver.log without W start, wrong budget flags)."""
import json, os, shutil, subprocess, sys, tempfile

H = sys.argv[1]
T0 = 1797000000.0  # 'native up' epoch
W0 = T0 + 40.0
SET = {'memtable_heap_space': '7936MiB', 'memtable_allocation_type': 'heap_buffers', 'memtable_cleanup_threshold': '0.33333334',
       'memtable_flush_writers': '2', 'concurrent_writes': '32', 'write_request_timeout': '2000ms', 'native_transport_max_threads': '128',
       'commitlog_total_space': '8192MiB', 'commitlog_segment_size': '32MiB', 'max_mutation_size': '16384KiB',
       'native_transport_max_frame_size': '16MiB', 'native_transport_rate_limiting_enabled': 'false', 'storage_compatibility_mode': 'CASSANDRA_4'}
COLS = 'epoch_ms eden surv old old_coll G1_Old_Generation_n G1_Old_Generation_ms G1_Young_Generation_n G1_Young_Generation_ms K_live K_all sw pflush applied K_global blocked_alloc pool_pending active pending completed ntr_active ntr_pending ntr_completed dropped_mut wr_timeouts cl_size'.split()


def utc(t):
    import datetime
    return datetime.datetime.utcfromtimestamp(t).strftime('%Y-%m-%dT%H:%M:%S,%f')[:-3]


def make(d, oom=True, stall=True, wend=700, tz=0, heap=33285996544, garble=False, nowstart=False, asserts=2):
    os.makedirs(os.path.join(d, 'logs'));
    os.makedirs(os.path.join(d, 'hist'))
    L = lambda p: os.path.join(d, 'logs', p)
    stop = 'node death' if oom else 'wmax'
    drv = ['%.3f 00:00:00 start label=x' % (T0 - 30), '%.3f 00:00:00 native up=1 pid=1' % T0]
    if not nowstart:
        drv.append('%.3f 00:00:00 W start sw0=0 applied0=0' % W0)
    drv.append('%.3f 00:00:00 stall check W+300: stalled=%s applied_delta10=%d issued_delta10=480 mutation_active=%d parked_in_allocate=32' % (W0 + 300, 'yes' if stall else 'no', 0 if stall else 470, 32 if stall else 1))
    drv.append('%.3f 00:00:00 W stop: %s after %d s' % (W0 + wend, stop, wend))
    open(L('driver.log'), 'w').write('\n'.join(drv) + '\n')
    open(L('vmflags.txt'), 'w').write('1:\n-XX:MaxHeapSize=%d -XX:InitialHeapSize=%d -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC -XX:ParallelGCThreads=23\n' % (heap, heap))
    json.dump(SET, open(L('settings.json'), 'w'))
    rows = [' '.join(COLS)]
    for s in range(-10, wend + 1):
        app = 48 * s if s < 166 or not stall else 48 * 166
        app = max(app, 0)
        r = dict.fromkeys(COLS, 0)
        r.update(epoch_ms=int((W0 + s) * 1000), applied=app, sw=(1 if s > 55 else 0) + (1 if s > 110 else 0), active=32 if stall and s > 166 else 1,
                 pending=max(0, 48 * (s - 166)) if stall else 0, K_all=100 * 2 ** 20, K_live=100 * 2 ** 20, cl_size=8000 * 2 ** 20)
        rows.append(' '.join(str(r[c]) for c in COLS))
    if garble:
        rows = rows[:5] + ['garbage line ###', '1 2 3'] + rows[5:8]
    open(L('poll.log'), 'w').write('\n'.join(rows) + '\n')
    sl = ['INFO  [main] %s PipelineConfigurator.java:148 - Starting listening for CQL clients on /127.0.0.1:9752 (unencrypted)...' % utc(T0 + tz * 3600)]
    for k in range(asserts):
        sl.append('INFO  [SlabPoolCleaner] %s ColumnFamilyStore.java:1055 - Enqueuing flush of u15.t, Reason: MEMTABLE_LIMIT, Usage: 2.584GiB (33%%) on-heap, 0B (0%%) off-heap' % utc(W0 + 55 * (k + 1) + tz * 3600))
        sl.append('ERROR [MemtablePostFlush:1] %s JVMStabilityInspector.java:70 - Exception in thread Thread[MemtablePostFlush:1,5,MemtablePostFlush]' % utc(W0 + 55 * (k + 1) + 3 + tz * 3600))
        sl.append('java.lang.AssertionError: Attempted serializing to buffer exceeded maximum of 65535 bytes: 70000')
        sl.append('ERROR [MemtablePostFlush:1] %s JVMStabilityInspector.java:70 - Exception in thread Thread[MemtablePostFlush:1,5,MemtablePostFlush]' % utc(W0 + 55 * (k + 1) + 3 + tz * 3600))
        sl.append('java.lang.NullPointerException: null')
        sl.append('\tat org.apache.cassandra.io.sstable.metadata.StatsMetadata$StatsMetadataSerializer.serialize(StatsMetadata.java:436)')
    if oom:
        sl.append('ERROR [Native-Transport-Requests-7] %s JVMStabilityInspector.java:196 - OutOfMemory error letting the JVM handle the error:' % utc(W0 + wend - 1 + tz * 3600))
    if garble:
        sl = ['\x00\xff garbled'] + sl[1:2]
    open(L('system.log'), 'w').write('\n'.join(sl) + '\n')
    open(L('stdout.txt'), 'w').write('java.lang.OutOfMemoryError: Java heap space\nDumping heap to /x.hprof ...\nHeap dump file created [33000000000 bytes in 60.0 secs]\n' if oom else 'normal\n')
    if oom:
        open(L('oom-grep.txt'), 'w').write('stdout.txt:1:java.lang.OutOfMemoryError: Java heap space\n')
    open(L('rss.log'), 'w').write(''.join('%d %d\n' % (int(W0 + s), 33 * 2 ** 20) for s in range(-10, wend + 1)))
    if not garble:
        for j in range(4):
            open(L('data%d.csv' % j), 'w').write('epoch_s,issued,capped_or_burst,ok,timeouts,errors,outstanding\n' +
                                                 ''.join('%d,%d,0,%d,0,0,0\n' % (int(W0 + s), 12 * s, 12 * min(s, 166)) for s in range(0, wend + 1)))
            json.dump({'issued': 12 * wend, 'capped': 0, 'ok': 12 * 166, 'timeouts': 12 * (wend - 166), 'errors': 0}, open(L('data%d.json' % j), 'w'))
    json.dump({'mode': 'delete', 'bound_bytes': 70000, 'issued': wend, 'ok': 0, 'timeouts': 0, 'errors': 0, 'invalid_request': 0, 'first_errors': []}, open(L('poison.json'), 'w'))
    open(os.path.join(d, 'hist/dump-hist.txt'), 'w').write('total shallow 30500 MiB, objects 1\norg.apache.cassandra.db.Mutation: 22000\nbyte[] == 1,048,576 B: 29800 arrays, 29800.0 MiB\norg.apache.cassandra.service.StorageProxy$4: 22000\n')


def analyze(d):
    r = subprocess.run([sys.executable, '-I', os.path.join(H, 'analyze.py'), d], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    return r.returncode, (json.loads(r.stdout.splitlines()[-1]) if r.stdout.strip() else None), r.stderr[-300:]


def verdict(base):
    r = subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), base], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    return json.loads(r.stdout) if r.returncode == 0 else {'rc': r.returncode, 'err': r.stderr[-300:]}


checks = []


def ck(name, got, want):
    checks.append((name, got == want, got, want))


tmp = tempfile.mkdtemp(prefix='ka-u15-')
try:
    # P: pass set, log zone UTC-7 (as the node clock) to exercise the calibration
    P = os.path.join(tmp, 'P')
    for n in ('DT-1', 'DT-2', 'DT-3'):
        make(os.path.join(P, n), oom=True, stall=True, wend=700, tz=-7)
    make(os.path.join(P, 'DC-1'), oom=False, stall=False, wend=900, tz=-7, asserts=0)
    rc, a, err = analyze(os.path.join(P, 'DT-1'))
    ck('P analyze rc', rc, 0)
    ck('P oom', a['oom'], True)
    ck('P hotspot heap OOM', a['hotspot_oom_stdout'], True)
    ck('P death W+', a['death_W_rel_s'], 700.0)
    ck('P failed flushes', a['assert_65535_n'], 2)
    ck('P stalled', a['stalled'], 'yes')
    ck('P failed flushes (postflush)', a['postflush_exc_n'], 2)
    ck('P applied flat from', a['applied_flat_from_W_s'], 166)
    ck('P log tz', a['log_tz_hours'], -7)
    ck('P OOM line W+ (tz-corrected)', a['oom_first_W_rel_s'], 699.0)
    ck('P flags heap', a['vmflag_MaxHeapSize'], 33285996544)
    ck('P dump SP4', a['dump']['SP4'], '22000')
    for n in ('DT-2', 'DT-3', 'DC-1'):
        analyze(os.path.join(P, n))
    v = verdict(P)
    ck('P verdicts', [r['verdict'] for r in v['runs']], ['HEAP_OOM'] * 3 + ['NONE'])
    ck('P dt', v['dt_n_oom'], '3/3')
    ck('P category', v['category'], 'yes')
    # F: no OOM, stall standing to the cap
    F = os.path.join(tmp, 'F')
    for n in ('DT-1', 'DT-2', 'DT-3'):
        make(os.path.join(F, n), oom=False, stall=True, wend=1800)
        analyze(os.path.join(F, n))
    make(os.path.join(F, 'DC-1'), oom=False, stall=False, wend=900, asserts=0)
    rc, a, err = analyze(os.path.join(F, 'DC-1'))
    ck('F DC oom', a['oom'], False)
    ck('F DC stalled', a['stalled'], 'no')
    v = verdict(F)
    ck('F verdicts', [r['verdict'] for r in v['runs']], ['NONE'] * 4)
    ck('F write loss', [r['write_loss'] for r in v['runs']], [True, True, True, False])
    ck('F category', v['category'], 'no – service loss only')
    # N: no stall, no OOM in D-T -> invalid-T; category mixed
    N = os.path.join(tmp, 'N')
    for n in ('DT-1', 'DT-2', 'DT-3'):
        make(os.path.join(N, n), oom=False, stall=False, wend=1800, asserts=0)
        analyze(os.path.join(N, n))
    make(os.path.join(N, 'DC-1'), oom=False, stall=False, wend=900, asserts=0)
    analyze(os.path.join(N, 'DC-1'))
    v = verdict(N)
    ck('N verdicts', [r['verdict'] for r in v['runs']], ['INVALID(invalid-T: no stall)'] * 3 + ['NONE'])
    ck('N category', v['category'], 'mixed / conditional')
    # M: malformed / NA
    M = os.path.join(tmp, 'M')
    make(os.path.join(M, 'DT-1'), oom=True, stall=True, wend=700, garble=True)
    rc, a, err = analyze(os.path.join(M, 'DT-1'))
    ck('M garbled analyze rc', rc, 0)
    ck('M garbled tz NA', a['log_tz_hours'], None)
    ck('M garbled issued 0', a['data_totals']['issued'], 0)
    make(os.path.join(M, 'DT-2'), oom=True, stall=True, wend=700, heap=16642998272)
    analyze(os.path.join(M, 'DT-2'))
    make(os.path.join(M, 'DT-3'), oom=True, stall=True, wend=700, nowstart=True)
    rc, a, err = analyze(os.path.join(M, 'DT-3'))
    ck('M no W start', a.get('error'), 'no W start')
    os.makedirs(os.path.join(M, 'DC-1'))  # empty: no analysis.json
    v = verdict(M)
    ck('M verdicts', [r['verdict'].split('(')[0] + ('(' + r['verdict'].split('(')[1][:6] if '(' in r['verdict'] else '') for r in v['runs']],
       ['INVALID(no loa', 'INVALID(budget', 'INVALID(no W: ', 'INVALID(no W: '])
    ck('M category', v['category'], 'mixed / conditional')
finally:
    shutil.rmtree(tmp)
ok = sum(c[1] for c in checks)
for c in checks:
    if not c[1]:
        print('FAIL %s: got %r want %r' % (c[0], c[2], c[3]))
print('KA %s %d/%d' % ('PASS' if ok == len(checks) else 'FAIL', ok, len(checks)))
sys.exit(0 if ok == len(checks) else 1)
