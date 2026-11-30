#!/usr/bin/env python3
"""B3e step 7 release probes: wait 5 s, then 5 CDC probes 1 s apart. usage: release-probe.py <cassandra dir>"""
import glob, os, sys, time
C = sys.argv[1]
z = glob.glob(os.path.join(C, 'lib', 'cassandra-driver-internal-only-*.zip'))[0]
ver = os.path.splitext(os.path.basename(z))[0][len('cassandra-driver-internal-only-'):]
sys.path.insert(0, os.path.join(z, 'cassandra-driver-' + ver))
for lib in ('six', 'futures', 'geomet', 'pyasyncore'):
    for zz in glob.glob(os.path.join(C, 'lib', lib + '*.zip')): sys.path.insert(0, zz)
from cassandra.cluster import Cluster
cl = Cluster(['127.0.0.1'], port=9042); s = cl.connect(); s.default_timeout = 5
time.sleep(5)
for i in range(5):
    t = int(time.time() * 1000)
    try:
        s.execute("INSERT INTO cdcks.t (k,v) VALUES (-1, 0x00)"); print('%d release probe %d P=1' % (t, i + 1))
    except Exception as e:
        print('%d release probe %d P=0 %s' % (t, i + 1, (type(e).__name__ + ': ' + str(e)).replace('\n', ' ')[:200]))
    sys.stdout.flush(); time.sleep(1)
cl.shutdown()
