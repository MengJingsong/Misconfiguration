#!/usr/bin/env python3
"""OOM-exp hbase:C10 per-run summary. Usage: summarize.py <run dir>
Windows (op start time = CSV time - latency): B = [T_B, T_A); A = attack build-up [T_A, T_H); H = [T_H, T_HE) minus
[T_HISTO - 5 s, T_HISTO_END + 5 s] when a histogram ran; R = [T_C, T_C + 60 s).
"""
import json, os, re, sys
from collections import defaultdict

R = sys.argv[1]
O = os.path.join(R, 'out')
M = 1 << 20


def rd(p):
    try:
        return open(p).read()
    except OSError:
        return ''


ep = rd(os.path.join(O, 'endpoint.txt')).splitlines()
hdr = dict(kv.split('=', 1) for kv in ep[0].split() if '=' in kv) if ep else {}
runlog = rd(os.path.join(R, 'run.log'))
T_B, T_A, T_C = int(hdr['T_B']), int(hdr['T_A']), int(hdr['T_C'])
att = [l.split('\t') for l in rd(os.path.join(O, 'attacker.tsv')).splitlines() if l]
ph = {}
for f in att:
    if f[0] == 'PHASE':
        ph.setdefault(f[1], (int(f[2]), f[3] if len(f) > 3 else ''))
T_H = ph.get('HOLD-START', (T_C, ''))[0]
T_HE = ph.get('HOLD-END', (T_C, ''))[0]
ex = None
m = re.search(r'H\+170 jmap -histo:live start\n.*histo done \((\d+) ms\) T_HISTO=(\d+)', runlog)
if m:
    ex = (int(m.group(2)) - 5000, int(m.group(2)) + int(m.group(1)) + 5000)

W = {'B': (T_B, T_A), 'A': (T_A, T_H), 'H': (T_H, T_HE), 'R': (T_C, T_C + 60000)}
st = defaultdict(lambda: [0, 0, []])  # (win, stream, op) -> ok, n, lat
fails = defaultdict(lambda: defaultdict(int))
rows = []
for l in rd(os.path.join(O, 'control.csv')).splitlines():
    if not l or l.startswith('#'):
        continue
    p = l.split(',', 5)
    t, s, op, ok, lat = int(p[0]), p[1], p[2], int(p[3]), int(p[4])
    t0 = t - lat
    rows.append((t0, t, s, op, ok, lat, p[5] if len(p) > 5 else ''))
    for w, (a, b) in W.items():
        if a <= t0 < b:
            if w == 'H' and ex and ex[0] <= t0 < ex[1]:
                continue
            x = st[(w, s, op)]
            x[0] += ok
            x[1] += 1
            x[2].append(lat)
            if not ok:
                fails[(w, s, op)][re.sub(r':.*', '', p[5])[:60]] += 1


def p99(v):
    if not v:
        return '-'
    v = sorted(v)
    return v[min(len(v) - 1, int(0.99 * len(v)))]


print(f'== {os.path.basename(R)}  HEAP={hdr.get("HEAP")} BUILD={hdr.get("BUILD")} MODE={hdr.get("MODE")} '
      f'D={int(hdr.get("D", 0)) / M:.1f} MiB B={int(hdr.get("BN", 0)) / M:.1f} MiB CMAX={hdr.get("CMAX")} E={hdr.get("E")}')
print(f'   windows (s from T_A): B {(T_B - T_A) / 1e3:.0f}..0  A 0..{(T_H - T_A) / 1e3:.1f}  H ..{(T_HE - T_A) / 1e3:.1f}  '
      f'C {(T_C - T_A) / 1e3:.1f}  excluded(histo) {"%.1f..%.1f" % ((ex[0] - T_A) / 1e3, (ex[1] - T_A) / 1e3) if ex else "-"}')
print('   RS_EXIT=%s RS_UP_AT_END=%s' % (hdr.get('RS_EXIT'), hdr.get('RS_UP_AT_END')))
for l in ep[1:6]:
    print('   ' + l)
# attacker
conns = [f for f in att if f[0] == 'CONN']
byph = defaultdict(lambda: defaultdict(int))
for f in conns:
    byph[f[2]][f[7]] += 1
print('   attacker: ' + '; '.join(f'{k}: ' + ','.join(f'{s}={n}' for s, n in v.items()) for k, v in byph.items()))
bulk = [f for f in conns if f[2] == 'bulk']
fc = next((f for f in bulk if f[7] != 'held'), None)
if fc:
    print(f'   bulk first non-held: #{fc[1]} state={fc[7]} sent={int(fc[4]) / M:.1f} MiB at +{(int(fc[6]) - T_A) / 1e3:.1f} s err={fc[9] if len(fc) > 9 else ""}')
for k in ('BULK-END', 'LADDER-END', 'HOLD-START', 'HOLD-END', 'CLOSED-ALL'):
    if k in ph:
        print(f'   {k} +{(ph[k][0] - T_A) / 1e3:.1f} s {ph[k][1]}')
for f in att:
    if f[0] == 'PHASE' and f[1] in ('RUNG-END', 'HOLD-TICK'):
        print(f'     {f[1]} +{(int(f[2]) - T_A) / 1e3:.1f} s {f[3]}')
cl = [f for f in conns if f[7] == 'closed-later']
if cl:
    print(f'   held connections later closed by the server: {len(cl)} (first at +{(min(int(f[8]) for f in cl) - T_A) / 1e3:.1f} s)')
# samplers
J = []
for l in rd(os.path.join(R, 's', 'jmx.jsonl')).splitlines():
    try:
        J.append(json.loads(l))
    except Exception:
        pass


def win(rows_, a, b):
    return [r for r in rows_ if a <= r['t'] < b]


def mx(rows_, k):
    v = [r[k] for r in rows_ if k in r]
    return max(v) if v else None


def mn(rows_, k):
    v = [r[k] for r in rows_ if k in r]
    return min(v) if v else None


pre = win(J, T_B, T_A)
hold = win(J, T_H, T_HE)
for lab, rr in (('pre(B)', pre), ('A', win(J, T_A, T_H)), ('H', hold), ('R', win(J, T_C, T_C + 60000))):
    if not rr:
        continue
    print(f'   jmx {lab}: nettyDirect max {(mx(rr, "nettyDirectMemoryUsage") or 0) / M:.1f} MiB min {(mn(rr, "nettyDirectMemoryUsage") or 0) / M:.1f}; '
          f'conns max {mx(rr, "numOpenConnections")}; queueSize max {mx(rr, "queueSize")}; nio direct max {(mx(rr, "nio_direct_used") or 0) / M:.1f} MiB; '
          f'heap used max {(mx(rr, "heap_used") or 0) / M:.0f} MiB; fds max {mx(rr, "fds")}; numRS min {mn(rr, "numRegionServers")}')
N = []
for l in rd(os.path.join(R, 's', 'nmt.txt')).splitlines():
    m = re.match(r'(\d+) total_committed_MB=(\d+) internal_committed_MB=(\d+)', l)
    if m:
        N.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
if N:
    b = [n for n in N if n[0] < T_A]
    base = b[-1] if b else N[0]
    def nw(a, c):
        v = [n for n in N if a <= n[0] < c]
        return (max(x[2] for x in v) - base[2], max(x[1] for x in v) - base[1]) if v else (None, None)
    print(f'   NMT Internal committed base {base[2]} MB; delta max in A {nw(T_A, T_H)[0]}, H {nw(T_H, T_HE)[0]}, R {nw(T_C, T_C + 60000)[0]} MB; '
          f'Total delta max A {nw(T_A, T_H)[1]} H {nw(T_H, T_HE)[1]} MB')
    end_bulk = ph.get('BULK-END', (None,))[0]
    if end_bulk:
        v = [n for n in N if n[0] >= end_bulk]
        if v:
            print(f'   NMT Internal delta at first sample after bulk end: {v[0][2] - base[2]} MB')
RS = [tuple(map(int, l.split())) for l in rd(os.path.join(R, 's', 'rss.txt')).splitlines() if len(l.split()) == 3]
if RS:
    rb = [r for r in RS if r[0] < T_A]
    print(f'   RSS base {(rb[-1][1] if rb else RS[0][1]) // 1024} MiB, max {max(r[1] for r in RS) // 1024} MiB; VmSwap max {max(r[2] for r in RS)} kB')
# victims
print('   control client (ok/n, p99 ms) per window:')
ops = [('warm', 'get1k'), ('warm', 'put1k'), ('warm', 'scan1m'), ('warm', 'put256k'), ('cold', 'get1k'), ('cold', 'scan1m'), ('cold', 'connect')]
for w in ('B', 'A', 'H', 'R'):
    cells = []
    for s, op in ops:
        x = st.get((w, s, op))
        if x and x[1]:
            cells.append(f'{s}.{op} {x[0]}/{x[1]} ({100 * x[0] / x[1]:.0f}%, p99 {p99(x[2])})')
    print(f'     {w}: ' + '; '.join(cells))
for k, v in sorted(fails.items()):
    if k[0] in ('H', 'A'):
        print(f'     fail {k[0]} {k[1]}.{k[2]}: ' + '; '.join(f'{e} x{n}' for e, n in sorted(v.items(), key=lambda z: -z[1])[:3]))
# recovery: first time after T_C from which every op (all streams) succeeds
after = sorted([r for r in rows if r[0] >= T_C])
lastfail = max([r[0] for r in after if not r[4]], default=None)
print(f'   recovery: last failing op start after T_C: {"none" if lastfail is None else "+%.1f s" % ((lastfail - T_C) / 1e3)}')
