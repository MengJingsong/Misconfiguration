#!/usr/bin/env python3
# One JMX reading of the RegionServer block cache (B3d as amended A5, order 38), or a 1-s sampler loop:
#   jmxread.py <label>   |   jmxread.py --loop <period_s>
# JMX values are cached up to 10 s by the metrics system: rest readings are taken >= 20 s after a workload ends.
import json, sys, time, urllib.request
BASE = 'http://localhost:16030/jmx?qry='
def bean(q):
    try:
        with urllib.request.urlopen(BASE + q, timeout=3) as r:
            return json.loads(r.read().decode())['beans'][0]
    except Exception:
        return {}
def line(label):
    s = bean('Hadoop:service=HBase,name=RegionServer,sub=Server')
    j = bean('java.lang:type=Memory')
    hm = j.get('HeapMemoryUsage', {}) if j else {}
    g = lambda k: s.get(k, 'NA')
    keys = ['l2CacheCount', 'l2CacheSize', 'l2CacheFreeSize', 'l2CacheHitCount', 'l2CacheMissCount', 'l2CacheEvictionCount',
            'blockCacheFailedInsertionCount', 'l1CacheCount', 'l1CacheSize', 'blockCacheCount', 'blockCacheSize',
            'regionCount', 'storeFileCount', 'readRequestCount', 'memStoreSize']
    return 'READ %s epoch=%.3f %s heapMax=%s heapUsed=%s' % (
        label, time.time(), ' '.join('%s=%s' % (k, g(k)) for k in keys), hm.get('max', 'NA'), hm.get('used', 'NA'))
if __name__ == '__main__':
    if sys.argv[1] == '--loop':
        p = float(sys.argv[2])
        while True:
            print(line('sample'), flush=True)
            time.sleep(p)
    else:
        print(line(sys.argv[1]), flush=True)
