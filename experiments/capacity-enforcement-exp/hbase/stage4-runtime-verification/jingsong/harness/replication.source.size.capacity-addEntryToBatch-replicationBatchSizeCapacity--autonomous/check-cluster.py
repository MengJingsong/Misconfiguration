#!/usr/bin/env python3
"""Frozen B3f/B3g check for order 107 (cluster tier).
Per arm:   check-cluster.py <arm-dir> <ARM> <C> <nb.batches> <quota|-> -> prints bands, writes <arm-dir>/check.json
Summary:   check-cluster.py --summary <mode-dir>                   -> per-arm table and the B3g verdict
Bands (EMAX = 12,000 B, upper bound of one PE row entry (10,240 B value): every batch overshoots by < one entry):
 size arm (effective quota > (nb+2) C): P in [(nb+2) C, (nb+2) (C + EMAX)]
 quota arm (quota <= (nb+2) C; R5): P in [quota, quota + EMAX] and the quota WARN present (count > 0)
 every arm: dH = H1 - H0 (live-heap Total) in [0.75 P, 1.25 P]
Validity: the reader's 'inited' line shows C and nb.batches; a plateau was found (unchanged >= 60 s with
shippedBatches == 1). Recorded only: H1b - H0, KeyValue instance delta, per-batch 'Read N WAL entries' lines, P/C."""
import json, os, re, sys

EMAX = 12000
DEFAULT_QUOTA = 268435456

def jload(p):
    try:
        return json.load(open(p))
    except Exception:
        return None

def arm(d, name, C, nbb, q):
    C, nbb = int(C), int(nbb)
    quota = DEFAULT_QUOTA if q == '-' else int(q)
    res = {'arm': name, 'C': C, 'nbb': nbb, 'quota': quota, 'bands': {}, 'valid': True, 'notes': []}
    def band(k, cond, txt):
        res['bands'][k] = bool(cond)
        print('%-4s %-14s %s  %s' % (name, k, 'PASS' if cond else 'FAIL', txt))
    inited = open(os.path.join(d, 'inited.txt')).read() if os.path.exists(os.path.join(d, 'inited.txt')) else ''
    m = re.search(r'replicationBatchSizeCapacity=(\d+), replicationBatchCountCapacity=(\d+), replicationBatchQueueCapacity=(\d+)', inited)
    eff_ok = bool(m) and int(m.group(1)) == C and int(m.group(3)) == nbb
    print('%-4s validity: inited %s -> %s' % (name, m.group(0) if m else 'NA', 'ok' if eff_ok else 'WRONG'))
    pl = open(os.path.join(d, 'plateau.txt')).read().strip() if os.path.exists(os.path.join(d, 'plateau.txt')) else 'NA'
    P = int(pl) if pl.isdigit() else None
    if not eff_ok or P is None:
        res['valid'] = False
        res['notes'].append('invalid: %s' % ('effective value' if not eff_ok else 'no plateau'))
        print('%-4s INVALID (%s)' % (name, res['notes'][-1]))
    res['P'] = P
    size_arm = quota > (nbb + 2) * C
    res['kind'] = 'size' if size_arm else 'quota'
    if P is not None:
        if size_arm:
            n = nbb + 2
            lo, hi = n * C, n * (C + EMAX)
            band('P', lo <= P <= hi, 'P %d in [%d, %d] (%d batches; P/C %.4f)' % (P, lo, hi, n, P / C))
        else:
            lo, hi = quota, quota + EMAX
            band('P', lo <= P <= hi, 'P %d in [%d, %d] (quota-bound; P/C %.4f)' % (P, lo, hi, P / C))
            try:
                w = int(open(os.path.join(d, 'warn-count.txt')).read().split()[0])
            except Exception:
                w = 0
            band('WARN', w > 0, 'quota WARN lines %d' % w)
    else:
        band('P', False, 'no plateau reading')
    h0, h1, h1b = (jload(os.path.join(d, f)) for f in ('hist-H0.json', 'hist-H1.json', 'hist-H1b.json'))
    if P and h0 and h1 and isinstance(h0.get('live_bytes'), int) and isinstance(h1.get('live_bytes'), int):
        dh = h1['live_bytes'] - h0['live_bytes']
        res['dH'] = dh
        band('dH', 0.75 * P <= dh <= 1.25 * P, 'dH %d vs P %d (ratio %.3f; band 0.75-1.25)' % (dh, P, dh / P))
        kv0 = h0.get('classes', {}).get('org.apache.hadoop.hbase.KeyValue', {}).get('instances')
        kv1 = h1.get('classes', {}).get('org.apache.hadoop.hbase.KeyValue', {}).get('instances')
        if kv0 is not None and kv1 is not None:
            res['dKV'] = kv1 - kv0
            print('%-4s recorded: KeyValue instances delta %d' % (name, kv1 - kv0))
        if h1b and isinstance(h1b.get('live_bytes'), int):
            res['dH1b'] = h1b['live_bytes'] - h0['live_bytes']
            print('%-4s recorded: H1b - H0 %d (ratio %.3f)' % (name, res['dH1b'], res['dH1b'] / P))
    else:
        band('dH', False, 'NA heap reading')
    rb = os.path.join(d, 'read-batches.txt')
    if os.path.exists(rb):
        ns = [int(x) for x in re.findall(r'Read (\d+) WAL entries', open(rb).read())]
        res['read_batches'] = ns
        print('%-4s recorded: reader batches (entries) %s' % (name, ns[:12]))
    json.dump(res, open(os.path.join(d, 'check.json'), 'w'), indent=1)

def summary(md):
    arms = {}
    for a in sorted(os.listdir(md)):
        j = jload(os.path.join(md, a, 'check.json'))
        if j:
            arms[a] = j
    for a, j in arms.items():
        print('%-4s %-5s C=%-10d nbb=%d P=%s dH=%s bands=%s valid=%s' % (a, j['kind'], j['C'], j['nbb'], j.get('P'), j.get('dH'), j['bands'], j['valid']))
    if not any(a.startswith('R') for a in arms):
        print('INSTCHECK: %d arms, bands %d pass / %d' % (len(arms), sum(sum(j['bands'].values()) for j in arms.values()), sum(len(j['bands']) for j in arms.values())))
        return
    need = ['R1', 'R2', 'R3', 'R4', 'R5']
    missing = [a for a in need if a not in arms]
    invalid = [a for a in need if a in arms and not arms[a]['valid']]
    Ps = [arms[a]['P'] for a in ('R1', 'R2', 'R3') if a in arms and arms[a].get('P')]
    allp = all(all(arms[a]['bands'].values()) for a in need if a in arms)
    pband = all(arms[a]['bands'].get('P') for a in need if a in arms)
    dh_big = [a for a in need if a in arms and arms[a].get('dH') and arms[a].get('P') and arms[a]['dH'] > 2 * arms[a]['P']]
    alt = all(a in arms and arms[a].get('P') and (arms[a]['nbb'] + 1) * arms[a]['C'] <= arms[a]['P'] <= (arms[a]['nbb'] + 1) * (arms[a]['C'] + EMAX) for a in ('R1', 'R2', 'R3', 'R4'))
    if missing or invalid:
        v = 'Not confirmed (arms missing %s, invalid %s)' % (missing, invalid)
    elif len(Ps) == 3 and max(Ps) / min(Ps) < 1.2:
        v = 'Refuted - does not cap (P the same in R1-R3: %s)' % Ps
    elif allp:
        v = 'Confirmed - caps'
    elif alt:
        v = 'Confirmed - caps (amended multiplier nb.batches + 1)'
    elif dh_big:
        v = 'Partial - claim weakened: dH > 2 P in %s' % dh_big
    elif pband:
        v = 'Partial - caps at the counter; missed: %s' % ['%s:%s' % (a, k) for a in need for k, ok in arms[a]['bands'].items() if not ok]
    else:
        v = 'Not confirmed (missed: %s)' % ['%s:%s' % (a, k) for a in need for k, ok in arms[a]['bands'].items() if not ok]
    if len(Ps) == 3:
        print('recorded: P(R3)/P(R1) = %.3f' % (arms['R3']['P'] / arms['R1']['P']))
    print('VERDICT cluster: ' + v)

if sys.argv[1] == '--summary':
    summary(sys.argv[2])
else:
    arm(*sys.argv[1:6])
