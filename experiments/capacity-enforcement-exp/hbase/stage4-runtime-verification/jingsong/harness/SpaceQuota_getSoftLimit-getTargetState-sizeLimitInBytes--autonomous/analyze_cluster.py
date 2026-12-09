#!/usr/bin/env python3
"""Cluster-tier bands (case B3f/B3g as amended A7), order 62.
usage: analyze_cluster.py <out-dir> <run|instcheck>
Reads: w-<ns>.csv (writer: epoch,r,acc,rej,dur,usage,limit,viol,why), cluster-run-<mode>.log (FINAL lines),
master-decisions-*.txt (INFO 'moving into violation of namespace space quota with policy NO_INSERTS'), tz-*.txt.
Prints one line per band (PASS/FAIL/NA) and a VERDICT line.
"""
import sys, os, re, glob, datetime

MiB = 1024 * 1024
VAL = 16384           # bytes per Put value
PER_BATCH = 64

def read_writer(path):
    rows, bad = [], []
    if not os.path.exists(path):
        return None, ['missing ' + path]
    for ln in open(path, encoding='utf-8', errors='replace'):
        ln = ln.rstrip('\n')
        if not ln:
            continue
        f = ln.split(',', 8)
        try:
            rows.append(dict(epoch=float(f[0]), r=int(f[1]), acc=int(f[2]), rej=int(f[3]), dur=float(f[4]),
                             usage=int(f[5]), limit=int(f[6]), viol=(f[7] == 'true'), why=f[8] if len(f) > 8 else ''))
        except (ValueError, IndexError) as e:
            bad.append(ln + ' <-- ' + str(e))
    return rows, bad

def read_finals(logpath):
    fin = {}
    for ln in open(logpath, encoding='utf-8', errors='replace'):
        m = re.search(r'\] FINAL ns=(\S+) L=(\d+) H=(\d+) nfiles=(\d+) crc_b=(\d+) du_b=(\d+) du_alloc=(\d+) wal_b=(\d+) '
                      r'archive_b=(\d*) ns=(\S+) nviol=(\S+)', ln)
        if m:
            g = m.groups()
            jm = re.search(r'namespace=%s,usage=(\d+),limit=(\d+)' % re.escape(g[0]), g[9])
            fin[g[0]] = dict(L=int(g[1]), H=int(g[2]), nfiles=int(g[3]), du_b=int(g[5]), du_alloc=int(g[6]), wal=int(g[7]),
                             jmx_usage=int(jm.group(1)) if jm else None, jmx_limit=int(jm.group(2)) if jm else None, jmx_raw=g[9])
    return fin

def read_decisions(outdir):
    offs = {}
    for t in glob.glob(os.path.join(outdir, 'tz-*.txt')):
        m = re.search(r'offset=([+-]\d{4})', open(t).read())
        if m:
            offs[os.path.basename(t)[3:-4]] = m.group(1)
    dec = {}
    for p in glob.glob(os.path.join(outdir, 'master-decisions-*.txt')):
        tag = os.path.basename(p)[len('master-decisions-'):-4]
        off = offs.get(tag, '+0000')
        for ln in open(p, encoding='utf-8', errors='replace'):
            m = re.match(r'(\d{4}-\d\d-\d\d)T(\d\d:\d\d:\d\d),(\d{3}) .*? (\w+):t[12] moving into violation of namespace space quota with policy (?:Optional\[)?NO_INSERTS', ln)
            if m:
                dt = datetime.datetime.strptime(m.group(1) + ' ' + m.group(2) + ' ' + off, '%Y-%m-%d %H:%M:%S %z')
                ep = dt.timestamp() + int(m.group(3)) / 1000.0
                dec[m.group(4)] = min(dec.get(m.group(4), ep), ep)
    return dec

def main():
    out, mode = sys.argv[1], sys.argv[2]
    if mode == 'run':
        paced = [('capns64', 64 * MiB, 13, 8), ('capns128', 128 * MiB, 21, 8), ('capns256', 256 * MiB, 37, 8)]
        ctl = ('freens', 37, 8)
        lag5, lagdef = ('caplag5', 256 * MiB, 200, 4), ('caplagdef', 256 * MiB, 200, 4)
        attempted_lag = 800 * MiB
    else:
        paced = [('icns8', 8 * MiB, 7, 2)]
        ctl = ('icfree', 2, 2)
        lag5, lagdef = ('iclag8', 8 * MiB, 15, 2), None
        attempted_lag = 30 * MiB
    logp = os.path.join(out, 'cluster-run-%s.log' % mode)
    fin = read_finals(logp) if os.path.exists(logp) else {}
    dec = read_decisions(out)
    res = []

    def band(name, ok, text, kind='core'):
        res.append((name, 'NA' if ok is None else ('PASS' if ok else 'FAIL'), text, kind))

    finals_paced = {}
    for ns, L, R, chunk in paced:
        w, bad = read_writer(os.path.join(out, 'w-%s.csv' % ns))
        f = fin.get(ns)
        if w is None or f is None or len(w) != R or bad:
            band('V0 %s complete' % ns, None if (w is None or f is None) else False,
                 'writer lines %s of %d, FINAL %s, bad %s' % (None if w is None else len(w), R, f is not None, bad[:1]), 'valid')
            continue
        full = chunk * PER_BATCH
        band('V1 %s quota active (JMX limit == L)' % ns, f['jmx_limit'] == L, 'JMX %s' % f['jmx_raw'][:200], 'valid')
        A = 0
        while A < len(w) and w[A]['acc'] == full and w[A]['rej'] == 0:
            A += 1
        post = w[A:]
        ok_post = len(post) >= 1 and all(x['acc'] == 0 and x['rej'] == full and 'NO_INSERTS' in x['why'] for x in post)
        H = f['H']
        cross_ok = A >= 1 and H * (A - 1) / A <= L < H
        band('K1 %s rounds 1..A accepted, all later rejected (NO_INSERTS), A = crossing round' % ns, ok_post and cross_ok,
             'A=%d; later rounds %d all rejected with NO_INSERTS: %s; H*(A-1)/A=%.3f MiB <= L=%.0f MiB < H=%.3f MiB: %s'
             % (A, len(post), ok_post, H * (A - 1) / A / MiB if A else -1, L / MiB, H / MiB, cross_ok))
        band('K2 %s final H in (L, L+8.15 MiB]' % ns, L < H <= L + 8.15 * MiB,
             'H=%d overshoot=%.3f MiB (nfiles %d)' % (H, (H - L) / MiB, f['nfiles']))
        band('K3 %s du -sb - H in [0, 1 MiB]' % ns, 0 <= f['du_b'] - H <= MiB,
             'du_b=%d du_alloc=%d du_b-H=%d B' % (f['du_b'], f['du_alloc'], f['du_b'] - H))
        ju = f['jmx_usage']
        band('K4 %s Master usage (JMX) == H within 0.1%%' % ns, ju is not None and abs(ju - H) <= 0.001 * H,
             'jmx_usage=%s H=%d' % (ju, H))
        d = dec.get(ns)
        lo = w[A - 2]['epoch'] if A >= 2 else w[0]['epoch'] - w[0]['dur']
        hi = w[A]['epoch'] if A < len(w) else None
        band('K5 %s Master decision NO_INSERTS between round A-1 end and first rejected round end' % ns,
             d is not None and hi is not None and lo < d <= hi,
             'decision epoch %s, window (%.3f, %s]' % ('%.3f' % d if d else None, lo, hi))
        # refuting rows
        fv = next((i for i, x in enumerate(w) if x['viol']), None)
        acc_after = sum(1 for x in w[fv + 1:] if x['acc'] > 0) if fv is not None else 0
        band('R2 %s accepted rounds after a violation snapshot < 2' % ns, acc_after < 2,
             'first writer line with inViolation=true: round %s; accepted rounds after it: %d' % (w[fv]['r'] if fv is not None else None, acc_after), 'refute')
        band('R3 %s final H <= L + 2c\' (16.3 MiB)' % ns, H <= L + 16.3 * MiB, 'overshoot %.3f MiB' % ((H - L) / MiB), 'refute')
        band('R5 %s not rejected below L' % ns, not (H <= L and any('NO_INSERTS' in x['why'] for x in w)),
             'H=%d L=%d' % (H, L), 'refute')
        finals_paced[ns] = H
    # control
    ns, R, chunk = ctl
    w, bad = read_writer(os.path.join(out, 'w-%s.csv' % ns))
    f = fin.get(ns)
    if w is None or f is None:
        band('KC %s present' % ns, None, 'missing', 'valid')
    else:
        full = chunk * PER_BATCH
        allacc = len(w) == R and all(x['acc'] == full and x['rej'] == 0 for x in w)
        band('KC %s all %d rounds accepted, final H >= %d MiB' % (ns, R, R * chunk), allacc and f['H'] >= R * chunk * MiB,
             'rounds %d, all accepted %s, H=%d (%.3f MiB), du_b-H=%d' % (len(w), allacc, f['H'], f['H'] / MiB, f['du_b'] - f['H']), 'valid')
        if finals_paced and allacc:   # a control that stopped is 'not conclusive' (KC), not a refutation
            band('R1 quota finals below the control', all(v < f['H'] - 8 * MiB for v in finals_paced.values()),
                 'finals %s vs control %d' % (finals_paced, f['H']), 'refute')
    if len(finals_paced) >= 2:
        v = sorted(finals_paced.values())
        band('R1 final follows L (not flat)', v[-1] - v[0] > 8.15 * MiB, 'finals %s' % finals_paced, 'refute')
    # lag variant
    over = {}
    for spec, secs, tag in ((lag5, 18.0, 'KT1'), (lagdef, 183.0, 'KT2')):
        if spec is None:
            continue
        ns, L, R, chunk = spec
        w, bad = read_writer(os.path.join(out, 'w-%s.csv' % ns))
        f = fin.get(ns)
        if w is None or f is None or not w:
            band('%s %s present' % (tag, ns), None, 'missing', 'valid')
            continue
        start = w[0]['epoch'] - w[0]['dur']
        accd = [x for x in w if x['acc'] > 0]
        rejd = [x for x in w if x['rej'] > 0 and 'NO_INSERTS' in x['why']]
        if not accd:
            band('%s %s' % (tag, ns), None, 'nothing accepted', 'valid'); continue
        rate = sum(x['acc'] for x in accd) * VAL / MiB / (accd[-1]['epoch'] - start)
        H = f['H']; ov = H - L; over[tag] = ov
        bound = 1.02 * rate * secs * MiB
        band('%s %s rejected, overshoot <= 1.02*R*%gs, H < attempted' % (tag, ns, secs), bool(rejd) and 0 < ov <= bound and H < attempted_lag,
             'R=%.3f MiB/s; first NO_INSERTS round %s; H=%d overshoot=%.3f MiB, bound %.3f MiB; accepted rounds %d of %d'
             % (rate, rejd[0]['r'] if rejd else None, H, ov / MiB, bound / MiB, len(accd), len(w)))
        band('R3 %s overshoot within the lag bound' % ns, not rejd or ov <= bound, 'overshoot %.3f MiB vs %.3f' % (ov / MiB, bound / MiB), 'refute')
        if tag == 'KT1':
            ju = f['jmx_usage']
            band('K4 %s Master usage (JMX) == H within 0.1%%' % ns, ju is not None and abs(ju - H) <= 0.001 * H, 'jmx_usage=%s H=%d' % (ju, H))
    if 'KT1' in over and 'KT2' in over:
        band('R4 default-chore overshoot > 5 s-chore overshoot', over['KT2'] > over['KT1'],
             '%.3f MiB vs %.3f MiB' % (over['KT2'] / MiB, over['KT1'] / MiB), 'refute')
    for b in res:
        print('%-4s %s: %s' % (b[1], b[0], b[2]))
    if any(b[1] == 'FAIL' and b[3] == 'refute' for b in res):
        v = 'Refuted'
    elif any(b[1] in ('FAIL', 'NA') and b[3] == 'valid' for b in res):
        v = 'Not confirmed'
    elif all(b[1] == 'PASS' for b in res):
        v = 'Confirmed - caps'
    else:
        v = 'Partial - caps'
    print('VERDICT (%s): %s' % (mode, v))

if __name__ == '__main__':
    main()
