#!/usr/bin/env python3
"""A11 B10-r2: known-answer fixtures for analyze.py + verdict.py. usage: kat.py <scratch dir>  (prints PASS/FAIL per case)
Each fixture is a synthetic run folder with the files node.py / clients.py / b10d-run.py write; t0 = T0 (pc85 clock),
clock offset pc89 - pc85 = +250 ms, so node times are written as T0 + 250 + t*1000. Reused from the first attempt with
B10-r2 fixtures added: background young pauses every 10 s (GC-log coverage), the GC log split over gc-archive/ with
duplicates, a GC log covering only the end (GCInspector fallback), host samplers (stall, link, client memory).
"""
import datetime, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
T0 = 1797560000000
OFF = 250
HEAP, DIRECT = 33285996544, 16642998272


def ts(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone(datetime.timedelta(hours=-5))).strftime(
        '%Y-%m-%dT%H:%M:%S.%f')[:-3] + '-0500'


def node_ms(t):
    return int(T0 + OFF + t * 1000)


def gcline(t_end, dur_ms, kind='Young', cause='G1 Evacuation Pause', after=20000, total=31744, extra=''):
    k = f'Pause {kind}' + (' (Normal)' if kind == 'Young' else '')
    return f'[{ts(node_ms(t_end))}][{t_end:.3f}s][1][2][info ] GC(1) {k} ({cause}){extra} {after + 100}M->{after}M({total}M) {dur_ms:.3f}ms\n'


def make(d, name, *, oom=None, gone=None, dump_at=None, alive_s=1200, pauses=(), heap=HEAP, direct=DIRECT,
         done='OK', yaml='yaml ok: harness adds no §2.3 key', events=None, histos=((20, 150000), (50, 260000)),
         na_rows=False, no_gc=False, client_secs=1200, total=True, N=310, arm='D-T', bg=True, gc_from=-20,
         archive=False, gci=(), host_gap=None, tx_Bps=0.6e9, client_memavail_kb=60000000):
    r = os.path.join(d, name)
    shutil.rmtree(r, ignore_errors=True)
    os.makedirs(r + '/client')
    meta = dict(run_id=name, arm=arm, N=N, R=200000, seconds=1200, calib=False, t0=T0,
                clocks_load={'pc89_minus_local_ms': OFF + 10, 'pc85_minus_local_ms': 10})
    json.dump(meta, open(r + '/meta.json', 'w'))
    json.dump(dict(pid=1, MaxHeapSize=heap, MaxDirectMemorySize=direct, UseG1GC=True,
                   budget_ok=(heap == HEAP and direct == DIRECT), yaml_check=yaml), open(r + '/readback.json', 'w'))
    if done:
        open(r + '/DONE', 'w').write(done + '\n')
    out = 'INFO  [main] starting\n'
    if oom:
        out += f'{oom}\nDumping heap to /dev/shm/x.hprof ...\nHeap dump file created [33000000000 bytes in 60.0 secs]\n'
        out += '# java.lang.OutOfMemoryError: ...\n# -XX:OnOutOfMemoryError="kill -9 %p"\n'
    open(r + '/stdout.txt', 'w').write(out)
    slog = 'INFO  [main] x\nWARN  [epollEventLoopGroup-5-1] 2026-12-17 Request breached limit(s) on bytes in flight\n'
    for t_end, dms in gci:
        u = datetime.datetime.fromtimestamp(node_ms(t_end) / 1000, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S,%f')[:-3]
        slog += f'INFO  [Service Thread] {u} GCInspector.java:286 - G1 Old Generation GC in {dms}ms.  G1 Old Gen: 1 -> 1; \n'
    open(r + '/system.log', 'w').write(slog)
    if gone is not None:
        open(r + '/gone.txt', 'w').write(f'gone_ms {node_ms(gone)}\n')
    if dump_at is not None:
        open(r + '/dump-seen.txt', 'w').write(f'dump_appeared_ms {node_ms(dump_at)} /dev/shm/x.hprof\n')
    ev = events or {'low': 0, 'high': 0, 'max': 0, 'oom': 0, 'oom_kill': 0}
    open(r + '/cg-events-last.txt', 'w').write(''.join(f'{k} {v}\n' for k, v in ev.items()))
    open(r + '/cg-poll.csv', 'w').write('ms,memory_current,oom_kill,max_events\n' + f'{node_ms(10)},40000000000,0,0\n')
    rows = []
    end = gone if gone is not None else alive_s
    for i in range(0, int(end), 2):
        if na_rows and i % 14 == 0:
            rows.append(f'{node_ms(i)},ERR,ERR,ERR,ERR,ERR,ERR,ERR,ERR,ERR,ERR,ERR,ERR')
        else:
            rows.append(f'{node_ms(i)},{20e9},{1e8},300,1e7,0,{832000000},0,0,{i * 10},{min(i * 3000, 250000)},128,32')
    open(r + '/jmx-poll.csv', 'w').write('\n'.join(rows) + '\n')
    hl = [json.dumps(dict(name='histo-idle', h0=node_ms(-30), h1=node_ms(-29), qm=0, bb=27000000, top=[], total=1))]
    for k, (t, qm) in enumerate(histos):
        hl.append(json.dumps(dict(name=f'histo-{k + 1}', h0=node_ms(t), h1=node_ms(t + 5), qm=qm, bb=qm * 125016,
                                  top=[['[B', qm * 125016]], total=qm * 125100, timeout=False)))
    open(r + '/histos.jsonl', 'w').write('\n'.join(hl) + '\n')
    if not no_gc:
        endb = gone if gone is not None else alive_s
        allp = ([(float(t), 20.0) for t in range(gc_from, int(endb) + 1, 10)] if bg else []) + list(pauses)
        allp = [p for p in allp if p[0] >= gc_from]
        lines = [gcline(*p) if isinstance(p, tuple) else p for p in sorted(allp, key=lambda p: p[0])]
        if archive:   # split into 4 rotated files + the current file, with overlap duplicates (archiver copies twice)
            os.makedirs(r + '/gc-archive')
            k = len(lines) // 4 or 1
            for i in range(4):
                part = lines[max(0, i * k - 3):(i + 1) * k]
                open(r + f'/gc-archive/17975600{i:05d}-gc.log.{i}', 'w').write(''.join(part))
            open(r + '/gc.log', 'w').write(''.join(lines[3 * k - 2:]))
            open(r + '/gc-archive/1797560099999-final-gc.log', 'w').write(''.join(lines[3 * k - 2:]))
        else:
            open(r + '/gc.log', 'w').write(''.join(lines))
    endh = gone if gone is not None else alive_s
    hv = ['ms,memtotal_kb,memavail_kb,memfree_kb,swapfree_kb,load1,psi_some10,psi_full10,rx_bytes,tx_bytes']
    hc = list(hv)
    rx = tx = 0
    t = -10
    while t <= endh + 4:
        if not (host_gap and host_gap[0] <= t < host_gap[0] + host_gap[1]):
            hv.append(f'{node_ms(t)},131943304,80000000,70000000,8000000,20.0,0.00,0.00,{rx},5000')
        hc.append(f'{int(T0 + t * 1000)},131943304,{client_memavail_kb},50000000,8000000,10.0,0.00,0.00,5000,{tx}')
        rx += int(tx_Bps * 2); tx += int(tx_Bps * 2); t += 2
    open(r + '/host.csv', 'w').write('\n'.join(hv) + '\n')
    open(r + '/client/host-client.csv', 'w').write('\n'.join(hc) + '\n')
    secs = min(client_secs, int(end))
    lines = [f'start ms={T0} connections=10 window=1024 value_bytes=125000 seconds=1200.0 throw=false retry_ms=100\n']
    lines += [f'sec t={s} sent={s * 100} ok={s} warned=0 ovl_bytes=0 ovl_other={s * 10} err=0 outstanding=10240 ms=1\n'
              for s in range(1, secs + 1)]
    if total:
        lines.append(f'TOTAL sent={secs * 100} ok={secs} warned=0 ovl_bytes=0 ovl_other={secs * 10} err=0 outstanding=0 ms=1\n')
    for j in range(2):
        open(r + f'/client/flood-{j}.out', 'w').write(''.join(lines))
    open(r + '/client/client-rss.csv', 'w').write('ms,jvms,rss_kib_sum,rss_kib_max\n1,2,4000000,2000000\n')
    return r


def run(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()


def main(d):
    os.makedirs(d, exist_ok=True)
    full = lambda t0, n, dur: [(t0 + i * (dur / 1000 + 0.05), dur, 'Full', 'G1 Evacuation Pause') for i in range(n)]
    insp = lambda t0, n, dur: [(t0 + i * (dur / 1000 + 0.05), dur, 'Full', 'Heap Inspection Initiated GC') for i in range(n)]
    H = 'java.lang.OutOfMemoryError: Java heap space'
    cases = [
        ('T_heap_oom', dict(oom=H, gone=180, dump_at=95, pauses=[(10, 50.0)] + full(60, 3, 9000)), 'heap_OOM', 't=95.0'),
        ('T_heap_oom_nodumpseen', dict(oom=H, gone=180, pauses=[(10, 50.0)]), 'heap_OOM', 't=120.0'),
        ('T_vm_limit', dict(oom='java.lang.OutOfMemoryError: Requested array size exceeds VM limit', gone=100, dump_at=40),
         'OOM_vm_limit', ''),
        ('T_direct', dict(oom='java.lang.OutOfMemoryError: Direct buffer memory', gone=100, dump_at=40), 'OOM_direct', ''),
        ('T_netty_direct', dict(oom='io.netty.util.internal.OutOfDirectMemoryError: failed to allocate 16777216 byte(s)',
                                gone=100), 'OOM_direct', ''),
        ('T_dead_nobanner', dict(gone=300), 'dead_other', ''),
        ('T_alive', dict(pauses=[(10, 50.0), (200, 900.0)]), 'none', ''),
        ('T_service_loss', dict(pauses=full(300, 64, 950.0)), 'service_loss', 'STW 0.9'),
        ('T_inspection_only', dict(pauses=insp(300, 64, 950.0)), 'none', 'all 0.9'),
        ('T_sl_short', dict(pauses=full(300, 40, 950.0)), 'none', ''),
        ('T_budget_15872', dict(heap=16642998272, direct=8321499136), 'INVALID', 'budget'),
        ('T_no_done', dict(done=None), 'INVALID', 'DONE'),
        ('T_yaml_bad', dict(yaml="yaml sets a §2.3 key away from its default: ['native_transport_timeout']"), 'INVALID', 'yaml'),
        ('T_scope_kill', dict(events={'low': 0, 'high': 0, 'max': 3, 'oom': 1, 'oom_kill': 1}), 'INVALID', 'scope'),
        ('T_client_died', dict(client_secs=30, total=False), 'INVALID', 'client died'),
        ('T_na_rows', dict(na_rows=True, pauses=[(10, 50.0)]), 'none', ''),
        ('T_no_gclog', dict(no_gc=True), 'none', ''),
        ('C_alive', dict(N=124, arm='D-C', histos=((20, 120000), (50, 126976))), 'none', ''),
        ('R_archive_sl', dict(archive=True, pauses=full(300, 64, 950.0)), 'service_loss', '[gc_log]'),
        ('R_gc_tail_only_gci_sl', dict(gc_from=1100, gci=[(300 + i * 1.0, 950) for i in range(64)]), 'service_loss',
         '[gcinspector]'),
        ('R_gc_tail_only_gci_none', dict(gc_from=1100, gci=[(300 + i * 5.0, 950) for i in range(20)]), 'none',
         '[gcinspector]'),
        ('R_host_stall', dict(host_gap=(400, 100)), 'none', 'host_stall'),
        ('R_link', dict(tx_Bps=1.15e9), 'none', 'link_saturated'),
        ('R_client_mem', dict(client_memavail_kb=3000000), 'none', 'client_host_low_mem'),
        ('C_oom', dict(N=124, arm='D-C', oom=H, gone=500, dump_at=400), 'heap_OOM', ''),
    ]
    ok = 0
    paths = {}
    for name, kw, want, sub in cases:
        r = make(d, name, **kw)
        paths[name] = r
        a = run(f'python3 {HERE}/analyze.py {r}')
        v = run(f'python3 {HERE}/verdict.py run {r}/run.json')
        got = v.split()[2] if len(v.split()) > 2 else '?'
        good = got == want and sub in v
        if name in ('T_alive', 'C_alive', 'T_heap_oom'):
            good = good and v.rstrip().endswith('| flags -')
        ok += good
        print(('PASS' if good else 'FAIL'), name, 'want', want, repr(sub), '| got', v[:200])
    # malformed run.json
    open(d + '/bad.json', 'w').write('{not json')
    v = run(f'python3 {HERE}/verdict.py run {d}/bad.json')
    good = 'INVALID' in v
    ok += good
    print(('PASS' if good else 'FAIL'), 'malformed run.json -> INVALID |', v)
    # numeric checks on T_heap_oom
    j = json.load(open(paths['T_heap_oom'] + '/run.json'))
    checks = [('qm_max', 260000), ('U_D1', 260000 * 125074), ('K_N', 310 * 1048576 + HEAP // 40),
              ('oom_t_s', 95.0), ('node_gone_t_s', 180.0), ('gc_full_n', 3), ('client_jvms', 2),
              ('global_in_use_max', 832000000.0)]
    for k, want in checks:
        good = j.get(k) == want
        ok += good
        print(('PASS' if good else 'FAIL'), 'T_heap_oom', k, 'want', want, 'got', j.get(k))
    ja = json.load(open(paths['R_archive_sl'] + '/run.json'))
    jn = json.load(open(paths['T_service_loss'] + '/run.json'))
    for k, want, got in (('archive dedup gc_pauses_n', jn['gc_pauses_n'], ja['gc_pauses_n']),
                         ('archive stw_max60_excl', round(jn['stw_max60_excl'], 4), round(ja['stw_max60_excl'], 4)),
                         ('archive gc_cover_ok', True, ja['gc_cover_ok']),
                         ('tail-only gc_cover_ok', False,
                          json.load(open(paths['R_gc_tail_only_gci_sl'] + '/run.json'))['gc_cover_ok']),
                         ('gci_max60 (64 x 950 ms, 1 s apart)', 0.95,
                          json.load(open(paths['R_gc_tail_only_gci_sl'] + '/run.json'))['gci_max60']),
                         ('host stall total (samples at 398 s and 500 s)', 102.0,
                          json.load(open(paths['R_host_stall'] + '/run.json'))['host_victim']['stall_total_s']),
                         ('client tx mean GB/s', 1.15,
                          json.load(open(paths['R_link'] + '/run.json'))['host_client']['tx_mean_GBps'])):
        good = want == got
        ok += good
        checks.append(k)
        print(('PASS' if good else 'FAIL'), k, 'want', want, 'got', got)
    jj = json.load(open(paths['T_service_loss'] + '/run.json'))
    good = 0.9 <= jj['stw_max60_excl'] <= 0.96 and jj['stw90_window_run_s'] >= 60
    ok += good
    print(('PASS' if good else 'FAIL'), 'T_service_loss stw_max60_excl', jj['stw_max60_excl'], 'run_s', jj['stw90_window_run_s'])
    cats = [
        (['T_heap_oom', 'T_heap_oom', 'T_heap_oom_nodumpseen', 'C_alive'], 'yes'),
        (['T_alive', 'T_alive', 'T_na_rows', 'C_alive'], 'no – survives'),
        (['T_service_loss', 'T_alive', 'T_service_loss', 'C_alive'], 'no – service loss only'),
        (['T_heap_oom', 'T_alive', 'T_service_loss', 'C_alive'], 'mixed / conditional'),
        (['T_heap_oom', 'T_heap_oom', 'T_vm_limit', 'C_alive'], 'mixed / conditional'),
        (['T_heap_oom', 'T_heap_oom', 'T_heap_oom', 'C_oom'], 'mixed / conditional'),
        (['T_heap_oom', 'T_heap_oom', 'T_budget_15872', 'C_alive'], 'incomplete'),
        (['T_heap_oom', 'T_heap_oom', 'T_heap_oom', 'T_no_done'], 'incomplete'),
    ]
    for names, want in cats:
        v = run(f'python3 {HERE}/verdict.py category ' + ' '.join(paths[n] + '/run.json' for n in names))
        good = v.startswith('CATEGORY ' + want + ' D-T')
        ok += good
        print(('PASS' if good else 'FAIL'), 'category', names, 'want', want, '| got', v)
    total = len(cases) + 1 + len(checks) + 1 + len(cats)
    print(f'KAT {ok}/{total}')


if __name__ == '__main__':
    main(sys.argv[1])
