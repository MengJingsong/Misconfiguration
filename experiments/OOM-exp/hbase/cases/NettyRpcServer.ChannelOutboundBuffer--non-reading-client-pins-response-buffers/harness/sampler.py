#!/usr/bin/env python3
"""U5 stage-2 sampler (§2.6 instruments; the design's `sampler.sh`). Usage: sampler.py <rs-pid> <outdir> <histo-interval-s> <stop-file>
Writes into <outdir>: jmx.jsonl (1 s), proc.jsonl (1 s), ss.txt (5 s), nmt.txt (10 s), histo.txt (jmap -histo, no :live,
every <histo-interval-s>), jstat.txt (jstat -gc -t 1000). Stops when <stop-file> exists or the RS pid is gone."""
import json, os, subprocess, sys, threading, time, urllib.request
pid, out, hint, stop = int(sys.argv[1]), sys.argv[2], float(sys.argv[3]), sys.argv[4]
os.makedirs(out, exist_ok=True)
J = '/usr/lib/jvm/java-8-openjdk-amd64/bin/'
BASE = 'http://localhost:16030/jmx?qry='
Q = {'IPC': 'Hadoop:service=HBase,name=RegionServer,sub=IPC', 'Server': 'Hadoop:service=HBase,name=RegionServer,sub=Server',
     'Mem': 'java.lang:type=Memory', 'Direct': 'java.nio:type=BufferPool,name=direct'}
KEEP = {'IPC': ['nettyTotalPendingOutboundBytes', 'nettyMaxPendingOutboundBytes', 'nettyDirectMemoryUsage', 'numOpenConnections',
                'queueSize', 'numCallsInGeneralQueue', 'numActiveHandler', 'numActiveGeneralHandler', 'exceptions.callQueueTooBig',
                'sentBytes', 'receivedBytes', 'maxOutboundBytesExceeded', 'exceptions', 'TotalCallTime_num_ops'],
        'Server': ['ByteBuffAllocatorUsedBufferCount', 'ByteBuffAllocatorHeapAllocationBytes', 'ByteBuffAllocatorPoolAllocationBytes',
                   'ByteBuffAllocatorTotalBufferCount', 'getRequestCount', 'totalRequestCount'],
        'Mem': ['HeapMemoryUsage'], 'Direct': ['MemoryUsed', 'Count', 'TotalCapacity']}
CLS = (' [B', 'org.apache.hadoop.hbase.ipc.NettyServerCall', 'ChannelOutboundBuffer$Entry', 'PooledUnsafeDirectByteBuf',
       'java.nio.HeapByteBuffer', 'java.nio.DirectByteBuffer', 'org.apache.hadoop.hbase.ipc.BufferChain',
       'org.apache.hadoop.hbase.io.ByteBufferListOutputStream', 'PooledUnsafeHeapByteBuf', 'org.apache.hadoop.hbase.nio.SingleByteBuff',
       'org.apache.hadoop.hbase.nio.MultiByteBuff')
def alive():
    try: os.kill(pid, 0); return True
    except OSError: return False
def done(): return os.path.exists(stop) or not alive()
def loop(fn, period):
    while not done():
        t0 = time.time()
        try: fn()
        except Exception as e:
            pass
        time.sleep(max(0.0, period - (time.time() - t0)))
fj = open(out + '/jmx.jsonl', 'a')
def jmx():
    rec = {'epoch': round(time.time(), 3)}
    for k, q in Q.items():
        try:
            with urllib.request.urlopen(BASE + q, timeout=3) as r:
                beans = json.load(r).get('beans', [])
            b = beans[0] if beans else {}
            for a in KEEP[k]:
                v = b.get(a)
                if isinstance(v, dict): v = v.get('used')
                rec[k + '.' + a] = v
        except Exception as e:
            rec['err_' + k] = str(e)[:60]
    fj.write(json.dumps(rec) + '\n'); fj.flush()
fp = open(out + '/proc.jsonl', 'a')
def proc():
    rec = {'epoch': round(time.time(), 3)}
    with open('/proc/%d/status' % pid) as f:
        for line in f:
            k = line.split(':')[0]
            if k in ('VmRSS', 'VmSwap', 'Threads', 'VmHWM'):
                rec[k] = line.split()[1] if k != 'Threads' else int(line.split()[1])
    fp.write(json.dumps(rec) + '\n'); fp.flush()
fs = open(out + '/ss.txt', 'a')
def ss():
    r = subprocess.run(['ss', '-tmni', '( sport = :16020 or dport = :16020 )'], capture_output=True, text=True, timeout=10)
    fs.write('### %.3f\n%s' % (time.time(), r.stdout)); fs.flush()
fn = open(out + '/nmt.txt', 'a')
def nmt():
    t = time.time()
    r = subprocess.run([J + 'jcmd', str(pid), 'VM.native_memory', 'summary'], capture_output=True, text=True, timeout=30)
    keep = [l for l in r.stdout.splitlines() if l.startswith('Total') or l.startswith('-')]
    fn.write('### %.3f\n%s\n' % (t, '\n'.join(keep))); fn.flush()
fh = open(out + '/histo.txt', 'a')
def histo():
    t = time.time()
    r = subprocess.run([J + 'jmap', '-histo', str(pid)], capture_output=True, text=True, timeout=120)
    lines = r.stdout.splitlines()
    keep = lines[:13] + [l for l in lines[13:] if any(c in l for c in CLS)] + [l for l in lines if l.startswith('Total')]
    fh.write('### %.3f (took %.1f s)\n%s\n' % (t, time.time() - t, '\n'.join(keep))); fh.flush()
js = subprocess.Popen([J + 'jstat', '-gc', '-t', str(pid), '1000'], stdout=open(out + '/jstat.txt', 'a'), stderr=subprocess.STDOUT)
with open(out + '/jstat-start.txt', 'w') as f: f.write('%.3f\n' % time.time())
ths = [threading.Thread(target=loop, args=a, daemon=True) for a in ((jmx, 1), (proc, 1), (ss, 5), (nmt, 10), (histo, hint))]
for t in ths: t.start()
while not done(): time.sleep(0.5)
js.terminate()
time.sleep(1.5)
