#!/usr/bin/env python3
"""R22 A17 known-answer check of analyze.py (stage 2, unchanged) + verdict.py on synthetic run folders.
usage: kat.py <scratch dir> <harness dir>   -> prints PASS/FAIL per case and a total; exit 1 on any FAIL."""
import json, os, subprocess, sys, shutil

S, H = sys.argv[1], sys.argv[2]
HDR = ('epoch_ms eden surv old old_coll G1_Old_Generation_n G1_Old_Generation_ms G1_Young_Generation_n G1_Young_Generation_ms '
       'K_rt sw_rt wl_rt K_blob sw_blob wl_blob K_all active pending completed ntr_active ntr_pending ntr_completed hints_inprog '
       'hints_total dropped_mut wr_timeouts cl_size')
WS = 1796880000  # W start epoch (s)
GOOD_FLAGS = '-XX:MaxHeapSize=33285996544 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC\n'
BAD_FLAGS = '-XX:MaxHeapSize=16642998272 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC\n'


def gcline(t, kind, before, after, ms, n):
    from datetime import datetime, timezone, timedelta
    ts = datetime.fromtimestamp(t, timezone(timedelta(hours=-7))).strftime('%Y-%m-%dT%H:%M:%S.%f')[:23] + '-0700'
    return '[%s][%.3fs][info ][gc       ] GC(%d) %s %dM->%dM(31744M) %.3fms\n' % (ts, t - WS + 100, n, kind, before, after, ms)


def make(name, W=600, dead=False, banner=None, dump_at=None, entry=(32, 400), flags=GOOD_FLAGS, flush=None, stw_full=False,
         na_rows=False, no_gc=False, gap_at=None, no_done=False, done_word=None, fill_switch=0, stop='wmax'):
    d = os.path.join(S, name)
    shutil.rmtree(d, ignore_errors=True)
    L = os.path.join(d, 'logs')
    os.makedirs(L)
    os.makedirs(os.path.join(d, 'hist'))
    we = WS + W
    drv = ['%d.000 00:00:00 start label=%s' % (WS - 300, name), '%d.000 00:00:00 W start I0=1 sw_rt0=0' % WS,
           '%d.000 00:00:40 entry check W+40: active=%s pending=%s' % (WS + 40, entry[0], entry[1])]
    if dump_at is not None:
        drv.append('%d.000 00:00:00 dump file appeared at W+%d' % (WS + dump_at, dump_at))
    drv.append('%d.000 00:00:00 W stop: %s after %d s' % (we, stop, W))
    open(os.path.join(L, 'driver.log'), 'w').write('\n'.join(drv) + '\n')
    if not no_done:
        open(os.path.join(d, 'DONE'), 'w').write(done_word or 'alive=%d why=%s switch_at= dump_at=%s\n' % (0 if dead else 1, stop, dump_at or ''))
    open(os.path.join(L, 'vmflags.txt'), 'w').write(flags)
    json.dump({'tombstones': 2458000, 'partitions': 1, 'K_after': 1248700000, 'K_per_tombstone': 508.0, 'switch': fill_switch, 'seconds': 300, 'I0': 2458000},
              open(os.path.join(L, 'fill.json'), 'w'))
    open(os.path.join(L, 'stdout.txt'), 'w').write('INFO start\n' + ('%s\nDumping heap to /x.hprof ...\n' % banner if banner else ''))
    open(os.path.join(L, 'flushes.txt'), 'w').write(
        'INFO  [COMMIT-LOG-ALLOCATOR] 2026-12-10T05:55:05,319 ColumnFamilyStore.java:1055 - Enqueuing flush of r22.rt, Reason: %s, Usage: 1.2GiB\n' % flush if flush else '')
    # poll: 1 s rows; blob applied 0.5/s, hot applied 2/s; active 32 / pending 500 in T-like fixtures
    with open(os.path.join(L, 'poll.log'), 'w') as f:
        f.write(HDR + '\n')
        for t in range(WS - 10, we + 1):
            k = max(0, t - WS)
            row = [t * 1000, 10**9, 0, 5 * 10**9, 4 * 10**9, 0, 0, 1, 10, 1248700000, 0, 2 * k, 0, 0, k // 2, 0, entry[0], entry[1], 0, 10, 0, 0, 0, 0, 0, 0, 64 * 2**20 + k * 6 * 2**20]
            if na_rows and k % 7 == 3:
                row = [t * 1000] + [-1] * 26
            f.write(' '.join(map(str, row)) + '\n')
    # clients: blob 4/s issued total, hot 12/s
    for j in range(3):
        with open(os.path.join(L, 'blob%d.csv' % j), 'w') as f:
            f.write('epoch_s,issued,capped_or_burst,ok,timeouts,errors,outstanding\n')
            for t in range(WS, we + 1):
                k = t - WS
                f.write('%d,%d,0,0,%d,0,28\n' % (t, int(k * 4 / 3), int(k * 4 / 3)))
    with open(os.path.join(L, 'hot.csv'), 'w') as f:
        f.write('epoch_s,issued,capped_or_burst,ok,timeouts,errors,outstanding\n')
        for t in range(WS, we + 1):
            k = t - WS
            f.write('%d,%d,128,0,%d,0,40\n' % (t, 12 * k, 12 * k))
    if not no_gc:
        with open(os.path.join(L, 'gc.log'), 'w') as f:
            n = 0
            for t in range(WS, we, 5):
                if gap_at is not None and gap_at < t - WS < W - 5:
                    continue
                f.write(gcline(t + 0.5, 'Pause Young (Normal) (G1 Evacuation Pause)', 20000, 9000, 25.0, n)); n += 1
            if stw_full:  # 60 x 950 ms Full GCs within W+100..W+160
                for i in range(60):
                    f.write(gcline(WS + 100 + i + 0.97, 'Pause Full (G1 Humongous Allocation)', 31000, 30900, 950.0, n)); n += 1
    return d


def analyze_and_verdict(d, arm):
    aj = d + '.analysis.json'
    with open(aj, 'w') as f:
        r = subprocess.run(['python3', '-I', os.path.join(H, 'analyze.py'), d], stdout=f, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        open(aj, 'w').write('{}')
    v = subprocess.run(['python3', '-I', os.path.join(H, 'verdict.py'), 'run', d, arm, aj], capture_output=True, text=True)
    if v.returncode != 0:
        return {'endpoint': 'CRASH: ' + v.stderr[-300:]}, r.returncode
    return json.loads(v.stdout), r.returncode


os.makedirs(S, exist_ok=True)
HB = 'java.lang.OutOfMemoryError: Java heap space'
cases = [
    ('T_oom', 'T', dict(W=500, dead=True, banner=HB, dump_at=480, stop='node death'), 'heap_OOM', 480),
    ('T_oom_gcgap', 'T', dict(W=500, dead=True, banner=HB, stop='node death', gap_at=470), 'heap_OOM', 470.5),
    ('T_alive', 'T', dict(W=1800), 'none', None),
    ('T_flush', 'T', dict(W=700, flush='COMMITLOG_DIRTY', stop='60 s after rt switch at W+640'), 'protective_flush', None),
    ('T_sl', 'T', dict(W=600, stw_full=True), 'service_loss', None),
    ('T_noentry', 'T', dict(W=600, entry=(3, 0)), 'INVALID', None),
    ('T_budget', 'T', dict(W=600, flags=BAD_FLAGS), 'INVALID', None),
    ('T_memlimit', 'T', dict(W=600, flush='MEMTABLE_LIMIT'), 'INVALID', None),
    ('T_fillswitch', 'T', dict(W=600, fill_switch=1), 'INVALID', None),
    ('T_vmlimit', 'T', dict(W=500, dead=True, banner='java.lang.OutOfMemoryError: Requested array size exceeds VM limit', dump_at=400, stop='node death'), 'OOM_other', 400),
    ('T_deadnobanner', 'T', dict(W=500, dead=True, stop='node death'), 'dead_other', None),
    ('T_hung', 'T', dict(W=500, dead=True, stop='hung'), 'hung', None),
    ('T_na_rows', 'T', dict(W=600, na_rows=True), 'none', None),
    ('T_nogc', 'T', dict(W=600, no_gc=True), 'none', None),
    ('T_nodone', 'T', dict(W=600, no_done=True), 'INVALID', None),
    ('T_budgetdone', 'T', dict(W=600, done_word='budget\n'), 'INVALID', None),
    ('C_alive', 'C', dict(W=1200, entry=(0, 0)), 'none', None),
    ('C_flush', 'C', dict(W=1200, entry=(0, 0), flush='COMMITLOG_DIRTY'), 'protective_flush', None),
    ('C_storage', 'C', dict(W=1100, entry=(0, 0), stop='storage stop (tmpfs < 3 GiB free)'), 'none', None),
]
fails = 0
res = {}
for name, arm, kw, want, want_t in cases:
    d = make(name, **kw)
    v, rc = analyze_and_verdict(d, arm)
    res[name] = v
    ok = v.get('endpoint') == want and (want_t is None or v.get('oom_at_W_s') == want_t)
    extra = ''
    if name == 'T_oom_gcgap':  # no dump line: OOM time from the last >= 10 s GC-log gap (GC every 5 s, none after W+470 until W+495)
        ok = ok and v.get('oom_time_source') == 'gc gap'
    if name == 'T_sl':
        extra = ' stw60=%s' % v.get('stw_frac_max60')
        ok = ok and v.get('stw_frac_max60') is not None and v['stw_frac_max60'] >= 0.9
    if name == 'T_alive':  # analyze.py readings: blob applies 0.5/s, mu_h 2/s, backlog = 4/s issued - 0.5/s applied
        r = v.get('readings', {})
        extra = ' mu=%s blobapp=%s peak=%s' % (r.get('mu_h_per_s'), r.get('blob_applied_per_s'), r.get('backlog_peak'))
        ok = ok and abs((r.get('mu_h_per_s') or 0) - 2.0) < 0.05 and abs((r.get('blob_applied_per_s') or 0) - 0.5) < 0.05 and abs((r.get('backlog_peak') or 0) - 6300) <= 10
    print('%s %-16s want=%-16s got=%-16s t=%s analyze_rc=%d%s' % ('PASS' if ok else 'FAIL', name, want, v.get('endpoint'), v.get('oom_at_W_s'), rc, extra))
    fails += 0 if ok else 1
    json.dump(v, open(os.path.join(S, name + '.verdict.json'), 'w'))


def cat(names):
    out = subprocess.run(['python3', '-I', os.path.join(H, 'verdict.py'), 'category'] + [os.path.join(S, n + '.verdict.json') for n in names],
                         capture_output=True, text=True)
    return json.loads(out.stdout)['category'] if out.returncode == 0 else 'CRASH'


ccases = [
    (['T_oom', 'T_oom', 'T_oom', 'C_alive'], 'yes'),
    (['T_alive', 'T_flush', 'T_alive', 'C_alive'], 'no – survives'),
    (['T_alive', 'T_sl', 'T_flush', 'C_alive'], 'no – service loss only'),
    (['T_oom', 'T_alive', 'T_alive', 'C_alive'], 'mixed / conditional'),
    (['T_oom', 'T_oom', 'T_oom', 'T_vmlimit'.replace('T_', 'T_')], 'incomplete'),
    (['T_oom', 'T_oom', 'T_noentry', 'C_alive'], 'incomplete'),
    (['T_oom', 'T_oom', 'T_oom'], 'incomplete'),
]
# a control that OOMs: re-label T_vmlimit's verdict as arm C
v = dict(res['T_oom'])
v['arm'] = 'C'
json.dump(v, open(os.path.join(S, 'C_oom.verdict.json'), 'w'))
ccases.append((['T_oom', 'T_oom', 'T_oom', 'C_oom'], 'mixed / conditional'))
for names, want in ccases:
    got = cat(names)
    ok = got == want
    fails += 0 if ok else 1
    print('%s category %s -> want %s got %s' % ('PASS' if ok else 'FAIL', '+'.join(names), want, got))
print('TOTAL %d FAIL' % fails)
sys.exit(1 if fails else 0)
