#!/usr/bin/env python3
"""A11 B10-r2 default heap (2026-12-17 rerun; clients on pc85 over the 10 GbE LAN): victim-side helper on pc89. Called by the local coordinator b10d-run.py over ssh.
Node logic is stage 2's b10-run.py (start_node, histogram, CgPoller, stop_node) split into subcommands, with the budget
change (no MAX_HEAP_SIZE / HEAP_NEWSIZE / MAX_DIRECT_MEMORY_SIZE: cassandra-env.sh resolves them) and pc89's tools
(JDK 11 is a JRE; jcmd on PATH is JDK 8, which attaches to the JDK 11 JVM).

  node.py pids                              CassandraDaemon java pids (argv[0] ends in java), one per line
  node.py start <run> <memmax_gib> [<data_src>]   restore data, make conf, start the node in a scope (setsid), return
  node.py ready <run>                       wait <= 300 s for UN + native transport; read back budget and settings
  node.py watch <run> <pid>                 background: cg poll 2 s, death watch 1 s, dump-file watch 1 s,
                                            GC-log archiver 2 s (gc-archive/), host sampler 2 s (host.csv)
  node.py jmxpoll <run>                     background: Jmx poll 2 s (stage 2 beans) -> jmx-poll.csv
  node.py meters <run> <file>               one Jmx get of every poll bean -> <file>
  node.py histo <run> <pid> <name>          jcmd GC.class_histogram (timeout 150 s) -> <name>.txt; prints JSON summary
  node.py stop <run>                        stop pollers, stop node (stopdaemon, kill -9 after 60 s), report leftovers
  node.py hprof <run>                       if 'Heap dump file created': sha256, hprof-histo.py (stage 2), delete the dump
Layout: BASE/cassandra (copy of /mydata/s4/cassandra-base), BASE/classes, BASE/harness, BASE/node, BASE/data.pristine-<R>,
BASE/logs/<run>/. Heap dumps: DUMPROOT/<run>/ (deleted after hprof-histo).
"""
import json, os, re, signal, subprocess, sys, time

BASE = '/mydata/jingsong-oom/a11-B10-r2'
C = BASE + '/cassandra'
NODE = BASE + '/node'
HARNESS = BASE + '/harness'
CLASSES = BASE + '/classes'
DUMPROOT = '/mydata/jingsong-oom/a11-B10-r2/dumps'   # on disk (DESIGN §3)
RPC = '10.10.1.3'   # pc89's LAN address: the client JVMs run on pc85 (DESIGN §3); stage 2 had 127.0.0.1
JMX = 7199
JCMD = '/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd'   # pc89: JDK 11 is a JRE
QM = 'org.apache.cassandra.transport.messages.QueryMessage'
HEAP_WANT, DIRECT_WANT = 33285996544, 16642998272   # 31,744 MiB, 15,872 MiB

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
POLL = [(B_HEAP, 'HeapMemoryUsage'), (B_DIRECT, 'MemoryUsed'), (B_DIRECT, 'Count'), (B_POOLU, 'Value'),
        (B_POOLO, 'Value'), (B_RSIZE, 'Value'), (B_PAUSED, 'Value'), (B_DISC, 'Count'), (B_TOBP, 'Count'),
        (B_NTRP, 'Value'), (B_NTRA, 'Value'), (B_RSP, 'Value')]


def logs(run):
    return f'{BASE}/logs/{run}'


def log(run, s):
    line = f'[{time.strftime("%F %T")} {int(time.time() * 1000)}] {s}'
    with open(logs(run) + '/node-session.log', 'a') as f:
        f.write(line + '\n')
    print(line, flush=True)


def sh(run, cmd, timeout=600, check=True, env=None, cwd=C):
    log(run, '+ ' + cmd)
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, env=env, cwd=cwd)
    out = (r.stdout or '') + (r.stderr or '')
    with open(logs(run) + '/node-session.log', 'a') as f:
        f.write(out[-4000:] + f'\n  rc={r.returncode}\n')
    if check and r.returncode != 0:
        raise RuntimeError(f'command failed rc={r.returncode}: {cmd}\n{out[-1500:]}')
    return r.returncode, out


def pids():
    out = []
    for p in os.listdir('/proc'):
        if not p.isdigit():
            continue
        try:
            cl = open(f'/proc/{p}/cmdline').read().split('\0')
        except OSError:
            continue
        if cl and cl[0].endswith('java') and 'org.apache.cassandra.service.CassandraDaemon' in cl:
            out.append(int(p))
    return out


def my_pid():
    for p in pids():
        try:
            if BASE in open(f'/proc/{p}/cmdline').read():
                return p
        except OSError:
            pass
    return None


def cgroup_dir(pid):
    for l in open(f'/proc/{pid}/cgroup'):
        if l.startswith('0::'):
            return '/sys/fs/cgroup' + l.strip()[3:]
    return None


def start(run, memmax_gib, data_src=None):
    L = logs(run)
    os.makedirs(L, exist_ok=True)
    if pids():
        print('FAIL a CassandraDaemon already runs: %s' % pids()); sys.exit(1)
    subprocess.run(f'rm -rf {NODE}/data', shell=True)
    os.makedirs(NODE, exist_ok=True)
    if data_src:
        sh(run, f'cp -a {data_src} {NODE}/data')
    env = dict(os.environ, CASSANDRA_HOME=C, NODE=NODE, RPC_ADDRESS=RPC)
    _, y = sh(run, f'bash {HARNESS}/make-node-yaml.sh', env=env)
    open(L + '/yaml-check.txt', 'w').write(y.strip().splitlines()[-1] + '\n')
    subprocess.run(f'cp {NODE}/conf/cassandra.yaml {L}/cassandra.yaml.used', shell=True)
    dumpdir = f'{DUMPROOT}/{run}'
    os.makedirs(dumpdir, exist_ok=True)
    env = dict(os.environ, CASSANDRA_CONF=NODE + '/conf', CASSANDRA_LOG_DIR=L, CASSANDRA_HEAPDUMP_DIR=dumpdir)
    # THE CHANGE (A11 default heap): no MAX_HEAP_SIZE, HEAP_NEWSIZE, MAX_DIRECT_MEMORY_SIZE, JVM_EXTRA_OPTS
    for k in ('MAX_HEAP_SIZE', 'HEAP_NEWSIZE', 'MAX_DIRECT_MEMORY_SIZE', 'JVM_EXTRA_OPTS', 'JVM_OPTS'):
        env.pop(k, None)
    memmax = int(memmax_gib) * 1024 ** 3
    unit = f'a11-b10r2-{run}'
    cmd = (f'setsid nohup systemd-run --user --scope --unit {unit} -p MemoryMax={memmax} -p MemorySwapMax=0 '
           f'bash -c "ulimit -n 100000 && exec bin/cassandra -f" > {L}/stdout.txt 2>&1 < /dev/null &')
    log(run, '+ ' + cmd)
    subprocess.run(cmd, shell=True, cwd=C, env=env)
    open(L + '/memmax.txt', 'w').write(f'{memmax}\n')
    print('STARTED')


def ready(run):
    L = logs(run)
    t0 = time.time()
    pid = None
    while time.time() - t0 < 300:
        pid = pid or my_pid()
        if pid is None and time.time() - t0 > 30:
            print('FAIL node not running after 30 s; see stdout.txt'); sys.exit(1)
        if pid:
            if not os.path.exists(f'/proc/{pid}'):
                print('FAIL node exited during start-up'); sys.exit(1)
            r1 = subprocess.run(f'bin/nodetool -p {JMX} status', shell=True, capture_output=True, text=True, cwd=C)
            r2 = subprocess.run(f'bin/nodetool -p {JMX} statusbinary', shell=True, capture_output=True, text=True, cwd=C)
            if re.search(r'^UN\s+127\.0\.0\.1\s', r1.stdout, re.M) and re.search(r'^running\s*$', r2.stdout, re.M):
                break
        time.sleep(2)
    else:
        print('FAIL node not UN / native transport not running in 300 s'); sys.exit(1)
    log(run, f'node UN and native transport running after {time.time() - t0:.0f} s, pid {pid}')
    cg = cgroup_dir(pid)
    rb = {'pid': pid, 'ready_s': round(time.time() - t0, 1), 'cgroup': cg,
          'memory.max': open(cg + '/memory.max').read().strip(), 'memory.swap.max': open(cg + '/memory.swap.max').read().strip()}
    jvm = open(f'/proc/{pid}/cmdline').read().split('\0')
    rb['cmdline_budget'] = [t for t in jvm if t.startswith(
        ('-Xmx', '-Xms', '-Xmn', '-XX:MaxDirect', '-XX:+UseG1GC', '-XX:+UseParallel', '-XX:+UseConcMark', '-XX:+HeapDump',
         '-XX:OnOutOfMemoryError', '-XX:+CrashOnOutOfMemory', '-XX:+ExitOnOutOfMemory', '-javaagent', '-XX:HeapDumpPath',
         '-XX:ParallelGCThreads', '-XX:ConcGCThreads', '-XX:G1HeapRegionSize', '-XX:+AlwaysPreTouch'))]
    r = subprocess.run(f'{JCMD} {pid} VM.flags', shell=True, capture_output=True, text=True, timeout=120)
    open(L + '/vmflags.txt', 'w').write(r.stdout + r.stderr)
    fl = dict(re.findall(r'-XX:([A-Za-z0-9]+)=(\S+)', r.stdout))
    rb['MaxHeapSize'] = int(fl.get('MaxHeapSize', -1))
    rb['MaxDirectMemorySize'] = int(fl.get('MaxDirectMemorySize', -1))
    rb['UseG1GC'] = '+UseG1GC' in r.stdout
    rb['budget_ok'] = rb['MaxHeapSize'] == HEAP_WANT and rb['MaxDirectMemorySize'] == DIRECT_WANT and rb['UseG1GC']
    for k in ('ParallelGCThreads', 'ConcGCThreads', 'G1HeapRegionSize', 'InitialHeapSize'):
        rb[k] = fl.get(k)
    try:
        sl = open(L + '/system.log', errors='replace').read()
        res = {}
        for k in ['native_transport_max_message_size', 'native_transport_max_request_data_in_flight=',
                  'native_transport_max_request_data_in_flight_per_ip', 'native_transport_receive_queue_capacity',
                  'native_transport_timeout', 'read_request_timeout', 'native_transport_throw_on_overload',
                  'native_transport_max_threads', 'native_transport_queue_max_item_age_threshold',
                  'native_transport_max_concurrent_connections=', 'native_transport_max_concurrent_connections_per_ip',
                  'concurrent_reads', 'allow_filtering_enabled', 'native_transport_rate_limiting_enabled', 'rpc_address']:
            m = re.search(r'[\s,{;]' + re.escape(k) + r'=?([^;,\]]*)', sl)
            res[k.rstrip('=')] = m.group(1).strip() if m else 'not in system.log'
        rb['resolved'] = res
    except OSError:
        rb['resolved'] = None
    rb['yaml_check'] = open(L + '/yaml-check.txt').read().strip()
    json.dump(rb, open(L + '/readback.json', 'w'), indent=1)
    print(json.dumps(rb))


WATCH = r'''
L=%(L)s; PID=%(pid)s; CG=%(cg)s; DD=%(dd)s
echo ms,memory_current,oom_kill,max_events > $L/cg-poll.csv
i=0; dumpseen=0
while [ -d /proc/$PID ] && [ ! -e $L/stop-poll ]; do
  now=$(date +%%s%%3N)
  if [ $dumpseen = 0 ] && ls $DD/*.hprof >/dev/null 2>&1; then echo "dump_appeared_ms $now $(ls $DD/*.hprof)" > $L/dump-seen.txt; dumpseen=1; fi
  if [ $((i %% 2)) = 0 ] && [ -r $CG/memory.current ]; then
    echo "$now,$(cat $CG/memory.current),$(awk '/^oom_kill /{print $2}' $CG/memory.events),$(awk '/^max /{print $2}' $CG/memory.events)" >> $L/cg-poll.csv
    cp $CG/memory.events $L/cg-events-last.txt 2>/dev/null
  fi
  i=$((i+1)); sleep 1
done
if [ ! -d /proc/$PID ]; then echo "gone_ms $(date +%%s%%3N)" > $L/gone.txt; fi
'''


# B10-r2 (first attempt's lesson): the shipped GC log rotates (gc.log -> gc.log.0..9, 10 x 10 MB), which at 31 GiB kept
# only the last 90-250 s of a 1,200 s run. Copy every rotated file once (keyed by name, mtime, size) while the node runs;
# the JVM and its logging options are unchanged. Final pass copies gc.log and the rotated files once more.
GCARCH = r"""
L=%(L)s; PID=%(pid)s; A=$L/gc-archive; mkdir -p $A; touch $A/.seen
pass() {
  for f in $L/gc.log.[0-9]*; do
    [ -f "$f" ] || continue
    k="$(basename $f) $(stat -c '%%Y %%s' $f)"
    if ! grep -qxF "$k" $A/.seen; then
      cp -p "$f" "$A/$(date +%%s%%3N)-$(basename $f)" && echo "$k" >> $A/.seen
    fi
  done
}
while [ -d /proc/$PID ] && [ ! -e $L/stop-poll ]; do pass; sleep 2; done
pass; cp -p $L/gc.log "$A/$(date +%%s%%3N)-final-gc.log" 2>/dev/null
echo "gcarch_end $(date +%%s%%3N) files $(ls $A | wc -l)"
"""


def watch(run, pid):
    L = logs(run)
    cg = cgroup_dir(int(pid))
    script = WATCH % dict(L=L, pid=pid, cg=cg, dd=f'{DUMPROOT}/{run}')
    open(L + '/watch.sh', 'w').write(script)
    subprocess.run(f'setsid nohup bash {L}/watch.sh > {L}/watch.out 2>&1 < /dev/null &', shell=True)
    open(L + '/gcarch.sh', 'w').write(GCARCH % dict(L=L, pid=pid))
    subprocess.run(f'setsid nohup bash {L}/gcarch.sh > {L}/gcarch.out 2>&1 < /dev/null &', shell=True)
    subprocess.run(f'setsid nohup bash {HARNESS}/hostmon.sh {L}/host.csv {L}/stop-poll enp4s0f0np0 > /dev/null 2>&1 '
                   f'< /dev/null &', shell=True)
    print('WATCHING', cg)


def jmxpoll(run):
    L = logs(run)
    args = ' '.join(f"'{x}'" for p in POLL for x in p)
    cmd = (f'setsid nohup java -cp {CLASSES} Jmx {JMX} poll 2000 100000 {L}/stop-poll {args} > {L}/jmx-poll.csv 2>&1 '
           f'< /dev/null &')
    log(run, '+ ' + cmd)
    subprocess.run(cmd, shell=True)
    print('POLLING')


def meters(run, path):
    args = ' '.join(f"'{x}'" for p in POLL for x in p)
    r = subprocess.run(f'timeout 60 java -cp {CLASSES} Jmx {JMX} get {args}', shell=True, capture_output=True, text=True)
    open(path, 'w').write(r.stdout + r.stderr)
    print('METERS', path)


def histo(run, pid, name):
    L = logs(run)
    path = f'{L}/{name}.txt'
    h0 = int(time.time() * 1000)
    to = False
    try:
        subprocess.run(f'{JCMD} {pid} GC.class_histogram > {path} 2>&1', shell=True, timeout=150)
    except subprocess.TimeoutExpired:
        to = True
        subprocess.run(f"pkill -f 'jcmd {pid} GC.class_histogram'", shell=True)
    h1 = int(time.time() * 1000)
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
            elif len(p) >= 3 and p[0] == 'Total':
                total = int(p[2])
    except (OSError, ValueError):
        pass
    d = dict(name=name, h0=h0, h1=h1, qm=qm, bb=bb, top=top, total=total, timeout=to)
    with open(L + '/histos.jsonl', 'a') as f:
        f.write(json.dumps(d) + '\n')
    log(run, f'histogram {name}: {h0}-{h1} QM={qm} [B={bb} total={total} timeout={to}')
    print(json.dumps(d))


def stop(run):
    L = logs(run)
    open(L + '/stop-poll', 'w').close()
    pid = my_pid()
    if pid is not None:
        sh(run, f'bin/nodetool -p {JMX} stopdaemon', check=False, timeout=120)
        for _ in range(60):
            if my_pid() is None:
                break
            time.sleep(1)
        pid = my_pid()
        if pid is not None:
            log(run, f'node did not stop; kill -9 {pid}')
            os.kill(pid, signal.SIGKILL)
            time.sleep(3)
    time.sleep(3)
    subprocess.run(f"pkill -u $USER -f 'Jmx {JMX} poll'", shell=True)
    subprocess.run(f"pkill -u $USER -f '{L}/watch.sh'", shell=True)
    for _ in range(20):   # gcarch.sh makes its final pass when stop-poll appears or the node is gone
        if 'gcarch_end' in (open(L + '/gcarch.out').read() if os.path.exists(L + '/gcarch.out') else 'gcarch_end'):
            break
        time.sleep(1)
    subprocess.run(f"pkill -u $USER -f '{L}/gcarch.sh'", shell=True)
    subprocess.run(f"pkill -u $USER -f 'hostmon.sh {L}/host.csv'", shell=True)
    time.sleep(1)
    left = subprocess.run("ps -u $USER -o pid,args | grep -E '[C]assandraDaemon|[J]mx 7199|[w]atch.sh|[g]carch.sh|[h]ostmon.sh|[j]cmd' || true",
                          shell=True, capture_output=True, text=True).stdout.strip()
    log(run, 'after stop, leftovers: ' + (left or 'none'))
    print('STOPPED leftovers=' + (left or 'none'))


def hprof(run):
    L = logs(run)
    dd = f'{DUMPROOT}/{run}'
    stdout = open(L + '/stdout.txt', errors='replace').read()
    m = re.search(r'Heap dump file created \[(\d+) bytes in ([\d.]+) secs\]', stdout)
    files = [f for f in os.listdir(dd) if f.endswith('.hprof')] if os.path.isdir(dd) else []
    out = {'dump_created': bool(m), 'files': files}
    if m and files:
        f = f'{dd}/{files[0]}'
        out['bytes'] = os.path.getsize(f)
        t0 = time.time()
        try:
            r = subprocess.run(f'nice -n 19 python3 {HARNESS}/hprof-histo.py {f} --value-len 125000 --top 30 '
                               f'> {L}/hprof-histo.txt 2>&1', shell=True, timeout=2400)
            out['hprof_histo_rc'] = r.returncode
        except subprocess.TimeoutExpired:
            out['hprof_histo_rc'] = 'timeout'
            subprocess.run(f"pkill -u $USER -f 'hprof-histo.py {f}'", shell=True)
        out['hprof_histo_s'] = round(time.time() - t0)
        r = subprocess.run(f'head -c 1073741824 {f} | sha256sum', shell=True, capture_output=True, text=True)
        out['sha256_first_GiB'] = r.stdout.split()[0] if r.stdout else None
    elif files:
        out['note'] = 'dump file without "Heap dump file created" line: not used'
    subprocess.run(f'rm -rf {dd}', shell=True)
    out['deleted'] = not os.path.exists(dd)
    json.dump(out, open(L + '/hprof.json', 'w'), indent=1)
    print(json.dumps(out))


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'pids':
        print('\n'.join(map(str, pids())))
    elif a[0] == 'start':
        start(a[1], a[2], a[3] if len(a) > 3 else None)
    elif a[0] == 'ready':
        ready(a[1])
    elif a[0] == 'watch':
        watch(a[1], a[2])
    elif a[0] == 'jmxpoll':
        jmxpoll(a[1])
    elif a[0] == 'meters':
        meters(a[1], a[2])
    elif a[0] == 'histo':
        histo(a[1], a[2], a[3])
    elif a[0] == 'stop':
        stop(a[1])
    elif a[0] == 'hprof':
        hprof(a[1])
    else:
        sys.exit('unknown ' + a[0])
