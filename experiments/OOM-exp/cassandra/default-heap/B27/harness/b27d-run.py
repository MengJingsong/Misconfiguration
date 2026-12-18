#!/usr/bin/env python3
"""A11 batch B, B27 at the shipped default budget (2026-12-17). Stage 2's harness/b27-run.py (copy in stage2-orig/) with only
these changes (DESIGN.md §2-§4):
  - budget: MAX_HEAP_SIZE, HEAP_NEWSIZE, MAX_DIRECT_MEMORY_SIZE, JVM_EXTRA_OPTS removed from the launch environment, so
    conf/cassandra-env.sh resolves heap 31,744 MiB / direct 15,872 MiB under the shipped G1; `jcmd VM.flags -all` is read back
    (V-flags.txt) and the run is aborted (FAIL budget) if MaxHeapSize / MaxDirectMemorySize / UseG1GC differ;
  - load placement: client JVMs (stage 2's NativeFlood command, <= 500 connections each) on the victim (loopback) and on
    pc75 / pc82 (10 GbE LAN), started by harness/clients.sh per host (--place local=N,pc75=N,pc82=N); the node's
    rpc_address is the victim's LAN address 10.10.1.3 (RPC env of make-node-yaml.sh), every client connects to it;
  - TIME-WAIT check per client host (TW + planned N of that host <= the host's ephemeral port range - 2,232, stage 2's
    headroom); lock-line check on all three nodes;
  - cap: --seconds (600 in D-T and D-C); containment MemoryMax B27_MEMMAX_GIB (80);
  - an OOM watcher thread (stdout.txt every 0.5 s: epoch of the first OutOfMemoryError line) -> oom-watch.json; once seen,
    no more histograms; the driver waits (<= 900 s) for the shipped heap dump + kill -9, then 30 s, then stops the clients;
  - the shipped dump is analysed with stage 2's hprof-histo.py (hprof-histo.txt) and deleted (unless --keep-dump);
  - jvm.py (measure-lib) snapshot of the idle node and VM.flags; client outputs collected into clients-<host>/.
Classification and verdict are NOT done here (b27class.py, verdict.py).

usage:
  b27d-run.py dataset
  b27d-run.py run <run-id> <arm> --place local=N,pc75=N,pc82=N [--window 7] [--seconds 600] [--per-jvm 500]
      [--hist-step 30] [--keep-dump] [--connect-threads 64]
Layout: BASE=/mydata/jingsong-oom/a11-B27 on every node: cassandra/ (cp -a /mydata/s4/cassandra-base), classes/, harness/,
node/ (victim), data.pristine-200000/ (victim), logs/<run-id>/ (victim: session.log, stdout.txt, system.log, gc.log*,
jmx-poll.csv, cg-poll.csv, histo-*.txt, V-*.txt, run.json, oom-watch.json, hprof-histo.txt, clients-<host>/...).
"""
import glob, json, os, re, signal, subprocess, sys, threading, time

BASE = os.environ.get('B27_BASE', '/mydata/jingsong-oom/a11-B27')
C = BASE + '/cassandra'
NODE = BASE + '/node'
HARNESS = os.path.dirname(os.path.abspath(__file__))
CLASSES = BASE + '/classes'
LIB = '/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib'
# Amendment 2026-12-17 21:00 EST (before the freeze, after pc72 rebooted under LAN ingress three times, DESIGN §0): the
# victim is chosen by B27_VICTIM (pc72 or pc75); the other two locked nodes are the client hosts.
ADDR = {'pc72': '10.10.1.3', 'pc75': '10.10.1.4', 'pc82': '10.10.1.2'}   # LAN addresses
HN = {'pc72': 'node2', 'pc75': 'node3', 'pc82': 'node1'}                 # hostname -s (client folder names)
VICTIM = os.environ.get('B27_VICTIM', 'pc72')
RPC = ADDR[VICTIM]
REMOTES = tuple(h for h in ADDR if h != VICTIM)
SSH_OPTS = ['-o', 'BatchMode=yes', '-i', '/proj/misconfiguration-PG0/.ssh/id_ed25519', '-o', 'IdentitiesOnly=yes',
            '-o', f'UserKnownHostsFile={os.environ.get("B27_BASE", "/mydata/jingsong-oom/a11-B27")}/known_hosts',
            '-o', 'StrictHostKeyChecking=accept-new']
LOCK = '/mydata/s4/NODE-LOCK/owner'
HEAP_B, DIRECT_B = 33285996544, 16642998272
JMX = 7199
FLOOD_CP = f'{CLASSES}:{C}/build/classes/main:{C}/build/lib/jars/*'
QM = 'org.apache.cassandra.transport.messages.QueryMessage'
VALUE = 125000
M = VALUE + 74
W = 7
CONNECT_THREADS = 64
TW_HEADROOM = 2232

B_HEAP = 'java.lang:type=Memory'
B_DIRECT = 'java.nio:type=BufferPool,name=direct'
B_POOLU = 'org.apache.cassandra.metrics:type=BufferPool,scope=networking,name=UsedSize'
B_POOLO = 'org.apache.cassandra.metrics:type=BufferPool,scope=networking,name=OverflowSize'
B_RSIZE = 'org.apache.cassandra.metrics:type=Client,name=RequestsSize'
B_PAUSED = 'org.apache.cassandra.metrics:type=Client,name=PausedConnections'
B_DISC = 'org.apache.cassandra.metrics:type=Client,name=RequestDiscarded'
B_TOBP = 'org.apache.cassandra.metrics:type=Client,name=TimedOutBeforeProcessing'
B_NTRP = 'org.apache.cassandra.metrics:type=ThreadPools,path=transport,scope=Native-Transport-Requests,name=PendingTasks'
B_NTRA = 'org.apache.cassandra.metrics:type=ThreadPools,path=transport,scope=Native-Transport-Requests,name=ActiveTasks'
B_RSP = 'org.apache.cassandra.metrics:type=ThreadPools,path=request,scope=ReadStage,name=PendingTasks'
B_CONN = 'org.apache.cassandra.metrics:type=Client,name=connectedNativeClients'
POLL = [(B_HEAP, 'HeapMemoryUsage'), (B_DIRECT, 'MemoryUsed'), (B_DIRECT, 'Count'), (B_POOLU, 'Value'),
        (B_POOLO, 'Value'), (B_RSIZE, 'Value'), (B_PAUSED, 'Value'), (B_DISC, 'Count'), (B_TOBP, 'Count'),
        (B_NTRP, 'Value'), (B_NTRA, 'Value'), (B_RSP, 'Value'), (B_CONN, 'Value')]
POLL_COLS = ['ms', 'heap_used', 'direct_used', 'direct_count', 'pool_used', 'pool_overflow', 'global_in_use', 'paused',
             'discarded', 'timedout_before', 'ntr_pending', 'ntr_active', 'read_pending', 'native_clients']

LOGS = None
SESSION = SUMMARY = None
CHILDREN = []
NODE_PROC = None
PLACE = {}
OOMW = {}


def log(s):
    line = f'[{time.strftime("%F %T")} {int(time.time() * 1000)}] {s}'
    print(line, file=sys.stderr, flush=True)
    if SESSION:
        SESSION.write(line + '\n'); SESSION.flush()


def note(s):
    if SUMMARY:
        SUMMARY.write(s + '\n'); SUMMARY.flush()
    log(s)


def sh(cmd, timeout=600, check=True, env=None, cwd=C, quiet=False):
    log('+ ' + cmd)
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, env=env, cwd=cwd)
    out = (r.stdout or '') + (r.stderr or '')
    if not quiet and SESSION:
        SESSION.write(out[-4000:] + f'\n  rc={r.returncode}\n'); SESSION.flush()
    if check and r.returncode != 0:
        raise RuntimeError(f'command failed rc={r.returncode}: {cmd}\n{out[-1500:]}')
    return r.returncode, out


def ssh(host, cmd, timeout=120):
    r = subprocess.run(['ssh'] + SSH_OPTS + [ADDR[host], cmd], capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def daemons():
    return subprocess.run("ps -eo pid,cmd | grep '[C]assandraDaemon' || true", shell=True, capture_output=True,
                          text=True).stdout.strip()


def floods_here():
    return subprocess.run("ps -eo pid,cmd | grep '[N]ativeFlood' || true", shell=True, capture_output=True,
                          text=True).stdout.strip()


def node_pid():
    for p in os.listdir('/proc'):
        if not p.isdigit():
            continue
        try:
            cl = open(f'/proc/{p}/cmdline').read()
        except OSError:
            continue
        if 'CassandraDaemon' in cl and BASE in cl:
            return int(p)
    return None


def stop_node():
    pid = node_pid()
    if pid is not None:
        sh(f'bin/nodetool -p {JMX} stopdaemon', check=False, timeout=120)
        for _ in range(60):
            if node_pid() is None:
                break
            time.sleep(1)
        pid = node_pid()
        if pid is not None:
            log(f'node did not stop; kill -9 {pid}')
            os.kill(pid, signal.SIGKILL)
            time.sleep(2)
    if NODE_PROC is not None:
        try:
            NODE_PROC.wait(timeout=30)
        except subprocess.TimeoutExpired:
            NODE_PROC.kill()
    left = daemons()
    note(f'after stop, CassandraDaemon processes on {os.uname().nodename.split(".")[0]}: ' + (left[:300] if left else 'none'))


def kill_clients(run_id):
    for h in PLACE:
        if h == 'local':
            sh(f'bash {HARNESS}/kill-clients.sh {run_id}', check=False, quiet=True)
        else:
            rc, out = ssh(h, f'bash {BASE}/harness/kill-clients.sh {run_id}')
            log(f'kill-clients {h}: {out.strip()[-300:]}')
    for p in CHILDREN:
        if p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except Exception:
                p.kill()


def fail(msg, run_id=''):
    note('FAIL: ' + msg)
    kill_clients(run_id)
    stop_node()
    sys.exit(1)


def jmx(*args):
    _, out = sh(f'java -cp {CLASSES} Jmx {JMX} ' + ' '.join(f"'{a}'" for a in args), check=False, timeout=60,
                quiet=True)
    return out


def cgroup_dir(pid):
    for l in open(f'/proc/{pid}/cgroup'):
        if l.startswith('0::'):
            return '/sys/fs/cgroup' + l.strip()[3:]
    return None


def start_node(unit, memmax_gib, data_src=None):
    """steps 1-2; the budget is left to cassandra-env.sh"""
    global NODE_PROC
    if daemons():
        fail('a CassandraDaemon already runs on this host: ' + daemons()[:200])
    sh(f'rm -rf {NODE}/data', check=False)
    if data_src:
        sh(f'cp -a {data_src} {NODE}/data')
    env = dict(os.environ, CASSANDRA_HOME=C, NODE=NODE, EXTRA='', RPC=RPC)
    _, y = sh(f'bash {HARNESS}/make-node-yaml.sh', env=env)
    note('yaml check: ' + y.strip().splitlines()[-1])
    sh(f'diff {NODE}/shipped.yaml {NODE}/conf/cassandra.yaml > {LOGS}/V-yaml.diff; '
       f'for f in cassandra-env.sh jvm-server.options jvm11-server.options; do diff /mydata/s4/cassandra-base/conf/$f {NODE}/conf/$f; done '
       f'> {LOGS}/V-env.diff', check=False, quiet=True)
    env = dict(os.environ, CASSANDRA_CONF=NODE + '/conf', CASSANDRA_LOG_DIR=LOGS, CASSANDRA_HEAPDUMP_DIR=LOGS)
    for k in ('MAX_HEAP_SIZE', 'HEAP_NEWSIZE', 'MAX_DIRECT_MEMORY_SIZE', 'JVM_EXTRA_OPTS', 'JVM_OPTS'):
        env.pop(k, None)
    open(LOGS + '/V-launch-env.txt', 'w').write(
        '\n'.join(f'{k}={env.get(k, "(unset)")}' for k in ('MAX_HEAP_SIZE', 'HEAP_NEWSIZE', 'MAX_DIRECT_MEMORY_SIZE',
                                                            'JVM_EXTRA_OPTS', 'CASSANDRA_CONF', 'CASSANDRA_LOG_DIR')) + '\n')
    memmax = memmax_gib * 1024 ** 3
    cmd = ['systemd-run', '--user', '--scope', '--unit', unit, '-p', f'MemoryMax={memmax}', '-p', 'MemorySwapMax=0',
           'bash', '-c', 'ulimit -n 100000 && exec bin/cassandra -f']
    log('+ ' + ' '.join(cmd))
    NODE_PROC = subprocess.Popen(cmd, cwd=C, env=env, stdout=open(LOGS + '/stdout.txt', 'w'),
                                 stderr=subprocess.STDOUT)
    t0 = time.time()
    pid = None
    while time.time() - t0 < 400:
        if NODE_PROC.poll() is not None:
            fail(f'node exited during start-up rc={NODE_PROC.returncode}; see stdout.txt')
        pid = pid or node_pid()
        if pid:
            _, st = sh(f'bin/nodetool -p {JMX} status', check=False, quiet=True)
            _, sb = sh(f'bin/nodetool -p {JMX} statusbinary', check=False, quiet=True)
            if re.search(r'^UN\s+127\.0\.0\.1\s', st, re.M) and re.search(r'^running\s*$', sb, re.M):
                log(f'node UN and native transport running after {time.time() - t0:.0f} s')
                break
        time.sleep(2)
    else:
        fail('node not UN / native transport not running in 400 s')
    cg = cgroup_dir(pid)
    mm = open(cg + '/memory.max').read().strip()
    ms = open(cg + '/memory.swap.max').read().strip()
    nof = re.search(r'Max open files\s+(\d+)', open(f'/proc/{pid}/limits').read())
    note(f'node pid {pid} scope {cg} memory.max {mm} (want {memmax}) memory.swap.max {ms} nofile {nof.group(1) if nof else "?"}')
    jvm = open(f'/proc/{pid}/cmdline').read().split('\0')
    note('jvm readback: ' + ' '.join(t for t in jvm if t.startswith(
        ('-Xmx', '-Xms', '-Xmn', '-XX:MaxDirect', '-XX:+UseG1GC', '-XX:+UseParallel', '-XX:+UseConcMark', '-XX:+HeapDump',
         '-XX:OnOutOfMemoryError', '-XX:+CrashOnOutOfMemory', '-XX:+ExitOnOutOfMemory', '-javaagent', '-XX:HeapDumpPath',
         '-XX:+AlwaysPreTouch'))))
    _, fl = sh(f'jcmd {pid} VM.flags -all', check=False, quiet=True, timeout=120)
    open(LOGS + '/V-flags.txt', 'w').write(fl)

    def flag(n):
        m = re.search(rf'\b{n}\s*=\s*(\S+)', fl)
        return m.group(1) if m else None
    got = dict(MaxHeapSize=flag('MaxHeapSize'), MaxDirectMemorySize=flag('MaxDirectMemorySize'), UseG1GC=flag('UseG1GC'),
               AlwaysPreTouch=flag('AlwaysPreTouch'), HeapDumpOnOutOfMemoryError=flag('HeapDumpOnOutOfMemoryError'),
               G1HeapRegionSize=flag('G1HeapRegionSize'), ParallelGCThreads=flag('ParallelGCThreads'))
    note(f'VM.flags: {got}')
    if got['MaxHeapSize'] != str(HEAP_B) or got['MaxDirectMemorySize'] != str(DIRECT_B) or got['UseG1GC'] != 'true':
        fail(f'budget: flags {got} differ from {HEAP_B} / {DIRECT_B} / G1')
    try:
        sl = open(LOGS + '/system.log', errors='replace').read()
        m = re.search(r'Node configuration:\[([^\n]*)\]', sl)
        if m:
            open(LOGS + '/V-nodeconf.txt', 'w').write(m.group(1).replace('; ', '\n') + '\n')
        for k in ['native_transport_max_message_size', 'native_transport_max_request_data_in_flight=',
                  'native_transport_max_request_data_in_flight_per_ip', 'native_transport_receive_queue_capacity',
                  'native_transport_timeout', 'read_request_timeout', 'native_transport_throw_on_overload',
                  'native_transport_max_threads', 'native_transport_queue_max_item_age_threshold',
                  'native_transport_max_concurrent_connections=', 'native_transport_max_concurrent_connections_per_ip',
                  'native_transport_idle_timeout', 'native_transport_rate_limiting_enabled', 'concurrent_reads',
                  'allow_filtering_enabled', 'rpc_address']:
            m = re.search(re.escape(k) + r'=?([^;,\]]*)', sl)
            note(f'resolved {k.rstrip("=")}: {m.group(1).strip() if m else "not in system.log"}')
    except OSError:
        pass
    return pid, cg


def histogram(pid, path):
    h0 = int(time.time() * 1000)
    try:
        sh(f'jcmd {pid} GC.class_histogram > {path}', check=False, timeout=150, quiet=True)
    except subprocess.TimeoutExpired:
        log(f'histogram {path} timed out after 150 s; jcmd killed, run continues')
        subprocess.run(f"pkill -f 'jcmd {pid} GC.class_histogram'", shell=True)
    h1 = int(time.time() * 1000)
    sc = server_conns()
    qm = bb = 0
    top = []
    total = None
    try:
        for l in open(path, errors='replace'):
            p = l.split()
            if len(p) >= 4 and p[0].endswith(':'):
                if len(top) < 6:
                    top.append((p[3], int(p[2])))
                if p[3] == QM:
                    qm = int(p[1])
                if p[3] == '[B':
                    bb = int(p[2])
            elif len(p) == 3 and p[0] == 'Total':
                total = int(p[2])
    except OSError:
        pass
    log(f'histogram {path}: {h0}-{h1} QueryMessage={qm} [B={bb} total={total} server_conns={sc} top={top[:4]}')
    return dict(h0=h0, h1=h1, qm=qm, bb=bb, total=total, top=top, sc=sc)


def server_conns():
    r = subprocess.run("ss -Htn state established '( sport = :9042 )' | wc -l", shell=True, capture_output=True,
                       text=True)
    try:
        return int(r.stdout.strip())
    except ValueError:
        return -1


TW_CMD = ("ss -Htan state time-wait '( dport = :9042 or sport = :9042 )' | wc -l; "
          "awk '{print $2-$1+1}' /proc/sys/net/ipv4/ip_local_port_range")


def tw_check():
    """per client host: TIME-WAIT (to or from :9042) + planned N <= port range - TW_HEADROOM; wait <= 120 s"""
    t_w = time.time()
    while True:
        bad, rows = [], []
        for h, n in PLACE.items():
            if h == 'local':
                out = subprocess.run(TW_CMD, shell=True, capture_output=True, text=True).stdout
            else:
                _, out = ssh(h, TW_CMD)
            tw, rng = [int(x) for x in out.split()[:2]]
            ok = tw + n <= rng - TW_HEADROOM
            rows.append(f'{h}: TW {tw} + N {n} = {tw + n} vs {rng} - {TW_HEADROOM} {"ok" if ok else "NOT YET"}')
            if not ok:
                bad.append(h)
        if not bad or time.time() - t_w > 120:
            note('TIME-WAIT check: ' + '; '.join(rows) + ('' if not bad else ' FAILED (recorded)'))
            return not bad
        time.sleep(5)


class CgPoller(threading.Thread):
    def __init__(self, cg, path):
        super().__init__(daemon=True)
        self.cg, self.f, self.stop_flag, self.max, self.events = cg, open(path, 'w'), False, 0, {}
        self.sc_max = 0
        self.f.write('ms,memory_current,oom_kill,max_events,server_conns,nic_rx_bytes,lo_rx_bytes\n')

    def run(self):
        while not self.stop_flag:
            try:
                cur = int(open(self.cg + '/memory.current').read())
                ev = dict(l.split() for l in open(self.cg + '/memory.events'))
                self.max = max(self.max, cur)
                self.events = ev
                sc = server_conns()
                self.sc_max = max(self.sc_max, sc)
                rx = open('/sys/class/net/enp4s0f0np0/statistics/rx_bytes').read().strip()
                lo = open('/sys/class/net/lo/statistics/rx_bytes').read().strip()
                self.f.write(f'{int(time.time() * 1000)},{cur},{ev.get("oom_kill")},{ev.get("max")},{sc},{rx},{lo}\n'); self.f.flush()
            except (OSError, ValueError):
                pass
            time.sleep(2)


def oom_line_ok(l):
    # amendment before the freeze (IC-1 on pc75): CompileCommand lines name OutOfMemoryError in a method signature
    return 'OutOfMemoryError' in l and 'OnOutOfMemoryError' not in l and 'HeapDumpOnOutOfMemory' not in l \
        and 'JVM Arguments' not in l and 'CompileCommand' not in l


class OomWatch(threading.Thread):
    """first java.lang.OutOfMemoryError line of stdout.txt (the JVM's own message; launch-argument lines excluded)"""
    def __init__(self, path, out):
        super().__init__(daemon=True)
        self.path, self.out, self.stop_flag = path, out, False

    def run(self):
        while not self.stop_flag and 'first_oom_ms' not in OOMW:
            try:
                for l in open(self.path, errors='replace'):
                    if oom_line_ok(l):
                        OOMW['first_oom_ms'] = int(time.time() * 1000)
                        OOMW['line'] = l.strip()[:300]
                        json.dump(OOMW, open(self.out, 'w'))
                        log(f'OOM WATCH: {l.strip()[:200]}')
                        break
            except OSError:
                pass
            time.sleep(0.5)


def start_clients(run_id, window, seconds, per_jvm):
    procs = {}
    for h, n in PLACE.items():
        args = f'{run_id} {n} {window} {seconds} {per_jvm} {RPC} {CONNECT_THREADS}'
        if h == 'local':
            cmd = ['bash', f'{HARNESS}/clients.sh'] + args.split()
        else:
            cmd = ['ssh'] + SSH_OPTS + [ADDR[h], f'bash {BASE}/harness/clients.sh {args}']
        log('+ (clients ' + h + ') ' + ' '.join(cmd))
        p = subprocess.Popen(cmd, stdout=open(f'{LOGS}/clients-launch-{h}.txt', 'w'), stderr=subprocess.STDOUT,
                             start_new_session=True)
        CHILDREN.append(p)
        procs[h] = p
    return procs


def host_dir(h):
    return os.uname().nodename.split('.')[0] if h == 'local' else h


START_CMD = ("cat {d}/flood-*.out 2>/dev/null | grep -h '^start ms=' | sed 's/^start ms=\\([0-9]*\\).*/\\1/' "
             "| sort -n | head -1")


def first_start(run_id):
    t = []
    for h in PLACE:
        if h == 'local':
            out = subprocess.run(START_CMD.format(d=f'{LOGS}/clients-{host_dir(h)}'), shell=True, capture_output=True,
                                 text=True).stdout
        else:
            _, out = ssh(h, START_CMD.format(d=f'{BASE}/logs/{run_id}/clients-{HN[h]}'))
        out = out.strip()
        if out.isdigit():
            t.append(int(out))
    return min(t) if t else None


def collect_clients(run_id):
    for h in PLACE:
        if h == 'local':
            continue
        d = f'{LOGS}/clients-{HN[h]}'
        os.makedirs(d, exist_ok=True)
        r = subprocess.run(f"ssh {' '.join(SSH_OPTS)} {ADDR[h]} 'cd {BASE}/logs/{run_id}/clients-{HN[h]} && tar cf - .' | tar xf - -C {d}",
                           shell=True, capture_output=True, text=True, timeout=300)
        log(f'collected {h}: rc={r.returncode} {r.stderr[-200:]}')


def flood_total(path):
    total, start_ms, last, startline = {}, None, {}, {}
    for l in open(path, errors='replace'):
        m = re.match(r'^start ms=(\d+)', l)
        if m:
            start_ms = int(m.group(1))
            startline = {k: int(v) for k, v in re.findall(r'(\w+)=(-?\d+)', l)}
        if l.startswith(('sec ', 'drain ', 'TOTAL')):
            d = {k: int(v) for k, v in re.findall(r'(\w+)=(-?\d+)', l)}
            last = d
            if l.startswith('TOTAL'):
                total = d
    return total or last, start_ms, startline


def lock_check():
    rows = []
    for h in ('local',) + tuple(x for x in PLACE if x != 'local'):   # the victim and the client hosts in use
        if h == 'local':
            line = open(LOCK).read().strip()
        else:
            _, line = ssh(h, f'cat {LOCK}')
            line = line.strip()
        rows.append(f'{h}: {line[:60]}')
        if not line.startswith('jingsong-a11 B27'):
            return False, rows
    return True, rows


def dataset():
    global LOGS, SESSION, SUMMARY
    R = 200000
    LOGS = f'{BASE}/logs/dataset-{R}'
    os.makedirs(LOGS, exist_ok=True)
    SESSION = open(LOGS + '/session.log', 'a'); SUMMARY = open(LOGS + '/summary.txt', 'w')
    start_node('oom-b27d-dataset', 80)
    sh(f'bin/cqlsh {RPC} 9042 -e "CREATE KEYSPACE ks WITH replication = '
       "{'class':'SimpleStrategy','replication_factor':1}; CREATE TABLE ks.t (pk int, ck int, v blob, "
       'PRIMARY KEY (pk, ck));"', timeout=120)
    csv = f'{BASE}/rows-{R}.csv'
    with open(csv, 'w') as f:
        for i in range(R):
            f.write(f'0,{i},0x{os.urandom(16).hex()}\n')
    t0 = time.time()
    rc, out = sh(f"bin/cqlsh {RPC} 9042 --request-timeout=120 -e \"COPY ks.t (pk, ck, v) FROM '{csv}' "
                 f"WITH MAXBATCHSIZE=50 AND NUMPROCESSES=8\"", timeout=1200, check=False)
    note(f'COPY rc={rc} in {time.time() - t0:.0f} s: ' + ' | '.join(out.strip().splitlines()[-3:]))
    sh(f'bin/nodetool -p {JMX} flush ks t', timeout=300)
    _, cnt = sh(f'bin/cqlsh {RPC} 9042 --request-timeout=120 -e "SELECT count(*) FROM ks.t WHERE pk = 0"',
                timeout=300, check=False)
    note('count: ' + ' '.join(cnt.split()))
    sh(f'bin/nodetool -p {JMX} drain', timeout=300, check=False)
    stop_node()
    sh(f'rm -rf {BASE}/data.pristine-{R} && cp -a {NODE}/data {BASE}/data.pristine-{R} && rm -f {csv}')
    note(f'data.pristine-{R} written; du: ' + sh(f'du -sh {BASE}/data.pristine-{R}', quiet=True)[1].strip())


def run(run_id, arm, seconds, per_jvm, hist_step, keep_dump):
    global LOGS, SESSION, SUMMARY
    R = 200000
    LOGS = f'{BASE}/logs/{run_id}'
    os.makedirs(LOGS, exist_ok=True)
    SESSION = open(LOGS + '/session.log', 'a'); SUMMARY = open(LOGS + '/summary.txt', 'w')
    n = sum(PLACE.values())
    note(f'run {run_id} arm={arm} victim={VICTIM} rpc={RPC} budget=shipped default N={n} place={PLACE} W={W} value={VALUE} M={M} R={R} '
         f'seconds={seconds} per_jvm={per_jvm} hist_step={hist_step} connect_threads={CONNECT_THREADS}')
    ok, rows = lock_check()
    note('lock: ' + '; '.join(rows))
    if not ok:
        fail('lock line does not name B27', run_id)
    if daemons() or floods_here():
        fail('CassandraDaemon or NativeFlood already running here', run_id)
    for h in PLACE:
        if h != 'local':
            _, out = ssh(h, "ps -u $USER -o pid,args | grep '[N]ativeFlood' | wc -l")
            if out.strip() != '0':
                fail(f'NativeFlood already running on {h}', run_id)
    tw_ok = tw_check()
    note('harness sha256: ' + sh(f'sha256sum {HARNESS}/*.py {HARNESS}/*.sh {HARNESS}/*.java {HARNESS}/*.xml',
                                 quiet=True)[1].replace('\n', '; '))
    note('host memory before: ' + sh("grep -E 'MemTotal|MemAvailable' /proc/meminfo | tr -s ' ' | tr '\\n' ' '",
                                     quiet=True)[1])
    src = f'{BASE}/data.pristine-{R}'
    if not os.path.isdir(src):
        fail('no ' + src, run_id)
    memmax = int(os.environ.get('B27_MEMMAX_GIB', '80'))
    pid, cg = start_node(f'oom-b27d-{run_id}', memmax, src)
    # step 3: warm-up (not a reading), on the victim as in stage 2
    copts = ' '.join(l.strip() for l in open(C + '/conf/jvm11-clients.options') if l.strip().startswith('-'))
    wcmd = (f'ulimit -n 100000 && exec java -Xmx1g -XX:MaxDirectMemorySize=2g -Xss512k -Dio.netty.eventLoopThreads=1 '
            f'{copts} -Dlogback.configurationFile={HARNESS}/flood-logback.xml -cp "{FLOOD_CP}" '
            f'org.apache.cassandra.transport.NativeFlood --host {RPC} --port 9042 --connections 1 --window 7 '
            f'--value-bytes {VALUE} --seconds 10 --throw false --retry-ms 100 --connect-threads {CONNECT_THREADS}')
    wp = subprocess.Popen(wcmd, shell=True, cwd=C, stdout=open(LOGS + '/flood-warmup.out', 'w'), stderr=subprocess.STDOUT,
                          start_new_session=True)
    CHILDREN.append(wp)
    try:
        wp.wait(timeout=200)
    except subprocess.TimeoutExpired:
        os.killpg(wp.pid, signal.SIGKILL)
    time.sleep(20)
    # step 4: idle readings
    hidle = histogram(pid, LOGS + '/histo-idle.txt')
    open(LOGS + '/meters-idle.txt', 'w').write(jmx('get', *[x for p in POLL for x in p]))
    sh(f'python3 {LIB}/jvm.py snapshot {pid} --classes {QM} > {LOGS}/jvmpy-snapshot-idle.json', check=False, timeout=300,
       quiet=True)
    # step 5: pollers
    stopf = LOGS + '/stop-poll'
    pj = subprocess.Popen(['java', '-cp', CLASSES, 'Jmx', str(JMX), 'poll', '2000', '100000', stopf] +
                          [x for p in POLL for x in p], stdout=open(LOGS + '/jmx-poll.csv', 'w'),
                          stderr=subprocess.STDOUT, start_new_session=True)
    CHILDREN.append(pj)
    cgp = CgPoller(cg, LOGS + '/cg-poll.csv'); cgp.start()
    ow = OomWatch(LOGS + '/stdout.txt', LOGS + '/oom-watch.json'); ow.start()
    # step 6: load
    launch_ms = int(time.time() * 1000)
    procs = start_clients(run_id, W, seconds, per_jvm)
    t0 = None
    for _ in range(600):
        t0 = first_start(run_id)
        if t0 is not None or node_pid() is None:
            break
        time.sleep(1)
    if t0 is None:
        t0 = int(time.time() * 1000)
        note('WARNING: no client start line in 600 s; t0 = now')
    note(f'launch_ms = {launch_ms}; t0 = {t0} (first client start line, +{(t0 - launch_ms) / 1000:.1f} s after launch)')
    # steps 7-8
    marks = list(range(20, seconds + 1, hist_step))
    histos = []
    end_ms, death_ms = t0 + seconds * 1000, None
    while True:
        now = int(time.time() * 1000)
        if node_pid() is None:
            death_ms = now
            note(f'NODE GONE at t={(now - t0) / 1000:.1f} s')
            break
        if 'first_oom_ms' in OOMW:
            note(f'OOM seen at t={(OOMW["first_oom_ms"] - t0) / 1000:.1f} s; waiting (<= 900 s) for the dump and kill -9')
            dl = time.time() + 900
            while time.time() < dl and node_pid() is not None:
                time.sleep(1)
            death_ms = int(time.time() * 1000)
            note(f'node gone={node_pid() is None} at t={(death_ms - t0) / 1000:.1f} s')
            break
        if now >= end_ms:
            break
        if marks and now >= t0 + marks[0] * 1000:
            marks.pop(0)
            h = histogram(pid, f'{LOGS}/histo-{len(histos) + 1}.txt')
            h['t'] = (h['h0'] - t0) / 1000
            histos.append(h)
            continue
        time.sleep(1)
    # step 9
    if death_ms is not None:
        time.sleep(30)
    else:
        dl = time.time() + 150
        while time.time() < dl and any(p.poll() is None for p in procs.values()):
            if node_pid() is None:
                death_ms = death_ms or int(time.time() * 1000)
                note('NODE GONE during client drain')
                time.sleep(20); break
            time.sleep(1)
    kill_clients(run_id)
    open(stopf, 'w').close()
    time.sleep(3)
    meters_end = jmx('get', *[x for p in POLL for x in p]) if node_pid() else 'node gone'
    open(LOGS + '/meters-end.txt', 'w').write(meters_end)
    if node_pid():
        histogram(node_pid(), LOGS + '/histo-end.txt')
    cgp.stop_flag = True
    ow.stop_flag = True
    stop_node()
    note('NativeFlood left here: ' + (floods_here()[:200] or 'none'))
    collect_clients(run_id)
    sh(f'sudo dmesg -T | grep -iE "killed process|out of memory" | tail -20 > {LOGS}/dmesg-oom.txt', check=False, quiet=True)
    # step 10
    stdout = open(LOGS + '/stdout.txt', errors='replace').read()
    oom = next((l.strip() for l in stdout.splitlines() if oom_line_ok(l)), None)
    dump = re.search(r'Dumping heap to ([^\s]+)', stdout)
    polls = []
    for l in open(LOGS + '/jmx-poll.csv', errors='replace'):
        p = l.strip().split(',')
        if len(p) == len(POLL_COLS) and p[0].isdigit():
            row = {}
            for k, v in zip(POLL_COLS, p):
                try:
                    row[k] = float(v)
                except ValueError:
                    row[k] = None
            polls.append(row)

    def mx(k):
        v = [r[k] for r in polls if r.get(k) is not None]
        return max(v) if v else None

    totals, starts, per_host = {}, [], {}
    for f in sorted(glob.glob(f'{LOGS}/clients-*/flood-*.out')):
        t, sm, sl0 = flood_total(f)
        hst = f.split('/clients-')[1].split('/')[0]
        ph = per_host.setdefault(hst, {})
        for k, v in t.items():
            if k in ('sent', 'ok', 'warned', 'ovl_bytes', 'ovl_other', 'err', 'outstanding'):
                totals[k] = totals.get(k, 0) + v
                ph[k] = ph.get(k, 0) + v
        for k in ('connected', 'refused'):
            totals[k] = totals.get(k, 0) + sl0.get(k, 0)
            ph[k] = ph.get(k, 0) + sl0.get(k, 0)
        if sm:
            starts.append(sm)
    load_s = ((death_ms or end_ms) - t0) / 1000
    G = HEAP_B // 10
    E = HEAP_B // 40
    qmax = max([h['qm'] for h in histos] or [0])
    per_conn = [round(h['qm'] / h['sc'], 3) for h in histos if h.get('sc', 0) > 0]
    sl = ''
    try:
        sl = open(LOGS + '/system.log', errors='replace').read()
    except OSError:
        pass
    res = dict(run_id=run_id, arm=arm, victim=VICTIM, rpc=RPC, pid=pid, N=n, place=PLACE, W=W, M=M, R=R, seconds=seconds, per_jvm=per_jvm,
               launch_ms=launch_ms, t0=t0, end_ms=end_ms, death_ms=death_ms,
               client_start_ms=[min(starts), max(starts)] if starts else None,
               oom_line=oom, oom_watch=dict(OOMW), dump=dump.group(1) if dump else None,
               histos=[dict(t=h['t'], qm=h['qm'], bb=h['bb'], total=h['total'], sc=h.get('sc'), top=h['top'][:4],
                            dur_ms=h['h1'] - h['h0']) for h in histos],
               qm_idle=hidle['qm'], bb_idle=hidle['bb'], total_idle=hidle['total'], qm_max=qmax, U_D1_hist=qmax * M,
               qm_per_server_conn=per_conn, qm_per_conn_max=max(per_conn) if per_conn else None,
               K_max_global_in_use=mx('global_in_use'), G=G, E=E, breached_lines=len(re.findall(r'breached limit', sl)),
               exceeded_conn_limit_lines=len(re.findall(r'Exceeded maximum native connection limit', sl)),
               server_conns_max=cgp.sc_max, native_clients_max=mx('native_clients'),
               ntr_pending_max=mx('ntr_pending'), read_pending_max=mx('read_pending'), heap_used_max=mx('heap_used'),
               direct_used_max=mx('direct_used'), pool_used_max=mx('pool_used'), discarded_max=mx('discarded'),
               timedout_before_max=mx('timedout_before'), paused_max=mx('paused'),
               client=totals, client_per_host=per_host, ok_per_s=totals.get('ok', 0) / max(load_s, 1), load_s=load_s,
               scope_mem_max=cgp.max, scope_events=cgp.events, tw_ok=tw_ok)
    if dump and os.path.exists(dump.group(1)):
        res['dump_bytes'] = os.path.getsize(dump.group(1))
        note(f'hprof {dump.group(1)} {res["dump_bytes"]} B: running hprof-histo.py')
        sh(f'python3 {HARNESS}/hprof-histo.py {dump.group(1)} --value-len {VALUE} --top 30 > {LOGS}/hprof-histo.txt',
           check=False, timeout=3600, quiet=True)
        if not keep_dump:
            os.remove(dump.group(1))
            note('hprof deleted after analysis')
    json.dump(res, open(LOGS + '/run.json', 'w'), indent=1)
    for k, v in res.items():
        note(f'{k}: {v}')
    sh(f'python3 {HARNESS}/b27class.py {LOGS} > {LOGS}/class.json', check=False, quiet=True)
    note('class: ' + open(LOGS + '/class.json').read().replace('\n', ' ')[:1500])
    note('DONE')


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'dataset':
        dataset()
    else:
        def opt(k, d):
            return a[a.index(k) + 1] if k in a else d
        for kv in opt('--place', '').split(','):
            if kv:
                h, v = kv.split('=')
                PLACE[h] = int(v)
        seconds = int(opt('--seconds', '600'))
        per_jvm = int(opt('--per-jvm', '500'))
        W = int(opt('--window', '7'))
        CONNECT_THREADS = int(opt('--connect-threads', '64'))
        hist_step = int(opt('--hist-step', '30'))
        try:
            run(a[1], a[2], seconds, per_jvm, hist_step, '--keep-dump' in a)
        except SystemExit:
            raise
        except BaseException as e:
            import traceback
            note('EXCEPTION ' + traceback.format_exc()[-1500:])
            kill_clients(a[1])
            stop_node()
            sys.exit(2)
