#!/usr/bin/env python3
"""C6 at the shipped default heap (A11 batch B, W1). Stage-2 lifetime driver (case harness/run.py, frozen design 2a16e1e2...)
with the A11 changes marked 'A11': run root /mydata/jingsong-oom/a11-C6 on pc34; NO heap/direct override (cassandra-env.sh
resolves 31,744 / 15,872 MiB under the shipped G1), checked from the command line and `jcmd VM.flags`; scope guard 48G;
heap-derived settings read back at 31,744 MiB; caps scaled by M (DESIGN.md §4); a gc.log pause follower; measure-lib jvm.py
snapshot at start; histogram-from-dump in the scan. One node lifetime per call.
usage:
  run.py build <label> <restore-template|-> <first> <last> <out-template> <step>   schema-template lifetime (default heap)
  run.py life <label> <arm> <template> <M>                                          arm: T | C   (A11: no heap argument)
  run.py buildfinish <label> <out-template>                                          finish a build stopped by stopbuild.sh
  run.py down                                                                        stop this harness's node, if any
Output: /mydata/jingsong-oom/a11-C6/logs/<label>/ (session.log, summary.json, hist-*.txt, client.csv, acks.csv, sampler.csv,
rss.csv, gcpause.log, system.log, debug.log, gc.log*, stdout.txt, scan-*.json, yaml.diff, env.diff, jvm-cmdline.txt,
vmflags.txt, launch-env-budget-vars.txt, jvmpy-snapshot.json)."""
import json, os, re, shutil, subprocess, sys, threading, time

W = os.environ.get('C6_ROOT', '/mydata/jingsong-oom/a11-C6')     # A11
C = W + '/cassandra'
RD = os.environ.get('C6_RUNDIR', W + '/run')   # A11: the schema-template build runs on tmpfs (DDL on pc34's HDD: 1.5 s/table)
HARNESS = os.path.dirname(os.path.abspath(__file__))
ADDR, JMXPORT = os.environ.get('C6_ADDR', '127.0.9.1'), int(os.environ.get('C6_JMX', '7196'))   # A11: env only for the instcheck node
G_ON = 'org.apache.cassandra.metrics:type=Table,name=AllMemtablesOnHeapDataSize'
SAMPLER_BEANS = [
    ('java.lang:type=Memory', 'HeapMemoryUsage'),
    ('java.lang:type=MemoryPool,name=G1 Old Gen', 'Usage'),
    ('java.lang:type=MemoryPool,name=G1 Old Gen', 'CollectionUsage'),
    ('java.lang:type=GarbageCollector,name=G1 Young Generation', 'CollectionCount'),
    ('java.lang:type=GarbageCollector,name=G1 Young Generation', 'CollectionTime'),
    ('java.lang:type=GarbageCollector,name=G1 Old Generation', 'CollectionCount'),
    ('java.lang:type=GarbageCollector,name=G1 Old Generation', 'CollectionTime'),
    (G_ON, 'Value'),
    ('org.apache.cassandra.metrics:type=MemtablePool,name=BlockedOnAllocation', 'Count'),
    ('org.apache.cassandra.metrics:type=ThreadPools,path=request,scope=MutationStage,name=CompletedTasks', 'Value'),
    ('org.apache.cassandra.metrics:type=ThreadPools,path=request,scope=MutationStage,name=PendingTasks', 'Value'),
    ('org.apache.cassandra.metrics:type=DroppedMessage,scope=MUTATION_REQ,name=Dropped', 'Count'),
]
SAMPLER_COLS = 'ms,heap_used,old_used,old_coll_used,young_n,young_ms,old_n,old_ms,K,blocked,mut_completed,mut_pending,mut_dropped'
ARM_ALLOC = {'T': 'heap_buffers', 'C': 'heap_buffers'}
# A11: the shipped budget, as cassandra-env.sh resolves it on a node with 1/2 RAM > 31,744 MiB under G1
HEAP_MIB, DIRECT_MIB = 31744, 15872
WANT_CMD = ['-Xms31744M', '-Xmx31744M', '-XX:MaxDirectMemorySize=15872M']
WANT_VMFLAGS = {'MaxHeapSize': str(HEAP_MIB << 20), 'MaxDirectMemorySize': str(DIRECT_MIB << 20)}
BUDGET_VARS = ('MAX_HEAP_SIZE', 'HEAP_NEWSIZE', 'MAX_DIRECT_MEMORY_SIZE', 'JVM_OPTS', 'JVM_EXTRA_OPTS')
SCOPE_MAX = '48G'          # A11: safety guard only (heap 31 GiB pre-touched + non-heap), must not bind (oom_kill 0)
# A11 caps (DESIGN.md §4)
SERVE_S = int(os.environ.get('C6_SERVE_S', '1800'))
STALL_WAIT_S = int(os.environ.get('C6_STALL_WAIT_S', '1200'))
DUMP_WAIT_S = int(os.environ.get('C6_DUMP_WAIT_S', '1200'))

args = sys.argv[1:]
if not args or args[0] not in ('build', 'life', 'down', 'buildfinish'):
    sys.exit(__doc__)
mode = args[0]
label = args[1] if mode in ('build', 'life', 'buildfinish') else mode
LOGS = f'{W}/logs/{label}'
os.makedirs(LOGS, exist_ok=True)
SESSION = open(LOGS + '/session.log', 'a')
SUM = {'label': label, 'mode': mode, 'args': args, 'budget': 'auto (A11)'}


def log(s):
    line = f'[{time.strftime("%F %T")} {int(time.time()*1000)}] {s}'
    SESSION.write(line + '\n'); SESSION.flush()


def note(k, v):
    SUM[k] = v
    log(f'{k}: {json.dumps(v)}')
    json.dump(SUM, open(LOGS + '/summary.json', 'w'), indent=1)


def sh(cmd, timeout=600, check=True, env=None, cwd=C, quiet=False):
    if not quiet:
        log('+ ' + cmd)
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, env=env, cwd=cwd)
    out = r.stdout + r.stderr
    if not quiet:
        SESSION.write(out[-4000:] + '\n'); SESSION.flush()
    if check and r.returncode != 0:
        raise RuntimeError(f'command failed ({r.returncode}): {cmd}\n{out[-1500:]}')
    return r.returncode, out


def pid_of():
    for d in os.listdir('/proc'):
        if not d.isdigit():
            continue
        try:
            cl = open(f'/proc/{d}/cmdline').read()
        except OSError:
            continue
        if 'CassandraDaemon' in cl and f'-Dcassandra-pidfile={RD}/cassandra.pid' in cl:
            return int(d)
    return None


def daemons():
    return sh("ps -eo pid,cmd | grep '[C]assandraDaemon' | cut -c1-160 || true", check=False, quiet=True)[1].strip()


def stop_node(sig='TERM'):
    pid = pid_of()
    if pid is None:
        return
    log(f'stopping node pid {pid} (SIG{sig})')
    subprocess.run(['kill', '-' + sig, str(pid)])
    for _ in range(300):
        if pid_of() is None:
            return
        time.sleep(1)
    log(f'node did not stop; kill -9 {pid}')
    subprocess.run(['kill', '-9', str(pid)])
    time.sleep(2)


def fail(msg):
    note('FAIL', msg)
    stop_samplers()
    stop_node()
    collect()
    stop_gcfollow()
    sys.exit(1)


def client(*a, timeout=3600, quiet=False, extra_env=None):
    env = dict(os.environ, CASSANDRA_HOME=C)
    env.update(extra_env or {})
    rc, out = sh(f'python3 -I {HARNESS}/client.py {ADDR} ' + ' '.join(str(x) for x in a), timeout=timeout, check=False,
                 env=env, quiet=quiet)
    js = [l for l in out.splitlines() if l.startswith('{')]
    return json.loads(js[-1]) if js else None


def jmx(*pairs):
    _, out = sh(f'java -cp {W}/jmxcls Jmx {JMXPORT} get ' + ' '.join(f"'{b}' {a}" for b, a in pairs), check=False, quiet=True, timeout=120)
    res = {}
    for l in out.splitlines():
        p = l.rsplit('|', 2)
        if len(p) == 3:
            res[p[0] + '|' + p[1]] = p[2]
    return [res.get(b + '|' + a) for b, a in pairs]


def hist(pid, tag, timeout=600):
    try:
        rc, out = sh(f'jcmd {pid} GC.class_histogram', check=False, quiet=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {'bb': None, 'bn': None, 'total': None, 'timeout': True}
    open(f'{LOGS}/hist-{tag}.txt', 'w').write(out)
    bb = bn = tot = None
    for l in out.splitlines():
        m = re.match(r'\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)', l)
        if m and m.group(3) == '[B':
            bn, bb = int(m.group(1)), int(m.group(2))
        m = re.match(r'Total\s+(\d+)\s+(\d+)', l.strip())
        if m:
            tot = int(m.group(2))
    return {'bb': bb, 'bn': bn, 'total': tot, 'ms': int(time.time() * 1000)}


def hist2(pid, tag):
    h1 = hist(pid, tag + '-1')
    h2 = hist(pid, tag + '-2')
    k = jmx((G_ON, 'Value'))[0]
    r = {'h1_total': h1['total'], 'total': h2['total'], 'bb': h2['bb'], 'bn': h2['bn'], 'K': int(k) if k and k.isdigit() else k,
         'ms': h2.get('ms')}
    note('hist ' + tag, r)
    return r


def readf(p):
    try:
        return open(p).read().strip()
    except OSError:
        return None


def cgroup_path(pid):
    for l in open(f'/proc/{pid}/cgroup'):
        if l.startswith('0::'):
            return '/sys/fs/cgroup' + l.strip()[3:]
    return None


# ---------------- samplers ----------------
SAMP = {'proc': None, 'stop': threading.Event(), 'thread': None, 'last_events': None, 'gcf': None}


def start_gcfollow():
    # A11: the shipped gc.log (10 x 10 MB, heap*=trace) keeps only minutes at a 31 GiB heap (A17 B25 lesson); follow it by
    # name from the start and keep every pause line for the whole lifetime. Reads a file; does not touch the JVM.
    f = open(LOGS + '/gcpause.log', 'a')
    SAMP['gcf'] = subprocess.Popen(f"tail -n +1 -F --sleep-interval=0.2 {RD}/logs/gc.log 2>/dev/null | "
                                   f"grep --line-buffered -E 'Pause (Young|Full|Remark|Cleanup)|To-space|Concurrent Cycle'",
                                   shell=True, stdout=f, cwd='/', start_new_session=True)


def stop_gcfollow():
    p = SAMP.get('gcf')
    if p is not None:
        try:
            os.killpg(p.pid, 15)
        except OSError:
            pass
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        SAMP['gcf'] = None


def start_samplers(pid, cg):
    stopf = f'{RD}/sampler.stop'
    cmd = (f"exec java -cp {W}/jmxcls Jmx {JMXPORT} poll 1000 100000 {stopf} " + ' '.join(f"'{b}' {a}" for b, a in SAMPLER_BEANS))
    f = open(LOGS + '/sampler.csv', 'w')
    f.write(SAMPLER_COLS + '\n'); f.flush()
    SAMP['proc'] = subprocess.Popen(cmd, shell=True, stdout=f, stderr=open(LOGS + '/sampler.err', 'w'), cwd='/')

    def rssloop():
        rf = open(LOGS + '/rss.csv', 'w')
        rf.write('ms,rss_anon_kb,cg_current,cg_oom_kill,cg_oom\n')
        while not SAMP['stop'].is_set():
            st = readf(f'/proc/{pid}/status')
            if st is None:
                rf.write(f'{int(time.time()*1000)},gone,,,\n'); rf.flush()
                break
            m = re.search(r'RssAnon:\s+(\d+)', st)
            ev = readf(cg + '/memory.events') or ''
            SAMP['last_events'] = ev
            ok = re.search(r'oom_kill (\d+)', ev); oo = re.search(r'^oom (\d+)', ev, re.M)
            rf.write(f"{int(time.time()*1000)},{m.group(1) if m else ''},{readf(cg + '/memory.current')},"
                     f"{ok.group(1) if ok else ''},{oo.group(1) if oo else ''}\n")
            rf.flush()
            SAMP['stop'].wait(1)
        rf.close()

    SAMP['thread'] = threading.Thread(target=rssloop, daemon=True)
    SAMP['thread'].start()


def stop_samplers():
    try:
        open(f'{RD}/sampler.stop', 'w').close()
    except OSError:
        pass
    SAMP['stop'].set()
    p = SAMP['proc']
    if p is not None:
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
    if SAMP['thread'] is not None:
        SAMP['thread'].join(timeout=5)


# ---------------- node ----------------
def write_conf(alloc):
    if os.path.exists(RD):
        shutil.rmtree(RD)
    for d in ('logs', 'data', 'commitlog', 'hints', 'saved_caches', 'cdc_raw', 'dump'):
        os.makedirs(f'{RD}/{d}')
    shutil.copytree(C + '/conf', RD + '/conf')
    env_sh = open(RD + '/conf/cassandra-env.sh').read()
    if 'JMX_PORT="7199"' not in env_sh:
        fail('JMX_PORT line not found in cassandra-env.sh')
    open(RD + '/conf/cassandra-env.sh', 'w').write(env_sh.replace('JMX_PORT="7199"', f'JMX_PORT="{JMXPORT}"', 1))
    lines = ['cluster_name: c6', f'listen_address: {ADDR}', f'rpc_address: {ADDR}',
             'seed_provider:', '  - class_name: org.apache.cassandra.locator.SimpleSeedProvider', '    parameters:', f'      - seeds: "{ADDR}:7000"',
             'data_file_directories:', f'    - {RD}/data', f'commitlog_directory: {RD}/commitlog', f'hints_directory: {RD}/hints',
             f'saved_caches_directory: {RD}/saved_caches', f'cdc_raw_directory: {RD}/cdc_raw']
    if alloc != 'heap_buffers':
        lines.append(f'memtable_allocation_type: {alloc}')
    keys = {l.split(':', 1)[0] for l in lines if re.match(r'^[A-Za-z_]+:', l)}
    out, skip = [], False
    for l in open(RD + '/conf/cassandra.yaml').read().splitlines():
        m = re.match(r'^([A-Za-z_]+):', l)
        if m:
            skip = m.group(1) in keys
            if skip:
                continue
        elif skip and (l.startswith((' ', '\t', '-')) or l.strip() == '' or l.lstrip().startswith('#')):
            continue
        else:
            skip = False
        out.append(l)
    open(RD + '/conf/cassandra.yaml', 'w').write('\n'.join(out) + '\n# ---- c6 lines ----\n' + '\n'.join(lines) + '\n')
    sh(f'diff {C}/conf/cassandra.yaml {RD}/conf/cassandra.yaml > {LOGS}/yaml.diff; true', check=False)
    sh(f'diff {C}/conf/cassandra-env.sh {RD}/conf/cassandra-env.sh > {LOGS}/env.diff; true', check=False)


def restore(tmpl):
    t0 = time.time()
    for d in ('data', 'commitlog', 'hints', 'saved_caches', 'cdc_raw'):
        shutil.rmtree(f'{RD}/{d}')
        sh(f'cp -a {W}/tmpl/{tmpl}/{d} {RD}/{d}', check=True, quiet=True, timeout=3600)
    note('restored', {'template': tmpl, 'seconds': round(time.time() - t0, 1)})


NODE = {'popen': None}


def start(alloc, tmpl=None):
    if pid_of() is not None:
        fail('a node of this harness is already running')
    for _ in range(30):                                  # A11: a just-stopped JVM can hold its listen sockets a few seconds
        busy = sh('ss -ltn', quiet=True)[1]
        held = [w for w in (f'{ADDR}:7000', f'{ADDR}:9042', f':{JMXPORT}') if re.search(re.escape(w) + r'\s', busy)]
        if not held:
            break
        time.sleep(2)
    else:
        fail(f'port {held} is busy')
    mem = int(re.search(r'MemAvailable:\s+(\d+)', open('/proc/meminfo').read()).group(1)) // 1024
    note('cotenancy', {'daemons': daemons() or 'none', 'MemAvailable_MiB': mem})
    if mem < 80 * 1024:                                  # A11: 31 GiB pre-touched heap + dump + client
        fail('MemAvailable < 80 GiB')
    write_conf(alloc)
    if tmpl:
        restore(tmpl)
    env = dict(os.environ, CASSANDRA_CONF=RD + '/conf', CASSANDRA_LOG_DIR=RD + '/logs', CASSANDRA_HEAPDUMP_DIR=RD + '/dump',
               XDG_RUNTIME_DIR=f'/run/user/{os.getuid()}')
    for k in BUDGET_VARS:                               # A11: no budget override at all
        env.pop(k, None)
    open(LOGS + '/launch-env-budget-vars.txt', 'w').write(''.join(f'{k}={env[k]}\n' for k in BUDGET_VARS if k in env))
    unit = f'c6a11-{label.lower()}-{int(time.time())}'
    cmd = (f"systemd-run --user --scope --unit={unit} -p MemoryMax={SCOPE_MAX} -p MemorySwapMax=0 "
           f"bash -c 'ulimit -n 100000 && exec bin/cassandra -f -p {RD}/cassandra.pid' > {RD}/stdout.txt 2>&1")
    log('+ ' + cmd)
    NODE['popen'] = subprocess.Popen(cmd, shell=True, cwd=C, env=env)
    t0 = time.time()
    gcf = False
    while time.time() - t0 < SERVE_S:
        time.sleep(3)
        if not gcf and os.path.exists(RD + '/logs/gc.log'):
            start_gcfollow(); gcf = True
        if NODE['popen'].poll() is not None:
            fail(f'node died during start (exit {NODE["popen"].returncode})')
        if pid_of() and client('probe', quiet=True, timeout=120):
            break
    else:
        fail(f'node not serving after {SERVE_S} s')
    if not gcf:
        start_gcfollow()
    pid = pid_of()
    cg = cgroup_path(pid)
    want_max = str(int(SCOPE_MAX[:-1]) << 30)
    mmax, sw = readf(cg + '/memory.max'), readf(cg + '/memory.swap.max')
    jvm = open(f'/proc/{pid}/cmdline').read().replace('\0', ' ')
    open(LOGS + '/jvm-cmdline.txt', 'w').write(jvm + '\n')
    flags = {f: (f in jvm) for f in ['-XX:+UseG1GC', '-XX:G1HeapRegionSize=16m', '-XX:+AlwaysPreTouch', '-XX:+HeapDumpOnOutOfMemoryError',
                                     '-XX:OnOutOfMemoryError=kill -9 %p', '-XX:G1NewSizePercent=50'] + WANT_CMD}
    flags['one_Xmx'] = len(re.findall(r'-Xmx\S+', jvm)) == 1
    flags['one_MaxDirect'] = len(re.findall(r'-XX:MaxDirectMemorySize=\S+', jvm)) == 1
    _, vmf = sh(f'jcmd {pid} VM.flags', check=False, quiet=True, timeout=120)
    open(LOGS + '/vmflags.txt', 'w').write(vmf)
    vm = {}
    for k in WANT_VMFLAGS:
        m = re.search(rf'-XX:{k}=(\d+)', vmf)
        vm[k] = m.group(1) if m else None
    vm['UseG1GC'] = '-XX:+UseG1GC' in vmf
    vm_ok = all(vm[k] == v for k, v in WANT_VMFLAGS.items()) and vm['UseG1GC']
    budget_vars = readf(LOGS + '/launch-env-budget-vars.txt')
    note('start', {'pid': pid, 'up_s': round(time.time() - t0), 'unit': unit, 'cgroup': cg, 'memory.max': mmax, 'swap.max': sw,
                   'scope_ok': mmax == want_max and sw == '0', 'flags': flags, 'flags_ok': all(flags.values()),
                   'vmflags': vm, 'vmflags_ok': vm_ok, 'budget_vars': budget_vars or '',
                   'MaxDirectMemorySize': re.findall(r'-XX:MaxDirectMemorySize=\S+', jvm), 'xmx': re.findall(r'-Xmx\S+', jvm)})
    if mmax != want_max or sw != '0':
        fail('scope not applied')
    if not all(flags.values()) or not vm_ok or budget_vars:
        fail('JVM flags / budget differ')
    # A11: measure-lib snapshot right after start (forces full GCs on the idle node; before s0)
    rc, out = sh(f'python3 -I {HARNESS}/jvm.py snapshot {pid}', check=False, quiet=True, timeout=600, cwd='/')
    open(LOGS + '/jvmpy-snapshot.json', 'w').write(out)
    return pid, cg


def readback(alloc):
    names = ['memtable_allocation_type', 'memtable_heap_space', 'memtable_offheap_space', 'memtable_cleanup_threshold',
             'memtable_flush_writers', 'commitlog_total_space', 'num_tokens', 'key_cache_size', 'counter_cache_size',
             'prepared_statements_cache_size', 'tables_fail_threshold', 'tables_warn_threshold', 'concurrent_writes']
    got = client('settings', *names, quiet=True)
    s = got and got.get('settings') or {}
    quarter = f'{HEAP_MIB // 4}MiB'                      # A11: heap/4 at 31,744 MiB = 7936MiB
    ok = (s.get('memtable_allocation_type') == alloc and s.get('memtable_heap_space') == quarter
          and s.get('memtable_offheap_space') == quarter and s.get('commitlog_total_space') == '8192MiB'
          and str(s.get('tables_fail_threshold')) == '-1' and str(s.get('tables_warn_threshold')) == '-1')
    note('settings', {'values': s, 'ok': ok})
    if not ok:
        fail('settings read-back differs')


def collect():
    for f in ('logs/system.log', 'logs/debug.log', 'stdout.txt'):
        sh(f'cp {RD}/{f} {LOGS}/ 2>/dev/null; true', check=False, quiet=True)
    sh(f'cp {RD}/logs/gc.log* {LOGS}/ 2>/dev/null; true', check=False, quiet=True)
    if SAMP['last_events'] is not None:
        open(LOGS + '/memory.events', 'w').write(SAMP['last_events'] + '\n')


def flush_lines():
    out = []
    for f in ('system.log', 'debug.log'):
        try:
            out += [l.rstrip() for l in open(f'{RD}/logs/{f}') if 'Enqueuing flush of ks.' in l]
        except OSError:
            pass
    return out


def scan_dump(path, tag):
    t0 = time.time()
    rc, out = sh(f'python3 -I {HARNESS}/hprof_scan.py {path}', check=False, timeout=7200, cwd='/')
    js = [l for l in out.splitlines() if l.startswith('{')]
    r = json.loads(js[-1]) if js else {'error': out[-500:]}
    r['scan_seconds'] = round(time.time() - t0, 1)
    json.dump(r, open(f'{LOGS}/scan-{tag}.json', 'w'))
    note('scan ' + tag, {k: v for k, v in r.items() if k not in ('class_hist', 'slab_trace_samples')})
    return r


def finish():
    stop_gcfollow()
    left = daemons()
    note('end', {'daemons_left': left or 'none'})
    if pid_of() is None:
        shutil.rmtree(RD, ignore_errors=True)


# ---------------- modes ----------------
def mode_build(restore_t, first, last, out_t, step):
    pid, cg = start('heap_buffers', None if restore_t == '-' else restore_t)
    readback('heap_buffers')
    note('tablecount_start', client('tablecount', quiet=True))
    time.sleep(20)
    hist2(pid, f'n{first}')
    for a in range(first, last + 1, step):
        b = min(a + step - 1, last)
        r = client('schema', a, b, LOGS, timeout=36000)
        note(f'schema {a}-{b}', r)
        if not r or not r.get('agreement'):
            fail('schema creation failed')
        hist2(pid, f'n{b + 1}')
    note('tablecount_end', client('tablecount', quiet=True))
    sh(f'bin/nodetool -h 127.0.0.1 -p {JMXPORT} drain', timeout=3600)
    stop_node()
    collect()
    note('commitlog_after_drain', sh(f'ls -la {RD}/commitlog', check=False, quiet=True)[1])
    tdirs = len([d for d in os.listdir(f'{RD}/data/ks')]) if os.path.isdir(f'{RD}/data/ks') else 0
    sst = sh(f'find {RD}/data/ks -name "*-Data.db" | wc -l', check=False, quiet=True)[1].strip()
    note('template_check', {'ks_table_dirs': tdirs, 'ks_sstables': sst})
    dst = f'{W}/tmpl/{out_t}'
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(dst)
    for d in ('data', 'commitlog', 'hints', 'saved_caches', 'cdc_raw'):
        sh(f'cp -a {RD}/{d} {dst}/{d}', quiet=True, timeout=3600)
    shutil.copy(RD + '/conf/cassandra.yaml', dst + '/cassandra.yaml')
    note('template', dst)
    finish()


def mode_buildfinish(out_t):
    # A11: end a template build at the table count chosen by the DESIGN.md §4 rule: the build's run.py and client were
    # stopped by stopbuild.sh after the client logged table <M-1>; this takes the node they left running to the end of the
    # stage-2 build steps (checkpoint histograms, drain, stop, template check, copy).
    pid = pid_of()
    if pid is None:
        fail('no build node running')
    tc = client('tablecount', quiet=True)
    note('tablecount_end', tc)
    hist2(pid, f'n{tc and tc.get("tables")}')
    sh(f'bin/nodetool -h 127.0.0.1 -p {JMXPORT} drain', timeout=3600)
    stop_node()
    collect()
    note('commitlog_after_drain', sh(f'ls -la {RD}/commitlog', check=False, quiet=True)[1])
    tdirs = len([d for d in os.listdir(f'{RD}/data/ks')]) if os.path.isdir(f'{RD}/data/ks') else 0
    sst = sh(f'find {RD}/data/ks -name "*-Data.db" | wc -l', check=False, quiet=True)[1].strip()
    note('template_check', {'ks_table_dirs': tdirs, 'ks_sstables': sst})
    dst = f'{W}/tmpl/{out_t}'
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(dst)
    for d in ('data', 'commitlog', 'hints', 'saved_caches', 'cdc_raw'):
        sh(f'cp -a {RD}/{d} {dst}/{d}', quiet=True, timeout=3600)
    shutil.copy(RD + '/conf/cassandra.yaml', dst + '/cassandra.yaml')
    note('template', dst)
    finish()


def wait_death(limit):
    t0 = time.time()
    while time.time() - t0 < limit:
        if pid_of() is None:
            return True
        time.sleep(1)
    return pid_of() is None


def mode_life(arm, tmpl, M, nwrite=None):
    alloc = ARM_ALLOC[arm]
    pid, cg = start(alloc, tmpl)
    readback(alloc)
    tc = client('tablecount', quiet=True)
    note('tablecount', tc)
    if not tc or tc.get('tables') != M:
        fail(f'table count {tc} != {M}')
    replay = sh(f"grep -E 'Replaying|replayed|No commitlog files' {RD}/logs/system.log | head -5", check=False, quiet=True)[1]
    note('commitlog_replay_lines', replay)
    time.sleep(20)
    start_samplers(pid, cg)
    time.sleep(10)
    l0 = hist2(pid, 's0')
    note('L0', l0)
    # A11: the stage-2 gate (case §2.4) on this lifetime's own L0 (DESIGN.md §4); a measured lifetime fails if it does not hold
    l0m = (l0.get('total') or 0) / (1 << 20)
    gate = {'L0_MiB': round(l0m, 1), 'test_ok': l0m + (M - 1) >= 1.10 * HEAP_MIB, 'control_ok': 0 < l0m <= 0.60 * HEAP_MIB}
    note('gate', gate)
    if nwrite is None and not (gate['test_ok'] and gate['control_ok']):
        fail('gate fails at s0')
    time.sleep(10)
    note('flush_lines_before', len(flush_lines()))
    n = nwrite if nwrite else M - 1                     # instcheck only: fewer rows (not a reading)
    limit_s = int(round(900 * M / 2500))                # A11: stage-2 15-min workload cap x M/2,500
    note('caps', {'rows': n, 'workload_limit_s': limit_s, 'stall_wait_s': STALL_WAIT_S, 'dump_wait_s': DUMP_WAIT_S, 'serve_s': SERVE_S})
    cenv = {'C6_LIMIT_S': str(limit_s)}
    if arm == 'T':
        r = client('spread', 1, n, 100, 8, LOGS, timeout=limit_s + 1200, extra_env=cenv)
    else:
        r = client('fill', 't0', 1, n, 100, 8, LOGS, timeout=limit_s + 1200, extra_env=cenv)
    note('client', r)
    fl = flush_lines()
    note('flush_lines_ks', fl[:20])
    alive = pid_of() is not None
    if alive and r and (r.get('stopped') != 'end' or r.get('unacked_at_end')):
        log(f'client stopped ({r.get("stopped")}, unacked {r.get("unacked_at_end")}) with the node alive: wait <= {STALL_WAIT_S} s for an OOM')
        note('stall_wait', {'start_ms': int(time.time() * 1000)})
        alive = not wait_death(STALL_WAIT_S)
        note('stall_wait_end', {'end_ms': int(time.time() * 1000), 'alive': alive})
        if alive:
            # stage-2 rule: classify (GC log), one histogram if the JVM answers within 120 s, then stop the node
            h = hist(pid, 'stall', timeout=120)
            note('stall_hist', h)
            stop_samplers()
            stop_node('KILL')
            collect()
            note('stall_end', 'node killed after the stall wait (no OOM)')
            finish()
            return
    if not alive:
        # OOM path: shipped HeapDumpOnOutOfMemoryError then kill -9 %p
        wait_death(DUMP_WAIT_S)
        stop_samplers()
        out = readf(RD + '/stdout.txt') or ''
        oom_lines = [l for l in out.splitlines() if 'OutOfMemoryError' in l or 'Dumping heap' in l or 'Heap dump file' in l
                     or 'kill -9' in l or 'Killed' in l or 'VM limit' in l]
        dumps = [f for f in os.listdir(RD + '/dump') if f.endswith('.hprof')]
        dinfo = []
        for d in dumps:
            p = f'{RD}/dump/{d}'
            birth = sh(f'stat -c "%W %Y %s" {p}', check=False, quiet=True)[1].split()
            dinfo.append({'file': d, 'birth_s': birth[0], 'mtime_s': birth[1], 'bytes': birth[2]})
        note('oom', {'stdout_lines': oom_lines[:20], 'dumps': dinfo, 'exit': NODE['popen'].poll()})
        collect()
        for d in dumps:
            scan_dump(f'{RD}/dump/{d}', 'oom')
            os.remove(f'{RD}/dump/{d}')
        finish()
        return
    # surviving lifetime
    time.sleep(10)
    note('U_end', hist2(pid, 'end'))
    if label.endswith('-1'):
        rc, _ = sh(f'jcmd {pid} GC.heap_dump {RD}/dump/end.hprof', check=False, timeout=3600)
        stop_samplers()
        stop_node()
        collect()
        scan_dump(f'{RD}/dump/end.hprof', 'end')
        try:
            os.remove(f'{RD}/dump/end.hprof')
        except OSError:
            pass
    else:
        stop_samplers()
        stop_node()
        collect()
    finish()


try:
    sh(f'mkdir -p {W}/jmxcls && javac -d {W}/jmxcls {HARNESS}/Jmx.java', cwd='/', quiet=True)
    if mode == 'down':
        stop_node()
        note('down', daemons() or 'none')
    elif mode == 'buildfinish':
        mode_buildfinish(args[2])
    elif mode == 'build':
        mode_build(args[2], int(args[3]), int(args[4]), args[5], int(args[6]))
    else:
        mode_life(args[2], args[3], int(args[4]), int(args[5]) if len(args) > 5 else None)
    note('DONE', True)
except SystemExit:
    raise
except Exception as e:
    fail(f'exception {e!r}')
