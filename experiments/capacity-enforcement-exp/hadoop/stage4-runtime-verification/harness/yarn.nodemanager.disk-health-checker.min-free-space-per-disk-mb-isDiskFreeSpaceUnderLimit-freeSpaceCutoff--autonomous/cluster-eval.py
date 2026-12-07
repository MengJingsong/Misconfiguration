#!/usr/bin/env python3
"""Order 61 cluster-tier evaluator: B3f bands (A6) and B3g rows K0-K6 (A7). Usage: cluster-eval.py <logs/cluster dir>"""
import glob, os, re, sys, calendar, time
L = sys.argv[1]; MIB = 1048576; A = 200
def df(arm):
    rows = []
    for ln in open(os.path.join(L, 'df-%s.csv' % arm)):
        p = ln.strip().split(',')
        if len(p) < 5: continue
        t, bav, bs, blocks, bfree = float(p[0]), int(p[1]), int(p[2]), int(p[3]), int(p[4])
        rows.append((t, bav * bs // MIB, blocks * bs // MIB))
    return rows
def nodes(arm):
    out = []
    for ln in open(os.path.join(L, 'node-%s.csv' % arm)):
        t, _, rest = ln.partition(',')
        m = re.search(r'"state":"([A-Z_]+)"', rest)
        out.append((float(t), m.group(1) if m else '?', rest.strip()[:200]))
    return out
def logts(line):
    m = re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),(\d{3})', line)
    if not m: return None
    return calendar.timegm(time.strptime(m.group(1), '%Y-%m-%d %H:%M:%S')) + int(m.group(2)) / 1000.0
def meta(arm):
    s = open(os.path.join(L, 'meta-%s.txt' % arm)).read()
    return float(re.search(r'start=([0-9.]+)', s).group(1))
def lines(path, pat):
    if not os.path.exists(path): return []
    return [l.rstrip() for l in open(path, errors='replace') if re.search(pat, l)]
res = {}; invalid = []
for arm, N in (('N0', 0), ('N512', 512), ('N1024', 1024), ('PC', None)):
    try:
        d = df(arm); nd = nodes(arm); start = meta(arm)
    except Exception as e:
        invalid.append('%s files missing: %s' % (arm, e)); continue
    nm = os.path.join(L, 'nm-%s.log' % arm); rm = os.path.join(L, 'rm-%s.log' % arm)
    first_nm = next((logts(l) for l in open(nm, errors='replace') if logts(l)), None) if os.path.exists(nm) else None
    off = round((first_nm - d[0][0]) / 3600.0) * 3600 if first_nm else 0  # daemon log clock offset (UTC naive)
    pre = [r for r in d if r[0] <= start] or d[:1]
    U0 = pre[-1][1]; T = d[0][2]
    thr = N if N is not None else T / 2.0
    mn = min(r[1] for r in d); t_min = next(r[0] for r in d if r[1] == mn)
    cross = next((r[0] for r in d if r[1] < thr), None)
    final = d[-1][1]
    # write rate: decline over the 20 s before the crossing (or before the minimum for N0)
    tref = cross if (cross and N) else t_min
    win = [r for r in d if tref - 20 <= r[0] <= tref]
    rate = (win[0][1] - win[-1][1]) / (win[-1][0] - win[0][0]) if len(win) > 2 and win[-1][0] > win[0][0] else float('nan')
    fsl = lines(nm, r'free space below limit')
    usl = lines(nm, r'used space above threshold')
    t_line = None
    key = fsl if N is not None else usl
    if key: t_line = logts(key[0]) - off
    unh = [t for t, s, _ in nd if s == 'UNHEALTHY']
    t_unh = unh[0] if unh else None
    end_state = nd[-1][1] if nd else '?'
    run_after = [t for t, s, _ in nd if s == 'RUNNING' and t_unh and t > t_unh]
    cl = os.path.join(L, 'containerlogs-%s' % arm)
    enospc = []; exitst = []
    for f in glob.glob(cl + '/**/*', recursive=True):
        if os.path.isfile(f):
            for l in open(f, errors='replace'):
                if re.search(r'dd failed|No space left', l): enospc.append(os.path.basename(f) + ': ' + l.strip()[:120])
                m = re.search(r'exitStatus=(-?\d+)', l)
                if m: exitst.append(int(m.group(1)))
    rmu = lines(rm, r'reported UNHEALTHY'); rmk = lines(rm, r'RUNNING to KILLED|lost\* node')
    r = dict(N=N, U0=U0, T=T, thr=thr, min=mn, t_min=t_min, cross=cross, final=final, rate=rate, fsl=len(fsl), usl=len(usl),
             fsl_first=(fsl[0][:200] if fsl else ''), usl_first=(usl[0][:200] if usl else ''),
             lag_line=(t_line - cross if (t_line and cross) else None), t_unh=t_unh, lag_unh=(t_unh - cross if (t_unh and cross) else None),
             lag_min=(t_min - cross if cross else None), end_state=end_state, recovered=bool(run_after), enospc=enospc[:3],
             exitst=sorted(set(exitst)), rm_unhealthy=len(rmu), rm_killed=len(rmk), decline=U0 - mn, offset_h=off / 3600)
    res[arm] = r
    print('%-6s U0=%d T=%d thr=%.1f min=%d D=%d final=%d rate=%.1f MiB/s cross=%s lag_line=%s lag_unh=%s lag_min=%s fsl=%d usl=%d unhealthy=%s end=%s recovered=%s exitStatus=%s rmUnhealthy=%d rmKilled=%d logoff=%+dh' % (
        arm, U0, T, thr, mn, U0 - mn, final, rate, ('%.1f' % (cross - start)) if cross else None,
        ('%.1f' % r['lag_line']) if r['lag_line'] is not None else None, ('%.1f' % r['lag_unh']) if r['lag_unh'] is not None else None,
        ('%.1f' % r['lag_min']) if r['lag_min'] is not None else None, r['fsl'], r['usl'], bool(t_unh), end_state, r['recovered'], r['exitst'], r['rm_unhealthy'], r['rm_killed'], r['offset_h']))
    if r['fsl_first']: print('       first free-space line: ' + r['fsl_first'])
    if r['usl_first']: print('       first utilization line: ' + r['usl_first'])
    for e in enospc[:3]: print('       ENOSPC: ' + e)
# rows
for arm, r in res.items():
    if not (1800 <= r['U0'] <= 2100): invalid.append('%s U0 %d outside [1800, 2100]' % (arm, r['U0']))
    if r['decline'] < 300: invalid.append('%s decline %d < 300 MiB (workload did not run)' % (arm, r['decline']))
for arm in ('N0', 'N512', 'N1024'):
    if arm in res and res[arm]['usl']: invalid.append('%s has a utilization line (isolation failed)' % arm)
k1 = []
if 'N0' in res:
    n0 = res['N0']
    if n0['min'] >= 64: k1.append('N0 min avail %d >= 64 MiB' % n0['min'])
    if n0['fsl']: k1.append('N0 has a free-space line')
if 'PC' in res:
    pc = res['PC']
    if not pc['usl']: k1.append('PC has no utilization line')
    if not (pc['thr'] - A <= pc['min'] < pc['thr']): k1.append('PC min %d outside [%.1f, %.1f)' % (pc['min'], pc['thr'] - A, pc['thr']))
k2 = [a for a in ('N512', 'N1024') if a in res and res[a]['min'] < 64]
k4m = []
for a in ('N512', 'N1024'):
    if a not in res: continue
    r = res[a]; N = r['N']
    if not r['fsl']: k4m.append('%s no free-space line' % a)
    if not (N - A <= r['min'] < N): k4m.append('%s min %d outside [%d, %d)' % (a, r['min'], N - A, N))
    if not r['t_unh']: k4m.append('%s node never UNHEALTHY' % a)
    if r['enospc']: k4m.append('%s ENOSPC in container logs' % a)
    if not (r['final'] >= N and r['end_state'] == 'RUNNING' and r['recovered']): k4m.append('%s no recovery (final %d, end %s)' % (a, r['final'], r['end_state']))
    if r['lag_line'] is None or r['lag_line'] > 6: k4m.append('%s free-space line lag %s > 6 s' % (a, r['lag_line']))
rel = None
if 'N512' in res and 'N1024' in res:
    rel = res['N512']['decline'] - res['N1024']['decline']
    print('relation D(512) - D(1024) = %d MiB (band [%d, %d])' % (rel, 512 - A, 512 + A))
    if not (512 - A <= rel <= 512 + A): k4m.append('relation %d outside band' % rel)
k5ok = ('N512' in res and 'N1024' in res and all(res[a]['fsl'] and res[a]['min'] >= 64 and not res[a]['enospc'] for a in ('N512', 'N1024'))
        and res['N1024']['min'] - res['N512']['min'] >= 256)
if invalid or len(res) < 4: row = 'K0 Invalid'
elif k1: row = 'K1 Not confirmed - undetermined (control)'
elif k2: row = 'K2 Refuted - does not cap'
elif not k4m: row = 'K4 Confirmed - caps'
elif k5ok: row = 'K5 Confirmed - caps (soft: a K4 band missed; to section D)'
else: row = 'K6 Not confirmed - undetermined'
for x in invalid: print('INVALID:', x)
for x in k1: print('K1:', x)
for x in k2: print('K2:', x)
for x in k4m: print('K4 miss:', x)
print('ROW:', row)
