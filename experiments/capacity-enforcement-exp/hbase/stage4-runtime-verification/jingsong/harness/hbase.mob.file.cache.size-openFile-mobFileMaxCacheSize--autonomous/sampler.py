#!/usr/bin/env python3
"""1-s sampler for order 58 (cluster): MOB data/.crc fds of the RegionServer (table) and MOB data fds of any table (/proc/<pid>/fd, paths under
/mobdir/data/default/<table>/) and the RegionServer /jmx MOB-cache gauges (NA when unreadable).
Usage: sampler.py <rs_pid> <out.tsv> <stopfile> <max_seconds> [table]"""
import os, sys, time, json, urllib.request
pid, out, stopf, maxs = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
table = sys.argv[5] if len(sys.argv) > 5 else 'mobt'
URL = 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'
ATTRS = ['mobFileCacheCount', 'mobFileCacheEvictedCount', 'mobFileCacheMissCount', 'mobFileCacheAccessCount']
def fds():
    d = c = a = 0
    base = '/proc/%s/fd' % pid
    try:
        names = os.listdir(base)
    except OSError:
        return 'NA', 'NA', 'NA'
    for n in names:
        try:
            t = os.readlink(os.path.join(base, n))
        except OSError:
            continue
        if '/mobdir/data/' in t and not t.endswith('.crc'):
            a += 1
        if '/mobdir/data/default/%s/' % table in t:
            if t.endswith('.crc'):
                c += 1
            else:
                d += 1
    return d, c, a
def jmx():
    try:
        with urllib.request.urlopen(URL, timeout=2) as r:
            b = json.loads(r.read().decode())['beans'][0]
        return [b.get(a, 'NA') for a in ATTRS]
    except Exception:
        return ['NA'] * len(ATTRS)
t0 = time.time()
with open(out, 'w') as f:
    f.write('epoch\tmobFds\tcrcFds\tallMobFds\t' + '\t'.join(ATTRS) + '\n')
    while time.time() - t0 < maxs and not os.path.exists(stopf):
        ts = time.time()
        d, c, a = fds()
        f.write('%.3f\t%s\t%s\t%s\t%s\n' % (ts, d, c, a, '\t'.join(str(x) for x in jmx())))
        f.flush()
        time.sleep(max(0.0, 1.0 - (time.time() - ts)))
