#!/usr/bin/env python3
"""Poll the RegionServer JMX every 1 s; one JSON line per poll: epoch, IPC and Server attributes. Usage: jmxpoll.py <out> [once]"""
import json, sys, time, urllib.request
BASE = 'http://localhost:16030/jmx?qry='
Q = {'IPC': 'Hadoop:service=HBase,name=RegionServer,sub=IPC', 'Server': 'Hadoop:service=HBase,name=RegionServer,sub=Server'}
KEEP = {'IPC': ['nettyMaxPendingOutboundBytes', 'nettyTotalPendingOutboundBytes', 'maxOutboundBytesExceeded', 'numOpenConnections'],
        'Server': ['ByteBuffAllocatorUsedBufferCount', 'ByteBuffAllocatorHeapAllocationBytes', 'ByteBuffAllocatorPoolAllocationBytes']}
def read():
    rec = {'epoch': round(time.time(), 3)}
    for k, q in Q.items():
        try:
            with urllib.request.urlopen(BASE + q, timeout=3) as r:
                beans = json.load(r).get('beans', [])
            b = beans[0] if beans else {}
            for a in KEEP[k]:
                rec[a] = b.get(a)
        except Exception as e:
            rec['err_' + k] = str(e)[:80]
    return rec
out = open(sys.argv[1], 'a')
once = len(sys.argv) > 2 and sys.argv[2] == 'once'
while True:
    t0 = time.time()
    out.write(json.dumps(read()) + '\n'); out.flush()
    if once:
        break
    time.sleep(max(0, 1 - (time.time() - t0)))
