# $S4/client/o172.py   usage: python3 o172.py <cassandra_home> load | read <pk>
import sys, os, glob, time
C = sys.argv[1]
z = glob.glob(os.path.join(C, 'lib', 'cassandra-driver-internal-only-*.zip'))[0]
ver = os.path.basename(z)[len('cassandra-driver-internal-only-'):-4]
sys.path.insert(0, os.path.join(z, 'cassandra-driver-' + ver))
from cassandra.cluster import Cluster
from cassandra.query import SimpleStatement
s = Cluster(['127.0.0.1'], port=19042, connect_timeout=60, idle_heartbeat_interval=0).connect()   # S4-A6 (defect R3)
s.default_timeout = 900
if sys.argv[2] == 'load':
    s.execute("CREATE KEYSPACE IF NOT EXISTS o172 WITH replication = {'class':'SimpleStrategy','replication_factor':1}")
    s.execute("CREATE TABLE IF NOT EXISTS o172.p (pk int, ck int, v blob, PRIMARY KEY (pk, ck)) WITH compression = {'enabled':'false'} AND compaction = {'class':'SizeTieredCompactionStrategy','enabled':'false'}")
    ins = s.prepare("INSERT INTO o172.p (pk, ck, v) VALUES (?, ?, ?)")
    for pk in (150, 400, 2560):
        for ck in range(pk):
            s.execute(ins, (pk, ck, os.urandom(1048576)))
        print('loaded', pk, flush=True)
else:
    pk = int(sys.argv[3]); t = time.time()
    try:
        rows = list(s.execute(SimpleStatement("SELECT pk, ck, v FROM o172.p WHERE pk = %s", fetch_size=None), (pk,)))
        print('READ pk=%d OK rows=%d bytes=%d secs=%.1f' % (pk, len(rows), sum(len(r.v) for r in rows), time.time() - t))
    except Exception as e:
        print('READ pk=%d FAIL %s: %s secs=%.1f' % (pk, type(e).__name__, e, time.time() - t))
