import os, sys
from cassandra.cluster import Cluster
n = int(sys.argv[1])
s = Cluster(['127.0.0.1']).connect()
s.default_timeout = 120
s.execute("CREATE KEYSPACE IF NOT EXISTS dobcap WITH replication = {'class':'SimpleStrategy','replication_factor':1}")
s.execute("DROP TABLE IF EXISTS dobcap.t")
s.execute("CREATE TABLE dobcap.t (pk int, ck int, v blob, PRIMARY KEY (pk, ck)) WITH compression = {'enabled':'false'}")
ins = s.prepare("INSERT INTO dobcap.t (pk, ck, v) VALUES (0, ?, ?)")
for i in range(n):
    s.execute(ins, (i, os.urandom(1 << 20)))
print("loaded", n)
