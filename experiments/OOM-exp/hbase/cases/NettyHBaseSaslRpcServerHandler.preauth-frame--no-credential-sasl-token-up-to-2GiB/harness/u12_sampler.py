#!/usr/bin/env python3
"""OOM-exp hbase:U12 sampler (design §2.6; copied from C10 c10_sampler.py, IPC keys + authentication counters). Usage: u12_sampler.py <outdir> <rs_pid> <fqdn>
Writes (epoch ms first on every line), until <outdir>/STOP or the RS is gone:
  rss.txt   every 1 s: VmRSS kB, VmSwap kB
  jmx.jsonl every 5 s: RS IPC bean (numOpenConnections, queueSize, nettyDirectMemoryUsage, ...), java.nio direct
            BufferPool, heap (used, max), fd count, Master numRegionServers
  nmt.txt   every 5 s: NMT summary Total and Internal lines (jcmd VM.native_memory summary)
"""
import json, os, re, subprocess, sys, threading, time, urllib.request

O, PID, FQDN = sys.argv[1], int(sys.argv[2]), sys.argv[3]
J = os.environ.get('JAVA_HOME', '/usr/lib/jvm/java-8-openjdk-amd64') + '/bin/jcmd'
STOP = os.path.join(O, 'STOP')


def now():
    return int(time.time() * 1000)


def alive():
    if os.path.exists(STOP):
        return False
    try:
        os.kill(PID, 0)
        return True
    except OSError:
        return False


def jmx(url):
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            return json.loads(r.read().decode('utf-8', 'replace')).get('beans', [])
    except Exception as e:
        return [{'error': repr(e)[:100]}]


def rss_loop():
    with open(os.path.join(O, 'rss.txt'), 'a', buffering=1) as f:
        while alive():
            try:
                s = open(f'/proc/{PID}/status').read()
                r = re.search(r'VmRSS:\s+(\d+)', s).group(1)
                w = re.search(r'VmSwap:\s+(\d+)', s).group(1)
                f.write(f'{now()} {r} {w}\n')
            except Exception:
                pass
            time.sleep(1)


IPC_KEYS = ['numOpenConnections', 'queueSize', 'nettyDirectMemoryUsage', 'numActiveHandler', 'numCallsInGeneralQueue',
            'receivedBytes', 'sentBytes', 'exceptions', 'exceptions.callQueueTooBig', 'nettyTotalPendingOutboundBytes',
            'authenticationFailures', 'authenticationSuccesses']


def jmx_loop():
    rs = f'http://{FQDN}:16030/jmx?qry='
    with open(os.path.join(O, 'jmx.jsonl'), 'a', buffering=1) as f:
        while alive():
            t = now()
            d = {'t': t}
            b = jmx(rs + 'Hadoop:service=HBase,name=RegionServer,sub=IPC')
            if b and 'error' not in b[0]:
                for k in IPC_KEYS:
                    if k in b[0]:
                        d[k] = b[0][k]
            else:
                d['ipc_err'] = b[0].get('error') if b else 'none'
            b = jmx(rs + 'java.nio:type=BufferPool,name=direct')
            if b and 'MemoryUsed' in b[0]:
                d['nio_direct_used'] = b[0]['MemoryUsed']
                d['nio_direct_count'] = b[0].get('Count')
            b = jmx(rs + 'java.lang:type=Memory')
            if b and 'HeapMemoryUsage' in b[0]:
                d['heap_used'] = b[0]['HeapMemoryUsage']['used']
                d['heap_max'] = b[0]['HeapMemoryUsage']['max']
            b = jmx(f'http://{FQDN}:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Server')
            if b and 'numRegionServers' in b[0]:
                d['numRegionServers'] = b[0]['numRegionServers']
            try:
                d['fds'] = len(os.listdir(f'/proc/{PID}/fd'))
            except Exception:
                pass
            d['dt'] = now() - t
            f.write(json.dumps(d) + '\n')
            time.sleep(max(0.1, 5 - (now() - t) / 1000))


def nmt_loop():
    with open(os.path.join(O, 'nmt.txt'), 'a', buffering=1) as f:
        while alive():
            t = now()
            try:
                p = subprocess.run([J, str(PID), 'VM.native_memory', 'summary', 'scale=MB'], capture_output=True,
                                   text=True, timeout=20)
                tot = re.search(r'Total: reserved=(\d+)MB, committed=(\d+)MB', p.stdout)
                inn = re.search(r'-\s+Internal \(reserved=(\d+)MB, committed=(\d+)MB\)', p.stdout)
                f.write(f'{t} total_committed_MB={tot.group(2) if tot else "?"} internal_committed_MB='
                        f'{inn.group(2) if inn else "?"}\n')
            except Exception as e:
                f.write(f'{t} err {repr(e)[:80]}\n')
            time.sleep(max(0.1, 5 - (now() - t) / 1000))


ts = [threading.Thread(target=x, daemon=True) for x in (rss_loop, jmx_loop, nmt_loop)]
for x in ts:
    x.start()
while alive():
    time.sleep(1)
time.sleep(1)
