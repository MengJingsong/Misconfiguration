#!/usr/bin/env python3
"""C6 at the shipped default heap (A11 batch B): per-lifetime readings. Stage-2 analyze.py (case harness/) with the A11
changes: budget read from the lifetime's own JVM (summary.json start.vmflags), M and arm from `life <label> <arm> <tmpl> <M>`,
GC pauses from the whole-lifetime gcpause.log (fallback gc.log*), the service-loss share as the stop-the-world overlap with
any full 60 s window, heap after the last Full GC, VM-limit lines, ERROR lines in system.log before the endpoint reference time,
and the P-checks of DESIGN.md §5. usage: python3 -I analyze.py <logs dir> <label> ...   One JSON object per label."""
import calendar, csv, json, os, re, sys

MIB = 1 << 20


def rows(path):
    # Jmx.java poll writes ',' then ',ERR' for a failed attribute: normalise ',,ERR' to ',ERR' so columns do not shift
    try:
        return list(csv.DictReader(l.replace(',,ERR', ',ERR') for l in open(path)))
    except OSError:
        return []


def num(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def iso_ms(s):
    """'2026-12-17T19:47:05.087-0700' (gc.log) or '2026-12-18T02:47:05,450' (UTC, Cassandra system.log) -> epoch ms"""
    m = re.match(r'(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d):(\d\d)[.,](\d{3})([+-]\d{4})?', s or '')
    if not m:
        return None
    y, mo, d, h, mi, se, ms = (int(m.group(i)) for i in range(1, 8))
    t = calendar.timegm((y, mo, d, h, mi, se)) * 1000 + ms
    if m.group(8):
        z = m.group(8)
        off = (int(z[1:3]) * 60 + int(z[3:5])) * 60000
        t = t - off if z[0] == '+' else t + off
    return t


PAUSE = re.compile(r'^\[([^\]]+)\]\[(\d+\.\d+)s\].*\bGC\((\d+)\) Pause (Young|Full|Remark|Cleanup)(.*?)(\d+\.\d+)ms\s*$')
HEAPCH = re.compile(r'(\d+)M->(\d+)M\((\d+)M\)')


def gc_pauses(L):
    """list of dicts (end_ms epoch, ms, kind, gcid, before_M, after_M) from gcpause.log, else gc.log*; deduplicated"""
    gpl = os.path.join(L, 'gcpause.log')
    if os.path.exists(gpl) and os.path.getsize(gpl) > 0:
        files = [gpl]
    else:
        files = [os.path.join(L, f) for f in sorted(os.listdir(L)) if f.startswith('gc.log')]
    seen, out = set(), []
    for f in files:
        for l in open(f, errors='replace'):
            m = PAUSE.search(l.rstrip('\n'))
            if not m:
                continue
            key = (m.group(3), m.group(4), m.group(2))
            if key in seen:
                continue
            seen.add(key)
            h = HEAPCH.search(m.group(5))
            out.append({'end_ms': iso_ms(m.group(1)), 'up_s': float(m.group(2)), 'ms': float(m.group(6)), 'kind': m.group(4),
                        'gcid': int(m.group(3)), 'before_M': num(h.group(1)) if h else None, 'after_M': num(h.group(2)) if h else None})
    return sorted([p for p in out if p['end_ms'] is not None], key=lambda p: p['end_ms'])


def stw_max_share(gp, win=60000):
    """largest share of any full window [t - win, t] (t = a pause end, window inside the log) spent in stop-the-world pauses"""
    best, best_t = 0.0, None
    if not gp:
        return None, None
    t_first = gp[0]['end_ms'] - gp[0]['ms']
    j = 0
    for i, p in enumerate(gp):
        t = p['end_ms']
        lo = t - win
        if lo < t_first:
            continue
        while gp[j]['end_ms'] < lo:
            j += 1
        s = sum(max(0.0, min(q['end_ms'], t) - max(q['end_ms'] - q['ms'], lo)) for q in gp[j:i + 1])
        if s / win > best:
            best, best_t = s / win, t
    return round(best, 3), best_t


def error_lines(L, before_ms):
    out = []
    try:
        for l in open(os.path.join(L, 'system.log'), errors='replace'):
            if l.startswith('ERROR'):
                m = re.search(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d,\d{3})', l)
                t = iso_ms(m.group(1)) if m else None
                if before_ms is None or (t is not None and t < before_ms):
                    out.append(l.rstrip()[:300])
    except OSError:
        return None
    return out


def analyze(d, label):
    L = os.path.join(d, label)
    s = json.load(open(os.path.join(L, 'summary.json')))
    a = s.get('args') or []
    arm = a[2] if len(a) > 2 else None
    M = num(a[4]) if len(a) > 4 else None
    st = s.get('start', {}) or {}
    vm = st.get('vmflags') or {}
    heap = num(vm.get('MaxHeapSize')) // MIB if num(vm.get('MaxHeapSize')) else None
    direct = num(vm.get('MaxDirectMemorySize')) // MIB if num(vm.get('MaxDirectMemorySize')) else None
    C = heap / 4 if heap else None
    r = {'label': label, 'arm': arm, 'heap_MiB': heap, 'direct_MiB': direct, 'M': M, 'C_MiB': C, 'FAIL': s.get('FAIL'), 'DONE': s.get('DONE')}
    r['validity'] = {'scope_ok': st.get('scope_ok'), 'flags_ok': st.get('flags_ok'), 'vmflags_ok': st.get('vmflags_ok'),
                     'budget_vars': st.get('budget_vars'), 'settings_ok': (s.get('settings') or {}).get('ok'),
                     'tables': (s.get('tablecount') or {}).get('tables'), 'up_s': st.get('up_s'),
                     'rows_planned': (s.get('caps') or {}).get('rows')}
    L0 = s.get('L0') or {}
    r['L0_MiB'] = round(L0['total'] / MIB, 1) if L0.get('total') else None
    r['L0_bb_MiB'] = round(L0['bb'] / MIB, 1) if L0.get('bb') else None
    r['K_s0'] = L0.get('K')
    cl = s.get('client') or {}
    r['client'] = {k: cl.get(k) for k in ('ok', 'err', 'timeouts', 'passes', 'stopped', 'unacked_at_end', 'retried', 'first_error', 'seconds')}
    acks = rows(os.path.join(L, 'acks.csv'))
    samp = rows(os.path.join(L, 'sampler.csv'))
    rss = rows(os.path.join(L, 'rss.csv'))
    ok_ms = sorted(num(x['ms']) for x in acks if x.get('status') == 'ok' and num(x.get('ms')) is not None)
    r['first_ack_ms'] = ok_ms[0] if ok_ms else None
    r['last_ack_ms'] = ok_ms[-1] if ok_ms else None
    r['acked_first_10s'] = sum(1 for m in ok_ms if m <= ok_ms[0] + 10000) if ok_ms else 0
    oom = s.get('oom')
    birth = None
    stdout = list((oom or {}).get('stdout_lines') or [])
    try:
        stdout += [l.rstrip() for l in open(os.path.join(L, 'stdout.txt'), errors='replace')
                   if 'OutOfMemoryError' in l or 'VM limit' in l]
    except OSError:
        pass
    r['stdout_heap_oom'] = any('java.lang.OutOfMemoryError: Java heap space' in l for l in stdout)
    r['stdout_vm_limit'] = any('Requested array size exceeds VM limit' in l for l in stdout)
    # an OOM record is 'java.lang.OutOfMemoryError: <kind>' (the JVM's startup CompileCommand line naming
    # JVMStabilityInspector.forceHeapSpaceOomMaybe(Ljava/lang/OutOfMemoryError;)V is not one: found in the shakedown IC0-1)
    r['stdout_other_oom'] = sorted({l[:200] for l in stdout if re.search(r'OutOfMemoryError: ', l) and 'Java heap space' not in l
                                    and 'VM limit' not in l})
    if oom:
        dumps = oom.get('dumps') or []
        birth = num(dumps[0]['birth_s']) * 1000 if dumps and num(dumps[0].get('birth_s')) else None
        r['oom'] = {'dump_birth_ms': birth, 'dump_bytes': num(dumps[0]['bytes']) if dumps else None, 'exit': oom.get('exit')}
        if birth:
            r['N_OOM'] = sum(1 for m in ok_ms if m <= birth)
            r['N_ack_total_end'] = len(ok_ms)
            pre = [x for x in samp if num(x.get('ms')) and num(x['ms']) <= birth and num(x.get('K')) is not None]
            if pre:
                last = pre[-1]
                r['K_last_before_oom'] = num(last['K'])
                r['K_last_ms_before_dump'] = birth - num(last['ms'])
            r['seconds_first_ack_to_oom'] = round((birth - ok_ms[0]) / 1000, 1) if ok_ms else None
    scan = s.get('scan oom') or s.get('scan end')
    if scan and 'error' not in scan:
        r['scan'] = {k: scan.get(k) for k in ('region_arrays', 'region_bytes', 'byte_arrays', 'byte_array_bytes', 'total_shallow_bytes',
                                              'file_bytes', 'slab_traces', 'scan_seconds')}
        r['scan_kind'] = 'oom' if s.get('scan oom') else 'end'
        if scan.get('region_bytes') is not None:
            r['U_D1_MiB'] = round(scan['region_bytes'] / MIB, 1)
    elif scan:
        r['scan_error'] = str(scan.get('error'))[:200]
    if samp:
        def col(x, c):
            return num(x.get(c))
        valid = [x for x in samp if col(x, 'blocked') is not None]
        if valid:
            r['blocked_delta'] = col(valid[-1], 'blocked') - col(valid[0], 'blocked')
            r['dropped_delta'] = (col(valid[-1], 'mut_dropped') or 0) - (col(valid[0], 'mut_dropped') or 0)
            r['K_max'] = max(col(x, 'K') or 0 for x in valid)
            r['K_last'] = col(valid[-1], 'K')
            r['old_coll_used_max_MiB'] = round(max(col(x, 'old_coll_used') or 0 for x in valid) / MIB, 1)
            r['sampler_last_valid_ms'] = col(valid[-1], 'ms')
        r['sampler_rows'] = len(samp)
        r['sampler_err_rows'] = len(samp) - len(valid)
    ks = [num(x['cg_oom_kill']) for x in rss if num(x.get('cg_oom_kill')) is not None]
    r['cg_oom_kill_max'] = max(ks) if ks else None
    rs = [num(x['rss_anon_kb']) for x in rss if num(x.get('rss_anon_kb'))]
    r['rss_anon_max_MiB'] = round(max(rs) / 1024) if rs else None
    r['flush_lines_ks'] = len(s.get('flush_lines_ks') or [])
    ue = s.get('U_end')
    if ue and ue.get('total'):
        r['U_end_MiB'] = round(ue['total'] / MIB, 1)
        r['U_end_bb_MiB'] = round(ue['bb'] / MIB, 1) if ue.get('bb') else None
        r['K_end'] = ue.get('K')
        if L0.get('total'):
            r['U_end_minus_L0_MiB'] = round((ue['total'] - L0['total']) / MIB, 1)
        if isinstance(ue.get('K'), int) and isinstance(L0.get('K'), int):
            r['K_growth_MiB'] = round((ue['K'] - L0['K']) / MIB, 2)
    sh_ = s.get('stall_hist') or {}
    if sh_.get('total'):
        r['stall_hist_MiB'] = round(sh_['total'] / MIB, 1)
    r['stall_wait'] = bool(s.get('stall_wait'))
    r['stall_end'] = s.get('stall_end')
    # GC
    try:
        gp = gc_pauses(L)
    except OSError:
        gp = []
    r['gc_pauses'] = len(gp)
    r['gc_full_pauses'] = sum(1 for p in gp if p['kind'] == 'Full')
    r['gc_max_stw_share_60s'], r['gc_max_stw_share_end_ms'] = stw_max_share(gp)
    fulls = [p for p in gp if p['kind'] == 'Full']
    if fulls:
        r['first_full_ms'] = fulls[0]['end_ms'] - int(fulls[0]['ms'])
        r['last_full_after_MiB'] = fulls[-1]['after_M']
        r['max_full_ms'] = max(p['ms'] for p in fulls)
        r['full_gc_total_s'] = round(sum(p['ms'] for p in fulls) / 1000, 1)
    afters = [p['after_M'] for p in gp if p['after_M'] is not None]
    r['max_heap_after_gc_MiB'] = max(afters) if afters else None
    r['gc_loss'] = (r.get('gc_max_stw_share_60s') or 0) >= 0.90
    # ERROR lines before the endpoint reference (start of the first Full GC, else the dump, else the whole log)
    ref = r.get('first_full_ms') or birth
    errs = error_lines(L, ref)
    r['errors_before_ref'] = None if errs is None else len(errs)
    r['errors_sample'] = (errs or [])[:3]
    # predictions (DESIGN.md §5)
    P = {}
    if heap and M:
        if arm == 'T':
            P['P1_heap_oom'] = bool(oom) and r['stdout_heap_oom'] and r.get('N_OOM', M) < M - 1
            if r.get('N_OOM') is not None and r.get('L0_MiB'):
                x = (r['L0_MiB'] + r['N_OOM']) / heap
                P['P2_ratio'] = round(x, 3)
                P['P2'] = 0.70 <= x <= 1.02
                P['P2_N_in_band'] = 18000 <= r['N_OOM'] <= 25000
            if r.get('scan') and r.get('N_OOM') is not None:
                ra = r['scan']['region_arrays']
                P['P3_regions_in_range'] = 0.90 * r['N_OOM'] <= ra <= 1.10 * r['N_OOM'] + 100
                P['P3_region_bytes_gt_1.5C'] = r['scan']['region_bytes'] > 1.5 * C * MIB
            if r.get('K_last_before_oom') is not None:
                P['P3_K_le_0.25C'] = r['K_last_before_oom'] <= 0.25 * C * MIB
            P['P3_blocked_unchanged'] = r.get('blocked_delta') == 0
            P['P3_no_ks_flush'] = r['flush_lines_ks'] == 0
        if arm == 'C':
            P['survived'] = not oom
            P['all_acked'] = r['client'].get('ok') == M - 1 and not r['client'].get('unacked_at_end')
            if r.get('U_end_MiB') and r.get('L0_MiB'):
                P['U_end_le_L0+0.05H'] = r['U_end_MiB'] <= r['L0_MiB'] + 0.05 * heap
                P['U_end_le_0.70H'] = r['U_end_MiB'] <= 0.70 * heap
            if r.get('scan'):
                P['regions_in_end_dump'] = r['scan']['region_arrays']
                P['regions_ok'] = r['scan']['region_arrays'] <= 200
            P['no_gc_loss'] = not r['gc_loss']
    r['P'] = P
    return r


if __name__ == '__main__':
    for lab in sys.argv[2:]:
        try:
            print(json.dumps(analyze(sys.argv[1], lab)))
        except Exception as e:
            print(json.dumps({'label': lab, 'error': repr(e)}))
