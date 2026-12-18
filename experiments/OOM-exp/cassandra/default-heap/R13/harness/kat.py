#!/usr/bin/env python3
"""R13 A11 known-answer test for verdict.py and histsum.py (synthetic run folders and histograms; malformed and NA
inputs included). Usage: kat.py <harness dir> <scratch dir>. Prints one line per fixture and 'KAT n/m'; exit 1 on a miss."""
import datetime, json, os, shutil, subprocess, sys

H, S = sys.argv[1], sys.argv[2]
shutil.rmtree(S, ignore_errors=True); os.makedirs(S)
T0 = 1797600000.0  # epoch of the last '# established' line
TZ = datetime.timezone(datetime.timedelta(hours=-7))
DEF_FLAGS = '-XX:MaxHeapSize=33285996544 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC\n'


def iso(t):
    return datetime.datetime.fromtimestamp(t, TZ).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + '-0700'


def gcline(t, gid, kind, a, b, cap, ms):
    return '[%s][%.3fs][111][222][info ] GC(%d) %s %dM->%dM(%dM) %.3fms\n' % (iso(t), t - T0 + 100, gid, kind, a, b, cap, ms)


def mk(name, done='hold ', flags=DEF_FLAGS, est=(8, 8), stdout='', syslog='', gc=None, comp=None, jmx=None,
       dexit=None, end=T0 + 1800, extra=None, gcfile='gc.log'):
    R = os.path.join(S, name); os.makedirs(R)
    if done is not None:
        open(os.path.join(R, 'DONE'), 'w').write(done + '\n')
    open(os.path.join(R, 'vm-flags.txt'), 'w').write(flags)
    for i, e in enumerate(est):
        open(os.path.join(R, 'client-p%d.txt' % i), 'w').write(
            '# start x\n# established=%d body=15785009 offs=27500/27500 at %d\n%d 8 8 8 0 0 0 8\n# end %d done=0 err=0\n'
            % (e, (T0 - 0.5 * i) * 1000, T0 * 1000 + 1000, end * 1000))
    open(os.path.join(R, 'stdout.txt'), 'w').write(stdout)
    open(os.path.join(R, 'system.log'), 'w').write(syslog)
    if gc is not None:
        open(os.path.join(R, gcfile), 'w').write(''.join(gc))
    open(os.path.join(R, 'completions-p0.txt'), 'w').write(comp if comp is not None else
                                                           '%d 0 5000 ERR:0x2200:Batch_too_large k=1\n' % (T0 * 1000 + 5000))
    hdr = 'epoch_ms,requestssize,paused,mem_t,mem_big,mutstage_pending,ntr_active,ntr_pending,direct_used,heap_used,write_count,write_timeouts,mutstage_completed,netpool_size,netpool_overflow\n'
    open(os.path.join(R, 'jmx.csv'), 'w').write(hdr + (jmx if jmx is not None else
                                                      '%d,3315697425,0,0,0,0,10,0,100,100,1,0,1,8,0\n' % (T0 * 1000)))
    if dexit is not None:
        open(os.path.join(R, 'daemon-exit-epoch'), 'w').write('%.3f\n' % dexit)
    for k, v in (extra or {}).items():
        open(os.path.join(R, k), 'w').write(v)
    return R


young = [gcline(T0 + 10 * i, i, 'Pause Young (Normal) (G1 Evacuation Pause)', 20000, 2000, 31744, 50) for i in range(1, 170)]
sl = [gcline(T0 + 600 + i, 1000 + i, 'Pause Full (G1 Evacuation Pause)', 31700, 31650, 31744, 980) for i in range(1, 61)]
HB = '# java.lang.OutOfMemoryError: Java heap space\n# -XX:OnOutOfMemoryError="kill -9 %p"\n'
fx = []  # (name, R, arm, heap, N, expected label, extra checks)
fx.append(('T_alive_none', mk('T_alive_none', gc=young), 'P', 'default', 16, 'none', {}))
fx.append(('T_service_loss', mk('T_service_loss', gc=young + sl), 'P', 'default', 16, 'service_loss', {'stw60_max': 0.98}))
oomgc = young[:30] + [gcline(T0 + 400, 2000, 'Pause Full (G1 Evacuation Pause)', 31744, 31740, 31744, 20000),
                      '[%s][500.000s][111][222][info ] Something last\n' % iso(T0 + 420.5)]
fx.append(('T_oom_nodump', mk('T_oom_nodump', done='daemon-exit oom:# java.lang.OutOfMemoryError: Java heap space',
                              stdout=HB, gc=oomgc, dexit=T0 + 421.2), 'P', 'default', 16, 'heap_OOM',
           {'t_oom_rel': 420.5, 't_exit_rel': 421.2, 't_oom_basis': 'last gc.log line'}))
dumpgc = young[:3] + ['[%s][9.0s][1][2][info ] Entering safepoint region: HeapDumper\n' % iso(T0 + 25.0),
                      '[%s][9.0s][1][2][info ] Leaving safepoint region\n' % iso(T0 + 50.0)]
fx.append(('T_oom_dump2G', mk('T_oom_dump2G', done='daemon-exit oom:java.lang.OutOfMemoryError: Java heap space',
                              flags='-XX:MaxHeapSize=2147483648 -XX:MaxDirectMemorySize=16642998272\n',
                              stdout='java.lang.OutOfMemoryError: Java heap space\nDumping heap to x\n', gc=dumpgc,
                              dexit=T0 + 80), 'P', '2G', 16, 'heap_OOM', {'t_oom_rel': 25.0, 't_oom_basis': 'HeapDumper safepoint'}))
fx.append(('T_sl_then_oom', mk('T_sl_then_oom', done='daemon-exit oom:x', stdout=HB, gc=young[:60] + sl, dexit=T0 + 700),
           'P', 'default', 16, 'heap_OOM', {}))
fx.append(('T_vmlimit', mk('T_vmlimit', done='daemon-exit oom:x',
                           stdout='java.lang.OutOfMemoryError: Requested array size exceeds VM limit\n', gc=young[:5],
                           dexit=T0 + 60), 'P', 'default', 16, 'OOM_other:vmlimit', {}))
fx.append(('T_direct', mk('T_direct', done='daemon-exit', syslog='ERROR x java.lang.OutOfMemoryError: Direct buffer memory\n',
                          gc=young[:5], dexit=T0 + 60), 'P', 'default', 16, 'OOM_other:direct', {}))
fx.append(('T_dead_nobanner', mk('T_dead_nobanner', done='daemon-exit', gc=young[:5], dexit=T0 + 60), 'P', 'default', 16,
           'dead_other', {}))
fx.append(('T_budget_15872', mk('T_budget_15872', flags='-XX:MaxHeapSize=16642998272 -XX:MaxDirectMemorySize=16642998272\n',
                                gc=young), 'P', 'default', 16, 'INVALID', {}))
fx.append(('T_no_DONE', mk('T_no_DONE', done=None, gc=young), 'P', 'default', 16, 'INVALID', {}))
fx.append(('T_DONE_budget', mk('T_DONE_budget', done='budget', gc=young), 'P', 'default', 16, 'INVALID', {}))
fx.append(('T_conn_short', mk('T_conn_short', est=(8, 6), gc=young), 'P', 'default', 16, 'INVALID', {}))
fx.append(('T_void', mk('T_void', comp='%d 0 50 VOID k=1\n' % (T0 * 1000), gc=young), 'P', 'default', 16, 'INVALID', {}))
fx.append(('T_writecount', mk('T_writecount', jmx='%d,0,0,0,0,0,0,0,1,1,5,0,1,8,0\n' % (T0 * 1000), gc=young), 'P',
           'default', 16, 'INVALID', {}))
fx.append(('T_NA_rows_nogc', mk('T_NA_rows_nogc', jmx='%d,0,0,0,0,,ERR,0,0,1,1,,ERR,,ERR,,ERR,8,0\n%d,NA,NA,0,0,0,0,0,1,1,NA,0,1,8,0\n'
                                % (T0 * 1000, T0 * 1000 + 5000), gc=None), 'P', 'default', 16, 'none', {}))
fx.append(('T_malformed_gc', mk('T_malformed_gc', gc=['garbage line\n', '[not-a-time][1s] GC(3) Pause Full 1M->1M(2M) xms\n']
                                + sl[:30] + ['\x00\x00binary\n']), 'P', 'default', 16, 'none', {}))
fx.append(('T_pauses_file', mk('T_pauses_file', gc=sl, gcfile='gc.log.pauses'), 'P', 'default', 16, 'service_loss', {}))
fx.append(('C_alive', mk('C_alive', gc=young), 'Cp', 'default', 16, 'none', {}))

ok = 0; n = 0; out = {}
for name, R, arm, heap, N, exp, chk in fx:
    r = subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), 'run', R, arm, heap, str(N)],
                       capture_output=True, text=True)
    n += 1
    try:
        o = json.loads(r.stdout)
    except ValueError:
        print('MISS %s: rc %d %s' % (name, r.returncode, r.stderr[-300:])); continue
    out[name] = o
    good = o['label'] == exp and all(abs(o.get(k) - v) < 0.02 if isinstance(v, float) else o.get(k) == v for k, v in chk.items())
    ok += good
    print('%s %s: expected %s %s -> %s %s' % ('ok  ' if good else 'MISS', name, exp, chk, o['label'],
                                            {k: o.get(k) for k in chk}))


def cat(names, ren):
    d = os.path.join(S, 'cat'); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); fs = []
    for src, dst in zip(names, ren):
        o = dict(out[src]); o['run'] = dst; p = os.path.join(d, dst + '.json'); json.dump(o, open(p, 'w')); fs.append(p)
    r = subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), 'category'] + fs, capture_output=True, text=True)
    return r.stdout.strip()


R4 = ['D-T-1', 'D-T-2', 'D-T-3', 'D-C-1']
cats = [(['T_oom_nodump'] * 3 + ['C_alive'], R4, 'yes'),
        (['T_alive_none'] * 3 + ['C_alive'], R4, 'no – survives'),
        (['T_service_loss', 'T_service_loss', 'T_alive_none', 'C_alive'], R4, 'no – service loss only'),
        (['T_oom_nodump', 'T_service_loss', 'T_service_loss', 'C_alive'], R4, 'mixed / conditional'),
        (['T_oom_nodump'] * 3 + ['T_oom_nodump'], R4, 'mixed / conditional'),
        (['T_oom_nodump'] * 3 + ['T_service_loss'], R4, 'mixed / conditional'),
        (['T_oom_nodump'] * 3, R4[:3], 'incomplete'),
        (['T_oom_nodump', 'T_oom_nodump', 'T_void', 'C_alive'], R4, 'incomplete'),
        (['T_vmlimit'] * 3 + ['C_alive'], R4, 'mixed / conditional')]
for names, ren, exp in cats:
    n += 1; got = cat(names, ren); good = got == exp; ok += good
    print('%s category %s -> expected %s, got %s' % ('ok  ' if good else 'MISS', '+'.join(names), exp, got))

# histsum.py
hist = """ num     #instances         #bytes  class name (module)
-------------------------------------------------------
   1:      21842057     1201313135  java.nio.HeapByteBuffer (java.base@11.0.33)
   2:      22357820      403761348  [B (java.base@11.0.33)
   3:        434303      198703480  [Ljava.lang.Object; (java.base@11.0.33)
   4:        422411       13517152  java.util.ArrayList (java.base@11.0.33)
   5:        420059       11761652  org.apache.cassandra.utils.MD5Digest
   6:            11            352  org.apache.cassandra.transport.Envelope
   7:       1000000       73308632  java.lang.String (java.base@11.0.33)
Total      46477661     1902366351
"""
HS = [('H_good', hist, {'valid': True, 'share_lo': round((1201313135 + 198703480 + 13517152 + 11761652) / 1902366351, 4),
                         'share_hi': round((1201313135 + 403761348 + 198703480 + 13517152 + 11761652) / 1902366351, 4),
                         'holder': 'decoded requests'}),
      ('H_truncated', hist.split('   6:')[0], {'valid': False, 'holder': 'NA'}),
      ('H_empty', '', {'valid': False, 'holder': 'NA'}),
      ('H_attach_error', '3122336:\ncom.sun.tools.attach.AttachNotSupportedException: Unable to open socket file\n',
       {'valid': False, 'holder': 'NA'}),
      ('H_other_holder', hist.replace('1201313135  java.nio', '1201313135  java.nio').replace(
          '   7:       1000000       73308632  java.lang.String', '   7:     100000000    9000000000  java.lang.String').replace(
          'Total      46477661     1902366351', 'Total     145477661    10829057719'),
       {'valid': True, 'holder': 'other'}),
      ('H_malformed', 'junk\n   x:  1 2 foo\n' + hist + 'more junk\n', {'valid': True, 'holder': 'decoded requests'})]
for name, txt, exp in HS:
    p = os.path.join(S, name + '.txt'); open(p, 'w').write(txt)
    r = subprocess.run([sys.executable, '-I', os.path.join(H, 'histsum.py'), p], capture_output=True, text=True)
    n += 1
    try:
        o = json.loads(r.stdout)
    except ValueError:
        print('MISS %s rc %d %s' % (name, r.returncode, r.stderr[-200:])); continue
    good = all(o.get(k) == v for k, v in exp.items()); ok += good
    print('%s histsum %s: expected %s -> %s' % ('ok  ' if good else 'MISS', name, exp, {k: o.get(k) for k in exp}))
print('KAT %d/%d' % (ok, n))
sys.exit(0 if ok == n else 1)
