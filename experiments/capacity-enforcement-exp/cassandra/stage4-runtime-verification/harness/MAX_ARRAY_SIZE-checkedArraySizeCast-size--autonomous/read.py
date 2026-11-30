import time
from cassandra.cluster import Cluster
from cassandra.query import SimpleStatement
s = Cluster(['127.0.0.1'], idle_heartbeat_interval=0, protocol_version=4).connect()   # amendments D2 (no driver heartbeat) and D3 (protocol v4)
t0 = time.time()
try:
    rows = s.execute(SimpleStatement("SELECT ck, v FROM dobcap.t WHERE pk=0", fetch_size=None), timeout=900)
    n = 0; b = 0
    for r in rows: n += 1; b += len(r.v)
    print("READ_OK rows=%d bytes=%d secs=%.1f" % (n, b, time.time() - t0))
except Exception as e:
    print("READ_FAIL %s: %s secs=%.1f" % (type(e).__name__, e, time.time() - t0))
