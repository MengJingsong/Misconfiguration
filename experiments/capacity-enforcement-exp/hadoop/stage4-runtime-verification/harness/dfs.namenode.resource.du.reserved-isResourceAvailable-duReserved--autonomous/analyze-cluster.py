# Cluster-tier analysis for order 38 (B3f as amended D1-8/D1-9). Usage: python3 -I analyze-cluster.py <dir with samples.csv, cluster-run.log, nn-resource-lines.txt>
import calendar, csv, re, sys, time
D = sys.argv[1]; MIB = 1048576
S = list(csv.DictReader(open(D + '/samples.csv')))
for s in S:
    for k in ('ms', 'avail', 'inprog_len', 'inprog_valid', 'edits_total_len'): s[k] = int(s[k])
    s['txid'] = int(s['txid']) if s['txid'] not in ('', 'down') else None
log = open(D + '/cluster-run.log').read().splitlines()
def note(pat):
    return [l for l in log if re.search(pat, l)]
def nv(line, key):
    m = re.search(key + r'=(\S+)', line); return m.group(1) if m else None
cal = note(r'## calibration:')[0]; b = float(nv(cal, 'b')); N = int(nv(cal, 'N'))
print('calibration: %s' % cal[cal.find('dtxid'):cal.find('  [')])
RB = {'r0': 0, 'r100': 100 * MIB, 'r130': 130 * MIB, 'r130s': 130 * MIB}
IV = {'r0': 1.0, 'r100': 1.0, 'r130': 1.0, 'r130s': 5.0}
nnl = open(D + '/nn-resource-lines.txt').read().splitlines()
def lms(l):
    m = re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),(\d{3})', l)
    return calendar.timegm(time.strptime(m.group(1), '%Y-%m-%d %H:%M:%S')) * 1000 + int(m.group(2)) if m else None
res = {}
for tag in ('r0', 'r100', 'r130', 'r130s'):
    R = RB[tag]; iv = IV[tag]
    st = note(r'## bench %s start' % tag)[0]; sp = note(r'## bench %s stop' % tag)[0]
    a0, e0, v0, x0 = int(nv(st, 'avail')), int(nv(st, 'E')), int(nv(st, 'V')), int(nv(st, 'txid'))
    a1, e1, v1, x1 = int(nv(sp, 'avail')), int(nv(sp, 'E')), int(nv(sp, 'V')), int(nv(sp, 'txid'))
    t0 = int(nv(st, 'ms')); t1 = int(nv(sp, 'ms'))
    work = [s for s in S if s['phase'] == tag + '-work']
    win = [s for s in S if s['phase'] == tag + '-window']
    safe_rows = [s for s in work + win if s['FSState'] == 'safeMode']
    first_safe = safe_rows[0] if safe_rows else None
    first_below = next((s for s in work + win if s['avail'] < R), None)
    pre = [s for s in work if s['FSState'] == 'Operational' and s['txid'] is not None and (first_safe is None or s['ms'] < first_safe['ms'])]
    rate = (pre[-1]['txid'] - x0) / ((pre[-1]['ms'] - t0) / 1000.0) if pre and pre[-1]['ms'] > t0 else float('nan')
    H = a0 - R; dE = e1 - e0; dV = v1 - v0
    bound = MIB + b * rate * iv
    out = {'H': H, 'dE': dE, 'dV': dV, 'rate': rate, 'bound': bound, 'a1': a1, 'ops': x1 - x0}
    print('== %s R=%d (%.0f MiB) interval=%.0f s: avail at start=%d (%.3f MiB) H=%.3f MiB; stop: %s' % (tag, R, R / MIB, iv, a0, a0 / MIB, H / MIB, sp[sp.find('stop:') + 6:sp.find(' txid')]))
    print('   ops (dtxid)=%d  dE=%d (%.3f MiB) dV=%d (%.3f MiB) final U=%d (%.3f MiB)  mean rate before trip=%.0f ops/s' % (x1 - x0, dE, dE / MIB, dV, dV / MIB, a1, a1 / MIB, rate))
    if R > 0:
        exc = dE - H; lo = R - MIB - b * rate * iv
        print('   excess dE-H=%d (%.3f MiB)  bound 1MiB+b*rate*iv=%d (%.3f MiB)  within: %s;  final U in [R-1MiB-b*rate*iv, R)=[%d,%d): %s (R-U=%.3f MiB)'
              % (exc, exc / MIB, bound, bound / MIB, exc <= bound, lo, R, lo <= a1 < R, (R - a1) / MIB))
        out['exc'] = exc
        if first_below and first_safe:
            print('   first sample U<R at %s (row ms %d); first FSState=safeMode at %s; rows apart=%d' % (first_below['utc'], first_below['ms'], first_safe['utc'],
                  [s['ms'] for s in S].index(first_safe['ms']) - [s['ms'] for s in S].index(first_below['ms'])))
        # NN log lines in [t0, t1+60s]
        w = [l for l in nnl if lms(l) and t0 - 2000 <= lms(l) <= t1 + 1000]
        wb = [l for l in w if 'below the configured reserved amount' in l]; we = [l for l in w if 'Entering safe mode' in l]
        if wb: print('   NN WARN first: %s' % wb[0][:23] + ' ' + wb[0][wb[0].find('Space available'):][:120])
        if we: print('   NN "Entering safe mode" first: %s (%+d ms after the WARN)' % (we[0][:23], lms(we[0]) - lms(wb[0]) if wb else 0))
    else:
        print('   safeMode rows during work/window: %d; dE vs b*N=%.3f MiB' % (len(safe_rows), b * N / MIB))
    if win:
        tx = sorted({s['txid'] for s in win}); el = sorted({s['edits_total_len'] for s in win}); av = [s['avail'] for s in win]
        print('   window 60 s: rows=%d FSState=%s txid values=%s edits_total_len values=%s avail spread=%d B' % (len(win), sorted({s['FSState'] for s in win}), tx[:4], el[:4], max(av) - min(av)))
    for l in note(r'probe %s-' % tag): print('   ' + l[3:l.find('  [')][:200])
    res[tag] = out
print('== across: dE r0=%.3f > r100=%.3f > r130=%.3f MiB: %s; r130s dE=%.3f MiB excess r130s=%.3f vs r130=%.3f MiB' % (
    res['r0']['dE'] / MIB, res['r100']['dE'] / MIB, res['r130']['dE'] / MIB, res['r0']['dE'] > res['r100']['dE'] > res['r130']['dE'],
    res['r130s']['dE'] / MIB, res['r130s'].get('exc', 0) / MIB, res['r130'].get('exc', 0) / MIB))
print('   stop point difference r130 - r100 final U = %.3f MiB (R difference 30 MiB)' % ((res['r130']['a1'] - res['r100']['a1']) / MIB))
for l in note(r'manual-leave|poll manual-leave|saveNamespace probe|recovery r|after-mkdir|filler freed|fallback mkdir|NN JMX up'):
    if 'poll' in l: continue
    print('  ' + l[:230])
for tag in ('r100', 'r130'):
    p = [l for l in log if l.startswith('  poll manual-leave-' + tag)]
    st = [l.split('FSState=')[1] for l in p]
    print('  manual leave %s: %d polls, states in order (run-length): %s' % (tag, len(p), [(k, st.count(k)) for k in dict.fromkeys(st)] if st else None))
    if p:
        first_ms = int(p[0].split('ms=')[1].split()[0]); back = next((l for l in p if 'safeMode' in l and p.index(l) > next((i for i, x in enumerate(p) if 'Operational' in x), 10**9)), None)
        print('    first poll %s; first Operational poll: %s; back to safeMode: %s' % (p[0][2:60], next((l[2:60] for l in p if 'Operational' in l), None), back[2:60] if back else None))
# startup run
st = [s for s in S if s['phase'].startswith('r200')]
up = [s for s in st if s['FSState'] not in ('down', '')]
if up:
    f = up[0]
    print('== r200 startup: first JMX row %s FSState=%s low=%s avail=%d E=%d txid=%s' % (f['utc'], f['FSState'], f['lowtip'], f['avail'], f['edits_total_len'], f['txid']))
    last = [s for s in st if s['phase'] == 'r200-window'][-1]
    print('   end of window: FSState=%s avail=%d E=%d txid=%s  dE=%d dtxid=%s; states seen=%s' % (last['FSState'], last['avail'], last['edits_total_len'], last['txid'],
          last['edits_total_len'] - f['edits_total_len'], (last['txid'] - f['txid']) if f['txid'] is not None else None, sorted({(s['phase'], s['FSState'], s['lowtip']) for s in st})))
