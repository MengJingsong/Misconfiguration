#!/usr/bin/env python3
# Frozen bands of case hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous (order 27),
# as amended A3 (copies, allowances) and A4 (bands and verdict words), 2026-12-08.
#   analyze.py unit <lines-file> <surefire-summary-txt>
#   analyze.py cluster <out-dir>        (out-dir holds load/ F03/ F06/ F12u/ F12s/ PC200/ BASE/)
# Prints one line per band (PASS/FAIL/REC = recorded only) and a final VERDICT line.
import glob, math, os, re, struct, sys

def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]

def fmul(a, b):
    """Java float * float (or long promoted to float): exact product of two floats, rounded to float."""
    return f32(f32(a) * f32(b))

def acceptable(m, af=0.99):
    return int(math.floor(fmul(m, af)))

def hard(f, acc):
    return int(fmul(f, acc))  # (long) cast truncates toward zero; values are positive

fails, refutes, invalid = [], [], []

def band(tag, ok, msg, kind='band'):
    print('%s %s: %s' % ('PASS' if ok else 'FAIL', tag, msg))
    if not ok:
        {'band': fails, 'refute': refutes, 'valid': invalid}[kind].append(tag)
    return ok

def rec(tag, msg):
    print('REC %s: %s' % (tag, msg))

def kv(line):
    return {k: v for k, v in re.findall(r'(\w+)=(\S+)', line)}

# ------------------------------------------------------------------------------------------------- unit
def unit(lines_file, surefire):
    L = open(lines_file).read().splitlines()
    sf = open(surefire).read() if os.path.exists(surefire) else ''
    m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', sf)
    band('U-V0 surefire', bool(m) and m.group(1) == '1' and m.group(2) == '0' and m.group(3) == '0',
         m.group(0) if m else 'no surefire summary', 'valid')
    band('U-V1 lines', any(l.startswith('ENV') for l in L) and any(l == 'WARMUP done' for l in L)
         and any(l == 'DONE' for l in L), 'ENV, WARMUP done and DONE present', 'valid')
    rows = {}
    for l in L:
        if l.startswith('ROW '):
            rows[l.split()[1]] = kv(l)
    creps = [kv(l) for l in L if l.startswith('CREP ')]
    need = ['S0.5', 'S1.0', 'S1.2', 'S2.0', 'N0.5', 'N1.2', 'N2.0']
    if not band('U-V2 arms', all(a in rows for a in need) and len(creps) == 10,
                'rows %s, CREP %d' % (sorted(rows), len(creps)), 'valid'):
        return verdict('unit')
    I = lambda r, k: int(r[k])
    MAX, NIT = 10 * 1024 * 1024, 400
    for a in need:
        r = rows[a]
        f = float(r['f'])
        A = acceptable(MAX)
        band('U-V3 %s operands' % a, I(r, 'A') == A and I(r, 'H') == hard(f, A) and I(r, 'B') == I(r, 'Bexp')
             and I(r, 'O') == I(r, 'OV') and r['pct'] == '100',
             'A=%s (pred %d) H=%s (pred %d) B=%s Bexp=%s O=%s OV=%s pct=%s'
             % (r['A'], A, r['H'], hard(f, A), r['B'], r['Bexp'], r['O'], r['OV'], r['pct']), 'valid')
    # U1: stalled arms plateau exactly at the first insert that reaches H
    for a in ['S0.5', 'S1.0', 'S1.2', 'S2.0']:
        r = rows[a]
        O, B, H = I(r, 'O'), I(r, 'B'), I(r, 'H')
        k = -(-(H - O) // B)
        fin = I(r, 'final')
        if fin >= O + int(0.9 * NIT * B):
            band('U-R1 %s grows' % a, False, 'final %d >= 0.9 x all items' % fin, 'refute')
        band('U1 %s plateau' % a, I(r, 'count') == k and fin == O + k * B and H <= fin < H + B
             and I(r, 'max') == fin,
             'count %s (k %d) final %d in [H %d, H+B %d) max %s' % (r['count'], k, fin, H, H + B, r['max']))
        band('U1 %s disallow' % a, I(r, 'failed') == NIT - k and I(r, 'evicted') == 0 and I(r, 'firstFail') == k
             and I(r, 'sizeAtFirstFail') >= H and I(r, 'okInserts') == k and I(r, 'exactSteps') == k,
             'failed %s (pred %d) evicted %s firstFail %s sizeAtFirstFail %s okInserts %s exactSteps %s'
             % (r['failed'], NIT - k, r['evicted'], r['firstFail'], r['sizeAtFirstFail'], r['okInserts'],
                r['exactSteps']))
        band('U1 %s keys' % a, I(r, 'cachedKeys') == k and I(r, 'cachedPrefix') == k,
             'cachedKeys %s cachedPrefix %s (first k=%d keys cached, rejected keys absent)'
             % (r['cachedKeys'], r['cachedPrefix'], k))
        rec('U1 %s evict requests' % a, 'evictCalls %s evictionRuns %s' % (r['evictCalls'], r['evictionRuns']))
    # U2: linear in f
    s05, s20 = rows['S0.5'], rows['S2.0']
    ratio = I(s20, 'final') / I(s05, 'final')
    tol = 4.0 * I(s05, 'B') / I(s05, 'H')
    band('U2 linear', abs(ratio - 4.0) <= tol, 'final(2.0)/final(0.5) = %.4f (|r-4| <= %.4f)' % (ratio, tol))
    if I(rows['S1.2'], 'final') == I(rows['S2.0'], 'final'):
        band('U-R2 no scaling', False, 'S1.2 final == S2.0 final', 'refute')
    # U3: retained heap follows the accounted size
    for a in ['S0.5', 'S1.0', 'S1.2', 'S2.0', 'N0.5', 'N1.2', 'N2.0']:
        r = rows[a]
        ret, fin = I(r, 'retained'), I(r, 'final')
        band('U3 %s heap' % a, abs(ret - fin) <= 0.15 * fin + 1048576 and r['collected'] == 'true',
             'retained %d vs final %d (ratio %.4f; |d| <= 0.15 final + 1 MiB) collected %s'
             % (ret, fin, ret / fin, r['collected']))
    d_ret = I(s20, 'retained') - I(s05, 'retained')
    d_fin = I(s20, 'final') - I(s05, 'final')
    if d_ret < 0.5 * d_fin:
        band('U-R3 heap does not follow', False, 'dRetained %d < 0.5 dFinal %d' % (d_ret, d_fin), 'refute')
    band('U3 heap follows f', 0.85 * d_fin <= d_ret <= 1.15 * d_fin,
         'retained(2.0)-retained(0.5) = %d = %.4f x (final(2.0)-final(0.5) = %d)' % (d_ret, d_ret / d_fin, d_fin))
    # U4: N0.5 == S0.5 (hard limit binds with eviction running, eviction frees nothing)
    n05 = rows['N0.5']
    band('U4 N0.5', all(I(n05, k) == I(s05, k) for k in ['final', 'count', 'failed']) and I(n05, 'evicted') == 0,
         'final %s count %s failed %s evicted %s (S0.5: %s %s %s)' % (n05['final'], n05['count'], n05['failed'],
                                                                   n05['evicted'], s05['final'], s05['count'],
                                                                   s05['failed']))
    rec('U4 N0.5 eviction runs', 'evictionRuns %s evictCalls %s (runs that freed nothing)' % (n05['evictionRuns'],
                                                                                              n05['evictCalls']))
    # U5: N1.2 and N2.0: eviction binds, identical
    n12, n20 = rows['N1.2'], rows['N2.0']
    for a, r in (('N1.2', n12), ('N2.0', n20)):
        A, B = I(r, 'A'), I(r, 'B')
        band('U5 %s' % a, I(r, 'failed') == 0 and I(r, 'max') <= A + B and I(r, 'final') <= A and I(r, 'evicted') > 0,
             'failed %s max %s <= A+B %d final %s <= A %d evicted %s' % (r['failed'], r['max'], A + B, r['final'],
                                                                       A, r['evicted']))
    band('U5 N1.2 == N2.0', all(n12[k] == n20[k] for k in ['final', 'count', 'failed', 'evicted', 'max']),
         'N1.2 %s / N2.0 %s' % ([n12[k] for k in ['final', 'count', 'failed', 'evicted', 'max']],
                                [n20[k] for k in ['final', 'count', 'failed', 'evicted', 'max']]))
    # U6: concurrent overshoot
    ovs = []
    for c in creps:
        H, B = I(c, 'H'), I(c, 'B')
        fin = I(c, 'final')
        ovs.append(fin - H)
        if fin >= H + 16 * B:
            band('U-R4 C%s overshoot' % c.get('f'), False, 'final %d >= H + 16B' % fin, 'refute')
        band('U6 CREP', H <= fin < H + 16 * B and I(c, 'count') + I(c, 'failed') == NIT and I(c, 'evicted') == 0
             and I(c, 'finalCheck') == fin,
             'final %d in [H %d, H+16B %d) count %s failed %s evicted %s' % (fin, H, H + 16 * B, c['count'],
                                                                           c['failed'], c['evicted']))
    B = I(creps[0], 'B')
    rec('U6 overshoot', 'per rep %s; max %d = %.2f B; reps with overshoot > B: %d'
        % (ovs, max(ovs), max(ovs) / B, sum(1 for o in ovs if o > B)))
    return verdict('unit')

# ------------------------------------------------------------------------------------------------- cluster
M400, M200, BC = 419430400, 209715200, 70000

def reading(path):
    if not os.path.exists(path):
        return None
    for l in open(path):
        if l.startswith('READ '):
            d = kv(l)
            return {k: (int(v) if re.fullmatch(r'-?\d+', v) else v) for k, v in d.items()}
    return None

def hist(path):
    out = {'total': None, 'lcb': 0}
    if not os.path.exists(path):
        return out
    for l in open(path):
        p = l.split()
        if l.startswith('Total') and len(p) >= 3:
            out['total'] = int(p[2])
        elif len(p) >= 4 and p[3].endswith('io.hfile.LruCachedBlock'):
            out['lcb'] = int(p[1])
    return out

def mib(s):
    m = re.search(r'([0-9.]+) ([KMG]?)B', s)
    if not m:
        return None
    return float(m.group(1)) * {'': 1, 'K': 2 ** 10, 'M': 2 ** 20, 'G': 2 ** 30}[m.group(2)]

def counts(path):
    return {k: int(v) for k, v in re.findall(r'(\w+)=(\d+)', open(path).read())} if os.path.exists(path) else {}

def pe_rows(path):
    if not os.path.exists(path):
        return None
    t = open(path).read()
    m = re.findall(r'Finished class \S+ in \d+ms at offset \d+ for (\d+) rows', t)
    return int(m[-1]) if m else None

def cluster(out):
    arms = {}
    for a in ['F03', 'F06', 'F12u', 'F12s', 'PC200', 'BASE']:
        d = os.path.join(out, a)
        arms[a] = {
            'dir': d,
            'start': reading(os.path.join(d, 'reading-start.txt')),
            'S1': reading(os.path.join(d, 'reading-S1.txt')),
            'S2': reading(os.path.join(d, 'reading-S2.txt')),
            'CLR': reading(os.path.join(d, 'reading-CLR.txt')),
            'hP': hist(os.path.join(d, 'P', 'histogram-excerpt.txt')),
            'hC': hist(os.path.join(d, 'CLR', 'histogram-excerpt.txt')),
            'c1': counts(os.path.join(d, 'rs-s1-counts.txt')),
            'c2': counts(os.path.join(d, 'rs-s2-counts.txt')),
            'alloc': open(os.path.join(d, 'allocating.txt')).read() if os.path.exists(os.path.join(d, 'allocating.txt')) else '',
            'pe1': pe_rows(os.path.join(d, 'pe-s1.out')), 'pe2': pe_rows(os.path.join(d, 'pe-s2.out')),
            'lru': os.path.exists(os.path.join(d, 'rs-cache-lines-head.txt')) and
                   'BlockCache evicted (MB)' in open(os.path.join(d, 'rs-cache-lines-head.txt')).read(),
        }
    nreg = (reading(os.path.join(out, 'load', 'reading-after-load.txt')) or {}).get('regions')
    # validity
    for a, x in arms.items():
        ok = all(x[k] is not None for k in ['start', 'S1', 'S2', 'CLR'])
        if not band('C-V0 %s readings' % a, ok, 'start/S1/S2/CLR present' if ok else 'missing reading', 'valid'):
            continue
        msize = '200 MB' if a == 'PC200' else '400 MB'
        band('C-V1 %s' % a, ('Allocating BlockCache size=%s' % msize) in x['alloc'] and x['lru']
             and x['start']['heapMax'] == 2147483648 and x['pe1'] == 1500000 and x['pe2'] == 1500000
             and x['start']['regions'] == nreg and x['start']['count'] <= 50,
             'alloc %s, LruAdaptive lines %s, heapMax %s, rows %s/%s, regions %s (load %s), start count %s'
             % (msize in x['alloc'], x['lru'], x['start']['heapMax'], x['pe1'], x['pe2'], x['start']['regions'],
                nreg, x['start']['count']), 'valid')
        if a == 'BASE':  # cacheBlocks=false: the baseline only isolates non-cache heap; misses recorded
            rec('C-V2 %s misses' % a, 'misses in scan 1: %d' % (x['S1']['miss'] - x['start']['miss']))
        else:
            band('C-V2 %s misses' % a, x['S1']['miss'] - x['start']['miss'] >= 20000,
                 'misses in scan 1: %d' % (x['S1']['miss'] - x['start']['miss']), 'valid')
    if invalid:
        return verdict('cluster')
    A4, MIN4 = acceptable(M400), int(math.floor(fmul(M400, 0.95)))
    A2, MIN2 = acceptable(M200), int(math.floor(fmul(M200, 0.95)))
    rec('C constants', 'A=%d min=%d H(0.3)=%d H(0.6)=%d H(1.2)=%d; PC A=%d min=%d; BC=%d'
        % (A4, MIN4, hard(0.3, A4), hard(0.6, A4), hard(1.2, A4), A2, MIN2, BC))
    D = {}
    for a in arms:
        x = arms[a]
        if x['hP']['total'] is not None and x['hC']['total'] is not None:
            D[a] = x['hP']['total'] - x['hC']['total']
    # C1: f = 0.3 and 0.6
    for a, f in (('F03', 0.3), ('F06', 0.6)):
        x = arms[a]
        H = hard(f, A4)
        s1, s2, st = x['S1'], x['S2'], x['start']
        for lab, r in (('S1', s1), ('S2', s2)):
            if r['size'] >= H + 30 * BC:
                band('C-R1 %s %s above H+30BC' % (a, lab), False, 'size %d' % r['size'], 'refute')
            band('C1 %s %s plateau' % (a, lab), H <= r['size'] < H + 2 * BC and r['evicted'] == 0,
                 'size %d in [H %d, H+2BC %d) (over H by %d = %.2f BC) evicted %d'
                 % (r['size'], H, H + 2 * BC, r['size'] - H, (r['size'] - H) / BC, r['evicted']))
        miss1, fail1 = s1['miss'] - st['miss'], s1['failed'] - st['failed']
        ins1 = s1['count'] - st['count']
        band('C1 %s scan-1 disallow' % a, fail1 > 0 and abs(fail1 - (miss1 - ins1)) <= 0.01 * miss1 + 50,
             'failed %d vs misses %d - inserted %d = %d' % (fail1, miss1, ins1, miss1 - ins1))
        miss2, fail2 = s2['miss'] - s1['miss'], s2['failed'] - s1['failed']
        band('C1 %s scan-2 all misses rejected' % a,
             s2['size'] == s1['size'] and s2['count'] == s1['count'] and abs(fail2 - miss2) <= 0.01 * miss2 + 50,
             'size %d -> %d, count %d -> %d, failed %d vs misses %d'
             % (s1['size'], s2['size'], s1['count'], s2['count'], fail2, miss2))
        hv = open(os.path.join(x['dir'], 'rs-s1-hardlimit-values.txt')).read() if os.path.exists(
            os.path.join(x['dir'], 'rs-s1-hardlimit-values.txt')) else ''
        vals = [mib(l) for l in hv.splitlines() if mib(l) is not None]
        band('C1 %s TRACE reject lines' % a, x['c1'].get('rejectTrace', 0) > 0 and len(vals) >= 1
             and all(abs(v - H) <= 0.006 * 2 ** 20 for v in vals),
             'rejectTrace s1 %s s2 %s; printed hard limit %s vs H %.2f MB'
             % (x['c1'].get('rejectTrace'), x['c2'].get('rejectTrace'), hv.strip().replace('\n', ' | '), H / 2 ** 20))
        rec('C1 %s TRACE lines / failed' % a, 's1 %s / %d, s2 %s / %d' % (x['c1'].get('rejectTrace'), fail1,
                                                                        x['c2'].get('rejectTrace'), fail2))
        if a in D:
            dsz = s2['size'] - x['CLR']['size']
            band('C1 %s heap' % a, 0.85 * dsz <= D[a] <= 1.15 * dsz and abs(x['hP']['lcb'] - s2['count']) <= 5,
                 'live drop on clear %d = %.4f x accounted drop %d; live LruCachedBlock %d vs count %d'
                 % (D[a], D[a] / dsz, dsz, x['hP']['lcb'], s2['count']))
        else:
            band('C1 %s heap' % a, False, 'no histogram totals')
    s3, s6 = arms['F03']['S2']['size'], arms['F06']['S2']['size']
    rec('C1x plateau ratio', 'size(0.6)/size(0.3) = %.4f' % (s6 / s3))
    if abs(s6 - s3) < 0.1 * hard(0.3, A4):
        band('C-R2 no scaling', False, 'plateaus 0.3 %d 0.6 %d' % (s3, s6), 'refute')
    if 'F03' in D and 'F06' in D:
        dd = D['F06'] - D['F03']
        if dd < 0.5 * (s6 - s3):
            band('C-R3 heap does not follow f', False, 'D(0.6)-D(0.3) %d < 0.5 x %d' % (dd, s6 - s3), 'refute')
        band('C1x heap follows f', s6 != s3 and 0.85 * (s6 - s3) <= dd <= 1.15 * (s6 - s3),
             'D(0.6)-D(0.3) = %d = %.4f x (size(0.6)-size(0.3) = %d)' % (dd, dd / (s6 - s3) if s6 != s3 else float('nan'), s6 - s3))
    # C2: f = 1.2 unset and set -- eviction binds; the hard limit is never reached
    H12 = hard(1.2, A4)
    for a in ('F12u', 'F12s', 'PC200'):
        x = arms[a]
        A, MN = (A2, MIN2) if a == 'PC200' else (A4, MIN4)
        Hx = hard(1.2, A)
        mx = 0
        sp = os.path.join(x['dir'], 'samples.txt')
        if os.path.exists(sp):
            for l in open(sp):
                v = kv(l).get('size')
                if v and v.isdigit():
                    mx = max(mx, int(v))
        tmax = 0.0
        for s in ('s1', 's2'):
            p = os.path.join(x['dir'], 'rs-%s-max-evict-total.txt' % s)
            m = re.search(r'maxTotalBytes=(\d+)', open(p).read()) if os.path.exists(p) else None
            if m:
                tmax = max(tmax, int(m.group(1)))
        if max(mx, tmax) >= Hx and a != 'PC200':  # a control that misses is inconclusive, never a refutation
            band('C-R4 %s reaches 1.2 hard limit' % a, False, 'max %d >= H %d' % (max(mx, tmax), Hx), 'refute')
        st, s1, s2 = x['start'], x['S1'], x['S2']
        for lab, r in (('S1', s1), ('S2', s2)):
            band('%s %s %s plateau' % ('C3' if a == 'PC200' else 'C2', a, lab), MN - BC < r['size'] <= A + BC,
                 'size %d in (min-BC %d, A+BC %d]' % (r['size'], MN - BC, A + BC))
        band('%s %s eviction binds' % ('C3' if a == 'PC200' else 'C2', a),
             s2['failed'] - st['failed'] <= 10 and s1['evicted'] - st['evicted'] > 0 and max(mx, tmax) < Hx,
             'failed %d evicted(s1) %d evicted(s2) %d; max sampled size %d, max TRACE total %.0f < H(1.2) %d'
             % (s2['failed'] - st['failed'], s1['evicted'] - st['evicted'], s2['evicted'], mx, tmax, Hx))
        if a in D:
            dsz = s2['size'] - x['CLR']['size']
            band('%s %s heap' % ('C3' if a == 'PC200' else 'C2', a),
                 0.85 * dsz <= D[a] <= 1.15 * dsz and abs(x['hP']['lcb'] - s2['count']) <= 5,
                 'live drop on clear %d = %.4f x accounted drop %d; live LruCachedBlock %d vs count %d'
                 % (D[a], D[a] / dsz, dsz, x['hP']['lcb'], s2['count']))
    dpc = arms['F12u']['S2']['size'] - arms['PC200']['S2']['size']
    band('C3 control moves plateau', 0.85 * (MIN4 - MIN2) <= dpc <= 1.15 * (MIN4 - MIN2),
         'size(F12u) - size(PC200) = %d = %.4f x (min400 - min200 = %d)' % (dpc, dpc / (MIN4 - MIN2), MIN4 - MIN2))
    rec('C2 key unset vs set', 'F12u S2 size %d count %d evicted %d / F12s S2 size %d count %d evicted %d'
        % (arms['F12u']['S2']['size'], arms['F12u']['S2']['count'], arms['F12u']['S2']['evicted'],
           arms['F12s']['S2']['size'], arms['F12s']['S2']['count'], arms['F12s']['S2']['evicted']))
    # C4: baseline
    b = arms['BASE']
    ov = b['start']['size']
    band('C4 baseline', b['S2']['size'] - ov <= 10 * 2 ** 20 and b['S2']['failed'] - b['start']['failed'] == 0,
         'size %d - overhead %d = %d <= 10 MiB, failed %d' % (b['S2']['size'], ov, b['S2']['size'] - ov,
                                                              b['S2']['failed'] - b['start']['failed']))
    if b['hP']['total'] is not None:
        L0 = b['hP']['total']
        for a in ('F03', 'F06', 'F12u', 'F12s', 'PC200'):
            x = arms[a]
            if x['hP']['total'] is not None:
                rec('C L(f)-L0 %s' % a, 'live %d - L0 %d = %d vs accounted size - overhead %d (ratio %.3f)'
                    % (x['hP']['total'], L0, x['hP']['total'] - L0, x['S2']['size'] - x['start']['size'],
                       (x['hP']['total'] - L0) / (x['S2']['size'] - x['start']['size'])))
    return verdict('cluster')

def verdict(tier):
    if invalid:
        v = 'Invalid' if tier == 'cluster' else 'Not confirmed'
        why = 'validity failed: %s' % invalid
    elif refutes:
        v, why = 'Refuted', 'refute rows: %s' % refutes
    elif fails:
        v, why = 'Not confirmed', 'bands missed: %s' % fails
    else:
        v, why = 'Confirmed — caps', 'all bands met'
    print('VERDICT %s: %s (%s)' % (tier, v, why))
    return v

if __name__ == '__main__':
    if sys.argv[1] == 'unit':
        unit(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == 'cluster':
        cluster(sys.argv[2])
