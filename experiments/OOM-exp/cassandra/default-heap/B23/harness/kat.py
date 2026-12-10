#!/usr/bin/env python3
# B23 A17: synthetic known-answer runs for verdict.py (endpoint + category) and stage 2's summary.py. usage: kat.py <scratch dir>
import os, sys, json, subprocess, shutil, datetime
S = sys.argv[1]; H = os.path.dirname(os.path.abspath(__file__)); shutil.rmtree(S, ignore_errors=True); os.makedirs(S)
L0 = 1797000000.0; HEAP, DIR = 33285996544, 16642998272
HDR = 'epoch_ms eden surv old old_coll G1_Old_Generation_n G1_Old_Generation_ms G1_Young_Generation_n G1_Young_Generation_ms direct mut_active mut_pending mut_completed ntr_active ntr_pending ntr_completed K hints_total unavail timeouts failures wr_done dropped_mut dropped_hint'
def iso(t): return datetime.datetime.fromtimestamp(t, datetime.timezone(datetime.timedelta(hours=-7))).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + '-0700'
def mk(name, done='alive=1 why=1200 s cap valid=1 oom_banner_at=none', heap=HEAP, dn=True, C=4096, banner=None, dumpat=None,
       K=lambda s: 0, wr=lambda s: 0, old=lambda s: 10 * 2**30, secs=700, stdout='', syslog='', stw=None, na=False, nogc=False, hist=None, dur=None):
    d = f'{S}/{name}'; os.makedirs(f'{d}/logs'); os.makedirs(f'{d}/n1/logs')
    if done is not None: open(f'{d}/DONE', 'w').write(done + '\n')
    drv = [f'{L0 - 100:.3f} 00:00:00 start', f'{L0 - 2:.3f} 00:00:00 MaxHintsInProgress: MaxHintsInProgress={C}', f'{L0:.3f} 00:00:00 load start N=800000']
    if banner is not None: drv.append(f'{L0 + banner:.3f} 00:00:00 OOM banner in n1 stdout at L+{banner}: java.lang.OutOfMemoryError: Java heap space')
    open(f'{d}/logs/driver.log', 'w').write('\n'.join(drv) + '\n')
    open(f'{d}/logs/n1-vmflags.txt', 'w').write(f'-XX:MaxHeapSize={heap} -XX:MaxDirectMemorySize={DIR} -XX:+UseG1GC\n')
    open(f'{d}/logs/status-down.txt', 'w').write('UN  127.0.0.31\nUN  127.0.0.32\n' + ('DN  127.0.0.33  1 KiB\n' if dn else 'UN  127.0.0.33\n'))
    rows = [HDR]
    for s in range(-3, secs + 1):
        t = L0 + s
        if na and s % 7 == 0: rows.append(f'{int(t*1000)} ' + ' '.join(['-1'] * 23)); continue
        if na and s % 11 == 0: rows.append('garbage line'); continue
        k = K(max(s, 0)) if s > 0 else 0
        rows.append(f'{int(t*1000)} 1 1 {old(s)} {old(s)} 0 0 0 0 1000 32 {k} 0 0 0 0 {k} 0 0 0 0 {wr(max(s,0)) if s > 0 else 0} 0 0')
    open(f'{d}/logs/poll1.log', 'w').write('\n'.join(rows) + '\n')
    hr = [f'{L0 + s:.3f} {30_000_000 * max(s, 0)} 34000000' for s in range(-3, secs + 1)]
    open(f'{d}/logs/hints-rss.log', 'w').write('\n'.join(hr) + '\n')
    if dumpat is not None: open(f'{d}/logs/dumpfile.log', 'w').write(f'{int(L0 + dumpat)} 1000\n{int(L0 + dumpat + 2)} 5000\n')
    open(f'{d}/n1/logs/stdout.txt', 'w').write(CC + stdout); open(f'{d}/n1/logs/system.log', 'w').write(syslog)
    if not nogc:
        g = []
        for s in range(0, secs):
            dd = stw(s) if stw else 0.01
            g.append(f'[{iso(L0 + s + 0.99)}][{s}.990s][info][safepoint] Total time for which application threads were stopped: {dd:.4f} seconds, Stopping threads took: 0.0001 seconds')
            if stw and dd > 0.5: g.append(f'[{iso(L0 + s + 0.99)}][{s}.990s][info][gc] GC({s}) Pause Full (G1 Evacuation Pause) 31000M->31000M(31744M) {dd*1000:.0f}ms')
        open(f'{d}/n1/logs/gc.log', 'w').write('\n'.join(g) + '\n')
    if hist: open(f'{d}/logs/hprofhist.txt', 'w').write(hist)
    return d
CC = 'CompileCommand: exclude org/apache/cassandra/utils/JVMStabilityInspector.forceHeapSpaceOomMaybe(Ljava/lang/OutOfMemoryError;)V\n'  # every real stdout has it (IC_pre lesson)
OOMS = 'java.lang.OutOfMemoryError: Java heap space\nDumping heap to /x.hprof ...\nHeap dump file created [33000000000 bytes in 900.0 secs]\n'
HIST = 'total shallow 31700 MiB, objects 1\nbyte[] 64,000-64,500 B: 520000 arrays, 31750.0 MiB\norg.apache.cassandra.service.StorageProxy$7: 260000\n'
grow = lambda s: min(260000, 4000 * s)
cases = [  # name, kwargs, arm, expected endpoint, extra checks
 ('T_oom', dict(done='alive=0 why=n1 death at L+700 valid=1 oom_banner_at=650', banner=650, dumpat=651, K=grow, wr=lambda s: 4400 * min(s, 70), stdout=OOMS, hist=HIST), 'T', 'heap_OOM',
  dict(oom_at_s=650, K_max=260000, U_over_C=63.5, t_K_over_C=2.0, dump_StorageProxy7=260000, dump_64k_arrays=520000, dump_64k_share=1.002, refusals_unavail=0, C=4096)),
 ('T_oom_alive_B4G', dict(done='alive=1 why=OOM banner + 2400 s, n1 alive valid=1 oom_banner_at=500', banner=500, K=grow, stdout=OOMS), 'T', 'heap_OOM', dict(oom_at_s=500)),
 ('T_oom_dumpfile_only', dict(done='alive=0 why=n1 death at L+600 valid=1 oom_banner_at=none', dumpat=480, K=grow, syslog='ERROR java.lang.OutOfMemoryError: Java heap space\n'), 'T', 'heap_OOM', dict(oom_at_s=480)),
 ('T_cap_alive', dict(K=grow), 'T', 'none', dict(stw60_max=0.01)),
 ('T_service_loss', dict(K=grow, stw=lambda s: 0.95 if s >= 300 else 0.01), 'T', 'service_loss', dict(stw60_max=0.95, full_gcs=400)),
 ('T_sl_short', dict(K=grow, stw=lambda s: 0.95 if 300 <= s < 340 else 0.01), 'T', 'none', dict()),
 ('T_budget15872', dict(heap=16642998272), 'T', 'INVALID', dict()),
 ('T_n3_up', dict(dn=False), 'T', 'INVALID', dict()),
 ('T_noDONE', dict(done=None), 'T', 'INVALID', dict()),
 ('T_DONE_budget', dict(done='budget: budget flags differ'), 'T', 'INVALID', dict()),
 ('T_n2death', dict(done='alive=1 why=n2 death at L+30 valid=0 oom_banner_at=none'), 'T', 'INVALID', dict()),
 ('T_direct_oom', dict(done='alive=0 why=n1 death at L+90 valid=1 oom_banner_at=88', stdout='java.lang.OutOfMemoryError: Direct buffer memory\n'), 'T', 'OOM_other', dict()),
 ('T_hung', dict(done='alive=0 why=hung valid=1 oom_banner_at=none'), 'T', 'hung', dict()),
 ('T_dead', dict(done='alive=0 why=n1 death at L+90 valid=1 oom_banner_at=none'), 'T', 'dead_other', dict()),
 ('T_NA_rows', dict(K=grow, na=True), 'T', 'none', dict(K_max=260000)),
 ('T_no_gc_log', dict(K=grow, nogc=True), 'T', 'none', dict(stw60_max=None)),
 ('C_alive', dict(done='alive=1 why=stress done + 120 s (K=0 <= 4096) valid=1 oom_banner_at=none', dn=False, wr=lambda s: 6600 * min(s, 120), secs=250), 'C', 'none', dict(K_max=0, wr_done=792000)),
 ('C_storage', dict(done='alive=1 why=storage stop (shm 49200 MiB) at L+50 valid=1 oom_banner_at=none', dn=False, secs=50), 'C', 'storage_stop', dict()),
 ('C_oom', dict(done='alive=0 why=n1 death at L+90 valid=1 oom_banner_at=80', dn=False, stdout=OOMS, banner=80), 'C', 'heap_OOM', dict()),
]
ok = 0; tot = 0; V = {}
for name, kw, arm, exp, chk in cases:
    d = mk(name, **kw)
    out = subprocess.run([sys.executable, '-I', f'{H}/verdict.py', 'run', d, arm], capture_output=True, text=True)
    tot += 1
    try: v = json.loads(out.stdout)
    except Exception: print(f'FAIL {name}: no JSON rc={out.returncode} {out.stderr[-300:]}'); continue
    V[name] = f'{S}/{name}.json'; open(V[name], 'w').write(out.stdout)
    bad = [f'endpoint {v["endpoint"]} != {exp}'] if v['endpoint'] != exp else []
    for k, e in chk.items():
        if v.get(k) != e: bad.append(f'{k}={v.get(k)} != {e}')
    print(('PASS ' if not bad else 'FAIL ') + f'{name}: {v["endpoint"]}' + (' | ' + '; '.join(bad) if bad else '')); ok += not bad
cats = [
 (['T_oom', 'T_oom_alive_B4G', 'T_oom_dumpfile_only', 'C_alive'], 'yes'),
 (['T_cap_alive', 'T_NA_rows', 'T_no_gc_log', 'C_alive'], 'no – survives'),
 (['T_cap_alive', 'T_service_loss', 'T_NA_rows', 'C_storage'], 'no – service loss only'),
 (['T_oom', 'T_cap_alive', 'T_NA_rows', 'C_alive'], 'mixed / conditional'),
 (['T_oom', 'T_oom_alive_B4G', 'T_oom_dumpfile_only'], 'incomplete'),
 (['T_oom', 'T_oom_alive_B4G', 'T_budget15872', 'C_alive'], 'incomplete'),
 (['T_oom', 'T_oom_alive_B4G', 'T_oom_dumpfile_only', 'C_oom'], 'mixed / conditional'),
 (['T_cap_alive', 'T_NA_rows', 'T_no_gc_log', 'C_storage'], 'no – survives'),
]
for runs, exp in cats:
    out = subprocess.run([sys.executable, '-I', f'{H}/verdict.py', 'category'] + [V[r] for r in runs], capture_output=True, text=True)
    tot += 1
    try: c = json.loads(out.stdout)
    except Exception: print(f'FAIL category {runs}: rc={out.returncode} {out.stderr[-300:]}'); continue
    good = c['category'] == exp; ok += good
    print(('PASS' if good else 'FAIL') + f' category {"+".join(runs)} -> {c["category"]} (dt {c["dt"]}; dc {c["dc"]})')
# stage 2's summary.py on T_oom: D = 30 MB/s (hints dir grows 30 MB per s), lambda = 4,400 op/s (wr_done +4,400/s to s 70), Kmax 260000
out = subprocess.run([sys.executable, '-I', f'{H}/summary.py', f'{S}/T_oom'], capture_output=True, text=True); tot += 1
s = out.stdout; good = 'Kmax=260000' in s and 'D=30.0 MB/s' in s and 'lambda=4400 op/s' in s and 'D10max=30.0 MB/s' in s
ok += good; print(('PASS' if good else 'FAIL') + f' summary.py T_oom: {s.strip()[:400]} {out.stderr[-200:]}')
out = subprocess.run([sys.executable, '-I', f'{H}/summary.py', f'{S}/T_NA_rows'], capture_output=True, text=True); tot += 1
good = out.returncode == 0 and 'Kmax=260000' in out.stdout; ok += good
print(('PASS' if good else 'FAIL') + f' summary.py NA/malformed rows: rc={out.returncode} {out.stdout.strip()[:160]} {out.stderr[-200:]}')
print(f'{ok}/{tot} known answers')
