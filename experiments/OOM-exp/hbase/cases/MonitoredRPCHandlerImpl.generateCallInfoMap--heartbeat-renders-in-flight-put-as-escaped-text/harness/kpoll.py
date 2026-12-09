#!/usr/bin/env python3
"""hbase:B11 K and pool poller: the RS /jmx servlet (never /rs-status or /dump) every <ms>, until <stopfile> exists or
the RS pid is gone. TSV: epoch_ms, then the attributes below (NA when a read fails or times out). The metrics2 values
behind /jmx are cached up to ~10 s (measure-lib systems.json jmx_note): take maxima over windows, not single samples.
(Replaces measure-lib `jvm.py poll` here: its RMI connection to the node's public address was refused, HC-1.)
Usage: kpoll.py <pid> <ms> <stopfile>"""
import json, os, sys, time, urllib.request
pid, ms, stop = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
Q = [('IPC', ['queueSize', 'numActiveHandler', 'numCallsInGeneralQueue', 'numOpenConnections', 'exceptions.callQueueTooBig',
              'exceptions.RegionTooBusyException', 'exceptions.OutOfOrderScannerNextException']),
     ('Server', ['memStoreHeapSize', 'memStoreSize', 'blockCacheSize', 'blockCacheCount', 'flushQueueLength', 'compactionQueueLength'])]
print('epoch_ms\t' + '\t'.join('%s#%s' % (s, a) for s, al in Q for a in al), flush=True)
while not os.path.exists(stop):
    try:
        os.kill(pid, 0)
    except OSError:
        print('# RS pid gone at %d' % int(time.time() * 1000), flush=True)
        break
    t = int(time.time() * 1000)
    row = [str(t)]
    for s, al in Q:
        try:
            b = json.load(urllib.request.urlopen('http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=' + s,
                                                 timeout=3))['beans'][0]
            row += [str(b.get(a, 'NA')) for a in al]
        except Exception:
            row += ['NA'] * len(al)
    print('\t'.join(row), flush=True)
    time.sleep(max(0, ms / 1000 - (time.time() - t / 1000)))
