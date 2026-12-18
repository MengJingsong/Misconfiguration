#!/usr/bin/env python3
"""A11 B10-r2 default heap (2026-12-17 rerun): client-side helper, run on the client node pc85 (one client IP, 10.10.1.2,
over the 10 GbE LAN to pc89 = 10.10.1.3). Called by b10d-run.py. The client JVM command is stage 2's flood() unchanged
except --host 10.10.1.3 (stage 2: 127.0.0.1, clients on the victim host).

  clients.py warmup <run>                      stage 2 step 3: N=1, W=8, value 125,000, 10 s (foreground, <= 200 s)
  clients.py start <run> <N> <per_jvm> <seconds> [--throw]   start ceil(N/per_jvm) JVMs (setsid), return
  clients.py t0 <run>                          min 'start ms=' over flood-*.out, or 'none'
  clients.py alive <run>                       number of this run's client JVMs still running
  clients.py any                               number of NativeFlood JVMs of any run (java argv[0]; not pgrep -f)
  clients.py kill <run>                        SIGKILL every client JVM of the run; report leftovers
  clients.py rss <run>                         background samplers: RSS of the run's client JVMs every 5 s;
                                               client host memory + NIC tx/rx every 2 s (host-client.csv)
"""
import glob, json, os, re, signal, subprocess, sys, time

BASE = '/mydata/jingsong-oom/a11-B10-r2'
C = BASE + '/cassandra'
HARNESS = BASE + '/harness'
CLASSES = BASE + '/classes'
HOST = '10.10.1.3'   # pc89 over the LAN (B10-r2, DESIGN §3); stage 2: 127.0.0.1
VALUE = 125000
FLOOD_CP = f'{CLASSES}:{C}/build/classes/main:{C}/build/lib/jars/*'


def logs(run):
    d = f'{BASE}/logs/{run}/client'
    os.makedirs(d, exist_ok=True)
    return d


def client_jvm_opts():
    return ' '.join(l.strip() for l in open(C + '/conf/jvm11-clients.options') if l.strip().startswith('-'))


def cmd(conns, window, seconds, throw):
    args = (f'--host {HOST} --port 9042 --connections {conns} --window {window} --value-bytes {VALUE} '
            f'--seconds {seconds} --throw {"true" if throw else "false"} --retry-ms 100')
    return (f'exec java -Xmx4g -XX:MaxDirectMemorySize=8g -Dio.netty.eventLoopThreads=2 {client_jvm_opts()} '
            f'-Dlogback.configurationFile={HARNESS}/flood-logback.xml '
            f'-cp "{FLOOD_CP}" org.apache.cassandra.transport.NativeFlood {args}')


def jvm_pids(run):
    out = []
    for p in os.listdir('/proc'):
        if not p.isdigit():
            continue
        try:
            cl = open(f'/proc/{p}/cmdline').read().split('\0')
            env = open(f'/proc/{p}/environ').read()
        except OSError:
            continue
        if cl and cl[0].endswith('java') and 'org.apache.cassandra.transport.NativeFlood' in cl and \
                f'B10_RUN={run}\0' in env:
            out.append(int(p))
    return out


def all_flood_pids():
    out = []
    for p in os.listdir('/proc'):
        if p.isdigit():
            try:
                cl = open(f'/proc/{p}/cmdline').read().split('\0')
            except OSError:
                continue
            if cl and cl[0].endswith('java') and 'org.apache.cassandra.transport.NativeFlood' in cl:
                out.append(int(p))
    return out


def warmup(run):
    L = logs(run)
    env = dict(os.environ, B10_RUN=run)
    p = subprocess.Popen(cmd(1, 8, 10, False), shell=True, cwd=C, env=env, stdout=open(L + '/flood-warmup.out', 'w'),
                         stderr=subprocess.STDOUT, start_new_session=True)
    try:
        p.wait(timeout=200)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
    print('WARMUP rc', p.returncode)


def start(run, n, per_jvm, seconds, throw):
    L = logs(run)
    env = dict(os.environ, B10_RUN=run)
    left, j, specs = n, 0, []
    while left > 0:
        k = min(per_jvm, left)
        c = cmd(k, 1024, seconds, throw)
        open(f'{L}/flood-{j}.cmd', 'w').write(c + '\n')
        subprocess.run(f'setsid nohup bash -c \'{c}\' > {L}/flood-{j}.out 2>&1 < /dev/null &', shell=True, cwd=C,
                       env=env)
        specs.append(k)
        left -= k; j += 1
    json.dump({'jvms': len(specs), 'conns': specs, 'N': n, 'seconds': seconds, 'throw': throw,
               'start_ms': int(time.time() * 1000)}, open(L + '/clients.json', 'w'))
    print('STARTED', len(specs), specs)


def t0(run):
    L = logs(run)
    t = None
    for f in glob.glob(L + '/flood-[0-9]*.out'):
        for l in open(f, errors='replace'):
            m = re.match(r'^start ms=(\d+)', l)
            if m:
                t = int(m.group(1)) if t is None else min(t, int(m.group(1)))
    print(t if t is not None else 'none')


def alive(run):
    print(len(jvm_pids(run)))


def kill(run):
    for p in jvm_pids(run):
        try:
            os.killpg(os.getpgid(p), signal.SIGKILL)
        except Exception:
            try:
                os.kill(p, signal.SIGKILL)
            except Exception:
                pass
    time.sleep(2)
    subprocess.run(f"pkill -u $USER -f '{logs(run)}/rss.sh'", shell=True)
    subprocess.run(f"pkill -u $USER -f 'hostmon.sh {logs(run)}/host-client.csv'", shell=True)
    print('KILLED leftover_run_jvms', len(jvm_pids(run)), 'any_NativeFlood', len(all_flood_pids()))


RSS = r'''
L=%(L)s
echo ms,jvms,rss_kib_sum,rss_kib_max > $L/client-rss.csv
while [ ! -e $L/stop-rss ]; do
  s=0; m=0; n=0
  for p in $(pgrep -u $USER -f 'org.apache.cassandra.transport.NativeFlood'); do
    if tr '\0' '\n' < /proc/$p/environ 2>/dev/null | grep -qx "B10_RUN=%(run)s"; then
      r=$(awk '/^VmRSS/{print $2}' /proc/$p/status 2>/dev/null); r=${r:-0}; s=$((s+r)); n=$((n+1)); [ $r -gt $m ] && m=$r
    fi
  done
  echo "$(date +%%s%%3N),$n,$s,$m" >> $L/client-rss.csv
  sleep 5
done
'''


def rss(run):
    L = logs(run)
    open(L + '/rss.sh', 'w').write(RSS % dict(L=L, run=run))
    subprocess.run(f'setsid nohup bash {L}/rss.sh > /dev/null 2>&1 < /dev/null &', shell=True)
    subprocess.run(f'setsid nohup bash {HARNESS}/hostmon.sh {L}/host-client.csv {L}/stop-rss enp4s0f0np0 > /dev/null 2>&1 '
                   f'< /dev/null &', shell=True)
    print('RSS and host samplers started')


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'warmup':
        warmup(a[1])
    elif a[0] == 'start':
        start(a[1], int(a[2]), int(a[3]), int(a[4]), '--throw' in a)
    elif a[0] == 't0':
        t0(a[1])
    elif a[0] == 'alive':
        alive(a[1])
    elif a[0] == 'any':
        print(len(all_flood_pids()))
    elif a[0] == 'kill':
        open(logs(a[1]) + '/stop-rss', 'w').close()
        kill(a[1])
    elif a[0] == 'rss':
        rss(a[1])
    else:
        sys.exit('unknown ' + a[0])
