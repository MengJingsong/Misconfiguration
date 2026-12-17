#!/usr/bin/env python3
"""Known-answer test for c2peaks.py and verdict.py (A11 C2).  ka_test.py [workdir]  -> prints PASS/FAIL lines, 'KA PASS n/m'.
Builds synthetic run folders (log clock UTC-7 as pc89's system.log; epochs in args.txt) and checks the readings and verdicts."""
import json, os, shutil, subprocess, sys, tempfile
from datetime import datetime, timezone

H = os.path.dirname(os.path.abspath(__file__))
W = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='ka-c2-')
E0 = 1797500000.0; LS = E0 + 100; TZH = -7
def ts(e): return datetime.fromtimestamp(e + TZH * 3600, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%S,') + '%03d' % round((e % 1) * 1000)
def w(d, f, s):
    os.makedirs(os.path.dirname(os.path.join(d, f)) or d, exist_ok=True); open(os.path.join(d, f), 'w').write(s)

FLAGS_OK = ('   size_t MaxHeapSize                              = 33285996544                               {product} {command line}\n'
            '   uint64_t MaxDirectMemorySize                     = 16642998272                               {product} {command line}\n'
            '     bool UseG1GC                                  = true                                      {product} {command line}\n')
FLAGS_2G = FLAGS_OK.replace('33285996544', '2147483648')

def run(name, oom=None, flags=FLAGS_OK, gc='not met', oomkill='', hist_in_log=True, oom_at=30.0):
    d = os.path.join(W, name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    w(d, 'args.txt', f'label={name}\nsteps=16:8,32:8,48:8,64:455\ncap=598\nlistening_epoch={E0:.0f}\nload_start={LS:.3f}\n')
    w(d, 'V-flags.txt', flags)
    log = [f'INFO  [main] {ts(E0 - 0.4)} Server.java:172 - Starting listening for CQL clients on localhost/127.0.0.1:9042 (unencrypted)...']
    end = LS + oom_at if oom else LS + 200
    if oom:
        log.append(f'ERROR [Native-Transport-Requests-13] {ts(LS + oom_at)} JVMStabilityInspector.java:70 - Exception in thread Thread[Native-Transport-Requests-13,10,SharedPool]')
        if oom == 'netty':
            log += ['org.apache.cassandra.transport.messages.ErrorMessage$WrappedException: io.netty.util.internal.OutOfDirectMemoryError: failed to allocate 16777216 byte(s) of direct memory (used: 16642998272, max: 16642998272)',
                    '\tat org.apache.cassandra.transport.messages.ErrorMessage.wrap(ErrorMessage.java:486)',
                    '\tat org.apache.cassandra.transport.Message.encode(Message.java:423)']
        elif oom == 'netty-other':
            log += ['io.netty.util.internal.OutOfDirectMemoryError: failed to allocate 16777216 byte(s) of direct memory (used: 16642998272, max: 16642998272)',
                    '\tat io.netty.buffer.PoolArena$DirectArena.newChunk(PoolArena.java:693)']
        elif oom == 'heap': log += ['java.lang.OutOfMemoryError: Java heap space']
        elif oom == 'vmlimit': log += ['java.lang.OutOfMemoryError: Requested array size exceeds VM limit']
        if hist_in_log:
            log += [f'INFO  [Native-Transport-Requests-13] {ts(LS + oom_at + 0.1)} HeapUtils.java:133 - Trying to log the heap histogram using jcmd',
                    f'INFO  [Native-Transport-Requests-13] {ts(LS + oom_at + 0.9)} HeapUtils.java:200 -  num     #instances         #bytes  class name (module)',
                    f'INFO  [Native-Transport-Requests-13] {ts(LS + oom_at + 0.9)} HeapUtils.java:200 -    1:          7400         236800  io.netty.channel.ChannelOutboundBuffer$Entry',
                    f'INFO  [Native-Transport-Requests-13] {ts(LS + oom_at + 0.9)} HeapUtils.java:200 -    2:           992         103168  io.netty.buffer.PoolChunk']
        log.append(f'ERROR [Native-Transport-Requests-60] {ts(LS + oom_at + 1)} JVMStabilityInspector.java:197 - Force heap space OutOfMemoryError in the presence of')
    w(d, 'logs/system.log', '\n'.join(log) + '\n')
    if oom and not hist_in_log:
        w(d, 'hist-at-oom.txt', ' num     #instances         #bytes  class name (module)\n   1:          7000         224000  io.netty.channel.ChannelOutboundBuffer$Entry\n   2:           990         103000  io.netty.buffer.PoolChunk\nTotal 1 1\n')
    s = ['t_ms,heap_used,old_used,old_postgc,ntr_active,ntr_pending,ntr_completed,rs_active,rs_pending,direct_used,clients,crs_aborts,young_ms,old_ms,crs_max']
    t = LS - 10; c = 3763
    while t < end:
        act = 128 if t >= LS else 0
        if t >= LS: c += 180
        s.append(f'{int(t*1000)},{2**30},{2**28},{100*2**20},{act},10,{c},32,0,{50*2**20},64,-1,1,0,-1'); t += 1
    w(d, 'samples.csv', '\n'.join(s) + '\n')
    n = ['t_ms,nmt_other_kb,nmt_total_kb,rss_anon_kb']; t = LS - 10
    while t < end:
        o = 500 if t < LS else min(500 + 540 * (t - LS), 16500)
        n.append(f'{int(t*1000)},{int(o*1024)},NA,NA'); t += 2
    w(d, 'nmt.csv', '\n'.join(n) + '\n')
    cl = ['t,outstanding,responses,errors,MBps,lastErr,step_perconn']; t = LS + 1
    while t < end + 3:
        cl.append(f'{int(t*1000)},4096,{int(36*(t-LS))},0,128.0,,64'); t += 1
    w(d, 'client.csv', '\n'.join(cl) + '\n')
    w(d, 'gcwin.txt', f'full_gcs=0 total_pause=3s max60={95 if gc == "MET" else 3}% longest>=90%win=0s - service_loss(all STW)={gc} oom_marks=none\n')
    w(d, 'oomkill.txt', oomkill)
    return d

def peaks(d):
    subprocess.run([sys.executable, '-I', os.path.join(H, 'c2peaks.py'), d], capture_output=True, check=True)
    return json.load(open(os.path.join(d, 'readings.json')))

ok = bad = 0
def check(label, got, exp):
    global ok, bad
    g = got == exp if not callable(exp) else exp(got)
    ok += g; bad += (not g)
    print(('PASS' if g else 'FAIL') + f'  {label}: got {got!r} expected {exp if not callable(exp) else "predicate"}')

A = peaks(run('A', oom='netty'))
check('A class', A['class'], 'NETTY-ENC'); check('A oom_at_s', A['oom_at_s'], 30.0); check('A tz', A['log_tz_offset_h'], 7.0)
check('A netty used/max', (A['netty_used'], A['netty_max']), (16642998272, 16642998272)); check('A budget_ok', A['budget_ok'], True)
check('A hist PoolChunk/Entry (log)', (A['hist_PoolChunk'], A['hist_OutboundEntry'], A['hist_source']), (992, 7400, 'system.log (HeapUtils)'))
check('A nmt base', A['nmt_other_base_mib'], 500.0); check('A nmt peak', A['nmt_other_peak_mib'], lambda x: 15000 < x <= 16500)
check('A production/s', A['ntr_completed_per_s_saturated'], 180.0); check('A thread', A['first_oom_thread'], 'Native-Transport-Requests-13')
check('A forced heap', A['forced_heap_oom'], True); check('A held est', A['held_responses_est'], lambda x: 4000 < x < 5600)
A2 = peaks(run('A2', oom='netty', hist_in_log=False))
check('A2 hist from watcher', (A2['hist_PoolChunk'], A2['hist_source']), (990, 'hist-at-oom.txt (watcher)'))
B = peaks(run('B')); check('B class', B['class'], 'NONE'); check('B service_loss', B['service_loss'], False); check('B oom_at', B['oom_at_s'], None)
C = peaks(run('C', gc='MET')); check('C service_loss', C['service_loss'], True)
Dg = run('Dg'); w(Dg, 'samples.csv', 'garbage\n1,ERR x\n'); w(Dg, 'client.csv', 'zz\n'); os.remove(os.path.join(Dg, 'nmt.csv'))
Dgr = peaks(Dg); check('Dg garbled: no crash, samples 0, load not sent', (Dgr['samples_valid'], Dgr['load_sent']), (0, False))
De = os.path.join(W, 'De'); shutil.rmtree(De, ignore_errors=True); os.makedirs(De)
Der = peaks(De); check('De empty: class NONE, budget not ok', (Der['class'], Der['budget_ok']), ('NONE', False))
E = peaks(run('E', oom='heap')); check('E heap first', E['class'], 'COMPETING:HEAP')
F = peaks(run('F', oom='vmlimit')); check('F vm limit', (F['class'], F['vm_limit_line']), ('COMPETING:VMLIMIT', True))
G = peaks(run('G', flags=FLAGS_2G)); check('G budget wrong', G['budget_ok'], False)
Hh = peaks(run('Hh', oom='netty-other')); check('H netty other', Hh['class'], 'NETTY-OTHER')
I = peaks(run('I', oomkill='[x] Out of memory: Killed process 123 (java)\n')); check('I kernel kill', I['class'], 'COMPETING:KILL')

def verdict(sets):
    d = tempfile.mkdtemp(dir=W, prefix='v-')
    for n, src in sets.items():
        if src: shutil.copytree(os.path.join(W, src), os.path.join(d, n))
        else: os.makedirs(os.path.join(d, n))
    return json.loads(subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), d], capture_output=True, check=True, text=True).stdout)
v = verdict({'DT-1': 'A', 'DT-2': 'A', 'DT-3': 'A', 'DC-1': 'B'}); check('V1 3 OOM + DC NONE', (v['dt_oom'], v['dc'], v['category']), ('3/3', 'NONE', 'yes'))
v = verdict({'DT-1': 'B', 'DT-2': 'B', 'DT-3': 'B', 'DC-1': 'B'}); check('V2 3 NONE', (v['dt_oom'], v['category']), ('0/3', 'no – survives'))
v = verdict({'DT-1': 'C', 'DT-2': 'B', 'DT-3': 'B', 'DC-1': 'B'}); check('V3 NONE + service loss', v['category'], 'no – service loss only')
v = verdict({'DT-1': 'A', 'DT-2': None, 'DT-3': 'A', 'DC-1': 'G'}); check('V4 empty DT-2, DC wrong budget', (v['runs']['DT-2']['verdict'], v['runs']['DC-1']['verdict'], v['category']), ('INVALID', 'INVALID', 'mixed / conditional'))
v = verdict({'DT-1': 'A', 'DT-2': 'A', 'DT-3': 'B', 'DC-1': 'B'}); check('V5 2/3', (v['dt_oom'], v['category']), ('2/3', 'mixed / conditional'))
v = verdict({'DT-1': 'A', 'DT-2': 'A', 'DT-3': 'A', 'DC-1': 'A'}); check('V6 control OOM', (v['dc'], v['category']), ('OOM', 'mixed / conditional'))
v = verdict({'DT-1': 'A', 'DT-2': 'Hh', 'DT-3': 'A', 'DC-1': 'B'}); check('V7 NETTY-OTHER counts', (v['dt_oom'], v['category']), ('3/3', 'yes'))
v = verdict({'DT-1': 'E', 'DT-2': 'F', 'DT-3': 'B', 'DC-1': 'B'}); check('V8 heap + VM limit', (v['runs']['DT-1']['verdict'], v['runs']['DT-2']['verdict'], v['category']), ('COMPETING:HEAP', 'COMPETING:VMLIMIT', 'mixed / conditional'))

# gcwin.py (stage 2, unchanged): synthetic GC logs, >= 90 % STW over 80 s -> MET; 3 % -> not met; empty -> 'no pauses'
for lab, ms, exp in (('gcMET', 950, 'service_loss(all STW)=MET'), ('gcLOW', 30, 'service_loss(all STW)=not met')):
    d = os.path.join(W, lab); os.makedirs(d, exist_ok=True)
    w(d, 'gc.log', ''.join(f'[2026-12-17T07:00:00.000-0700][{t + ms / 1000:.3f}s][info][gc] GC({t}) Pause Full (G1 Compaction Pause) 100M->90M(31744M) {ms:.3f}ms\n' for t in range(10, 90)))
    g = subprocess.run([sys.executable, '-I', os.path.join(H, 'gcwin.py'), d], capture_output=True, text=True).stdout
    check(f'gcwin {lab}', exp in g, True)
d = os.path.join(W, 'gcEMPTY'); os.makedirs(d, exist_ok=True)
check('gcwin empty', subprocess.run([sys.executable, '-I', os.path.join(H, 'gcwin.py'), d], capture_output=True, text=True).stdout.strip(), 'no pauses')
print(f'KA {"PASS" if bad == 0 else "FAIL"} {ok}/{ok + bad}')
sys.exit(1 if bad else 0)
