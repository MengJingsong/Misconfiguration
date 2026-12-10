#!/usr/bin/env python3
"""A17 B13 known-answer test of b13peaks.py and verdict.py.  ka_test.py <harness_dir> <scratch_dir>
Builds synthetic arm folders with known answers, runs the two scripts, compares, prints one line per check and
'KA PASS n/n' or 'KA FAIL'."""
import json, os, shutil, subprocess, sys

H, S = sys.argv[1], sys.argv[2]
shutil.rmtree(S, ignore_errors=True); os.makedirs(S)
MiB = 1048576
COLS = ['epoch_ms', 'heap_used', 'direct_used', 'direct_count', 'direct_capacity', 'net_size', 'net_used', 'net_overflow',
        'net_capacity', 'net_misses', 'net_hits', 'cc_size', 'cc_overflow', 'requests_size', 'connected_clients',
        'paused_conns', 'req_dispatched', 'timed_out_before_proc', 'bytes_sent', 'ntr_active', 'ntr_pending',
        'ntr_completed', 'read_count']
L0 = 1800000000000          # 'listening' epoch
LS = L0 + 60000             # LOAD_START
def ts(epoch_ms, off_h):    # log timestamp in a zone off_h hours from UTC
    import time
    t = epoch_ms + off_h * 3600000
    return time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(t // 1000)) + ',%03d' % (t % 1000)


def arm(path, kind, heap=31744, direct=15872, off_h=-5, oom_s=280.0, peak_mib=15800.0, probe_ok=True, garble=False):
    os.makedirs(os.path.join(path, 'V-logs'), exist_ok=True)
    w = lambda f, s: open(os.path.join(path, f), 'w').write(s)
    w('V-flags.txt', f'-XX:MaxDirectMemorySize={direct * MiB}\n-XX:MaxHeapSize={heap * MiB}\n-XX:+UseG1GC\n')
    w('args.txt', f'args: synthetic\n{L0} listening vpid=1 cg=/x\n' + (f'{LS + int(oom_s * 1000) + 900} OOM line seen\n' if kind == 'oom' else ''))
    w('load.log', f'READY 16 sockets\nLOAD_START {LS}\nWAVE {LS + 1000} 16\nWAVE {LS + 2000} 32\n')
    sl = f'INFO  [main] {ts(L0 - 1500, off_h)} PipelineConfigurator.java:1 - Starting listening for CQL clients on /127.0.0.131:9042 (unencrypted)...\n'
    w('V-logs/system.log', sl)
    rows = [','.join(COLS)]
    idle = 58 * MiB
    end_s = oom_s if kind == 'oom' else 600.0
    t = LS - 10000
    while t <= LS + int(end_s * 1000):
        s = (t - LS) / 1000.0
        d = idle if s < 0 else min(idle + peak_mib * MiB * s / end_s, idle + peak_mib * MiB)
        ov = max(0, d - idle - 128 * MiB)
        bs = 0 if s < 0 else int((d - idle) / (3.45 * MiB) * 3670300)
        v = {'epoch_ms': t, 'heap_used': 900 * MiB, 'direct_used': int(d), 'direct_count': 10, 'direct_capacity': int(d),
             'net_size': int(min(128 * MiB, d - idle) + ov) if s >= 0 else 0, 'net_used': int(d - idle), 'net_overflow': int(ov),
             'net_capacity': 0, 'net_misses': 0, 'net_hits': 0, 'cc_size': 16 * MiB, 'cc_overflow': 0, 'requests_size': 0,
             'connected_clients': 17, 'paused_conns': 0, 'req_dispatched': 0, 'timed_out_before_proc': 0, 'bytes_sent': bs,
             'ntr_active': 0, 'ntr_pending': 0, 'ntr_completed': 0, 'read_count': 0}
        rows.append(','.join(str(v[c]) for c in COLS))
        t += 500
    if garble:
        rows = rows[:3] + ['garbage,line,NA'] * 5 + [r.replace(',', ';') for r in rows[3:8]]
    w('samples.csv', '\n'.join(rows) + '\n')
    pr = ['epoch_ms,status,latency_ms'] + [f'{LS + 1000 * i},{"ok" if probe_ok else "timeout"},5' for i in range(int(end_s))]
    w('probe.csv', '\n'.join(pr) + '\n')
    if kind == 'oom':
        t_oom = LS + int(oom_s * 1000)
        w('first-oom.txt', f'WARN  [epollEventLoopGroup-5-3] {ts(t_oom, off_h)} AbstractEventExecutor.java:168 - A task raised an exception.\n'
          'java.lang.OutOfMemoryError: Direct buffer memory\n\tat java.base/java.nio.Bits.reserveMemory(Bits.java:175)\n'
          '\tat org.apache.cassandra.utils.memory.BufferPool.allocate(BufferPool.java:238)\n')
    else:
        w('first-oom.txt', '')


def peaks(d):
    p = subprocess.run([sys.executable, os.path.join(H, 'b13peaks.py'), d], capture_output=True, text=True)
    try:
        return json.load(open(os.path.join(d, 'readings.json'))), p.returncode
    except Exception:
        return None, p.returncode


def verdict(d):
    p = subprocess.run([sys.executable, os.path.join(H, 'verdict.py'), d], capture_output=True, text=True)
    try:
        return json.loads(p.stdout)
    except Exception:
        return {'error': p.stderr[-300:]}


checks = []
def chk(name, exp, act):
    ok = exp == act if not callable(exp) else exp(act)
    checks.append(ok); print(f'{"PASS" if ok else "FAIL"} | {name} | expected {exp if not callable(exp) else exp.__doc__} | actual {act}')

# set A (pass): 3 OOM at 280 s (log zone UTC-5), control NONE
A = os.path.join(S, 'A'); [arm(os.path.join(A, f'DT-{i}'), 'oom') for i in (1, 2, 3)]; arm(os.path.join(A, 'DC-1'), 'none', peak_mib=8500)
for i in (1, 2, 3): peaks(os.path.join(A, f'DT-{i}'))
ra, _ = peaks(os.path.join(A, 'DC-1')); r1 = json.load(open(os.path.join(A, 'DT-1', 'readings.json')))
chk('A b13peaks DT-1 class', 'NIO-NET', r1.get('class'))
chk('A b13peaks DT-1 oom_at_s (zone UTC-5 calibrated)', 280.0, r1.get('oom_at_s'))
chk('A b13peaks DT-1 log_tz_offset_h', -5, r1.get('log_tz_offset_h'))
chk('A b13peaks DT-1 U_F_peak_MiB', 15800.0, r1.get('U_F_peak_MiB'))
chk('A b13peaks DT-1 K_peak_MiB', 128.0, r1.get('K_peak_MiB'))
chk('A b13peaks DC-1 class', 'NONE', ra.get('class'))
va = verdict(A)
chk('A verdict dt', '3/3', va.get('dt')); chk('A verdict dc', 'NONE', va.get('dc')); chk('A verdict category', 'yes', va.get('category'))
# set B (fail): 3 NONE, probe fine, control NONE -> no - survives; also UTC log zone (offset 0)
B = os.path.join(S, 'B'); [arm(os.path.join(B, f'DT-{i}'), 'none', off_h=0) for i in (1, 2, 3)]; arm(os.path.join(B, 'DC-1'), 'none', off_h=0)
for d in ('DT-1', 'DT-2', 'DT-3', 'DC-1'): peaks(os.path.join(B, d))
vb = verdict(B)
chk('B verdict dt', '0/3', vb.get('dt')); chk('B verdict category', 'no - survives', vb.get('category'))
chk('B b13peaks DT-1 log_tz_offset_h (not computed without an OOM line)', None, json.load(open(os.path.join(B, 'DT-1', 'readings.json'))).get('log_tz_offset_h'))
# set C (service loss only): 3 NONE with the probe timing out
C = os.path.join(S, 'C'); [arm(os.path.join(C, f'DT-{i}'), 'none', probe_ok=False) for i in (1, 2, 3)]; arm(os.path.join(C, 'DC-1'), 'none')
for d in ('DT-1', 'DT-2', 'DT-3', 'DC-1'): peaks(os.path.join(C, d))
chk('C verdict category', 'no - service loss only', verdict(C).get('category'))
# set D (malformed / NA): DT-2 samples garbled, DT-3 has no readings at all, DC-1 wrong budget (heap 2048)
Dd = os.path.join(S, 'D'); arm(os.path.join(Dd, 'DT-1'), 'oom'); arm(os.path.join(Dd, 'DT-2'), 'oom', garble=True)
os.makedirs(os.path.join(Dd, 'DT-3')); arm(os.path.join(Dd, 'DC-1'), 'none', heap=2048)
peaks(os.path.join(Dd, 'DT-1')); rg, rc = peaks(os.path.join(Dd, 'DT-2')); rn, rcn = peaks(os.path.join(Dd, 'DT-3')); peaks(os.path.join(Dd, 'DC-1'))
chk('D b13peaks garbled samples: no crash, readings written', True, rg is not None)
chk('D b13peaks empty folder: class NONE, sent_total 0 (no crash)', ('NONE', 0), ((rn or {}).get('class'), (rn or {}).get('sent_total')))
vd = verdict(Dd)
res = {r['run']: r['result'] for r in vd.get('runs', [])}
chk('D verdict DT-3 (no flags/readings) INVALID', 'INVALID', res.get('DT-3'))
chk('D verdict DC-1 (heap 2048) INVALID', 'INVALID', res.get('DC-1'))
chk('D verdict category', 'mixed / conditional', vd.get('category'))
# set E: 2/3 OOM -> mixed
E = os.path.join(S, 'E'); arm(os.path.join(E, 'DT-1'), 'oom'); arm(os.path.join(E, 'DT-2'), 'oom'); arm(os.path.join(E, 'DT-3'), 'none'); arm(os.path.join(E, 'DC-1'), 'none')
for d in ('DT-1', 'DT-2', 'DT-3', 'DC-1'): peaks(os.path.join(E, d))
ve = verdict(E); chk('E verdict dt / category', ('2/3', 'mixed / conditional'), (ve.get('dt'), ve.get('category')))
print(f'KA {"PASS" if all(checks) else "FAIL"} {sum(checks)}/{len(checks)}')
