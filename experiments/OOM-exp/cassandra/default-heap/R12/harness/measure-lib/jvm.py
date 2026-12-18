#!/usr/bin/env python3
"""measure-lib: shared JVM measurement helpers for stage-4 and phase-2 harnesses (Cassandra, Hadoop, HBase).

Run ON THE NODE that hosts the measured JVM (the repo is NFS-mounted there). Standard library only; Python 3.6+.
Import it (sys.path.insert(0, '<repo>/experiments/measure-lib'); import jvm) or use the CLI; every CLI command
prints one JSON object (or TSV for `poll`). README.md says which lesson each function encodes and how it was
validated (tests/known_answer.sh).

CLI
  jvm.py version                                  sha256 of the library files (record it in the results file)
  jvm.py pids <regex> [--cwd DIR]                 java pids whose command line matches (ps|awk form, never pgrep -f)
  jvm.py live-heap <pid> [--classes A,B] [--top N] [--no-finalize]
  jvm.py nmt <pid>                                NMT summary by category (bytes); null if NMT is off
  jvm.py direct <pid>                             BufferPool direct/mapped (JMX) + NMT Internal/Other
  jvm.py proc <pid>                               /proc status (RssAnon, VmRSS, VmHWM, VmSwap) + cgroup v2 memory
  jvm.py snapshot <pid> [--classes ...]           live-heap + direct + proc in one object, with a timestamp
  jvm.py jmx <pid> <objectName> <attr>...         one uncached read by attach (no JMX port needed)
  jvm.py poll <pid> <ms> <seconds> <obj#attr>...  time series by attach (TSV on stdout)
  jvm.py http-jmx <url> [<qry>]                   Hadoop/HBase /jmx servlet read (values may be up to 10 s old)
  jvm.py wait-port <host> <port> [--timeout S]
  jvm.py wait-http <url> [--timeout S]
  jvm.py wait-log <file> <regex> [--timeout S] [--from-end]
  jvm.py wait-exit <pid> [--timeout S]            waits for the JVM process itself (not its pid file)
  jvm.py ready <system> <role> [--host H] [--timeout S]   system adapters in systems.json
  jvm.py leftovers [--ports P,P] [--ignore REGEX] exit 1 if any java/helper process of this user or a listed port is left
"""
import argparse, hashlib, json, os, pwd, re, socket, subprocess, sys, time, urllib.request

LIB = os.path.dirname(os.path.abspath(__file__))
FILES = ('jvm.py', 'JmxAttach.java', 'systems.json')


# ---------------------------------------------------------------- basics
def version():
    h = {}
    for f in FILES:
        p = os.path.join(LIB, f)
        h[f] = hashlib.sha256(open(p, 'rb').read()).hexdigest() if os.path.exists(p) else None
    return h


def _run(argv, timeout=600, check=True):
    r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError('%s failed (%d): %s' % (' '.join(argv[:4]), r.returncode, (r.stderr or r.stdout)[-500:]))
    return r.stdout


def java_home(pid):
    """JDK home of a running JVM, from /proc/<pid>/exe (the jcmd on PATH may be another JDK: lesson HBase o1)."""
    exe = os.path.realpath('/proc/%d/exe' % int(pid))
    home = os.path.dirname(os.path.dirname(exe))
    if os.path.basename(home) == 'jre':
        home = os.path.dirname(home)
    return home


def owner(pid):
    return pwd.getpwuid(os.stat('/proc/%d' % int(pid)).st_uid).pw_name


def _as_owner(pid, argv):
    """Attach tools must run as the JVM's user (a NameNode under `sudo systemd-run --scope` may be root)."""
    o = owner(pid)
    return argv if o == pwd.getpwuid(os.getuid()).pw_name else ['sudo', '-n', '-u', o] + argv


def _jcmd_tool(pid):
    tool = os.path.join(java_home(pid), 'bin', 'jcmd')
    if not os.path.exists(tool):
        raise RuntimeError('%s has no jcmd (a JRE, not a JDK): install the matching -jdk-headless package; a jcmd of '
                           'another major version cannot attach' % java_home(pid))
    return tool


def jcmd(pid, *args, timeout=600):
    tool = _jcmd_tool(pid)
    out = _run(_as_owner(pid, [tool, str(pid)] + list(args)), timeout=timeout)
    if re.search(r'(?m)^(Could not|Command executed by .* failed|Exception)', out):
        raise RuntimeError('jcmd %s: %s' % (' '.join(args), out[-500:]))
    return out


def pids(regex, cwd=None):
    """Java pids whose args match regex. ps|awk-style listing in Python, so the checking shell never matches itself."""
    me = {os.getpid(), os.getppid()}
    out = _run(['ps', '-eo', 'pid=,comm=,args='])
    res = []
    for line in out.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) < 3 or int(parts[0]) in me or parts[1] != 'java':
            continue
        if re.search(regex, parts[2]):
            if cwd and os.path.realpath('/proc/%s/cwd' % parts[0]) != os.path.realpath(cwd):
                continue
            res.append(int(parts[0]))
    return res


# ---------------------------------------------------------------- heap
_HIST_ROW = re.compile(r'^\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)')
_HIST_TOTAL = re.compile(r'^Total\s+(\d+)\s+(\d+)')


def parse_histogram(text):
    """Parse `jcmd GC.class_histogram` (JDK 8 and 11 formats). Returns (total_instances, total_bytes, {class: (n, b)})."""
    classes, tot = {}, None
    for line in text.splitlines():
        m = _HIST_ROW.match(line)
        if m:
            n, b, c = int(m.group(1)), int(m.group(2)), m.group(3)
            pn, pb = classes.get(c, (0, 0))
            classes[c] = (pn + n, pb + b)
            continue
        m = _HIST_TOTAL.match(line.strip())
        if m:
            tot = (int(m.group(1)), int(m.group(2)))
    if tot is None:
        raise ValueError('no Total line in histogram (was it cut with head?)')
    return tot[0], tot[1], classes


def live_heap(pid, classes=(), top=0, finalize=True):
    """Live (reachable) heap after a full GC, TLAB-free: the class-histogram Total.

    finalize=True first runs GC.run + GC.run_finalization so objects pending finalization are not counted
    (lesson HBase o3: +7.2 MB in a baseline). The histogram itself forces the full GC that defines "live".
    """
    t0 = time.time()
    if finalize:
        jcmd(pid, 'GC.run')
        jcmd(pid, 'GC.run_finalization')
    text = jcmd(pid, 'GC.class_histogram')
    n, b, cl = parse_histogram(text)
    res = {'pid': int(pid), 'epoch': round(t0, 3), 'seconds': round(time.time() - t0, 3),
           'live_bytes': b, 'live_instances': n, 'method': 'jcmd GC.class_histogram Total (live, after full GC)'}
    if classes:
        res['classes'] = {c: {'instances': cl.get(c, (0, 0))[0], 'bytes': cl.get(c, (0, 0))[1]} for c in classes}
    if top:
        res['top'] = [{'class': c, 'instances': v[0], 'bytes': v[1]}
                      for c, v in sorted(cl.items(), key=lambda kv: -kv[1][1])[:top]]
    return res


# ---------------------------------------------------------------- native / direct
_NMT_ROW = re.compile(r'^-\s+(.+?)\s+\(reserved=(\d+)KB, committed=(\d+)KB\)')
_NMT_TOTAL = re.compile(r'^Total: reserved=(\d+)KB, committed=(\d+)KB')


def nmt(pid):
    """NMT summary in bytes by category, or None when the JVM runs without -XX:NativeMemoryTracking=summary|detail.

    Netty's no-cleaner direct buffers (shaded in HBase/Hadoop/Cassandra) use Unsafe.allocateMemory: they show in NMT
    "Internal" on JDK 8 and "Other" on JDK 11, NOT in the BufferPool MBean (lesson HBase o2/o41).
    """
    out = _run(_as_owner(pid, [_jcmd_tool(pid), str(pid), 'VM.native_memory', 'summary']), check=False)
    if 'not enabled' in out.lower() or 'native memory tracking' not in out.lower():
        return None
    res = {}
    for line in out.splitlines():
        line = line.strip()
        m = _NMT_TOTAL.match(line)
        if m:
            res['Total'] = {'reserved': int(m.group(1)) * 1024, 'committed': int(m.group(2)) * 1024}
        m = _NMT_ROW.match(line)
        if m:
            res[m.group(1).strip()] = {'reserved': int(m.group(2)) * 1024, 'committed': int(m.group(3)) * 1024}
    return res or None


def _helper_cmd(pid):
    """Compile JmxAttach once per JDK (into ~/.cache/measure-lib/<jdk>) and return the java command to run it."""
    home = java_home(pid)
    tag = os.path.basename(home.rstrip('/'))
    out = os.path.join(os.path.expanduser('~'), '.cache', 'measure-lib', tag)
    src = os.path.join(LIB, 'JmxAttach.java')
    cls = os.path.join(out, 'JmxAttach.class')
    tools = os.path.join(home, 'lib', 'tools.jar')
    cp = out + (':' + tools if os.path.exists(tools) else '')
    javac = os.path.join(home, 'bin', 'javac')
    ccp = cp
    if not os.path.exists(javac):
        # a JRE target (e.g. pc85's JDK 11): compile with JDK 8 (class file 52 runs on 11; jdk.attach is in the image)
        jdk8 = '/usr/lib/jvm/java-8-openjdk-amd64'
        javac, ccp = os.path.join(jdk8, 'bin', 'javac'), out + ':' + os.path.join(jdk8, 'lib', 'tools.jar')
    stamp = os.path.join(out, 'src.sha256')
    want = hashlib.sha256(open(src, 'rb').read()).hexdigest()
    if not (os.path.exists(cls) and os.path.exists(stamp) and open(stamp).read() == want):
        os.makedirs(out, exist_ok=True)
        _run([javac, '-nowarn', '-cp', ccp, '-d', out, src])
        open(stamp, 'w').write(want)
        # the owner of the target JVM must be able to read the class when we run under sudo -u
        os.chmod(out, 0o755)
    return _as_owner(pid, [os.path.join(home, 'bin', 'java'), '-cp', cp, 'JmxAttach', str(pid)])


def jmx(pid, object_name, *attrs):
    out = _run(_helper_cmd(pid) + ['get', object_name] + list(attrs), timeout=120)
    res = {}
    for line in out.splitlines():
        k, _, v = line.partition('\t')
        try:
            v = int(v)
        except ValueError:
            pass
        res[k] = v
    return res


def poll(pid, interval_ms, seconds, specs, out=sys.stdout):
    """Sample MBean attributes every interval_ms for seconds (stops when the JVM exits). Writes TSV to out.

    Hadoop/HBase metrics2 sources refresh their JMX values only every ~10 s and some histograms reset at each
    snapshot (lessons HBase o10-o12, o40): sample at 1 s and take the max over the window, or use a monotone counter.
    """
    p = subprocess.Popen(_helper_cmd(pid) + ['poll', str(interval_ms), str(seconds)] + list(specs),
                         stdout=subprocess.PIPE, universal_newlines=True)
    for line in p.stdout:
        out.write(line)
        out.flush()
    return p.wait()


def direct(pid):
    res = {'pid': int(pid)}
    for name in ('direct', 'mapped'):
        try:
            res['bufferpool_' + name] = jmx(pid, 'java.nio:type=BufferPool,name=' + name,
                                            'MemoryUsed', 'TotalCapacity', 'Count')
        except Exception as e:  # noqa: BLE001 - reported, not fatal
            res['bufferpool_' + name] = {'error': str(e)[-200:]}
    n = nmt(pid)
    if n is None:
        res['nmt'] = None
        res['note'] = 'NMT off: Unsafe/Netty no-cleaner direct memory is not visible; start the JVM with -XX:NativeMemoryTracking=summary'
    else:
        res['nmt'] = {k: n[k] for k in ('Internal', 'Other', 'Java Heap', 'Total') if k in n}
    return res


def proc(pid):
    """/proc/<pid>/status memory lines in bytes, and the process's cgroup v2 memory files when readable.

    Read RssAnon, not VmRSS (lesson Cassandra stage 4); cgroup memory.current includes page cache and
    file_mapped (lesson R10), so record it beside RssAnon for container budgets.
    """
    res = {'pid': int(pid)}
    for line in open('/proc/%d/status' % int(pid)):
        k, _, v = line.partition(':')
        if k in ('VmRSS', 'VmHWM', 'RssAnon', 'RssFile', 'RssShmem', 'VmSwap'):
            res[k] = int(v.split()[0]) * 1024
    try:
        cg = [l.strip().split('::', 1)[1] for l in open('/proc/%d/cgroup' % int(pid)) if l.startswith('0::')][0]
        base = '/sys/fs/cgroup' + cg
        c = {'path': cg}
        for f in ('memory.current', 'memory.peak', 'memory.max', 'memory.swap.current'):
            p = os.path.join(base, f)
            if os.path.exists(p):
                v = open(p).read().strip()
                c[f] = int(v) if v.isdigit() else v
        p = os.path.join(base, 'memory.events')
        if os.path.exists(p):
            c['memory.events'] = dict((l.split()[0], int(l.split()[1])) for l in open(p))
        res['cgroup'] = c
    except (IndexError, OSError):
        pass
    return res


def snapshot(pid, classes=()):
    return {'epoch': round(time.time(), 3), 'heap': live_heap(pid, classes=classes), 'direct': direct(pid),
            'proc': proc(pid)}


def http_jmx(url, qry=None):
    if qry:
        url += ('&' if '?' in url else '?') + 'qry=' + qry
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode())


# ---------------------------------------------------------------- waits
def _wait(pred, timeout, step=0.5):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if pred():
            return round(time.time() - t0, 2)
        time.sleep(step)
    raise TimeoutError('not ready after %ss' % timeout)


def wait_port(host, port, timeout=300):
    def ok():
        try:
            socket.create_connection((host, int(port)), timeout=2).close()
            return True
        except OSError:
            return False
    return _wait(ok, timeout)


def wait_http(url, timeout=300):
    def ok():
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                return r.status == 200
        except Exception:  # noqa: BLE001
            return False
    return _wait(ok, timeout)


def wait_log(path, regex, timeout=300, from_end=False):
    start = os.path.getsize(path) if (from_end and os.path.exists(path)) else 0
    rx = re.compile(regex)

    def ok():
        if not os.path.exists(path):
            return False
        with open(path, errors='replace') as f:
            f.seek(start)
            return any(rx.search(l) for l in f)
    return _wait(ok, timeout)


def wait_exit(pid, timeout=300):
    """Wait for the JVM process itself; stop scripts remove pid files before the JVM exits (lesson HBase o5/o6)."""
    def gone():
        try:  # a JVM that is the caller's own unreaped child stays a zombie ('Z') until waited for
            return open('/proc/%d/stat' % int(pid)).read().rsplit(')', 1)[1].split()[0] in ('Z', 'X')
        except OSError:
            return True
    return _wait(gone, timeout)


def ready(system, role, host=None, timeout=300):
    """Wait for a role's shipped ports (and HTTP check). host=None tries the node's FQDN and localhost and accepts
    either: HBase binds its RPC/info ports to the host address, not localhost (lesson HBase o48, measure-lib pc89)."""
    spec = json.load(open(os.path.join(LIB, 'systems.json')))[system]['roles'][role]
    hosts = [host] if host else [socket.getfqdn(), 'localhost']
    t = {'host': None}

    def port_on_any(p):
        for h in hosts:
            try:
                socket.create_connection((h, int(p)), timeout=2).close()
                t['host'] = t['host'] or h
                return True
            except OSError:
                pass
        return False
    for p in spec.get('ports', []):
        t['port %d' % p] = _wait(lambda: port_on_any(p), timeout)
    if spec.get('http'):
        h = t['host'] or hosts[0]
        t['http'] = wait_http(spec['http'].replace('{host}', h), timeout)
    return t


# ---------------------------------------------------------------- leftovers
# Session plumbing only. Shells are NOT skipped: a detached driver (nohup batch.sh, a sleep loop) is a leftover.
_SYSTEM_PROCS = re.compile(r'^(systemd|\(sd-pam\)|sd-pam|sshd)$')


def leftovers(ports=(), ignore=None, user=None):
    """Processes of this user that a run may have left (java, tail -f, sleep/ssh/rsync loops, monitors), plus listening
    ports from `ports`. Excludes this process and its ancestors."""
    user = user or pwd.getpwuid(os.getuid()).pw_name
    anc, p = set(), os.getpid()
    while p > 1:
        anc.add(p)
        try:
            p = int(open('/proc/%d/stat' % p).read().rsplit(')', 1)[1].split()[1])
        except OSError:
            break
    out = _run(['ps', '-u', user, '-o', 'pid=,ppid=,etime=,comm=,args='])
    procs = []
    for line in out.splitlines():
        parts = line.strip().split(None, 4)
        if len(parts) < 5 or int(parts[0]) in anc or (int(parts[1]) == os.getpid() and parts[3] == 'ps'):
            continue
        pid, _ppid, et, comm, args = parts
        if _SYSTEM_PROCS.match(comm):
            continue
        if ignore and re.search(ignore, args):
            continue
        procs.append({'pid': int(pid), 'etime': et, 'comm': comm, 'args': args[:200]})
    listening = []
    if ports:
        ss = _run(['ss', '-ltnH'], check=False)
        for line in ss.splitlines():
            cols = line.split()
            if len(cols) >= 4:
                port = cols[3].rsplit(':', 1)[-1]
                if port.isdigit() and int(port) in set(int(x) for x in ports):
                    listening.append(int(port))
    return {'user': user, 'processes': procs, 'listening': sorted(set(listening)),
            'clean': not procs and not listening}


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    sp.add_parser('version')
    a = sp.add_parser('pids'); a.add_argument('regex'); a.add_argument('--cwd')
    a = sp.add_parser('live-heap'); a.add_argument('pid', type=int); a.add_argument('--classes', default='')
    a.add_argument('--top', type=int, default=0); a.add_argument('--no-finalize', action='store_true')
    for c in ('nmt', 'direct', 'proc'):
        a = sp.add_parser(c); a.add_argument('pid', type=int)
    a = sp.add_parser('snapshot'); a.add_argument('pid', type=int); a.add_argument('--classes', default='')
    a = sp.add_parser('jmx'); a.add_argument('pid', type=int); a.add_argument('object'); a.add_argument('attrs', nargs='+')
    a = sp.add_parser('poll'); a.add_argument('pid', type=int); a.add_argument('ms', type=int)
    a.add_argument('seconds', type=int); a.add_argument('specs', nargs='+')
    a = sp.add_parser('http-jmx'); a.add_argument('url'); a.add_argument('qry', nargs='?')
    a = sp.add_parser('wait-port'); a.add_argument('host'); a.add_argument('port', type=int); a.add_argument('--timeout', type=float, default=300)
    a = sp.add_parser('wait-http'); a.add_argument('url'); a.add_argument('--timeout', type=float, default=300)
    a = sp.add_parser('wait-log'); a.add_argument('file'); a.add_argument('regex'); a.add_argument('--timeout', type=float, default=300)
    a.add_argument('--from-end', action='store_true')
    a = sp.add_parser('wait-exit'); a.add_argument('pid', type=int); a.add_argument('--timeout', type=float, default=300)
    a = sp.add_parser('ready'); a.add_argument('system'); a.add_argument('role'); a.add_argument('--host', default=None)
    a.add_argument('--timeout', type=float, default=300)
    a = sp.add_parser('leftovers'); a.add_argument('--ports', default=''); a.add_argument('--ignore')
    o = ap.parse_args(argv)
    cl = tuple(c for c in getattr(o, 'classes', '').split(',') if c)
    try:
        if o.cmd == 'version': r = version()
        elif o.cmd == 'pids': r = pids(o.regex, o.cwd)
        elif o.cmd == 'live-heap': r = live_heap(o.pid, cl, o.top, not o.no_finalize)
        elif o.cmd == 'nmt': r = nmt(o.pid)
        elif o.cmd == 'direct': r = direct(o.pid)
        elif o.cmd == 'proc': r = proc(o.pid)
        elif o.cmd == 'snapshot': r = snapshot(o.pid, cl)
        elif o.cmd == 'jmx': r = jmx(o.pid, o.object, *o.attrs)
        elif o.cmd == 'poll': return poll(o.pid, o.ms, o.seconds, o.specs)
        elif o.cmd == 'http-jmx': r = http_jmx(o.url, o.qry)
        elif o.cmd == 'wait-port': r = {'seconds': wait_port(o.host, o.port, o.timeout)}
        elif o.cmd == 'wait-http': r = {'seconds': wait_http(o.url, o.timeout)}
        elif o.cmd == 'wait-log': r = {'seconds': wait_log(o.file, o.regex, o.timeout, o.from_end)}
        elif o.cmd == 'wait-exit': r = {'seconds': wait_exit(o.pid, o.timeout)}
        elif o.cmd == 'ready': r = ready(o.system, o.role, o.host, o.timeout)
        elif o.cmd == 'leftovers':
            r = leftovers(tuple(int(p) for p in o.ports.split(',') if p), o.ignore)
            print(json.dumps(r, indent=1))
            return 0 if r['clean'] else 1
    except TimeoutError as e:
        print(json.dumps({'error': str(e)})); return 3
    print(json.dumps(r, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
