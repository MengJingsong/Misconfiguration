#!/usr/bin/env python3
"""B3d sampler for order 202 (amendment S4-A7). usage: cdc-sampler202.py <R> <cassandra dir> <out.csv> [interval=2]
Row (one every >= interval s): ms,A,D,J,N,P,Q,L,free,perr,qerr
  A  apparent bytes: sum of st_size of regular files under R/cdc_raw (recursive, lstat)
  D  du -sB1 R/cdc_raw ; J du -sB1 R/commitlog R/cdc_raw summed (hard links counted once)
  N  number of *.log files in R/cdc_raw ; L count of 'Rejecting mutation' in logs/system.log ; free = bytes free on R's fs
  P  CDC probe 1 ok / 0 CDC rejection (error naming CDC, or WriteFailure code=1500: S4-A12) / E other error ; Q non-CDC probe 1 ok / 0 / E
Stops on SIGTERM/SIGINT. Observation only (the two probe rows are the B3d statements)."""
import glob, os, signal, subprocess, sys, time
R, C, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
IV = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
z = glob.glob(os.path.join(C, 'lib', 'cassandra-driver-internal-only-*.zip'))[0]
ver = os.path.splitext(os.path.basename(z))[0][len('cassandra-driver-internal-only-'):]
sys.path.insert(0, os.path.join(z, 'cassandra-driver-' + ver))
for lib in ('six', 'futures', 'geomet', 'pyasyncore'):
    for zz in glob.glob(os.path.join(C, 'lib', lib + '*.zip')):
        sys.path.insert(0, zz)
from cassandra.cluster import Cluster
stop = False
def onsig(s, f):
    global stop; stop = True
signal.signal(signal.SIGTERM, onsig); signal.signal(signal.SIGINT, onsig)
raw, cl = os.path.join(R, 'cdc_raw'), os.path.join(R, 'commitlog')
syslog = os.path.join(C, 'logs', 'system.log')
def apparent():
    a = n = 0
    for root, dirs, files in os.walk(raw):
        for f in files:
            try:
                st = os.lstat(os.path.join(root, f))
            except OSError:
                continue
            if (st.st_mode & 0o170000) == 0o100000:
                a += st.st_size
                if root == raw and f.endswith('.log'):
                    n += 1
    return a, n
def du(*paths):
    ps = [p for p in paths if os.path.exists(p)]
    if not ps: return 0
    out = subprocess.run(['du', '-sB1'] + ps, capture_output=True, text=True).stdout
    return sum(int(l.split()[0]) for l in out.splitlines() if l.strip())
def rejcount():
    try:
        with open(syslog, errors='replace') as fh:
            return sum(1 for l in fh if 'Rejecting mutation' in l)
    except OSError:
        return -1
cluster = session = None
def sess():
    global cluster, session
    if session is None:
        try:
            cluster = Cluster(['127.0.0.1'], port=9042, connect_timeout=5, control_connection_timeout=5)
            session = cluster.connect()
            session.default_timeout = 5
        except Exception as e:
            cluster = session = None
    return session
def probe(stmt, cdc):
    s = sess()
    if s is None: return 'E', 'no session'
    try:
        s.execute(stmt); return '1', ''
    except Exception as e:
        msg = (type(e).__name__ + ': ' + str(e)).replace('\n', ' ').replace(',', ';')[:200]
        if cdc and ('CDC' in msg or 'Rejecting mutation' in msg or 'CDCWriteFailure' in msg):
            return '0', msg
        # S4-A12: the coordinator's local write path catches CDCWriteException (StorageProxy.java:1688) and the client sees
        # WriteFailure code=1500 (reason UNKNOWN); counted as P=0, the server-side cause is checked in system.log per run
        if cdc and 'WriteFailure' in msg and 'code=1500' in msg:
            return '0', msg
        return 'E', msg
with open(OUT, 'w', buffering=1) as o:
    o.write('ms,A,D,J,N,P,Q,L,free,perr,qerr\n')
    while not stop:
        t0 = time.time()
        A, N = apparent()
        D = du(raw); J = du(cl, raw)
        P, pe = probe("INSERT INTO cdcks.t (k,v) VALUES (-1, 0x00)", True)
        Q, qe = probe("INSERT INTO cdcks.plain (k,v) VALUES (1,'x')", False)
        st = os.statvfs(R)
        o.write('%d,%d,%d,%d,%d,%s,%s,%d,%d,%s,%s\n' % (int(t0 * 1000), A, D, J, N, P, Q, rejcount(), st.f_bavail * st.f_frsize, pe, qe))
        d = IV - (time.time() - t0)
        while d > 0 and not stop:
            time.sleep(min(d, 0.2)); d = IV - (time.time() - t0)
if cluster: cluster.shutdown()
