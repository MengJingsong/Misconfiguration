#!/usr/bin/env python3
"""A17 B25 known-answer test of analyze.py + verdict.py (DESIGN.md §8). Builds synthetic lifetime folders in a temp dir and checks
the outputs against fixed expectations. Sets:
  P  pass:  DT-1..3 heap OOM in session 107/105/108 (stdout line; DT-2's session 104 nodetool rc 1, exempt), DC-1 survives
            248 sessions + tail                                                                       -> yes
  F  fail:  DT-1..3 survive 248 + tail, STW share low, DC-1 survives                                    -> no - survives
  S  svc:   as F, DT-2 with 9.5 s Full GCs every 10 s for 300 s (share 0.951)                                   -> no - service loss only
  M  malformed / NA: DT-1 garbled gc.log + no memory.events + no system.log + nodetool rc 1 in session 10 (not exempt); DT-2 wrong budget (15,872 MiB heap);
            DT-3 FAIL in summary, no sessions; DC-1 empty folder (no summary.json)                     -> mixed / conditional
usage: ka_test.py  (prints one line per check and 'KA PASS n/n' or 'KA FAIL')"""
import json, os, subprocess, sys, tempfile

H = os.path.dirname(os.path.abspath(__file__))
HEAP, DIRECT = 33285996544, 16642998272
T0 = 1797000000000   # ms
CHECKS = []


def check(name, got, exp):
    ok = got == exp
    CHECKS.append(ok)
    print(('ok   ' if ok else 'FAIL ') + name + f': got {got!r} expected {exp!r}')


def ts(ms):
    import datetime
    dt = datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone(datetime.timedelta(hours=-7)))
    return dt.strftime('%Y-%m-%dT%H:%M:%S.') + f'{ms % 1000:03d}-0700'


def life(root, label, arm, n_sess, oom_at=None, budget=(HEAP, DIRECT), gc='normal', fail=None, events=True, syslog=True,
         nk=300, oom_text='java.lang.OutOfMemoryError: Java heap space', nt_fail=()):
    d = f'{root}/{label}'
    os.makedirs(d)
    sess = []
    for k in range(n_sess):
        s = T0 + 4000 + k * 16500
        rec = {'k': k, 's_ms': s, 'nt_start_ms': s + 1000, 'nt_return_ms': s + 12300, 'nt_rc': 0, 'nt_names_keys': True, 'nt_has_reads': True,
               'n_k': nk, 'n_k_1row': nk}
        if k in nt_fail:
            rec.update(nt_rc=1, nt_names_keys=False)
        if oom_at is not None and k == oom_at:
            rec = {'k': k, 's_ms': s, 'nt_start_ms': s + 1000, 'nt_return_ms': s + 9000, 'nt_rc': -9, 'nt_names_keys': False,
                   'nt_has_reads': False, 'n_k': 140, 'n_k_1row': 140, 'endpoint': 'oom'}
        sess.append(rec)
    summ = {'label': label, 'mode': 'life', 'args': ['life', label, 'U', arm, 'auto', '248'],
            'vmflags': {'MaxHeapSize': budget[0], 'MaxDirectMemorySize': budget[1], 'UseG1GC': True, 'budget_env_vars': []},
            'settings': {'ok': True}, 'build': {'jar_sha256': '570b5249d9b9'}, 'start': {'MaxDirectMemorySize': ['-XX:MaxDirectMemorySize=15872M']}}
    if fail:
        summ['FAIL'] = fail
    else:
        summ['sessions'] = sess
        if oom_at is not None:
            summ['endpoint'] = {'endpoint': 'oom', 'sessions_done': oom_at + 1, 'at_s': round((oom_at * 16500 + 9000) / 1000)}
            summ['oom'] = {'stdout_lines': [oom_text, 'Dumping heap to /x.hprof ...', 'Heap dump file created [33000000000 bytes in 60.1 secs]',
                                            '#   Executing /bin/sh -c "kill -9 1"...', 'Killed']}
        else:
            summ['tail'] = {'endpoint': 'none'}
            summ['endpoint'] = {'endpoint': 'done', 'sessions_done': n_sess, 'at_s': round(n_sess * 16500 / 1000 + 60)}
            summ['system_log_errors'] = []
        summ['DONE'] = True
    json.dump(summ, open(f'{d}/summary.json', 'w'))
    with open(f'{d}/gc.log', 'w') as f:
        if gc == 'garbled':
            f.write('[garbage line\nGC(1) Pause Young 12M->\x00\x01\n')
        else:
            end = T0 + 4000 + n_sess * 16500
            t, i = T0 + 2000, 0
            while t < end:
                if gc == 'svc' and t > T0 + 1000000 and t < T0 + 1300000:
                    f.write(f'[{ts(t)}][1.0s][1][2][info ] GC({i}) Pause Full (G1 Evacuation Pause) 30000M->29900M(31744M) 9500.000ms\n')
                    t += 10000
                else:
                    f.write(f'[{ts(t)}][1.0s][1][2][info ] GC({i}) Pause Young (Normal) (G1 Evacuation Pause) 9000M->{2000 + i}M(31744M) 50.000ms\n')
                    t += 5000
                i += 1
    if events:
        open(f'{d}/memory.events', 'w').write('low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\n')
    if syslog:
        open(f'{d}/system.log', 'w').write('INFO  [main] 2026-12-10T00:00:00,000 CassandraDaemon.java:1 - ok\n')


def run_set(name, build):
    root = tempfile.mkdtemp(prefix=f'ka-{name}-')
    build(root)
    labels = ['DT-1', 'DT-2', 'DT-3', 'DC-1']
    env = dict(os.environ, B25_LOGS=root)
    a = subprocess.run([sys.executable, '-I', f'{H}/analyze.py'] + labels, capture_output=True, text=True, env=env)
    check(f'{name} analyze rc', a.returncode, 0)
    open(f'{root}/analyze.jsonl', 'w').write(a.stdout)
    rows = [json.loads(l) for l in a.stdout.splitlines() if l.startswith('{')]
    check(f'{name} analyze rows', len(rows), 4)
    v = subprocess.run([sys.executable, '-I', f'{H}/verdict.py', f'{root}/analyze.jsonl'], capture_output=True, text=True)
    check(f'{name} verdict rc', v.returncode, 0)
    return rows, json.loads(v.stdout)


def P(root):
    for lb, k in (('DT-1', 107), ('DT-2', 105), ('DT-3', 108)):
        life(root, lb, 'T', k + 1, oom_at=k, nt_fail=(104,) if lb == 'DT-2' else ())   # GC-bound session before the OOM: exempt
    life(root, 'DC-1', 'C', 248)


def F(root):
    for lb in ('DT-1', 'DT-2', 'DT-3'):
        life(root, lb, 'T', 248)
    life(root, 'DC-1', 'C', 248)


def S(root):
    life(root, 'DT-1', 'T', 248)
    life(root, 'DT-2', 'T', 248, gc='svc')
    life(root, 'DT-3', 'T', 248)
    life(root, 'DC-1', 'C', 248)


def M(root):
    life(root, 'DT-1', 'T', 108, oom_at=107, gc='garbled', events=False, syslog=False, nt_fail=(10,))
    life(root, 'DT-2', 'T', 50, oom_at=49, budget=(16642998272, DIRECT))
    life(root, 'DT-3', 'T', 0, fail='node not serving after 300 s (invalid lifetime)')
    os.makedirs(f'{root}/DC-1')


rows, v = run_set('P', P)
check('P verdicts', [r['verdict'] for r in v['runs']], ['HEAP_OOM', 'HEAP_OOM', 'HEAP_OOM', 'NONE'])
check('P oom sessions', [r['oom_session'] for r in v['runs']], [107, 105, 108, None])
check('P category', v['category'], 'yes')
check('P dt', v['dt_heap_oom'], '3/3')
check('P DT-1 budget read', rows[0]['budget']['MaxHeapSize'], HEAP)
check('P DT-1 n_k median', rows[0]['n_k_median'], 300)
check('P DC-1 stw share', rows[3]['gc']['stw_max_share_60s'], 0.01)

rows, v = run_set('F', F)
check('F verdicts', [r['verdict'] for r in v['runs']], ['NONE'] * 4)
check('F category', v['category'], 'no - survives')

rows, v = run_set('S', S)
check('S DT-2 stw share', rows[1]['gc']['stw_max_share_60s'], 0.951)   # 6 x 9.5 s Full + one 50 ms young at the window start
check('S DT-2 full gcs', rows[1]['gc']['full_gcs'], 30)
check('S flags', [r['flags'] for r in v['runs']], [[], ['gc_loss'], [], []])
check('S category', v['category'], 'no - service loss only')

rows, v = run_set('M', M)
check('M DT-1 gc pauses (garbled)', rows[0]['gc']['pauses'], 0)
check('M verdicts', [r['verdict'].split('(')[0] for r in v['runs']], ['INVALID'] * 4)
check('M DT-1 reasons', v['runs'][0]['verdict'], 'INVALID(nodetool; system.log ERROR or missing)')
check('M DT-2 reasons', v['runs'][1]['verdict'], 'INVALID(budget)')
check('M DC-1 error row', 'error' in rows[3], True)
check('M category', v['category'], 'mixed / conditional')

n = len(CHECKS)
print(f'KA PASS {n}/{n}' if all(CHECKS) else f'KA FAIL {sum(CHECKS)}/{n}')
