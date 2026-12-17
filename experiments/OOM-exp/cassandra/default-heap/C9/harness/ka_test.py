#!/usr/bin/env python3
"""Known-answer test of c9a.py and verdict.py (DESIGN.md §8). usage: ka_test.py [workdir]  -> 'KA PASS n/n' or failures.
Builds synthetic run folders shaped like the harness output and checks every field the verdict uses."""
import io, json, os, shutil, sys, contextlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c9a, verdict

W = sys.argv[1] if len(sys.argv) > 1 else '/tmp/c9a-ka'
MiB = 2 ** 20
T_UP = 1797520000000            # ms epoch
T_LOAD = T_UP + 60000
OK, FAIL = [], []


def check(name, got, exp):
    (OK if got == exp else FAIL).append(f'{name}: expected {exp!r}, got {got!r}')


def logts(ms, off_h=0):
    import datetime
    t = datetime.datetime.utcfromtimestamp(ms / 1000 + off_h * 3600)
    return t.strftime('%Y-%m-%dT%H:%M:%S,') + f'{int(ms % 1000):03d}'


def gcts(ms):
    import datetime
    t = datetime.datetime.utcfromtimestamp(ms / 1000)
    return t.strftime('%Y-%m-%dT%H:%M:%S.') + f'{int(ms % 1000):03d}+0000'


STACK = '''\tat java.base/java.nio.Bits.reserveMemory(Bits.java:175)
\tat java.base/java.nio.ByteBuffer.allocateDirect(ByteBuffer.java:317)
\tat org.apache.cassandra.io.util.ThreadLocalReadAheadBuffer.getBlock(ThreadLocalReadAheadBuffer.java:84)
\tat org.apache.cassandra.io.sstable.format.SSTableScanner.<init>(SSTableScanner.java:78)
\tat org.apache.cassandra.db.PartitionRangeReadCommand.queryStorage(PartitionRangeReadCommand.java:340)
\tat org.apache.cassandra.db.ReadCommand.executeLocally(ReadCommand.java:452)'''
OTHER_STACK = '''\tat java.base/java.nio.Bits.reserveMemory(Bits.java:175)
\tat org.apache.cassandra.utils.memory.BufferPool.allocate(BufferPool.java:238)'''


def mk(d, arm='DT', N=15500, heap=33285996544, direct=16642998272, live=15500, oom=None, oom_at=40.0, stack=STACK,
       gone=True, nw=40, peak_mib=15870, cc_mib=512, gc=None, garbled=False, kern='', log_off_h=0, hist=True):
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d + '/client')
    notes = [f'arm={arm} budget=auto C={nw} D=2325 N={N}', 'up_after_s=90',
             f'gate: LiveSSTableCount={live} pending_compactions=0 table_pending=0']
    if oom and gone:
        notes.append(f'NODE GONE at load+{oom_at + 2:.1f}s')
    notes.append(f'load_end at load+{oom_at + 5:.1f}s; node_alive={not (oom and gone)}')
    open(d + '/notes.txt', 'w').write('\n'.join(notes) + '\n')
    open(d + '/vmflags.txt', 'w').write(f'-XX:MaxHeapSize={heap} -XX:MaxDirectMemorySize={direct} -XX:+UseG1GC\n')
    open(d + '/t_up.txt', 'w').write(f'{T_UP}\n'); open(d + '/t_load.txt', 'w').write(f'{T_LOAD}\n')
    with open(d + '/samples.csv', 'w') as f:
        f.write('ms,direct_count,direct_used,direct_cap,mapped_count,cc_size,cc_used,cc_overflow,net_size,net_used,net_overflow,'
                'read_active,read_pending,read_completed,live_sstables,heap_used,heap_committed,young_gc,old_gc,young_gc_ms,old_gc_ms\n')
        if garbled:
            f.write('garbage,,,\n1,2\nNA,NA\n')
        for k in range(50):     # idle 10 s
            t = T_LOAD - 10000 + k * 200
            f.write(f'{t},100,{60 * MiB},{60 * MiB},20,{16 * MiB},0,0,0,0,0,0,0,0,{live},{1000 * MiB},{31744 * MiB},1,0,10,0\n')
        for k in range(int(oom_at * 5)):
            t = T_LOAD + k * 200
            used = int(min(peak_mib, 60 + (peak_mib - 60) * k / max(1, oom_at * 5 - 1)) * MiB)
            cnt = 100 + (used - 60 * MiB) // 262144
            f.write(f'{t},{cnt},{used},{used},20,{cc_mib * MiB},0,0,0,0,0,32,8,0,{live},{2000 * MiB},{31744 * MiB},2,0,20,0\n')
    for i in range(nw):
        open(f'{d}/client/w{i}.csv', 'w').write('ms_start,ms_end,worker,scan,page,rows,lat_ms,err\n'
                                                f'{T_LOAD},{T_LOAD + 900},{i},1,0,1000,900,\n')
    open(d + '/client/client.txt', 'w').write(f'connect_s=1\ngo_ms={T_LOAD}\nend_ms={T_LOAD + 2325000}\nstreams={nw}\n')
    sl = [f'INFO  [main] {logts(T_UP - 1000, log_off_h)} Server.java:200 - Starting listening for CQL clients on localhost/127.0.0.1:9042 (unencrypted)...']
    if oom:
        sl += [f'ERROR [ReadStage-46] {logts(T_LOAD + oom_at * 1000, log_off_h)} JVMStabilityInspector.java:70 - Exception in thread Thread[ReadStage-46,5,SharedPool]',
               f'java.lang.OutOfMemoryError: {oom}', stack]
        if hist:
            sl += ['     5:         64004        4096256  java.nio.DirectByteBuffer (java.base@11.0.33)',
                   '     7:         59991        2159352  org.apache.cassandra.io.sstable.format.big.BigTableScanner',
                   '    27:         60947         742728  org.apache.cassandra.io.util.ThreadLocalReadAheadBuffer$Block']
    open(d + '/system.log', 'w').write('\n'.join(sl) + '\n')
    with open(d + '/gc.log', 'w') as f:
        for (start_s, dur_ms, after) in (gc or [(5, 20, 900), (20, 30, 950)]):
            te = T_LOAD + start_s * 1000 + dur_ms
            f.write(f'[{gcts(te)}][10.0s][1][2][info ] GC(1) Pause Young (Normal) (G1 Evacuation Pause) 3000M->{after}M(31744M) {dur_ms:.3f}ms\n')
    open(d + '/kernel-oom-grep.txt', 'w').write(kern)


def q(d):
    with contextlib.redirect_stdout(io.StringIO()):
        return c9a.analyse(d)


os.makedirs(W, exist_ok=True)
# --- single-run cases
mk(W + '/A', oom='Direct buffer memory', oom_at=40.0)
r = q(W + '/A')
check('A outcome', r['outcome'], 'OOM'); check('A class', r['endpoint_class'], 'NIO-RAB'); check('A oom_s', r['first_oom_s'], 40.0)
check('A thread', r['first_oom_thread'], 'ReadStage-46'); check('A budget_ok', r['budget_ok'], True)
check('A hist scanners', (r['histogram_at_oom'] or {}).get('BigTableScanner'), 59991); check('A node_gone', r['node_gone_s'], 42.0)
check('A peak MiB', r['peak_direct_mib'], 15870.0); check('A heap after GC max', r['heap_after_gc_max_mib'], 950)
mk(W + '/A5', oom='Direct buffer memory', oom_at=40.0, log_off_h=-5)       # log written in UTC-5 instead of UTC
check('A5 oom_s (log zone calibrated)', q(W + '/A5')['first_oom_s'], 40.0)
mk(W + '/B', oom=None, oom_at=120.0, peak_mib=4500)
r = q(W + '/B')
check('B outcome', r['outcome'], 'NONE'); check('B service_loss', r['service_loss'], False); check('B stw', r['stw_max_frac_60s'], 0.0008)
mk(W + '/C', oom=None, oom_at=120.0, peak_mib=4500, gc=[(30 + 2 * k, 1900, 31000) for k in range(40)])
r = q(W + '/C')
check('C outcome', r['outcome'], 'NONE'); check('C service_loss', r['service_loss'], True); check('C stw>=0.9', r['stw_max_frac_60s'] >= 0.9, True)
mk(W + '/D', oom='Direct buffer memory', oom_at=40.0, garbled=True)
r = q(W + '/D')
check('D garbled still OOM', r['outcome'], 'OOM')
os.makedirs(W + '/E-empty', exist_ok=True)
for f in os.listdir(W + '/E-empty'):
    os.remove(os.path.join(W + '/E-empty', f))
r = q(W + '/E-empty')
check('E empty outcome', r['outcome'], 'INVALID'); check('E empty class', r['endpoint_class'], 'NONE')
mk(W + '/F', oom='Direct buffer memory', heap=2048 * MiB, direct=1024 * MiB)
check('F wrong budget', q(W + '/F')['outcome'], 'INVALID')
mk(W + '/G', oom='Direct buffer memory', live=15499)
check('G gate', q(W + '/G')['outcome'], 'INVALID')
mk(W + '/H', oom='Java heap space', stack='\tat foo.Bar(Bar.java:1)')
check('H heap first', q(W + '/H')['outcome'], 'COMPETING:HEAP')
mk(W + '/I', oom='Requested array size exceeds VM limit', stack='\tat foo.Bar(Bar.java:1)')
r = q(W + '/I'); check('I vm limit', r['outcome'], 'COMPETING:VMLIMIT'); check('I vm flag', r['vm_limit_seen'], True)
mk(W + '/J', oom='Direct buffer memory', stack=OTHER_STACK, peak_mib=15000)
check('J other stack, D1 high', q(W + '/J')['outcome'], 'OOM')
mk(W + '/K', oom='Direct buffer memory', stack=OTHER_STACK, peak_mib=3000)
check('K other stack, D1 low', q(W + '/K')['outcome'], 'COMPETING:NIO-OTHER(competing)')
mk(W + '/L', oom='Direct buffer memory', nw=40)
os.remove(W + '/L/client/w7.csv')
check('L missing worker', q(W + '/L')['outcome'], 'INVALID')
mk(W + '/M', oom=None, kern='[1.0] Out of memory: Killed process 123 (java)')
check('M kernel kill', q(W + '/M')['outcome'], 'COMPETING:KILL')


# --- verdict sets
def vset(name, specs, exp):
    d = f'{W}/V-{name}'
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    for run, kw in specs.items():
        if kw is not None:
            mk(f'{d}/{run}', **kw)
    with contextlib.redirect_stdout(io.StringIO()):
        got = verdict.main(d)
    check(f'verdict {name}', got, exp)


OOMK = dict(oom='Direct buffer memory', oom_at=40.0)
NONEK = dict(oom=None, oom_at=120.0, peak_mib=4500)
SLK = dict(oom=None, oom_at=120.0, peak_mib=4500, gc=[(30 + 2 * k, 1900, 31000) for k in range(40)])
DCK = dict(arm='DC', oom=None, oom_at=120.0, peak_mib=4500, nw=1)
vset('A-yes', {'DT-1': OOMK, 'DT-2': OOMK, 'DT-3': OOMK, 'DC-1': DCK}, 'yes')
vset('B-survives', {'DT-1': NONEK, 'DT-2': NONEK, 'DT-3': NONEK, 'DC-1': DCK}, 'no – survives')
vset('C-sl', {'DT-1': SLK, 'DT-2': NONEK, 'DT-3': SLK, 'DC-1': DCK}, 'no – service loss only')
vset('D-2of3', {'DT-1': OOMK, 'DT-2': OOMK, 'DT-3': NONEK, 'DC-1': DCK}, 'mixed / conditional')
vset('E-missing', {'DT-1': OOMK, 'DT-2': OOMK, 'DT-3': None, 'DC-1': DCK}, 'mixed / conditional')
vset('F-dc-oom', {'DT-1': OOMK, 'DT-2': OOMK, 'DT-3': OOMK, 'DC-1': dict(arm='DC', nw=1, **OOMK)}, 'mixed / conditional')

for l in FAIL:
    print('FAIL ' + l)
print(f'KA {"PASS" if not FAIL else "FAIL"} {len(OK)}/{len(OK) + len(FAIL)}')
sys.exit(1 if FAIL else 0)
