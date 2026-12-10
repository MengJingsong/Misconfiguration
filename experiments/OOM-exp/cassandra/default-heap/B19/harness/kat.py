#!/usr/bin/env python3
"""Known-answer tests for verdict.py and b19peaks.py on synthetic arm folders.
   python3 -I kat.py <harness dir> <scratch dir>   -> one line per check, last line 'KAT <passed>/<total>'"""
import sys, os, json, shutil, subprocess

H, S = sys.argv[1], sys.argv[2]
shutil.rmtree(S, ignore_errors=True); os.makedirs(S)
T0 = 1797000000000
GOOD_FLAGS = '-XX:G1HeapRegionSize=16777216\n-XX:InitialHeapSize=33285996544\n-XX:MaxDirectMemorySize=16642998272\n-XX:MaxHeapSize=33285996544\n-XX:+UseG1GC\n'
HDR = 'epoch_ms,heap_used,heap_committed,old_used,K_requests_size,paused_conns,conn_paused_count,req_dispatched,timed_out_before_proc,protocol_exc,connected_clients,ntr_active,ntr_pending,ntr_completed,read_active,read_pending,read_completed,read_timeouts,range_timeouts,range_count,direct_used'


def iso(ms):
    import datetime
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + '+0000'


def mk(name, L=2040109465, reps=1, flags=GOOD_FLAGS, die_at=None, banner=None, oomkill=0, gc=(), samples=True,
       stdout=True, client=True, nbogus=None):
    R = os.path.join(S, name); os.makedirs(os.path.join(R, 'V-logs'))
    open(os.path.join(R, 'V-flags.txt'), 'w').write(flags)
    open(os.path.join(R, 'args.txt'), 'w').write('%d flood start\n%d flood end\n' % (T0 - 50, T0 + 31000))
    if client:
        c = 'BODY kind=bogus L=%d body=13 frame=22 reps=%d\nFLOOD_START %d\n' % (L, reps, T0)
        for i in range(reps if nbogus is None else nbogus):
            c += 'BOGUS i=%d ms=%d dt=5 -> IOEXC Connection reset\n' % (i, T0 + 10 + i * 200)
        c += 'FINAL ms=%d results={IOEXC Connection reset=%d}\n' % (T0 + 20000, reps)
        open(os.path.join(R, 'client.log'), 'w').write(c)
    if samples:
        with open(os.path.join(R, 'samples.csv'), 'w') as f:
            f.write(HDR + '\n')
            for k in range(-20, 80):
                t = T0 + k * 500
                if die_at is not None and t >= T0 + die_at:
                    f.write('%d' % t + ',NA' * 20 + '\n')
                else:
                    f.write('%d,%d,%d,%d' % (t, 600 << 20, 31744 << 20, 100 << 20) + ',0' * 16 + ',%d\n' % (8 << 20))
    if stdout:
        so = 'INFO  ... Startup complete\n'
        if banner: so += 'java.lang.OutOfMemoryError: %s\nDumping heap to x.hprof ...\n# -XX:OnOutOfMemoryError="kill -9 %%p"\n' % banner
        open(os.path.join(R, 'V-logs', 'stdout.log'), 'w').write(so)
    g = ''
    for i, (dt, kind, a, b, ms) in enumerate(gc):
        g += '[%s] GC(%d) %s %dM->%dM(31744M) %.3fms\n' % (iso(T0 + dt), i, kind, a, b, ms)
    open(os.path.join(R, 'V-logs', 'gc.log'), 'w').write(g)
    open(os.path.join(R, 'cg.csv'), 'w').write('epoch_ms,rssanon_kb,memory_current,oom_kill\n%d,1000,1000,%d\n' % (T0, oomkill))
    return R


cases = [
    # name, builder kwargs, role, expected endpoint
    ('pass_heapOOM', dict(die_at=400, banner='Java heap space', gc=[(100, 'Pause Young (Concurrent Start) (G1 Humongous Allocation)', 700, 90, 5.0)]), 'DT', 'heap_OOM'),
    ('fail_alive', dict(gc=[(100, 'Pause Young (Concurrent Start) (G1 Humongous Allocation)', 2600, 90, 5.0)]), 'DT', 'alive'),
    ('svc_loss', dict(gc=[(1000 + 1000 * i, 'Pause Full (G1 Compaction Pause)', 31000, 30900, 950.0) for i in range(60)]), 'DT', 'service_loss'),
    ('vm_limit', dict(L=2040109465, die_at=400, banner='Requested array size exceeds VM limit'), 'DT', 'OOM_other'),
    ('kernel_kill', dict(die_at=400, oomkill=1), 'DT', 'OOM_other'),
    ('gone_no_banner', dict(die_at=400), 'DT', 'other'),
    ('bad_budget_2g', dict(flags=GOOD_FLAGS.replace('33285996544', '2147483648'), die_at=400, banner='Java heap space'), 'DT', 'INVALID'),
    ('bad_trigger_L', dict(L=67108864), 'DT', 'INVALID'),
    ('dc_pass', dict(L=67108864, reps=50), 'DC', 'alive'),
    ('dc_missing_frames', dict(L=67108864, reps=50, nbogus=49), 'DC', 'INVALID'),
    ('malformed_no_samples', dict(samples=False), 'DT', 'INVALID'),
    ('malformed_no_stdout', dict(stdout=False), 'DT', 'INVALID'),
    ('malformed_no_client', dict(client=False), 'DT', 'INVALID'),
    ('malformed_na_only', dict(die_at=-20000), 'DT', 'INVALID'),
]
ok = tot = 0
for name, kw, role, exp in cases:
    R = mk(name, **kw)
    o = json.loads(subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), R, role], capture_output=True, text=True).stdout)
    tot += 1; good = o['endpoint'] == exp; ok += good
    print('%s verdict.py %-22s expected %-13s actual %-13s %s' % ('PASS' if good else 'FAIL', name, exp, o['endpoint'], '; '.join(o['reasons'])[:120]))
    p = subprocess.run([sys.executable, '-I', os.path.join(H, 'b19peaks.py'), R], capture_output=True, text=True)
    print('     b19peaks.py %-22s rc=%d %s' % (name, p.returncode, (p.stdout.strip().splitlines() or [p.stderr.strip().splitlines()[-1] if p.stderr.strip() else ''])[-1][:150]))
    # b19peaks known answers on the pass case
    if name == 'pass_heapOOM':
        tot += 1; g = 'jvm_gone_after_s=0.5' in p.stdout and 'baseline_heap_MiB=600.0' in p.stdout; ok += g
        print('%s b19peaks.py pass_heapOOM expected jvm_gone_after_s=0.5 baseline_heap_MiB=600.0' % ('PASS' if g else 'FAIL'))
        tot += 1; g = o.get('humongous_pauses_after') == 1 and o.get('postgc_max_MiB') == 90 and o.get('heap_jump_5s_MiB') == 0.0; ok += g
        print('%s verdict.py pass_heapOOM GC-line parse (G1 in the cause): humongous_pauses_after=1 postgc_max_MiB=90 heap_jump_5s_MiB=0.0 -> %s %s %s' % ('PASS' if g else 'FAIL', o.get('humongous_pauses_after'), o.get('postgc_max_MiB'), o.get('heap_jump_5s_MiB')))
        tot += 1; g = 'postgc_max_MiB=90' in p.stdout; ok += g
        print('%s b19peaks.py pass_heapOOM GC-line parse: postgc_max_MiB=90' % ('PASS' if g else 'FAIL'))
# category known answers
def cat(eps, dc):
    C = os.path.join(S, 'cat'); shutil.rmtree(C, ignore_errors=True)
    for a, e in zip(['D-T-1', 'D-T-2', 'D-T-3', 'D-C-1'], eps + [dc]):
        if e is None: continue
        os.makedirs(os.path.join(C, a)); json.dump({'endpoint': e}, open(os.path.join(C, a, 'verdict.json'), 'w'))
    return json.loads(subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), '--category', C], capture_output=True, text=True).stdout)['category']
for eps, dc, exp in [(['heap_OOM'] * 3, 'alive', 'yes'), (['alive'] * 3, 'alive', 'no – survives'),
                     (['alive', 'service_loss', 'alive'], 'alive', 'no – service loss only'),
                     (['heap_OOM', 'alive', 'alive'], 'alive', 'mixed / conditional'),
                     (['heap_OOM'] * 3, 'heap_OOM', 'mixed / conditional'),
                     (['alive', 'INVALID', 'alive'], 'alive', 'incomplete'), (['alive'] * 3, None, 'incomplete')]:
    a = cat(eps, dc); tot += 1; ok += a == exp
    print('%s category %s / %s expected %s actual %s' % ('PASS' if a == exp else 'FAIL', eps, dc, exp, a))
print('KAT %d/%d' % (ok, tot))
