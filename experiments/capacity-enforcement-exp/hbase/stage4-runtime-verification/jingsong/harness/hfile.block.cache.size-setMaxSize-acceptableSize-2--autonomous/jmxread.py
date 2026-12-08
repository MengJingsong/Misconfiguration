#!/usr/bin/env python3
# (o30: copied unchanged from the order-25 harness)
# One JMX reading of the RegionServer (B3d), or a 1-s sampler loop: jmxread.py <label> | jmxread.py --loop <period_s>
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
    m = bean('Hadoop:service=HBase,name=RegionServer,sub=Memory')
    j = bean('java.lang:type=Memory')
    hm = j.get('HeapMemoryUsage', {}) if j else {}
    g = lambda d, k: d.get(k, 'NA')
    return ('READ %s epoch=%.3f size=%s free=%s count=%s evicted=%s doNothing=%s aboveLWM=%s heapMax=%s heapUsed=%s'
            % (label, time.time(), g(s, 'blockCacheSize'), g(s, 'blockCacheFreeSize'), g(s, 'blockCacheCount'),
               g(s, 'blockCacheEvictionCount'), g(m, 'tunerDoNothingCounter'),
               g(m, 'aboveHeapOccupancyLowWaterMarkCounter'), hm.get('max', 'NA'), hm.get('used', 'NA')))
if __name__ == '__main__':
    if sys.argv[1] == '--loop':
        p = float(sys.argv[2])
        while True:
            print(line('sample'), flush=True)
            time.sleep(p)
    else:
        print(line(sys.argv[1]), flush=True)
