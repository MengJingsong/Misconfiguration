#!/usr/bin/env python3
# One JMX reading of the RegionServer block cache (B3d as amended A5), or a 1-s sampler loop:
#   jmxread.py <label>   |   jmxread.py --loop <period_s>
# JMX values are cached up to 10 s by the metrics system: rest readings are taken >= 30 s after a scan ends (A5).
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
    g = lambda d, k: d.get(k, 'NA')
    return ('READ %s epoch=%.3f size=%s free=%s count=%s dataCount=%s dataSize=%s evictedBlocks=%s failed=%s miss=%s hit=%s '
            'regions=%s memstore=%s storeFiles=%s heapMax=%s heapUsed=%s'
            % (label, time.time(), g(s, 'blockCacheSize'), g(s, 'blockCacheFreeSize'), g(s, 'blockCacheCount'),
               g(s, 'blockCacheDataBlockCount'), g(s, 'blockCacheDataBlockSize'), g(s, 'blockCacheEvictionCount'),
               g(s, 'blockCacheFailedInsertionCount'), g(s, 'blockCacheMissCount'), g(s, 'blockCacheHitCount'),
               g(s, 'regionCount'), g(s, 'memStoreSize'), g(s, 'storeFileCount'), hm.get('max', 'NA'), hm.get('used', 'NA')))
if __name__ == '__main__':
    if sys.argv[1] == '--loop':
        p = float(sys.argv[2])
        while True:
            print(line('sample'), flush=True)
            time.sleep(p)
    else:
        print(line(sys.argv[1]), flush=True)
