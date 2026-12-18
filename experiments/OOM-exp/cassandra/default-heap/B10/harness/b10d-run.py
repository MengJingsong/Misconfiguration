#!/usr/bin/env python3
"""A11 B10-r2 default heap (2026-12-17 rerun): one clean-start node lifetime, coordinated from the session host
(node0 of the same CloudLab experiment). Victim node.py on pc89; client JVMs clients.py on pc85 (10.10.1.2), which reach
pc89 (10.10.1.3) over the 10 GbE LAN. Steps are stage 2's b10-run.py steps 1-10 (case §2.5). Changes from stage 2
(DESIGN.md §2-§3): budget (cassandra-env.sh resolves it), clients on pc85 over the LAN, N scaled by the frozen formula,
load cap 1,200 s, histograms every 30 s from t = 20 s (stage 2's H >= 4 GiB cadence) with overdue marks skipped, heap
dump on /mydata analysed then deleted, GC-log archive and host samplers on both nodes. Reused from the first attempt
(~/a11-runs/B10/harness/b10d-run.py) with the client host, paths and the second session holder changed.

usage:
  b10d-run.py dataset <R>
  b10d-run.py run <run-id> <arm> <N> <R> [--seconds S] [--per-jvm 10] [--calib]
Writes the coordinator log to ~/a11-runs/B10-r2/run/<run-id>/coord.log (and a copy on pc89 at the end).
"""
import json, os, subprocess, sys, time

V, CL = 'pc89', 'pc85'   # victim, client node (B10-r2)
RPC = '10.10.1.3'
BASE = '/mydata/jingsong-oom/a11-B10-r2'
LOCAL = os.path.expanduser('~/a11-runs/B10-r2/run')
M, W, CAP = 125074, 1024, 1 << 20
HEAP = 33285996544
MEMMAX_GIB = 100
LOGF = None
HOLDERS = {}


def hold():
    """Keep one ssh session open on pc89 for the whole node lifetime: pc89 has Linger=no, so systemd-logind stops the
    user manager (and with it the node's --user scope: SIGTERM, shutdown hook) 10 s after the user's last session ends
    (found in IC-1, 2026-12-17 20:43). Restarted if it exits."""
    # B10-r2: one holder on each node (pc85 also has Linger=no; its client JVMs run in setsid shells, but the samplers
    # and any --user unit would be stopped the same way)
    for h in (V, CL):
        p = HOLDERS.get(h)
        if p is None or p.poll() is not None:
            if p is not None:
                log(f'session holder on {h} exited rc={p.returncode}; restarting')
            # remote 'cat' ends when this ssh ends (stdin EOF), so nothing is left on the node
            HOLDERS[h] = subprocess.Popen(['ssh', '-o', 'BatchMode=yes', '-o', 'ServerAliveInterval=15', h,
                                           'cat > /dev/null'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                          stderr=subprocess.DEVNULL)


def unhold():
    for h, p in list(HOLDERS.items()):
        if p.poll() is None:
            try:
                p.stdin.close()
            except Exception:
                pass
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
        del HOLDERS[h]


def log(s):
    line = f'[{time.strftime("%F %T")} {int(time.time() * 1000)}] {s}'
    print(line, flush=True)
    if LOGF:
        LOGF.write(line + '\n'); LOGF.flush()


def ssh(host, cmd, timeout=600, check=False, quiet=False):
    if HOLDERS:
        hold()
    if not quiet:
        log(f'+ [{host}] {cmd}')
    try:
        r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ServerAliveInterval=15', host, cmd],
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        log(f'  TIMEOUT after {timeout} s')
        if check:
            raise
        return 124, ''
    out = (r.stdout or '') + (r.stderr or '')
    if not quiet:
        log('  ' + out.strip()[-1500:].replace('\n', '\n  ') + f'  [rc={r.returncode}]')
    if check and r.returncode != 0:
        raise RuntimeError(f'{host}: {cmd} rc={r.returncode}')
    return r.returncode, out


def node(args, **kw):
    return ssh(V, f'python3 {BASE}/harness/node.py {args}', **kw)


def cli(args, **kw):
    return ssh(CL, f'python3 {BASE}/harness/clients.py {args}', **kw)


def clocks():
    a = time.time() * 1000
    _, o1 = ssh(V, 'date +%s%3N', quiet=True)
    b = time.time() * 1000
    _, o2 = ssh(CL, 'date +%s%3N', quiet=True)
    c = time.time() * 1000
    return {'local_mid_v': (a + b) / 2, 'pc89': int(o1.strip()), 'local_mid_c': (b + c) / 2, 'pc85': int(o2.strip()),
            'pc89_minus_local_ms': int(o1.strip()) - (a + b) / 2, 'pc85_minus_local_ms': int(o2.strip()) - (b + c) / 2}


def gone(run):
    rc, o = ssh(V, f'cat {BASE}/logs/{run}/gone.txt 2>/dev/null', quiet=True, timeout=30)
    if rc == 0 and o.startswith('gone_ms'):
        return int(o.split()[1])
    return None


def fail(run, msg):
    log('FAIL: ' + msg)
    cli(f'kill {run}')
    node(f'stop {run}')
    ssh(V, f'echo "FAIL {msg}" > {BASE}/logs/{run}/DONE')
    unhold()
    sys.exit(1)


def relay_client_logs(run):
    """pc85 -> pc89 (through the session host): client outputs (pc85 logs/<run>/client/) into the victim's
    logs/<run>/client/ (fixed in IC-1: the tar holds <run>/client/, A1 never exercised this path)."""
    cmd = (f"ssh -o BatchMode=yes {CL} 'cd {BASE}/logs && tar cf - {run}' | "
           f"ssh -o BatchMode=yes {V} 'mkdir -p {BASE}/logs/client-{run} && cd {BASE}/logs/client-{run} && tar xf - "
           f"&& rm -rf {BASE}/logs/{run}/client && mv {BASE}/logs/client-{run}/{run}/client {BASE}/logs/{run}/client && "
           f"rmdir {BASE}/logs/client-{run}/{run} && "
           f"rmdir {BASE}/logs/client-{run}'")
    log('+ ' + cmd)
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=600)
    log(f'  relay rc={r.returncode} {r.stderr[-300:]}')


def dataset(R):
    global LOGF
    run = f'dataset-{R}'
    os.makedirs(f'{LOCAL}/{run}', exist_ok=True)
    LOGF = open(f'{LOCAL}/{run}/coord.log', 'a')
    hold()
    node(f'start {run} {MEMMAX_GIB}', check=True)
    rc, o = node(f'ready {run}', timeout=400)
    if rc != 0:
        fail(run, 'node not ready')
    C = f'{BASE}/cassandra'
    ssh(V, f'cd {C} && bin/cqlsh {RPC} 9042 -e "CREATE KEYSPACE ks WITH replication = '
           "{'class':'SimpleStrategy','replication_factor':1}; CREATE TABLE ks.t (pk int, ck int, v blob, "
           'PRIMARY KEY (pk, ck));"', timeout=180, check=True)
    ssh(V, f"python3 -c \"import os; f=open('{BASE}/rows-{R}.csv','w'); "
           f"[f.write('0,%d,0x%s\\n' % (i, os.urandom(16).hex())) for i in range({R})]\"", check=True)
    t0 = time.time()
    ssh(V, f"cd {C} && bin/cqlsh {RPC} 9042 --request-timeout=120 -e \"COPY ks.t (pk, ck, v) FROM "
           f"'{BASE}/rows-{R}.csv' WITH MAXBATCHSIZE=50 AND NUMPROCESSES=8\"", timeout=1200)
    log(f'COPY took {time.time() - t0:.0f} s')
    ssh(V, f'cd {C} && bin/nodetool -p 7199 flush ks t', timeout=300, check=True)
    ssh(V, f'cd {C} && bin/cqlsh {RPC} 9042 --request-timeout=120 -e "SELECT count(*) FROM ks.t WHERE pk = 0"',
        timeout=300)
    ssh(V, f'cd {C} && bin/nodetool -p 7199 drain', timeout=300)
    node(f'stop {run}')
    ssh(V, f'rm -rf {BASE}/data.pristine-{R} && cp -a {BASE}/node/data {BASE}/data.pristine-{R} && '
           f'du -sh {BASE}/data.pristine-{R} && rm -f {BASE}/rows-{R}.csv && '
           f'echo OK > {BASE}/logs/{run}/DONE', check=True)
    unhold()


def run(run_id, arm, n, R, seconds, per_jvm, calib):
    global LOGF
    os.makedirs(f'{LOCAL}/{run_id}', exist_ok=True)
    LOGF = open(f'{LOCAL}/{run_id}/coord.log', 'a')
    L = f'{BASE}/logs/{run_id}'
    log(f'run {run_id} arm={arm} heap=default N={n} W={W} M={M} R={R} seconds={seconds} per_jvm={per_jvm} calib={calib}')
    ssh(V, f'mkdir -p {L} && md5sum {BASE}/harness/* > {L}/harness-md5.txt')
    meta = dict(run_id=run_id, arm=arm, N=n, W=W, M=M, R=R, seconds=seconds, per_jvm=per_jvm, calib=calib,
                clocks_start=clocks())
    # step 1: nothing running on either node
    rc, o = node('pids', quiet=True)
    if o.strip():
        fail(run_id, 'a CassandraDaemon already runs on pc89: ' + o.strip())
    rc, o = cli('any', quiet=True)
    if o.strip() != '0':
        fail(run_id, 'NativeFlood already runs on pc85: ' + o.strip())
    # step 2: start, read back
    hold()
    node(f'start {run_id} {MEMMAX_GIB} {BASE}/data.pristine-{R}', check=True)
    rc, o = node(f'ready {run_id}', timeout=400)
    if rc != 0:
        fail(run_id, 'node not ready: ' + o[-300:])
    rb = json.loads(o.strip().splitlines()[-1])
    pid = rb['pid']
    meta['readback'] = rb
    if not rb['budget_ok']:
        fail(run_id, f'budget readback {rb["MaxHeapSize"]} / {rb["MaxDirectMemorySize"]} / G1 {rb["UseG1GC"]}')
    if not rb['yaml_check'].startswith('yaml ok'):
        fail(run_id, 'yaml check: ' + rb['yaml_check'])
    # calibration (c): idle cqlsh timing, as stage 2 (before the warm-up); measure-lib check (B19: refuses a JRE target)
    if calib:
        ssh(V, f'timeout 120 python3 /proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py '
               f'direct {pid} > {L}/jvmpy-direct.txt 2>&1; echo rc=$?; tail -3 {L}/jvmpy-direct.txt', timeout=180)
        C = f'{BASE}/cassandra'
        for tag, q in (('base', 'SELECT now() FROM system.local'),
                       ('q1', 'SELECT pk FROM ks.t WHERE pk = 0 AND v = 0x00 ALLOW FILTERING'),
                       ('q2', 'SELECT pk FROM ks.t WHERE pk = 0 AND v = 0x00 ALLOW FILTERING')):
            ssh(V, f'cd {C} && s=$(date +%s%3N); bin/cqlsh {RPC} 9042 --request-timeout=60 -e "{q}" > /dev/null; '
                   f'e=$(date +%s%3N); echo "CALIB_{tag} $((e-s)) ms" | tee -a {L}/calib-c.txt', timeout=180)
    # step 3: warm-up from the client node, then 20 s idle
    cli(f'warmup {run_id}', timeout=260)
    time.sleep(20)
    # step 4: idle readings
    node(f'histo {run_id} {pid} histo-idle', timeout=200)
    node(f'meters {run_id} {L}/meters-idle.txt', timeout=120)
    # step 5: pollers
    node(f'watch {run_id} {pid}', check=True)
    node(f'jmxpoll {run_id}', check=True)
    cli(f'rss {run_id}')
    # step 6: load
    meta['clocks_load'] = clocks()
    cli(f'start {run_id} {n} {per_jvm} {seconds}', check=True)
    t0 = None
    for _ in range(300):
        rc, o = cli(f't0 {run_id}', quiet=True, timeout=30)
        if o.strip().isdigit():
            t0 = int(o.strip())
            break
        if gone(run_id):
            break
        time.sleep(0.5)
    if t0 is None:
        t0 = int(time.time() * 1000)
        log('WARNING: no client start line; t0 = now (session host clock)')
    log(f't0 = {t0} (pc85 clock)')
    meta['t0'] = t0
    off = meta['clocks_load']['pc85_minus_local_ms']
    t0_local = (t0 - off) / 1000.0     # t0 on the session host clock
    # steps 7-8: histograms every 30 s from t = 20 s (stage 2, H >= 4 GiB); endpoint watch every 1 s
    marks = [20, 40, 60] if calib else list(range(20, seconds + 1, 30))
    skipped = []
    end_local = t0_local + seconds
    death = None
    k = 0
    oom_seen = None
    while True:
        now = time.time()
        g = gone(run_id)
        if oom_seen is None:
            rc, o = ssh(V, f'cat {L}/dump-seen.txt 2>/dev/null', quiet=True, timeout=30)
            if o.startswith('dump_appeared_ms'):
                oom_seen = time.time()
                log('heap dump started (OOM): ' + o.strip() + '; clients killed 30 s later, then wait for the node to go')
                time.sleep(30)
                cli(f'kill {run_id}')
                dl = time.time() + 2400
                while time.time() < dl and not gone(run_id):
                    time.sleep(5)
                g = gone(run_id)
                if not g:
                    log('node not gone 2,400 s after the dump started')
                    break
        if g:
            death = g
            log(f'NODE GONE at t={(g - (t0 - off + meta["clocks_load"]["pc89_minus_local_ms"])) / 1000:.1f} s (pc89 clock {g})')
            break
        if now >= end_local:
            break
        while marks and now > t0_local + marks[0] + 15:      # overdue by > 15 s: skip (DESIGN §5)
            skipped.append(marks.pop(0))
            log(f'histogram mark {skipped[-1]} s skipped (overdue)')
        if marks and now >= t0_local + marks[0]:
            marks.pop(0)
            k += 1
            node(f'histo {run_id} {pid} histo-{k}', timeout=200)
            continue
        time.sleep(1)
    meta['histo_marks_skipped'] = skipped
    # step 9: end
    if death is not None:
        time.sleep(30)
        cli(f'kill {run_id}')
    else:
        dl = time.time() + 150
        while time.time() < dl:
            rc, o = cli(f'alive {run_id}', quiet=True, timeout=30)
            if o.strip() == '0':
                break
            g = gone(run_id)
            if g:
                death = g
                log('NODE GONE during client drain')
                time.sleep(20)
                break
            time.sleep(2)
        cli(f'kill {run_id}')
    rc, o = node('pids', quiet=True)
    if o.strip():
        node(f'meters {run_id} {L}/meters-end.txt', timeout=120)
    meta['clocks_end'] = clocks()
    node(f'stop {run_id}', timeout=300)
    unhold()
    if CL != V:
        relay_client_logs(run_id)
    # V5: the dump (if the shipped HeapDumpOnOutOfMemoryError wrote one) -> hprof-histo.py, then deleted
    node(f'hprof {run_id}', timeout=2700)
    ssh(V, f"cat > {L}/meta.json << 'EOF'\n{json.dumps(meta, indent=1)}\nEOF")
    ssh(V, f'echo OK > {L}/DONE')
    # step 10: analysis (frozen scripts) on pc89, small outputs back here
    ssh(V, f'cd {BASE}/harness && python3 analyze.py {L} > {L}/analyze.out 2>&1; python3 verdict.py run {L}/run.json '
           f'> {L}/verdict.txt 2>&1; tail -5 {L}/analyze.out; cat {L}/verdict.txt', timeout=900)
    ssh(V, f'python3 /proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py leftovers '
           f'--ports 9042,7000,7199 > {L}/leftovers-pc89.txt 2>&1; echo rc=$?; cat {L}/leftovers-pc89.txt | tail -5')
    cli('any')
    ssh(CL, f'python3 /proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py leftovers '
            f'> /tmp/a11-b10r2-leftovers.txt 2>&1; echo rc=$?; cat /tmp/a11-b10r2-leftovers.txt | tail -5; '
            f'rm -f /tmp/a11-b10r2-leftovers.txt')
    subprocess.run(f'scp -q {V}:{L}/run.json {V}:{L}/verdict.txt {V}:{L}/summary.txt {LOCAL}/{run_id}/', shell=True)
    log('DONE')


if __name__ == '__main__':
    a = sys.argv[1:]
    try:
        if a[0] == 'dataset':
            dataset(int(a[1]))
        else:
            seconds = int(a[a.index('--seconds') + 1]) if '--seconds' in a else 1200
            per_jvm = int(a[a.index('--per-jvm') + 1]) if '--per-jvm' in a else 10
            run(a[1], a[2], int(a[3]), int(a[4]), seconds, per_jvm, '--calib' in a)
    finally:
        unhold()
