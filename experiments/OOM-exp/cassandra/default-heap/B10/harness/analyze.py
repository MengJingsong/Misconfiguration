#!/usr/bin/env python3
"""A11 B10-r2 default heap (2026-12-17 rerun): summarise one run folder into run.json + summary.txt (stage 2's step-10
fields plus the GC windows of DESIGN.md §6). Read-only on the raw files.  usage: analyze.py <run dir>
Clocks: node files are pc89 ms; client files and t0 are pc85 ms; D = pc89 - pc85 offset from meta.json clocks_load.
B10-r2 additions (DESIGN §5-§6): GC pauses read from gc-archive/* plus gc.log* (exact duplicate lines collapse), GC-log
coverage of the load phase, GCInspector STW (the fallback source), host samplers (host.csv on pc89, client/host-client.csv
on pc85): sampler gaps, MemAvailable minimum, NIC rates; flags host_stall / link_saturated / client_host_low_mem.
"""
import datetime, glob, json, os, re, sys, time

M, W, CAP = 125074, 1024, 1 << 20
HEAP = 33285996544
E = HEAP // 40
QM = 'org.apache.cassandra.transport.messages.QueryMessage'
POLL_COLS = ['ms', 'heap_used', 'direct_used', 'direct_count', 'pool_used', 'pool_overflow', 'global_in_use', 'paused',
             'discarded', 'timedout_before', 'ntr_pending', 'ntr_active', 'read_pending']
OOM_RE = re.compile(r'(?:java\.lang\.OutOfMemoryError|io\.netty\.util\.internal\.OutOfDirectMemoryError)[^\n]*')


def rd(path, default=''):
    try:
        return open(path, errors='replace').read()
    except OSError:
        return default


def jload(path):
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return None


def oom_kind(line):
    if 'Requested array size exceeds VM limit' in line:
        return 'vm_limit'
    if 'Java heap space' in line:
        return 'heap'
    if 'Direct buffer memory' in line or 'OutOfDirectMemoryError' in line:
        return 'direct'
    if 'GC overhead limit' in line:
        return 'gc_overhead'
    return 'other'


def gc_pauses(d):
    """(end_ms, dur_ms, kind, cause, after_MB, total_MB) for every stop-the-world 'Pause' line of gc.log* (pc89 clock)"""
    out = []
    files = sorted(glob.glob(d + '/gc-archive/*') + glob.glob(d + '/gc.log*'))
    for f in files:
        for l in open(f, errors='replace'):
            if ' Pause ' not in l:
                continue
            m = re.match(r'^\[(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})([+-]\d{4})\]', l)
            md = re.search(r'(\d+(?:\.\d+)?)ms\s*$', l)
            if not m or not md:
                continue
            ts = datetime.datetime.strptime(m.group(1) + m.group(2), '%Y-%m-%dT%H:%M:%S.%f%z').timestamp() * 1000
            kind = re.search(r' Pause (\w+)', l).group(1)
            causes = re.findall(r'\(([A-Za-z][^()]*)\)', l)
            cause = causes[-1] if causes else ''
            mh = re.search(r'(\d+)M->(\d+)M\((\d+)M\)', l)
            out.append((int(ts), float(md.group(1)), kind, cause, int(mh.group(2)) if mh else None,
                        int(mh.group(3)) if mh else None))
    out = sorted(set(out))
    return out


def stw(pauses, a, b, exclude_inspection):
    s = 0.0
    for end, dur, kind, cause, _, _ in pauses:
        if exclude_inspection and 'Heap Inspection' in cause:
            continue
        st = end - dur
        s += max(0.0, min(end, b) - max(st, a))
    return s / (b - a) if b > a else None


def max60(pauses, a, b, exclude_inspection):
    """max STW fraction over 60 s windows [s, s+60 s] inside [a, b], 1 s steps; (frac, start_ms)"""
    best = (0.0, None)
    s = a
    while s + 60000 <= b:
        f = stw(pauses, s, s + 60000, exclude_inspection)
        if f is not None and f > best[0]:
            best = (f, s)
        s += 1000
    return best


def flood_total(path):
    total, last, start_ms = {}, {}, None
    for l in open(path, errors='replace'):
        m = re.match(r'^start ms=(\d+)', l)
        if m:
            start_ms = int(m.group(1))
        if l.startswith(('sec ', 'drain ', 'TOTAL')):
            d = {k: int(v) for k, v in re.findall(r'(\w+)=(-?\d+)', l)}
            last = d
            if l.startswith('TOTAL'):
                total = d
    return total or last, start_ms, bool(total)


def main(d):
    meta = jload(d + '/meta.json') or {}
    rb = jload(d + '/readback.json') or {}
    res = {'run_dir': d, 'run_id': meta.get('run_id'), 'arm': meta.get('arm'), 'N': meta.get('N'), 'W': W, 'M': M,
           'R': meta.get('R'), 'seconds': meta.get('seconds'), 'calib': meta.get('calib')}
    res['done'] = rd(d + '/DONE').strip() or None
    res['budget'] = {k: rb.get(k) for k in ('MaxHeapSize', 'MaxDirectMemorySize', 'UseG1GC', 'budget_ok',
                                             'ParallelGCThreads', 'ConcGCThreads', 'G1HeapRegionSize', 'InitialHeapSize',
                                             'cmdline_budget', 'memory.max', 'memory.swap.max')}
    res['yaml_check'] = rb.get('yaml_check')
    res['resolved'] = rb.get('resolved')
    t0 = meta.get('t0')
    cl = meta.get('clocks_load') or {}
    D = (cl.get('pc89_minus_local_ms', 0) - cl.get('pc85_minus_local_ms', 0)) if cl else 0
    res['clock_pc89_minus_pc85_ms'] = D
    t0n = t0 + D if t0 else None            # t0 on the pc89 clock

    def rel(ms_pc89):
        return round((ms_pc89 - t0n) / 1000, 1) if (ms_pc89 is not None and t0n) else None

    # endpoint
    stdout = rd(d + '/stdout.txt')
    sl = rd(d + '/system.log')
    ooms = [m.group(0) for m in OOM_RE.finditer(stdout)]
    res['stdout_oom_lines'] = ooms[:5]
    res['first_oom'] = ooms[0] if ooms else None
    res['first_oom_kind'] = oom_kind(ooms[0]) if ooms else None
    res['oom_kinds'] = sorted(set(oom_kind(x) for x in ooms))
    res['vm_limit_seen'] = 'Requested array size exceeds VM limit' in stdout + sl
    m = re.search(r'Heap dump file created \[(\d+) bytes in ([\d.]+) secs\]', stdout)
    res['dump_created'] = [int(m.group(1)), float(m.group(2))] if m else None
    res['kill9'] = bool(re.search(r'OnOutOfMemoryError|kill -9', stdout))
    sl_oom = re.search(r'^(\S+)\s+\[([^\]]+)\] (\S+ \S+|\S+) .*\n(?:.*\n)?.*OutOfMemoryError.*$', sl, re.M)
    sl_lines = [l for l in sl.splitlines() if 'OutOfMemoryError' in l]
    res['syslog_oom_first'] = sl_lines[0][:300] if sl_lines else None
    thr = re.findall(r'^(?:ERROR|WARN) \[([^\]]+)\][^\n]*\n(?:[^\n]*\n)?[^\n]*OutOfMemoryError', sl, re.M)
    res['syslog_oom_threads'] = thr[:5]
    res['breached_limit_lines'] = len(re.findall(r'breached limit', sl))
    g = rd(d + '/gone.txt').split()
    gone_ms = int(g[1]) if len(g) == 2 else None
    res['node_gone_t_s'] = rel(gone_ms)
    ds = rd(d + '/dump-seen.txt').split()
    dump_ms = int(ds[1]) if len(ds) >= 2 else None
    res['dump_appeared_t_s'] = rel(dump_ms)
    oom_ms = dump_ms
    if oom_ms is None and gone_ms and res['dump_created']:
        oom_ms = int(gone_ms - res['dump_created'][1] * 1000)
    if oom_ms is None and gone_ms and ooms:
        oom_ms = gone_ms
    res['oom_t_s'] = rel(oom_ms) if ooms else None
    cgev = dict(l.split() for l in rd(d + '/cg-events-last.txt').splitlines() if len(l.split()) == 2)
    res['scope_events'] = cgev
    cgmax = 0
    for l in rd(d + '/cg-poll.csv').splitlines()[1:]:
        p = l.split(',')
        try:
            cgmax = max(cgmax, int(p[1]))
        except (ValueError, IndexError):
            pass
    res['scope_mem_max'] = cgmax
    # jmx poll
    polls = []
    for l in rd(d + '/jmx-poll.csv').splitlines():
        p = l.strip().split(',')
        if len(p) == len(POLL_COLS) and p[0].isdigit():
            row = {}
            for k, v in zip(POLL_COLS, p):
                try:
                    row[k] = float(v)
                except ValueError:
                    row[k] = None
            polls.append(row)
    res['poll_rows'] = len(polls)

    def mx(k):
        v = [r[k] for r in polls if r.get(k) is not None]
        return max(v) if v else None
    for k in ('global_in_use', 'ntr_pending', 'read_pending', 'heap_used', 'direct_used', 'discarded', 'timedout_before',
              'paused', 'pool_used', 'pool_overflow'):
        res[k + '_max'] = mx(k)
    res['discarded_min'] = min([r['discarded'] for r in polls if r.get('discarded') is not None] or [None]) \
        if polls else None
    # ntr pending at t >= 30 and <= 60 (calibration (b))
    res['ntr_pending_30_60_max'] = max([r['ntr_pending'] for r in polls if r.get('ntr_pending') is not None and
                                        t0n and 30000 <= r['ms'] - t0n <= 60000] or [None]) if polls else None
    # histograms
    hs = []
    for l in rd(d + '/histos.jsonl').splitlines():
        try:
            h = json.loads(l)
        except ValueError:
            continue
        h['t'] = rel(h['h0'])
        h['dur_ms'] = h['h1'] - h['h0']
        hs.append(h)
    idle = [h for h in hs if h['name'] == 'histo-idle']
    load = [h for h in hs if h['name'] != 'histo-idle']
    res['histos'] = [dict(t=h['t'], qm=h['qm'], bb=h['bb'], total=h.get('total'), dur_ms=h['dur_ms'],
                          timeout=h.get('timeout'), top=h['top'][:4]) for h in load]
    res['qm_idle'] = idle[0]['qm'] if idle else None
    res['bb_idle'] = idle[0]['bb'] if idle else None
    qmax = max([h['qm'] for h in load] or [0])
    res['qm_max'] = qmax
    last = [h for h in load if h['qm'] > 0]
    res['last_histo_before_end'] = res['histos'][-1] if res['histos'] else None
    res['U_D1'] = qmax * M
    N = meta.get('N') or 0
    res['K_N'] = N * CAP + E
    res['U_over_KN'] = qmax * M / res['K_N'] if res['K_N'] else None
    res['NW'] = N * W
    res['qm_over_NW'] = qmax / (N * W) if N else None
    # gc
    pauses = gc_pauses(d)
    res['gc_pauses_n'] = len(pauses)
    res['gc_full_n'] = sum(1 for p in pauses if p[2] == 'Full')
    res['gc_log_first_t_s'] = rel(pauses[0][0]) if pauses else None
    res['gc_full_inspection_n'] = sum(1 for p in pauses if p[2] == 'Full' and 'Heap Inspection' in p[3])
    end_ms = oom_ms or gone_ms or ((t0n + meta.get('seconds', 0) * 1000) if t0n else None)
    if t0n and end_ms:
        res['stw_pre_oom60_all'] = stw(pauses, end_ms - 60000, end_ms, False) if oom_ms else None
        res['stw_pre_oom60_excl'] = stw(pauses, end_ms - 60000, end_ms, True) if oom_ms else None
        f, s = max60(pauses, t0n, end_ms, True)
        res['stw_max60_excl'] = f
        res['stw_max60_excl_start_t_s'] = rel(s)
        f2, s2 = max60(pauses, t0n, end_ms, False)
        res['stw_max60_all'] = f2
        # length of the longest run of consecutive 60 s windows >= 0.9 (excl.)
        run_s, best_s, s = 0, 0, t0n
        while s + 60000 <= end_ms:
            if stw(pauses, s, s + 60000, True) >= 0.9:
                run_s += 1; best_s = max(best_s, run_s)
            else:
                run_s = 0
            s += 1000
        res['stw90_window_run_s'] = best_s + 59 if best_s else 0
        inload = [p for p in pauses if t0n <= p[0] <= end_ms]
        fulls = [p for p in inload if p[2] == 'Full' and p[4] is not None]
        res['full_gc_after_MB_last5'] = [p[4] for p in fulls[-5:]]
        res['full_gc_after_MB_max'] = max([p[4] for p in fulls] or [None]) if fulls else None
        res['full_gc_after_MB_p50'] = sorted(p[4] for p in fulls)[len(fulls) // 2] if fulls else None
        res['full_gc_n_in_load'] = len(fulls)
        res['pause_max_ms'] = max([p[1] for p in inload] or [0])
        res['gc_last5'] = [f'{rel(p[0])} s {p[2]} ({p[3]}) ->{p[4]}M({p[5]}M) {p[1]:.0f} ms' for p in inload[-5:]]
    res['load_end_t_s'] = rel(end_ms) if end_ms else None
    # GC-log coverage of the load phase [t0, end]: first logged pause before t0 + 10 s and no gap between consecutive
    # GC-log pause lines longer than 120 s inside the load phase (a lost rotated file shows as such a gap)
    if t0n and end_ms and pauses:
        ends = [p[0] for p in pauses if t0n <= p[0] <= end_ms]
        gaps = [b - a for a, b in zip([t0n] + ends, ends + [end_ms])]
        res['gc_log_max_gap_s'] = round(max(gaps) / 1000, 1) if gaps else None
        res['gc_cover_ok'] = bool(pauses[0][0] <= t0n + 10000 and gaps and max(gaps) <= 120000)
    else:
        res['gc_log_max_gap_s'] = None
        res['gc_cover_ok'] = False
    # GCInspector (system.log, GCs >= 200 ms; logged at the end of a collection; merged intervals) -- fallback source
    iv = []
    for m in re.finditer(r'(\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d,\d{3}) GCInspector\.java:\d+ - (G1 [\w ]+?) GC in (\d+)ms',
                         sl):
        try:
            e = datetime.datetime.strptime(m.group(1).replace(' ', 'T'), '%Y-%m-%dT%H:%M:%S,%f')
        except ValueError:
            continue
        iv.append((e, int(m.group(3)), m.group(2)))
    res['gci_n'] = len(iv)
    res['gci_max60'] = None
    res['gci_max60_start_t_s'] = None
    if iv and t0n and end_ms:
        # system.log times are UTC (Cassandra 5's logback pattern %date{ISO8601, UTC}; checked on the first attempt's
        # logs: 02:56 in system.log = 19:56 MST in gc.log)
        segs = sorted((e.replace(tzinfo=datetime.timezone.utc).timestamp() * 1000 - dms,
                       e.replace(tzinfo=datetime.timezone.utc).timestamp() * 1000) for e, dms, _ in iv)
        mg = []
        for a, b in segs:
            if mg and a <= mg[-1][1]:
                mg[-1] = (mg[-1][0], max(mg[-1][1], b))
            else:
                mg.append((a, b))
        best = (0.0, None)
        cands = [a for a, _ in mg] + [b - 60000 for _, b in mg]
        for s0 in cands:
            if s0 < t0n or s0 + 60000 > end_ms:
                continue
            tot = sum(max(0.0, min(b, s0 + 60000) - max(a, s0)) for a, b in mg)
            if tot / 60000 > best[0]:
                best = (tot / 60000, s0)
        res['gci_max60'] = round(best[0], 3)
        res['gci_max60_start_t_s'] = rel(best[1]) if best[1] else None
        res['gci_total_s_in_load'] = round(sum(max(0.0, min(b, end_ms) - max(a, t0n)) for a, b in mg) / 1000, 1)
    # service-loss source (frozen rule, DESIGN §6): archived GC log if it covers the load phase, else GCInspector
    if res['gc_cover_ok']:
        res['stw_source'] = 'gc_log'
        res['stw_max60_verdict'] = res.get('stw_max60_excl')
        res['stw_max60_verdict_start_t_s'] = res.get('stw_max60_excl_start_t_s')
    else:
        res['stw_source'] = 'gcinspector'
        res['stw_max60_verdict'] = res['gci_max60']
        res['stw_max60_verdict_start_t_s'] = res['gci_max60_start_t_s']

    def host(path, a, b):
        rows = []
        for l in rd(path).splitlines()[1:]:
            p = l.split(',')
            try:
                rows.append((int(p[0]), int(p[2]), int(p[8]), int(p[9]), float(p[5])))
            except (ValueError, IndexError):
                pass
        rows = [r for r in rows if a - 5000 <= r[0] <= b + 5000] if (a and b) else rows
        if len(rows) < 2:
            return None
        gaps = [(rows[i + 1][0] - rows[i][0]) / 1000 for i in range(len(rows) - 1)]
        big = [g for g in gaps if g > 6]
        rx = [(rows[i + 1][2] - rows[i][2]) / max(gaps[i], 1e-3) for i in range(len(gaps))]
        tx = [(rows[i + 1][3] - rows[i][3]) / max(gaps[i], 1e-3) for i in range(len(gaps))]
        span = (rows[-1][0] - rows[0][0]) / 1000
        return dict(n=len(rows), stalls_gt6s=len(big), stall_total_s=round(sum(big), 1),
                    stall_max_s=round(max(big), 1) if big else 0, memavail_min_GiB=round(min(r[1] for r in rows) / 2 ** 20, 2),
                    load1_max=max(r[4] for r in rows),
                    rx_mean_GBps=round((rows[-1][2] - rows[0][2]) / span / 1e9, 3) if span else None,
                    tx_mean_GBps=round((rows[-1][3] - rows[0][3]) / span / 1e9, 3) if span else None,
                    rx_max_GBps=round(max(rx) / 1e9, 3), tx_max_GBps=round(max(tx) / 1e9, 3))
    a_n = t0n
    b_n = end_ms
    res['host_victim'] = host(d + '/host.csv', a_n, b_n)
    res['host_client'] = host(d + '/client/host-client.csv', (a_n - D) if a_n else None, (b_n - D) if b_n else None)
    hv, hc = res['host_victim'] or {}, res['host_client'] or {}
    flags = []
    if hv.get('stall_total_s', 0) > 60 or (hv.get('memavail_min_GiB') is not None and hv['memavail_min_GiB'] < 2):
        flags.append('host_stall')
    if hc.get('tx_mean_GBps') is not None and hc['tx_mean_GBps'] >= 0.9 * 1.177:
        flags.append('link_saturated')
    if hc.get('memavail_min_GiB') is not None and hc['memavail_min_GiB'] < 4:
        flags.append('client_host_low_mem')
    if not res['gc_cover_ok']:
        flags.append('gc_log_not_covering')
    res['flags'] = flags
    # clients
    totals, ends, starts = {}, [], []
    files = sorted(glob.glob(d + '/client/flood-[0-9]*.out'))
    for f in files:
        t, st, has_total = flood_total(f)
        for k, v in t.items():
            if k in ('sent', 'ok', 'warned', 'ovl_bytes', 'ovl_other', 'err', 'outstanding'):
                totals[k] = totals.get(k, 0) + v
        if st:
            starts.append(st)
        ends.append(has_total)
    res['client_jvms'] = len(files)
    res['client_jvms_with_TOTAL'] = sum(ends)
    res['client_start_spread_ms'] = (max(starts) - min(starts)) if starts else None
    res['client'] = totals
    res['ok_per_s'] = totals.get('ok', 0) / max((res['load_end_t_s'] or 1), 1)
    rss = []
    for l in rd(d + '/client/client-rss.csv').splitlines()[1:]:
        p = l.split(',')
        try:
            rss.append((int(p[1]), int(p[2]), int(p[3])))
        except (ValueError, IndexError):
            pass
    res['client_rss_sum_max_GiB'] = round(max([r[1] for r in rss] or [0]) / 1024 ** 2, 2)
    res['client_rss_per_jvm_max_GiB'] = round(max([r[2] for r in rss] or [0]) / 1024 ** 2, 2)
    # client crash before t = 60 s without node death (INVALID rule)
    early = None
    if files and t0:
        for f in files:
            txt = rd(f)
            mm = re.findall(r'^sec t=(\d+)', txt, re.M)
            if (not mm or int(mm[-1]) < 60) and not re.search(r'^TOTAL', txt, re.M):
                early = True
    res['client_died_before_60s'] = bool(early) and not gone_ms
    res['hprof'] = jload(d + '/hprof.json')
    hh = rd(d + '/hprof-histo.txt')
    mh = re.search(r'byte\[125000\] count (\d+) bytes (\d+)', hh)
    ms_ = re.search(r'shallow_bytes (\d+)', hh)
    res['hprof_b125000'] = int(mh.group(1)) if mh else None
    res['hprof_b125000_bytes'] = int(mh.group(2)) if mh else None
    res['hprof_shallow'] = int(ms_.group(1)) if ms_ else None
    for cls, key in (('QueryMessage', 'hprof_qm'), ('Dispatcher$RequestProcessor', 'hprof_rp')):
        mc = re.search(r'class \S*' + re.escape(cls) + r' count (\d+)', hh)
        res[key] = int(mc.group(1)) if mc else None
    res['calib_c'] = rd(d + '/calib-c.txt').strip() or None
    res['hist_marks_skipped'] = meta.get('histo_marks_skipped')
    json.dump(res, open(d + '/run.json', 'w'), indent=1, default=str)
    with open(d + '/summary.txt', 'w') as f:
        for k, v in res.items():
            f.write(f'{k}: {v}\n')
    print(f"run {res['run_id']}: first_oom={res['first_oom']} oom_t={res['oom_t_s']} gone_t={res['node_gone_t_s']} "
          f"qm_max={qmax} U/K_N={res['U_over_KN']} stw_max60_excl={res.get('stw_max60_excl')} done={res['done']}")


if __name__ == '__main__':
    main(sys.argv[1].rstrip('/'))
