#!/usr/bin/env python3
# load.py p1 <table> <rows> <bytes> <probe_file> | p2i <round> | p2q <queries>
#         | p3 <user> <pw> <start_key> <max_rows> <lwt 0|1> <csv>
import os, sys, time, random, string, subprocess
sys.path.insert(0, os.environ['SRC'] + '/lib/cassandra-driver-internal-only-3.29.0.zip/cassandra-driver-3.29.0')
from cassandra.cluster import Cluster
from cassandra.auth import PlainTextAuthProvider
from cassandra.concurrent import execute_concurrent_with_args
m = sys.argv[1]
auth = PlainTextAuthProvider(sys.argv[2], sys.argv[3]) if m == 'p3' else None
cl = Cluster(["127.0.0.1"], auth_provider=auth, idle_heartbeat_interval=0); s = cl.connect(); s.default_timeout = 60  # S4-A1(c): heartbeats off
if m == 'p1':
    t, n, size, probe = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    ps = s.prepare('INSERT INTO verify.%s (k, v) VALUES (?, ?)' % t)
    for i in range(n):
        v = ''.join(random.choices(string.ascii_lowercase, k=size))
        if i == 0: open(probe, 'w').write(v)
        s.execute(ps, (i, v))
elif m == 'p2i':
    r = int(sys.argv[2]); ps = s.prepare('INSERT INTO verify.p2 (k, v) VALUES (?, ?)')
    for j in range(10): s.execute(ps, (r * 10 + j, j))
elif m == 'p2q':
    ok = bad = 0; first = None; rows = None
    for _ in range(int(sys.argv[2])):
        try: rows = len(list(s.execute('SELECT k FROM verify.p2 WHERE v = 5'))); ok += 1
        except Exception as e: bad += 1; first = first or repr(e)[:300]
    print('ok=%d fail=%d rows=%s first_error=%s' % (ok, bad, rows, first))
elif m == 'p3':
    k0, mx, lwt, out = int(sys.argv[4]), int(sys.argv[5]), sys.argv[6] == '1', sys.argv[7]
    ps = s.prepare('INSERT INTO verify.p3 (k, v) VALUES (?, ?)' + (' IF NOT EXISTS' if lwt else ''))
    k, dead = k0, 0
    with open(out, 'a') as f:
        while k < k0 + mx and dead < 3:
            params = [(k + i, os.urandom(4096)) for i in range(2000)]
            res = execute_concurrent_with_args(s, ps, params, concurrency=32, raise_on_first_error=False)
            ok = sum(1 for r in res if r.success)
            err = next((repr(r.result_or_exc)[:200] for r in res if not r.success), '')
            du = int(subprocess.check_output(['du', '-sb', os.environ['RUN'] + '/data']).split()[0])
            f.write('%.1f,%d,%d,%d,%d,%s\n' % (time.time(), k, ok, len(params) - ok, du, err.replace(',', ';')))
            f.flush(); k += 2000; dead = dead + 1 if ok == 0 else 0
cl.shutdown()
