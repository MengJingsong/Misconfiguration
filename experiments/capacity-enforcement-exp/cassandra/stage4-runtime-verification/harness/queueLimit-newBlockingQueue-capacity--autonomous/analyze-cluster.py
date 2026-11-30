#!/usr/bin/env python3
"""Order 137 stage 4, cluster tier: readings and S4-A5 labels from the raw arm folders.
Usage: python3 -I analyze-cluster.py <cluster-dir>   (folders Cbase, C1, C2, C0, C1-r2, C2-r2)
Definitions are those of amendment S4-A5 (frozen 2026-11-29 before any reading)."""
import glob, os, re, statistics as st, sys

MiB = 1048576.0
root = sys.argv[1]


def lsq(xs, ys):
    n = len(xs)
    if n < 2:
        return float('nan')
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else float('nan')


def load(arm):
    d = os.path.join(root, arm)
    if not os.path.isdir(d):
        return None
    times = {}
    for l in open(os.path.join(d, 'times.txt')):
        k, v = l.split()
        times[k] = int(v)
    poll = []
    for l in open(os.path.join(d, 'poll.txt')):
        if l.startswith('#') or not l.strip():
            continue
        f = [int(x) for x in l.split()]
        poll.append(dict(t=f[0], p=f[1], a=f[2], c=f[3], tb=f[4], d=f[5], r=f[6]))
    histos = []
    for f in sorted(glob.glob(os.path.join(d, 'histo-[0-9]*.txt'))):
        t = int(re.search(r'histo-(\d+)\.txt', f).group(1))
        tot = b = node = None
        for l in open(f):
            m = re.match(r'\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)', l)
            if m:
                if m.group(3) == '[B':
                    b = int(m.group(2))
                elif m.group(3) == 'java.util.concurrent.LinkedBlockingQueue$Node':
                    node = int(m.group(1))
            m = re.match(r'Total\s+(\d+)\s+(\d+)', l)
            if m:
                tot = int(m.group(2))
        if tot is not None:
            histos.append(dict(t=t, H=tot, B=b or 0, node=node or 0))
    return dict(arm=arm, times=times, poll=poll, histos=histos, dir=d)


def nearest(poll, t):
    return min(poll, key=lambda s: abs(s['t'] - t))


def window(A):
    tm = A['times']
    return (tm.get('PL_START'), tm.get('PL_END'))


def summary(A, base):
    tm, poll, hs = A['times'], A['poll'], A['histos']
    T0 = tm['T0']
    ws, we = window(A)
    out = dict(arm=A['arm'])
    out['Pmax'] = max(s['p'] for s in poll)
    out['D'] = poll[-1]['d'] - poll[0]['d']
    out['Cw'] = poll[-1]['c'] - poll[0]['c']
    out['Pend'] = poll[-1]['p']
    out['TB'] = poll[-1]['tb'] - poll[0]['tb']
    if ws:
        inw = [s for s in poll if ws <= s['t'] <= we]
        out['winPmax'] = max(s['p'] for s in inw)
        out['winP990'] = any(s['p'] >= 990 for s in inw)
        out['P_at_win_end'] = nearest(poll, we)['p']
        out['R'] = nearest(poll, we)['r'] - nearest(poll, ws)['r']
        out['cons_err'] = out['D'] + out['Cw'] + out['Pend'] - out['R']
        out['cons_ok'] = abs(out['cons_err']) <= 0.10 * out['R'] if out['R'] > 0 else False
        rel0, rel1 = ws - T0, we - T0
    else:
        rel0, rel1 = 60000, 150000
    out['rel_win_s'] = (rel0 / 1000.0, rel1 / 1000.0)
    # H_base: median H of the C-base histograms over the same phase (time from T0)
    bT0 = base['times']['T0']
    bh = [h['H'] for h in base['histos'] if rel0 <= h['t'] - bT0 <= rel1]
    bB = [h['B'] for h in base['histos'] if rel0 <= h['t'] - bT0 <= rel1]
    bN = [h['node'] for h in base['histos'] if rel0 <= h['t'] - bT0 <= rel1]
    out['H_base'] = st.median(bh) if bh else float('nan')
    out['B_base'] = st.median(bB) if bB else float('nan')
    out['N_base'] = st.median(bN) if bN else float('nan')
    rows = []
    for h in hs:
        s = nearest(poll, h['t'])
        rows.append(dict(rel=(h['t'] - T0) / 1000.0, H=h['H'], B=h['B'], node=h['node'], P=s['p'],
                         inwin=bool(ws) and ws <= h['t'] <= we, dH=(h['H'] - out['H_base']) / MiB,
                         dB=(h['B'] - out['B_base']) / MiB, dN=h['node'] - out['N_base'], t=h['t']))
    out['rows'] = rows
    return out


arms = {a: load(a) for a in ['Cbase', 'C1', 'C2', 'C0', 'C1-r2', 'C2-r2']}
base = arms['Cbase']
S = {a: summary(A, base) for a, A in arms.items() if A}

for a, o in S.items():
    print('=== %s  Pmax=%d D=%d Cw=%d Pend=%d TB=%d H_base=%.1fMiB rel window %s' % (
        a, o['Pmax'], o['D'], o['Cw'], o['Pend'], o['TB'], o['H_base'] / MiB, o['rel_win_s']))
    if 'R' in o:
        print('    window: winPmax=%d anyP>=990=%s P_at_win_end=%d R=%d D+Cw+Pend-R=%d (%.2f%% of R) cons_ok=%s' % (
            o['winPmax'], o['winP990'], o['P_at_win_end'], o['R'], o['cons_err'],
            100.0 * o['cons_err'] / o['R'] if o['R'] else float('nan'), o['cons_ok']))
    for r in o['rows']:
        print('    t=%6.1fs P=%6d inwin=%-5s H=%8.1fMiB dH=%8.1f [B=%8.1fMiB d[B=%8.1f LBQnode=%7d dNode=%7d' % (
            r['rel'], r['P'], r['inwin'], r['H'] / MiB, r['dH'], r['B'] / MiB, r['dB'], r['node'], r['dN']))


def c2_fit(o):
    w = [r for r in o['rows'] if r['inwin']]
    s = lsq([r['P'] for r in w], [r['H'] for r in w])          # bytes per queued task
    g2 = lsq([r['t'] / 1000.0 for r in w], [r['H'] for r in w])  # bytes/s
    sB = lsq([r['P'] for r in w], [r['B'] for r in w])
    last = w[-1] if w else None
    return dict(s=s, g2=g2, sB=sB, n=len(w), last_dH=last['dH'] if last else float('nan'))


def label(c1, c2):
    f = c2_fit(c2)
    plat = [r for r in c1['rows'] if r['inwin'] and r['P'] >= 990]
    d1 = st.median([r['H'] - c1['H_base'] for r in plat]) if plat else float('nan')
    g1 = lsq([r['t'] / 1000.0 for r in plat], [r['H'] for r in plat]) if len(plat) >= 3 else float('nan')
    s, g2 = f['s'], f['g2']
    lo, hi = 0.5 * 1001 * s - 10 * MiB, 1001 * s * 1.1 + 10 * MiB
    c2grows = c2['P_at_win_end'] >= 10000 and f['last_dH'] >= 500
    info = ('C2[%s]: s=%.0f B/task (s_[B=%.0f) g2=%.2f MiB/s n=%d P_at_win_end=%d last in-window dH=%.1f MiB grows=%s | '
            'C1[%s]: plateau n=%d delta1=%.1f MiB band [%.1f, %.1f] g1=%.3f MiB/s |g1|/g2=%.3f Pmax=%d anyP>=990=%s D=%d cons_ok=%s' % (
                c2['arm'], s, f['sB'], g2 / MiB, f['n'], c2['P_at_win_end'], f['last_dH'], c2grows,
                c1['arm'], len(plat), d1 / MiB, lo / MiB, hi / MiB, g1 / MiB, abs(g1) / g2 if g2 else float('nan'),
                c1['Pmax'], c1['winP990'], c1['D'], c1['cons_ok']))
    if c1['Pmax'] > 1000:
        return 'K2', info
    if not c2grows or not c1['winP990'] or len(plat) < 3:
        return 'K5', info
    if g1 >= 0.5 * g2:
        return 'K3', info
    if c1['D'] > 0 and c1['cons_ok'] and abs(g1) <= 0.1 * g2:
        if lo <= d1 <= hi:
            return 'K1', info
        if d1 > 3 * 1001 * s:
            return 'K4', info
    return 'Not confirmed (no matching row)', info


print()
for c1, c2 in [('C1', 'C2'), ('C1-r2', 'C2-r2')]:
    if c1 in S and c2 in S:
        lab, info = label(S[c1], S[c2])
        print('LABEL %s/%s: %s\n    %s' % (c1, c2, lab, info))
if 'C0' in S:
    print('C0 (informational): Pmax=%d, Pmax>=990: %s, D=%d' % (S['C0']['Pmax'], S['C0']['Pmax'] >= 990, S['C0']['D']))
for c1 in ('C1', 'C1-r2'):
    if c1 in S:
        post = [r for r in S[c1]['rows'] if not r['inwin'] and r['t'] > S[c1]['rows'][0]['t'] and arms[c1]['times'].get('PL_END') and r['t'] > arms[c1]['times']['PL_END']]
        print('%s post-window dH (MiB): %s' % (c1, ['%.1f@%.0fs' % (r['dH'], r['rel']) for r in post]))
