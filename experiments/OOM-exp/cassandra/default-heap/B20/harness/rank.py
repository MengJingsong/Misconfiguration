#!/usr/bin/env python3
"""A11 B20: choose the wide partition key and give its rank in token order (offline; Murmur3 of the 8-byte big-endian
bigint, the bundled driver's Murmur3Token.hash_fn, as stage 2's rank.py).
  rank.py pick <q> <S>   first pk in -1, -2, ... whose token lies in [q - 0.001, q + 0.001] of the token range
  rank.py rank <pk> <S>  exact count of pk in 1..S with token < token(pk) (32 processes)"""
import glob, os, struct, sys
from multiprocessing import Pool
CASS = os.environ["CASSANDRA_HOME"]
z = max(glob.glob(os.path.join(CASS, "lib", "cassandra-driver-internal-only-*.zip")))
ver = os.path.splitext(os.path.basename(z))[0][len("cassandra-driver-internal-only-"):]
sys.path.insert(0, os.path.join(z, "cassandra-driver-" + ver))
from cassandra.metadata import Murmur3Token
h = lambda pk: Murmur3Token.hash_fn(struct.pack(">q", pk))
def q(t): return (t + 2**63) / 2**64
def cnt(args):
    a, b, t0 = args
    return sum(1 for pk in range(a, b) if h(pk) < t0)
if sys.argv[1] == 'pick':
    want = float(sys.argv[2])
    pk = -1
    while abs(q(h(pk)) - want) > 0.001: pk -= 1
    print(f"pick pk={pk} token={h(pk)} quantile={q(h(pk)):.5f}")
else:
    pk = int(sys.argv[2]); S = int(sys.argv[3]); t0 = h(pk); step = S // 64 + 1
    with Pool(32) as p:
        below = sum(p.map(cnt, [(a, min(a + step, S + 1), t0) for a in range(1, S + 1, step)]))
    print(f"pk={pk} token={t0} quantile={q(t0):.5f} small_partitions_before={below} of {S} ({100*below/S:.3f}%)")
