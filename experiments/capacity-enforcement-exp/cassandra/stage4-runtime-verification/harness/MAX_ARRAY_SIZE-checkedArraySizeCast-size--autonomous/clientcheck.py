# Instrument check for the B3 client (not a run reading): time a paging-off read of one partition of R x 1 MiB rows
# in keyspace ccheck, with the driver at protocol v5 and v4. Usage: clientcheck.py R
import os, sys, time
from cassandra.cluster import Cluster
from cassandra.query import SimpleStatement
r = int(sys.argv[1])
s = Cluster(['127.0.0.1'], idle_heartbeat_interval=0).connect()
s.execute("CREATE KEYSPACE IF NOT EXISTS ccheck WITH replication = {'class':'SimpleStrategy','replication_factor':1}")
s.execute("DROP TABLE IF EXISTS ccheck.t")
s.execute("CREATE TABLE ccheck.t (pk int, ck int, v blob, PRIMARY KEY (pk, ck)) WITH compression = {'enabled':'false'}")
ins = s.prepare("INSERT INTO ccheck.t (pk, ck, v) VALUES (0, ?, ?)")
for i in range(r): s.execute(ins, (i, os.urandom(1 << 20)))
print("loaded", r, flush=True)
for pv in (int(a) for a in sys.argv[2:]):
    c = Cluster(['127.0.0.1'], idle_heartbeat_interval=0, protocol_version=pv); ss = c.connect()
    t0 = time.time()
    try:
        rows = ss.execute(SimpleStatement("SELECT ck, v FROM ccheck.t WHERE pk=0", fetch_size=None), timeout=600)
        n = sum(1 for _ in rows)
        print("v%d READ_OK rows=%d secs=%.1f" % (pv, n, time.time() - t0), flush=True)
    except Exception as e:
        print("v%d READ_FAIL %s %s secs=%.1f" % (pv, type(e).__name__, str(e)[:200], time.time() - t0), flush=True)
    c.shutdown()
s.execute("DROP KEYSPACE ccheck")
print("done", flush=True)
