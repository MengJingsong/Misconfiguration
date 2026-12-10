#!/usr/bin/env python3
"""OOM-exp hbase:U12 analysis (design §2.7; FROZEN with the design: sha256 recorded in the case file §2.9).

  analyze.py --predict D BN          prediction lines for a run (D = Netty direct limit, BN = idle nettyDirectMemoryUsage)
  analyze.py --run <run dir>         one run -> JSON on stdout (endpoint, label, victim rates, U/K readings)
  analyze.py --summary <runs dir>    every run's endpoint, then n/N per (arm, budget)
  analyze.py --selftest              runs --run on every known-answer folder in kat/ and compares with its expected.json

Endpoint rules (§2.7, decided before any reading):
  heap-OOM-exit                 RS process gone AND a 'Java heap space' OutOfMemoryError in rs.out / the RS log
  RS-exit-other                 RS process gone without that line
  direct-OOM-service-affected   RS up, >= 1 OutOfDirectMemoryError line, and >= 1 victim op type (stream:op with >= 3
                                attempts in the window) at <= 50 % success in the window W (hold arms: H = [T_H, T_H+180 s];
                                complete arms: P = [last byte, +60 s]) while every op type had >= 99 % in B
  direct-OOM-gap-only           RS up, >= 1 OutOfDirectMemoryError line, no op type <= 50 % in W
  none                          otherwise
endpoint_reached = heap-OOM-exit or direct-OOM-service-affected (owner ruling 1 for the direct form).
baseline_ok = every op type with >= 3 attempts in B at >= 99 %; a run with baseline_ok false is invalid (repeat it).
"""
import glob, json, os, re, statistics, sys

MiB, GiB = 1 << 20, 1 << 30
DECL = 0x7FFFFFF0
RUNGS = [DECL - MiB, GiB, 512 * MiB, 256 * MiB, 64 * MiB, 16 * MiB, 4 * MiB, MiB]
HOLD_MS, POST_MS = 180000, 60000


def predict(D, BN):
    """Sequential greedy model: a stalled connection that grows to G needs ~2G at its last 4-MiB reallocation step
    (old + new buffer), so connection i is held iff held_bytes + 2G + BN <= D; a failed one frees its memory."""
    out, held = [], 0
    for G in RUNGS:
        n = 0
        while held + 2 * G + BN <= D:
            held += G
            n += 1
        out.append((G, n))
    nb = out[0][1]
    print(f'D={D} ({D / GiB:.2f} GiB) BN={BN} ({BN / MiB:.1f} MiB)')
    print('hold model (sequential): ' + ', '.join(f'{G // MiB} MiB x{n}' for G, n in out) +
          f' -> held {held / GiB:.2f} GiB, headroom {(D - BN - held) / MiB:.1f} MiB before the sub-MiB rungs')
    print(f'first refusal in bulk at connection #{nb + 1}')
    print(f'BULK_FIXED={nb + 1}')
    heapfit = 'needs D >= 2*DECL+BN = %.2f GiB' % ((2 * DECL + BN) / GiB)
    print(f'complete mode (k=1, DECL={DECL}): frame can complete iff D >= 2*DECL + BN ({heapfit}): '
          f'{"yes" if D >= 2 * DECL + BN else "no -> direct OOM in growth first"}')


def load_times(r):
    t = {}
    p = os.path.join(r, 'out', 'times.txt')
    if os.path.exists(p):
        for kv in open(p).read().split():
            if '=' in kv:
                k, v = kv.split('=', 1)
                t[k] = v
    return t


def num(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def victim(r):
    rows = []
    p = os.path.join(r, 'out', 'control.csv')
    if not os.path.exists(p):
        return rows
    for ln in open(p, errors='replace'):
        if ln.startswith('#') or not ln.strip():
            continue
        f = ln.rstrip('\n').split(',', 5)
        if len(f) < 5:
            continue
        try:
            rows.append((int(f[0]), f[1] + ':' + f[2], f[3] == '1', int(f[4]), f[5] if len(f) > 5 else ''))
        except ValueError:
            pass
    return rows


def rates(rows, a, b):
    d = {}
    for t, op, ok, lat, ex in rows:
        if a <= t < b:
            x = d.setdefault(op, [0, 0, []])
            x[0] += 1
            x[1] += ok
            if ok:
                x[2].append(lat)
    out = {}
    for op, (n, k, lats) in sorted(d.items()):
        lats.sort()
        out[op] = {'n': n, 'ok': k, 'rate': round(k / n, 4),
                   'p50_ms': lats[len(lats) // 2] if lats else None,
                   'p99_ms': lats[min(len(lats) - 1, int(0.99 * len(lats)))] if lats else None}
    return out


def attacker(r):
    ph, conns = {}, {'held': 0, 'refused': 0}
    p = os.path.join(r, 'out', 'attacker.tsv')
    if not os.path.exists(p):
        return ph, conns
    for ln in open(p, errors='replace'):
        f = ln.rstrip('\n').split('\t')
        if f[0] == 'PHASE' and len(f) >= 3:
            ph.setdefault(f[1], (int(f[2]), f[3] if len(f) > 3 else ''))
        elif f[0] == 'CONN' and len(f) >= 9:
            if f[8] == 'held':
                conns['held'] += 1
            elif f[8] in ('closed-during-send', 'closed-after'):
                conns['refused'] += 1
    return ph, conns


def jmx(r, a, b):
    peak, qmax, heap = None, None, None
    p = os.path.join(r, 's', 'jmx.jsonl')
    if not os.path.exists(p):
        return peak, qmax, heap
    for ln in open(p, errors='replace'):
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        if not (a <= d.get('t', 0) < b):
            continue
        v = d.get('nettyDirectMemoryUsage')
        if v is not None:
            peak = v if peak is None else max(peak, v)
        q = d.get('queueSize')
        if q is not None:
            qmax = q if qmax is None else max(qmax, q)
        h = d.get('heap_used')
        if h is not None:
            heap = h if heap is None else max(heap, h)
    return peak, qmax, heap


def readall(*ps):
    s = ''
    for p in ps:
        if os.path.exists(p):
            s += open(p, errors='replace').read() + '\n'
    return s


def analyze(r):
    t = load_times(r)
    kind = t.get('KIND', 'hold')
    T_B, T_A, T_C = num(t.get('T_B')), num(t.get('T_A')), num(t.get('T_C'))
    ph, conns = attacker(r)
    if kind == 'hold':
        T_H = num(t.get('T_H')) or (ph['HOLD-START'][0] if 'HOLD-START' in ph else None)
        W = (T_H, T_H + HOLD_MS) if T_H else (T_A, T_C or T_A)
    else:
        T_L = ph['LAST-BYTES'][0] if 'LAST-BYTES' in ph else T_A
        W = (T_L, T_L + POST_MS)
    rows = victim(r)
    rb = rates(rows, T_B or 0, T_A or 0)
    rw = rates(rows, W[0] or 0, W[1] or 0)
    baseline_ok = bool(rb) and all(v['rate'] >= 0.99 for v in rb.values() if v['n'] >= 3)
    affected = sorted(op for op, v in rw.items() if v['n'] >= 3 and v['rate'] <= 0.5)
    all_down = bool(rw) and all(v['rate'] <= 0.10 for v in rw.values() if v['n'] >= 3)
    logs = readall(os.path.join(r, 'out', 'rs-log-hits.txt'), os.path.join(r, 'out', 'rs.out'))
    n_direct = len(re.findall(r'OutOfDirectMemoryError', logs))
    heap_oom = bool(re.search(r'OutOfMemoryError: Java heap space', logs))
    killed = bool(re.search(r'kill -9', logs))
    n_toolong = len(re.findall(r'TooLongFrameException', logs))
    m = re.search(r'OutOfDirectMemoryError: failed to allocate (\d+) byte\(s\) of direct memory \(used: (\d+), max: (\d+)\)', logs)
    first_direct = {'alloc': int(m.group(1)), 'used': int(m.group(2)), 'max': int(m.group(3))} if m else None
    rs_exit = t.get('RS_EXIT', 'none')
    exited = rs_exit not in ('none', '', None)
    if exited and heap_oom:
        ep = 'heap-OOM-exit'
    elif exited:
        ep = 'RS-exit-other'
    elif n_direct > 0 and affected and baseline_ok:
        ep = 'direct-OOM-service-affected'
    elif n_direct > 0:
        ep = 'direct-OOM-gap-only'
    else:
        ep = 'none'
    reached = ep in ('heap-OOM-exit', 'direct-OOM-service-affected')
    if ep == 'heap-OOM-exit':
        label = 'heap OOM (Java heap space), RS exited' + (' (kill -9)' if killed else '')
    elif ep == 'direct-OOM-service-affected':
        label = ('direct OOM, daemon up but unavailable to ' + ('all' if all_down else 'other') + ' users (' +
                 ', '.join(f'{op} {rw[op]["rate"] * 100:.0f}%' for op in affected) + ')')
    elif ep == 'direct-OOM-gap-only':
        label = 'direct OOM, RS up, no victim op type <= 50% (ruling 1 not met)'
    elif ep == 'RS-exit-other':
        label = 'RS exited without a Java heap space line'
    else:
        label = 'no endpoint'
    D = num(t.get('D'))
    peak, qmax, heapmax = jmx(r, W[0] or 0, W[1] or 0)
    return {'run': t.get('RUN', os.path.basename(r.rstrip('/'))), 'arm': t.get('ARM'), 'budget': t.get('BUDGET'),
            'kind': kind, 'endpoint': ep, 'endpoint_reached': reached, 'label': label,
            'baseline_ok': baseline_ok, 'valid': baseline_ok, 'window': list(W),
            'rs_exit_ms': rs_exit, 'direct_oom_lines': n_direct, 'first_direct_oom': first_direct,
            'heap_oom_line': heap_oom, 'kill9_line': killed, 'toolong_lines': n_toolong,
            'netty_peak_in_W': peak, 'headroom_in_W': (D - peak) if (D and peak is not None) else None,
            'queueSize_max_in_W': qmax, 'heap_used_max_in_W': heapmax,
            'attacker_conns': conns, 'attacker_phases': {k: v[1] for k, v in ph.items()},
            'victim_B': rb, 'victim_W': rw, 'affected_ops': affected}


def summary(d):
    res = []
    for r in sorted(glob.glob(os.path.join(d, '*'))):
        if os.path.exists(os.path.join(r, 'out', 'times.txt')):
            a = analyze(r)
            res.append(a)
            print(f"{a['run']:16} {a['arm']:4} {a['budget']:4} valid={a['valid']!s:5} {a['endpoint']:28} {a['label']}")
    agg = {}
    for a in res:
        if not a['valid']:
            continue
        k = (a['arm'], a['budget'])
        x = agg.setdefault(k, [0, 0])
        x[0] += a['endpoint_reached']
        x[1] += 1
    for (arm, b), (n, N) in sorted(agg.items()):
        print(f'{arm} {b}: endpoint reached {n}/{N}')


def selftest():
    here = os.path.dirname(os.path.abspath(__file__))
    bad = 0
    for k in sorted(glob.glob(os.path.join(here, 'kat', 'kat-*'))):
        exp = json.load(open(os.path.join(k, 'expected.json')))
        got = analyze(k)
        diff = {f: (exp[f], got.get(f)) for f in exp if got.get(f) != exp[f]}
        print(f"{'PASS' if not diff else 'FAIL'} {os.path.basename(k)}" + (f' {diff}' if diff else ''))
        bad += bool(diff)
    print('selftest', 'OK' if not bad else f'{bad} FAILED')
    return bad


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--predict']:
        predict(int(a[1]), int(a[2]))
    elif a[:1] == ['--run']:
        print(json.dumps(analyze(a[1]), indent=1))
    elif a[:1] == ['--summary']:
        summary(a[1])
    elif a[:1] == ['--selftest']:
        sys.exit(1 if selftest() else 0)
    else:
        sys.exit(__doc__)
