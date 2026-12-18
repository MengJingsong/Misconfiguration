#!/usr/bin/env python3
"""A11 B20 writer / CQL helper, adapted from stage 2's writer.py (same driver settings: bundled Python driver of the
build copy (CASSANDRA_HOME), protocol 4, CL ONE, DCAwareRoundRobinPolicy, token_metadata_enabled=False).
Changes from stage 2 (data shape, DESIGN §3): writes streamed in chunks of 100,000 (2026-12-18 02:45); wide partition key WPK (env, default 0) and row value size R (env, default
1,048,576); failed writes are re-sent (same key, same seeded value) up to 5 passes, as 3-b did; 'durable' mode.
  writer.py schema                      ks (RF 1), ks.t (pk bigint, ck int, v blob, PRIMARY KEY (pk, ck))
  writer.py durable <true|false>        ALTER KEYSPACE ks WITH durable_writes (prep only; DESIGN §5)
  writer.py wide <a> <b> <inflight>     rows ck in [a, b) of pk = WPK, v = R seeded random bytes (seed as stage 2)
  writer.py small <a> <b> <inflight>    partitions pk in [a, b), one row ck = pk mod 4000, v = 64 random bytes
  writer.py cql "<statement>" [timeout] execute one statement, print the rows
Prints one JSON line per command.
"""
import glob, json, os, random, sys, time, collections
CASS = os.environ['CASSANDRA_HOME']
WPK = int(os.environ.get('WPK', '0')); R = int(os.environ.get('R', '1048576'))
def find_zip(prefix):
    z = glob.glob(os.path.join(CASS, 'lib', prefix + '*.zip')); return max(z) if z else None
cql = find_zip('cassandra-driver-internal-only-')
ver = os.path.splitext(os.path.basename(cql))[0][len('cassandra-driver-internal-only-'):]
sys.path.insert(0, os.path.join(cql, 'cassandra-driver-' + ver))
for lib in ('pure_sasl-', 'wcwidth-', 'pyasyncore-', 'geomet-'):
    z = find_zip(lib)
    if z: sys.path.insert(0, z)
from cassandra.cluster import Cluster, ExecutionProfile, EXEC_PROFILE_DEFAULT
from cassandra.policies import DCAwareRoundRobinPolicy
from cassandra import ConsistencyLevel
from cassandra.concurrent import execute_concurrent_with_args
mode = sys.argv[1]
tmo = float(sys.argv[3]) if mode == 'cql' and len(sys.argv) > 3 else 120
prof = ExecutionProfile(request_timeout=tmo, consistency_level=ConsistencyLevel.ONE,
                        load_balancing_policy=DCAwareRoundRobinPolicy(local_dc='datacenter1'))
cl = Cluster(['127.0.0.1'], protocol_version=4, execution_profiles={EXEC_PROFILE_DEFAULT: prof},
             connect_timeout=30, token_metadata_enabled=False)
s = cl.connect()
t0 = time.time()
def run(st, keys, mk, conc):
    """send mk(k) for every k in chunks of 100,000 (results streamed: results_generator=True, so memory stays
    O(concurrency); fixed 2026-12-18 02:45 after the first 26.5 M load exhausted the node's memory); re-send failures up
    to 5 passes; return (sent, first-pass errors, msgs, missing)"""
    sent = 0; msgs = collections.Counter(); first_err = 0; keys = list(keys); missing = 0
    for c0 in range(0, len(keys), 100000):
        todo = keys[c0:c0 + 100000]
        for p in range(5):
            if not todo: break
            res = execute_concurrent_with_args(s, st, (mk(k) for k in todo), concurrency=conc,
                                               raise_on_first_error=False, results_generator=True)
            bad = []
            for k, (good, r) in zip(todo, res):
                sent += 1
                if not good:
                    bad.append(k); msgs[f'pass{p}: ' + type(r).__name__ + ': ' + str(r)[:160]] += 1
            if p == 0: first_err += len(bad)
            todo = bad
        missing += len(todo)
        if os.environ.get('PROGRESS'): print(json.dumps({'chunk_end': keys[min(c0 + 100000, len(keys)) - 1], 'sent': sent, 'seconds': round(time.time() - t0, 1)}), flush=True)
    return sent, first_err, msgs, missing
if mode == 'schema':
    s.execute("CREATE KEYSPACE IF NOT EXISTS ks WITH replication = {'class':'SimpleStrategy','replication_factor':1}")
    s.execute("CREATE TABLE IF NOT EXISTS ks.t (pk bigint, ck int, v blob, PRIMARY KEY (pk, ck))")
    print(json.dumps({'created': 'ks.t'}))
elif mode == 'durable':
    s.execute(f"ALTER KEYSPACE ks WITH durable_writes = {sys.argv[2]}")
    r = list(s.execute("SELECT durable_writes FROM system_schema.keyspaces WHERE keyspace_name = 'ks'"))
    print(json.dumps({'durable_writes': str(r[0][0])}))
elif mode == 'wide':
    a, b, conc = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    st = s.prepare('INSERT INTO ks.t (pk, ck, v) VALUES (?, ?, ?)')
    mk = lambda i: (WPK, i, random.Random(1_000_003 * 7 + i).randbytes(R))
    sent, e1, msgs, miss = run(st, range(a, b), mk, conc)
    print(json.dumps({'kind': 'wide', 'pk': WPK, 'R': R, 'rows': [a, b], 'sent': sent, 'first_pass_errors': e1,
                      'missing_after_retries': miss, 'messages': msgs, 'seconds': round(time.time() - t0, 1)}))
elif mode == 'small':
    a, b, conc = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    st = s.prepare('INSERT INTO ks.t (pk, ck, v) VALUES (?, ?, ?)')
    mk = lambda pk: (pk, pk % 4000, random.Random(2_000_003 + pk).randbytes(64))
    sent, e1, msgs, miss = run(st, range(a, b), mk, conc)
    print(json.dumps({'kind': 'small', 'rows': [a, b], 'sent': sent, 'first_pass_errors': e1,
                      'missing_after_retries': miss, 'messages': msgs, 'seconds': round(time.time() - t0, 1)}))
elif mode == 'cql':
    rows = list(s.execute(sys.argv[2]))
    print(json.dumps({'cql': sys.argv[2], 'rows': [list(map(str, r)) for r in rows][:20],
                      'seconds': round(time.time() - t0, 1)}))
cl.shutdown()
