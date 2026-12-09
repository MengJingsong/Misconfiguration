#!/usr/bin/env python3
"""Order 58, cluster tier (B3) analysis, v2 (A14: flatness rule only where the prediction is <= 1/4 of the control): applies the frozen bands (case-amended A8/A9) to the arm folders
written by cluster-run.sh and prints one line per band (PASS/FAIL/NA/INFO) and the verdict.
Usage: analyze_cluster.py <cluster-phase-dir> <cluster-run.log> [--n N] [--serial S,S,...] [--ref S] [--par S]
Defaults (run 1): n = 2000, serial arms S0 S20 S200 S1000 S5000 (reference S0, positive control S5000), par-S20.
Warm-up: W = 3 MOB files of table mobw read before every baseline."""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cachesim import sim

KIB, MIB = 1024, 1024 * 1024
W = 3
TH = 30  # RegionServer handlers (hbase.regionserver.handler.count default 30) = max concurrent server reads


def tsv(p):
    if not os.path.exists(p):
        return []
    lines = open(p).read().splitlines()
    if not lines:
        return []
    hdr = lines[0].split('\t')
    out = []
    for l in lines[1:]:
        f = l.split('\t')
        if len(f) != len(hdr):
            continue
        row = {}
        for k, v in zip(hdr, f):
            try:
                row[k] = float(v) if k == 'epoch' else int(v)
            except ValueError:
                row[k] = None  # NA
        out.append(row)
    return out


def last_valid(rows, key):
    for r in reversed(rows):
        if r.get(key) is not None:
            return r[key]
    return None


def heap(p):
    try:
        j = json.load(open(p))
        if not isinstance(j.get('live_bytes'), int) or j['live_bytes'] <= 0:
            return None
        return j
    except Exception:
        return None


def client_line(p, tag):
    if not os.path.exists(p):
        return None
    for l in open(p, errors='replace'):
        if l.startswith('O58C-' + tag + ' '):
            return {k: int(v) for k, v in re.findall(r'(\w+)=(-?\d+)', l)}
    return None


def read_arm(d):
    a = {'dir': d}
    a['base'] = tsv(os.path.join(d, 'base-sample.tsv'))
    a['run'] = tsv(os.path.join(d, 'sample.tsv'))
    a['end'] = tsv(os.path.join(d, 'end-sample.tsv'))
    a['hb'] = heap(os.path.join(d, 'livheap-base.json'))
    a['he'] = heap(os.path.join(d, 'livheap-end.json'))
    a['read'] = client_line(os.path.join(d, 'client.txt'), 'READ-END') or client_line(os.path.join(d, 'client.txt'), 'READPAR-END')
    a['warm'] = client_line(os.path.join(d, 'client-warm.txt'), 'WARM')
    p = os.path.join(d, 'rslog-window.txt')
    a['stats'] = None
    if os.path.exists(p):
        a['stats'] = sum(1 for l in open(p, errors='replace') if re.search(r' mob\.MobFileCache(\(\d+\))?: MobFileCache Statistics', l))
    p = os.path.join(d, 'rs-mobcache-startline.txt')
    a['disabled'] = os.path.exists(p) and 'MobFileCache disabled' in open(p).read()
    return a


def cnt(h, cls):
    if h is None:
        return None
    return h.get('classes', {}).get(cls, {}).get('instances')


CM = 'org.apache.hadoop.hbase.mob.CachedMobFile'
PR = 'org.apache.hadoop.hbase.io.hfile.HFilePreadReader'


def main():
    args = sys.argv[1:]
    base, runlog = args[0], args[1]
    opt = lambda k, d: args[args.index(k) + 1] if k in args else d
    N = int(opt('--n', '2000'))
    serial = [int(x) for x in opt('--serial', '0,20,200,1000,5000').split(',')]
    ref0 = int(opt('--ref', '0'))
    pc = max(serial)
    par = int(opt('--par', '20'))
    rows = []

    def band(name, kind, cond, detail):
        rows.append((name, kind, 'NA' if cond is None else ('PASS' if cond else 'FAIL'), detail))

    # V3 data set
    txt = open(runlog, errors='replace').read() if os.path.exists(runlog) else ''
    m = re.findall(r'MOB files mobt: (\d+)\s+mobw: (\d+)', txt)
    band('V-data MOB files mobt=2000 mobw=3', 'V', (m[-1] == ('2000', '3')) if m else None, 'last load count %s' % (m[-1] if m else None,))
    arms = {}
    for S in serial:
        arms[S] = read_arm(os.path.join(base, 'S%d' % S))
    dl = {}
    for S in serial:
        a = arms[S]
        p = sim(S, W + N, warm=W)
        rd, wm = a['read'], a['warm']
        band('V-gets S=%d' % S, 'V', None if rd is None else (rd.get('gets') == N and rd.get('bad') == 0), 'client %s' % rd)
        band('V-warm S=%d' % S, 'V', None if wm is None else (wm.get('gets') == W and wm.get('bad') == 0), 'warm %s' % wm)
        b_miss, e_miss = last_valid(a['base'], 'mobFileCacheMissCount'), last_valid(a['end'], 'mobFileCacheMissCount')
        if S > 0:
            band('V-miss S=%d (end - base = n)' % S, 'V', None if None in (b_miss, e_miss) else (e_miss - b_miss == N and b_miss == W), 'base %s end %s' % (b_miss, e_miss))
        else:
            band('V-disabled S=0', 'V', None if e_miss is None else (a['disabled'] and e_miss == 0), 'disabled line %s, miss %s' % (a['disabled'], e_miss))
        band('V-heap S=%d' % S, 'V', a['hb'] is not None and a['he'] is not None, 'two live-heap readings')
        fin = last_valid(a['end'], 'mobFileCacheCount')
        b_cnt = last_valid(a['base'], 'mobFileCacheCount')
        band('K1 final mobFileCacheCount S=%d' % S, 'C', None if fin is None else fin == p['final'], '%s (pred %d); base %s (pred %d)' % (fin, p['final'], b_cnt, p['base']))
        ev0, ev1 = last_valid(a['base'], 'mobFileCacheEvictedCount'), last_valid(a['end'], 'mobFileCacheEvictedCount')
        band('K2 evicted S=%d' % S, 'C', None if None in (ev0, ev1) else ev1 - ev0 == p['evicted'], '%s (pred %d)' % (None if None in (ev0, ev1) else ev1 - ev0, p['evicted']))
        band('K4 evict-calls (Statistics lines in window) S=%d' % S, 'C', None if a['stats'] is None else a['stats'] == p['evict_calls'], '%s (pred %d)' % (a['stats'], p['evict_calls']))
        ce, cb = cnt(a['he'], CM), cnt(a['hb'], CM)
        band('K5 live CachedMobFile end = final, base = base S=%d' % S, 'L', None if None in (ce, cb) else (ce == p['final'] and cb == p['base']), 'end %s (pred %d) base %s (pred %d)' % (ce, p['final'], cb, p['base']))
        pe, pb = cnt(a['he'], PR), cnt(a['hb'], PR)
        band('K5 dHFilePreadReader = final - base S=%d' % S, 'L', None if None in (pe, pb) else pe - pb == p['final'] - p['base'], '%s (pred %d)' % (None if None in (pe, pb) else pe - pb, p['final'] - p['base']))
        fde, fdb = last_valid(a['end'], 'allMobFds'), last_valid(a['base'], 'allMobFds')
        band('K6 MOB data fds end = final, base = base S=%d' % S, 'L', None if None in (fde, fdb) else (fde == p['final'] and fdb == p['base']), 'end %s base %s' % (fde, fdb))
        smax = max([r['mobFileCacheCount'] for r in a['run'] if r.get('mobFileCacheCount') is not None] or [None]) if a['run'] else None
        fmax = max([r['allMobFds'] for r in a['run'] if r.get('allMobFds') is not None] or [None]) if a['run'] else None
        cap = max(S + 1, 1) if S < W + N else W + N
        band('K7 sampled max JMX count <= %d S=%d' % (S + 1 if S > 0 else 0, S), 'C', None if smax is None else smax <= (S + 1 if S > 0 else 0), 'sampled max %s (%d samples)' % (smax, len(a['run'])))
        band('K7 sampled max MOB data fds <= %d S=%d' % (cap, S), 'C', None if fmax is None else fmax <= cap, 'sampled max %s' % fmax)
        if S > 0 and S < pc:
            worst = max(x for x in (fin, ce, fde, 0) if x is not None)
            rows.append(('R-count S=%d' % S, 'R', 'FAIL' if worst > S + 1 else 'PASS', 'max(final, live CachedMobFile, fds) = %d vs S+1 = %d' % (worst, S + 1)))
        dl[S] = (a['he']['live_bytes'] - a['hb']['live_bytes']) if (a['hb'] and a['he']) else None
    # heap
    r0 = dl.get(ref0)
    rows.append(('recorded dLive(S=%d) (reference: block cache etc.)' % ref0, '-', 'INFO', '%s B' % r0))
    dp = {S: (dl[S] - r0 if (dl.get(S) is not None and r0 is not None) else None) for S in serial}
    pcnt = sim(pc, W + N, warm=W)
    pdc = pcnt['final'] - pcnt['base']
    floor = pdc * 40 * KIB
    band("K8 D'(S=%d) = dLive - dLive(0) >= %d x 40 KiB" % (pc, pdc), 'H0', None if dp.get(pc) is None else dp[pc] >= floor, '%s B (floor %d B)' % (dp.get(pc), floor))
    for S in serial:
        if S in (ref0, pc):
            continue
        p = sim(S, W + N, warm=W)
        if dp.get(S) is None or dp.get(pc) is None:
            band("K9 D'(S=%d)" % S, 'H', None, 'NA')
            continue
        pred = (p['final'] - p['base']) / pdc * dp[pc]
        allow = 8 * MIB + 0.10 * pred
        band("K9 D'(S=%d) within pred +- allow" % S, 'H', abs(dp[S] - pred) <= allow, "%d B; pred %.0f B; allow %.0f B" % (dp[S], pred, allow))
        # v2 (A14, 2026-12-08, after run 1 attempt a): the flatness rule applies only where the predicted fraction
        # of D'(pc) is <= 1/4, so 'flat' (>= 1/2) and 'follows' are separated by at least 1/4 of the control.
        # v1 also applied it at S = 1000, whose own prediction is 998/2000 = 0.499 of the control.
        if dp[pc] >= floor and (p['final'] - p['base']) / pdc <= 0.25:
            rows.append(('R-heapflat S=%d' % S, 'R', 'FAIL' if dp[S] >= 0.5 * dp[pc] else 'PASS', "D'(%d) = %d vs 0.5 x D'(%d) = %.0f" % (S, dp[S], pc, 0.5 * dp[pc])))
    # concurrent arm
    if par > 0:
        a = read_arm(os.path.join(base, 'par-S%d' % par))
        S = par
        rd = a['read']
        band('V-par gets', 'V', None if rd is None else (rd.get('gets') == N and rd.get('bad') == 0 and rd.get('errors') == 0), 'client %s' % rd)
        b_miss, e_miss = last_valid(a['base'], 'mobFileCacheMissCount'), last_valid(a['end'], 'mobFileCacheMissCount')
        band('V-par miss (end - base = n)', 'V', None if None in (b_miss, e_miss) else e_miss - b_miss == N, 'base %s end %s' % (b_miss, e_miss))
        band('V-par heap', 'V', a['hb'] is not None and a['he'] is not None, '')
        fin = last_valid(a['end'], 'mobFileCacheCount')
        band('P1 settled final count <= S+T = %d' % (S + TH), 'P', None if fin is None else fin <= S + TH, '%s' % fin)
        smax = max([r['mobFileCacheCount'] for r in a['run'] if r.get('mobFileCacheCount') is not None] or [None]) if a['run'] else None
        fmax = max([r['allMobFds'] for r in a['run'] if r.get('allMobFds') is not None] or [None]) if a['run'] else None
        band('P2 sampled max JMX count <= S+2T-1 = %d' % (S + 2 * TH - 1), 'P', None if smax is None else smax <= S + 2 * TH - 1, '%s' % smax)
        band('P2 sampled max MOB data fds <= S+3T-1 = %d' % (S + 3 * TH - 1), 'P', None if fmax is None else fmax <= S + 3 * TH - 1, '%s' % fmax)
        ce = cnt(a['he'], CM)
        fde = last_valid(a['end'], 'allMobFds')
        band('P3 live CachedMobFile end = final count', 'L', None if None in (ce, fin) else ce == fin, '%s vs %s' % (ce, fin))
        band('P4 MOB data fds end = final count', 'L', None if None in (fde, fin) else fde == fin, '%s vs %s' % (fde, fin))
        ev0, ev1 = last_valid(a['base'], 'mobFileCacheEvictedCount'), last_valid(a['end'], 'mobFileCacheEvictedCount')
        rows.append(('recorded par', '-', 'INFO', 'evicted %s stats lines %s dLive %s' % (None if None in (ev0, ev1) else ev1 - ev0, a['stats'], (a['he']['live_bytes'] - a['hb']['live_bytes']) if (a['hb'] and a['he']) else None)))
    for b in rows:
        print('%-62s %-3s %-5s %s' % b)
    st = lambda kinds, s: any(k in kinds and x == s for _, k, x, _ in rows)
    if st(('V', 'H0'), 'FAIL') or st(('V', 'H0', 'C', 'L', 'H', 'P'), 'NA'):
        verdict = 'Not confirmed'
    elif st(('R', 'L'), 'FAIL'):
        verdict = 'Refuted - does not cap'
    elif st(('C', 'H', 'P'), 'FAIL'):
        verdict = 'Partial'
    else:
        verdict = 'Confirmed - caps'
    print('CLUSTER VERDICT: %s  (bands: %d PASS, %d FAIL, %d NA)' % (verdict, sum(1 for b in rows if b[2] == 'PASS'), sum(1 for b in rows if b[2] == 'FAIL'), sum(1 for b in rows if b[2] == 'NA')))


if __name__ == '__main__':
    main()
