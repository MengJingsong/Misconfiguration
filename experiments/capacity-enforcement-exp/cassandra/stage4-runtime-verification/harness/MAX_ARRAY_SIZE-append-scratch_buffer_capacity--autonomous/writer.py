#!/usr/bin/env python3
# Stage-4 harness, order 169, cluster tier (case file B3c). Uses the driver bundled in lib/ (as cqlsh does).
# Usage: writer.py <cassandra_home> schema
#        writer.py <cassandra_home> write <pk> <updates> <F>
import glob, os, subprocess, sys, time

C = sys.argv[1]
for z in sorted(glob.glob(os.path.join(C, 'lib', '*.zip'))):
    sys.path.insert(0, z)
drv = glob.glob(os.path.join(C, 'lib', 'cassandra-driver-internal-only-*.zip'))[0]
ver = os.path.splitext(os.path.basename(drv))[0][len('cassandra-driver-internal-only-'):]
sys.path.insert(0, os.path.join(drv, 'cassandra-driver-' + ver))

from cassandra.cluster import Cluster  # noqa: E402


def ts():
    return time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime()) + 'Z %d' % int(time.time() * 1000)


cl = Cluster(['127.0.0.1'], port=9042, connect_timeout=60)
s = cl.connect()
s.default_timeout = 180
print(ts(), 'connected protocol_version=%s driver=%s' % (cl.protocol_version, ver), flush=True)

if sys.argv[2] == 'schema':
    s.execute("CREATE KEYSPACE ks WITH replication={'class':'SimpleStrategy','replication_factor':1}")
    s.execute("CREATE TABLE ks.t (pk int PRIMARY KEY, m map<int, blob>) WITH compression={'enabled':'false'} "
              "AND compaction={'class':'SizeTieredCompactionStrategy','enabled':'false'}")
    print(ts(), 'schema created', flush=True)
elif sys.argv[2] == 'write':
    pk, updates, F = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    ps = s.prepare("UPDATE ks.t SET m = m + ? WHERE pk = ?")
    key = 0
    for u in range(1, updates + 1):
        m = {key + j: os.urandom(1048576) for j in range(14)}  # 14 distinct int keys -> 1 MiB random blob
        key += 14
        t0 = time.time()
        s.execute(ps, (m, pk))
        print(ts(), 'UPDATE %d pk=%d entries_total=%d ms=%d' % (u, pk, key, (time.time() - t0) * 1000), flush=True)
        if u % F == 0:
            r = subprocess.run([os.path.join(C, 'bin', 'nodetool'), 'flush', 'ks', 't'],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            print(ts(), 'FLUSH after update %d rc=%d %s' % (u, r.returncode, r.stdout.strip()[-300:]), flush=True)
            if r.returncode != 0:
                sys.exit(4)
    print(ts(), 'WRITES DONE entries=%d' % key, flush=True)
cl.shutdown()
