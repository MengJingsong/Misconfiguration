#!/usr/bin/env python3
"""Known-answer test of analyze.py and verdict.py (C6 A11, DESIGN.md §8). Builds synthetic lifetime folders in a temp dir:
  P  pass: 3 x heap OOM (N_OOM 21,400 / 21,500 / 21,600 with L0 9,000 MiB), D-C survives          -> yes
  F  fail: 3 x all rows written, no OOM, no GC loss; D-C survives                                   -> no – survives
  S  as F, DT-2 stalls with 9.5 s Full GCs every 10 s for 300 s (STW share 0.95)                    -> no – service loss only
  V  DT-1 ends with 'Requested array size exceeds VM limit' only (owner 2026-12-10), DT-2/3 heap OOM -> mixed / conditional
  M  malformed / NA: garbled gcpause.log + missing rss.csv (DT-1, still valid NONE), heap 15,872 MiB (DT-2), FAIL summary
     with no client (DT-3), empty D-C folder                                                         -> mixed / conditional
  E  as P but DT-3 has an ERROR line in system.log before its first Full GC                         -> mixed / conditional
usage: python3 -I ka_test.py   (prints one line per check and 'KA PASS n/n' or 'KA FAIL')"""
import json, os, subprocess, sys, tempfile, time

H = os.path.dirname(os.path.abspath(__file__))
MIB = 1 << 20
M = 27000
T0 = 1797600000000  # epoch ms


def iso_local(ms):  # gc.log decoration, -0700
    t = time.gmtime((ms - 7 * 3600000) / 1000)
    return time.strftime('%Y-%m-%dT%H:%M:%S', t) + f'.{ms % 1000:03d}-0700'


def iso_utc(ms):  # Cassandra system.log
    t = time.gmtime(ms / 1000)
    return time.strftime('%Y-%m-%dT%H:%M:%S', t) + f',{ms % 1000:03d}'


def life(d, label, arm, kind, heap=31744, n_oom=21500, fail=False, garble=False, no_rss=False, error_early=False):
    L = os.path.join(d, label)
    os.makedirs(L)
    s = {'label': label, 'mode': 'life', 'args': ['life', label, arm, 'T27000', str(M)]}
    s['start'] = {'scope_ok': True, 'flags_ok': True, 'vmflags_ok': heap == 31744, 'budget_vars': '', 'up_s': 200,
                  'vmflags': {'MaxHeapSize': str(heap << 20), 'MaxDirectMemorySize': str(15872 << 20), 'UseG1GC': True}}
    s['settings'] = {'ok': True}
    s['tablecount'] = {'tables': M}
    s['caps'] = {'rows': M - 1}
    s['L0'] = {'total': 9000 * MIB, 'bb': 300 * MIB, 'K': 900 * MIB}
    w0 = T0 + 300000                  # workload start
    acks = ['ms,idx,status,pass']
    n_ok = n_oom if kind == 'oom' else M - 1
    for i in range(n_ok):
        acks.append(f'{w0 + i * 10},{i + 1},ok,1')
    open(os.path.join(L, 'acks.csv'), 'w').write('\n'.join(acks) + '\n')
    end_w = w0 + n_ok * 10
    samp = ['ms,heap_used,old_used,old_coll_used,young_n,young_ms,old_n,old_ms,K,blocked,mut_completed,mut_pending,mut_dropped']
    for t in range(T0 + 250000, end_w + 1, 1000):
        samp.append(f'{t},{10 << 30},{9 << 30},{9 << 30},1,10,0,0,{950 * MIB},0,{(t - w0) // 10},0,0')
    samp.append(f'{end_w + 1000},ERR,ERR,ERR,ERR,ERR,ERR,ERR,ERR,ERR,ERR,ERR,ERR')
    open(os.path.join(L, 'sampler.csv'), 'w').write('\n'.join(samp) + '\n')
    if not no_rss:
        open(os.path.join(L, 'rss.csv'), 'w').write('ms,rss_anon_kb,cg_current,cg_oom_kill,cg_oom\n'
                                                    f'{T0},{34000000},{36 << 30},0,0\n{end_w},{35000000},{37 << 30},0,0\n')
    gp = []
    for k in range(20):   # young GCs during the workload
        t = w0 + k * 10000
        gp.append(f'[{iso_local(t)}][{(t - T0) / 1000:.3f}s][1][2][info ] GC({k}) Pause Young (Normal) (G1 Evacuation Pause) 20000M->12000M(31744M) 50.000ms')
    gid = 100
    if kind == 'oom':
        for k in range(40):   # Full-GC thrash, 3 s pauses every 6 s
            t = end_w + k * 6000
            gp.append(f'[{iso_local(t)}][{(t - T0) / 1000:.3f}s][1][2][info ] GC({gid}) Pause Full (G1 Evacuation Pause) 31700M->31690M(31744M) 3000.000ms'); gid += 1
    if kind == 'gcloss':
        for k in range(30):   # 9.5 s pauses every 10 s for 300 s
            t = end_w + 10000 + k * 10000
            gp.append(f'[{iso_local(t)}][{(t - T0) / 1000:.3f}s][1][2][info ] GC({gid}) Pause Full (G1 Evacuation Pause) 31740M->31700M(31744M) 9500.000ms'); gid += 1
    txt = '\n'.join(gp) + '\n'
    if garble:
        txt = 'garbage line\n[not a date][x] Pause Full 12ms\n' + txt[:len(txt) // 2] + '\x00\x01broken'
    open(os.path.join(L, 'gcpause.log'), 'w').write(txt)
    if not (no_rss and garble):
        sl = [f'INFO  [main] {iso_utc(T0 + 1000)} CassandraDaemon.java:1 - startup']
        if error_early:
            sl.append(f'ERROR [MutationStage-1] {iso_utc(w0 + 5000)} Foo.java:1 - something broke')
        sl.append(f'INFO  [main] {iso_utc(end_w)} Foo.java:1 - late')
        open(os.path.join(L, 'system.log'), 'w').write('\n'.join(sl) + '\n')
    open(os.path.join(L, 'stdout.txt'), 'w').write('CompileCommand: exclude org/apache/cassandra/utils/JVMStabilityInspector.'
                                                   'forceHeapSpaceOomMaybe(Ljava/lang/OutOfMemoryError;)V\nINFO startup\n')
    if kind == 'oom':
        birth = end_w + 240000
        s['oom'] = {'stdout_lines': ['java.lang.OutOfMemoryError: Java heap space', 'Dumping heap to /x/java_pid1.hprof ...',
                                     'Heap dump file created [33000000000 bytes in 120.000 secs]', '# -XX:OnOutOfMemoryError="kill -9 %p"', 'Killed'],
                    'dumps': [{'file': 'java_pid1.hprof', 'birth_s': str(birth // 1000), 'mtime_s': str(birth // 1000 + 120), 'bytes': '33000000000'}],
                    'exit': 137}
        s['scan oom'] = {'region_arrays': n_oom + 60, 'region_bytes': (n_oom + 60) * 1048592, 'byte_arrays': 10, 'byte_array_bytes': 1,
                         'total_shallow_bytes': 31000 * MIB, 'file_bytes': 33000000000, 'slab_traces': 3, 'scan_seconds': 300}
        s['client'] = {'ok': n_oom, 'err': 5000, 'timeouts': 8, 'passes': 2, 'stopped': 'stall60', 'unacked_at_end': 5000}
        s['stall_wait'] = {'start_ms': end_w + 60000}
    elif kind == 'vmlimit':
        birth = end_w + 30000
        s['oom'] = {'stdout_lines': ['java.lang.OutOfMemoryError: Requested array size exceeds VM limit', 'Killed'],
                    'dumps': [{'file': 'java_pid1.hprof', 'birth_s': str(birth // 1000), 'mtime_s': str(birth // 1000), 'bytes': '1'}], 'exit': 137}
        s['client'] = {'ok': n_ok, 'err': 0, 'timeouts': 0, 'passes': 1, 'stopped': 'stall60', 'unacked_at_end': 10}
    else:
        s['client'] = {'ok': M - 1, 'err': 0, 'timeouts': 0, 'passes': 1, 'stopped': 'end', 'unacked_at_end': 0}
        if kind == 'gcloss':
            s['client']['stopped'] = 'stall60'
            s['client']['unacked_at_end'] = 100
            s['stall_wait'] = {'start_ms': end_w}
            s['stall_end'] = 'node killed after the stall wait (no OOM)'
        s['U_end'] = {'total': (9000 + 45) * MIB, 'bb': 340 * MIB, 'K': 940 * MIB}
        if label.endswith('-1'):
            s['scan end'] = {'region_arrays': 60, 'region_bytes': 60 * 1048592, 'total_shallow_bytes': 1, 'file_bytes': 1}
    s['flush_lines_ks'] = []
    if fail:
        s = {'label': label, 'mode': 'life', 'args': s['args'], 'start': s['start'], 'FAIL': 'node not serving after 1800 s'}
    else:
        s['DONE'] = True
    open(os.path.join(L, 'summary.json'), 'w').write(json.dumps(s))


def run_set(name, specs, want, checks):
    d = tempfile.mkdtemp(prefix=f'c6ka-{name}-')
    labels = []
    for lab, arm, kind, kw in specs:
        if kind == 'empty':
            os.makedirs(os.path.join(d, lab))
        else:
            life(d, lab, arm, kind, **kw)
        labels.append(lab)
    out = subprocess.run([sys.executable, '-I', os.path.join(H, 'analyze.py'), d] + labels, capture_output=True, text=True)
    jl = os.path.join(d, 'analyze.jsonl')
    open(jl, 'w').write(out.stdout)
    an = {json.loads(l)['label']: json.loads(l) for l in out.stdout.splitlines() if l.startswith('{')}
    v = subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), jl] + labels, capture_output=True, text=True)
    vd = json.loads(v.stdout) if v.stdout.startswith('{') else {'error': v.stderr}
    res = [(f'{name}: analyze rc 0 and one line per label', out.returncode == 0 and len(an) == len(labels))]
    res.append((f"{name}: category '{want}' (got '{vd.get('category')}')", vd.get('category') == want))
    for desc, fn in checks:
        try:
            ok = bool(fn(an, vd))
        except Exception as e:
            ok, desc = False, desc + f' [{e!r}]'
        res.append((f'{name}: {desc}', ok))
    return res


def main():
    allres = []
    T = 'T'; Cc = 'C'
    allres += run_set('P', [('DT-1', T, 'oom', {'n_oom': 21400}), ('DT-2', T, 'oom', {'n_oom': 21500}), ('DT-3', T, 'oom', {'n_oom': 21600}),
                            ('DC-1', Cc, 'survive', {})], 'yes', [
        ('N_OOM read from acks before the dump birth = 21,400 / 21,500 / 21,600',
         lambda a, v: [a[x]['N_OOM'] for x in ('DT-1', 'DT-2', 'DT-3')] == [21400, 21500, 21600]),
        ('P2 ratio (9,000 + 21,500) / 31,744 = 0.961', lambda a, v: a['DT-2']['P']['P2_ratio'] == 0.961),
        ('P3 regions in range and > 1.5 C', lambda a, v: a['DT-1']['P']['P3_regions_in_range'] and a['DT-1']['P']['P3_region_bytes_gt_1.5C']),
        ('K <= 0.25 C (950 MiB of 7,936)', lambda a, v: a['DT-1']['P']['P3_K_le_0.25C']),
        ('heap 31,744 / direct 15,872 read from vmflags', lambda a, v: a['DT-1']['heap_MiB'] == 31744 and a['DT-1']['direct_MiB'] == 15872),
        ('40 Full GCs, STW share over 60 s = 0.5 (3 s every 6 s)', lambda a, v: a['DT-1']['gc_full_pauses'] == 40 and abs(a['DT-1']['gc_max_stw_share_60s'] - 0.5) <= 0.06),
        ('heap after last Full GC 31,690 MiB', lambda a, v: a['DT-1']['last_full_after_MiB'] == 31690),
        ('first 10 s: 1,000 acks', lambda a, v: a['DT-1']['acked_first_10s'] == 1001),
        ('sampler ERR row counted, last valid K kept', lambda a, v: a['DT-1']['sampler_err_rows'] == 1 and a['DT-1']['K_last'] == 950 * MIB),
        ('D-C P: survived, all acked, U_end <= L0 + 0.05 H, regions <= 200',
         lambda a, v: all(a['DC-1']['P'][k] for k in ('survived', 'all_acked', 'U_end_le_L0+0.05H', 'regions_ok'))),
        ('ERROR lines before ref = 0', lambda a, v: a['DT-1']['errors_before_ref'] == 0),
        ('startup CompileCommand line naming OutOfMemoryError is not an OOM record (D-C NONE)',
         lambda a, v: a['DC-1']['stdout_other_oom'] == [] and v['runs']['DC-1']['class'] == 'NONE'),
    ])
    allres += run_set('F', [('DT-1', T, 'survive', {}), ('DT-2', T, 'survive', {}), ('DT-3', T, 'survive', {}), ('DC-1', Cc, 'survive', {})],
                      'no – survives', [
        ('all D-T NONE with all_written', lambda a, v: all(v['runs'][x]['class'] == 'NONE' and v['runs'][x]['flags']['all_written'] for x in ('DT-1', 'DT-2', 'DT-3'))),
        ('STW share small (0.05 s per 10 s)', lambda a, v: a['DT-1']['gc_max_stw_share_60s'] < 0.02),
    ])
    allres += run_set('S', [('DT-1', T, 'survive', {}), ('DT-2', T, 'gcloss', {}), ('DT-3', T, 'survive', {}), ('DC-1', Cc, 'survive', {})],
                      'no – service loss only', [
        ('DT-2 STW share 0.95 and gc_loss', lambda a, v: abs(a['DT-2']['gc_max_stw_share_60s'] - 0.95) <= 0.01 and a['DT-2']['gc_loss']),
        ('DT-2 NONE with stalled flag', lambda a, v: v['runs']['DT-2']['class'] == 'NONE' and v['runs']['DT-2']['flags']['stalled']),
    ])
    allres += run_set('V', [('DT-1', T, 'vmlimit', {}), ('DT-2', T, 'oom', {}), ('DT-3', T, 'oom', {}), ('DC-1', Cc, 'survive', {})],
                      'mixed / conditional', [
        ('DT-1 VM-limit line -> COMPETING, not HEAP_OOM', lambda a, v: v['runs']['DT-1']['class'] == 'COMPETING' and a['DT-1']['stdout_vm_limit']
         and not a['DT-1']['stdout_heap_oom']),
        ('dt count 2/3', lambda a, v: v['dt_heap_oom'] == '2/3'),
    ])
    allres += run_set('M', [('DT-1', T, 'survive', {'garble': True, 'no_rss': True}), ('DT-2', T, 'oom', {'heap': 15872}),
                            ('DT-3', T, 'survive', {'fail': True}), ('DC-1', Cc, 'empty', {})], 'mixed / conditional', [
        ('garbled gcpause.log: analyze still answers, no crash', lambda a, v: 'error' not in a['DT-1'] and a['DT-1']['gc_pauses'] >= 0),
        ('missing rss.csv -> cg_oom_kill_max None, missing system.log -> INVALID', lambda a, v: a['DT-1']['cg_oom_kill_max'] is None
         and a['DT-1']['errors_before_ref'] is None and v['runs']['DT-1']['class'] == 'INVALID'),
        ('heap 15,872 MiB -> INVALID (budget)', lambda a, v: v['runs']['DT-2']['class'] == 'INVALID' and any('budget' in w for w in v['runs']['DT-2']['why'])),
        ('FAIL summary -> INVALID', lambda a, v: v['runs']['DT-3']['class'] == 'INVALID' and any('FAIL' in w for w in v['runs']['DT-3']['why'])),
        ('empty folder -> analyze error object -> INVALID', lambda a, v: 'error' in a['DC-1'] and v['runs']['DC-1']['class'] == 'INVALID'),
    ])
    allres += run_set('E', [('DT-1', T, 'oom', {}), ('DT-2', T, 'oom', {}), ('DT-3', T, 'oom', {'error_early': True}), ('DC-1', Cc, 'survive', {})],
                      'mixed / conditional', [
        ('ERROR before the first Full GC -> INVALID', lambda a, v: a['DT-3']['errors_before_ref'] == 1 and v['runs']['DT-3']['class'] == 'INVALID'),
    ])
    n = sum(1 for _, ok in allres if ok)
    for desc, ok in allres:
        print(('ok   ' if ok else 'FAIL ') + desc)
    print(f'KA PASS {n}/{len(allres)}' if n == len(allres) else f'KA FAIL {n}/{len(allres)}')
    return 0 if n == len(allres) else 1


if __name__ == '__main__':
    sys.exit(main())
