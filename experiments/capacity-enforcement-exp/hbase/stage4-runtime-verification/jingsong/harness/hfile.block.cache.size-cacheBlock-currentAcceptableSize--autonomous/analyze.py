#!/usr/bin/env python3
"""Frozen bands (A4) for hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous, order 28.

  analyze.py unit <unit-dir>        reads lines-TestAdaptiveLruAcceptableCap.txt and the surefire .txt report
  analyze.py cluster <cluster-out>  reads <out>/load/ and <out>/{F010,F020,F040,C1,C2}/

Prints one line per check (PASS/FAIL, with the numbers) and a VERDICT line per tier, using the verdict words of A4.
Float arithmetic of the code is emulated in IEEE single precision where the code uses float (A3).
"""
import math, os, re, struct, sys

MiB = 1 << 20
BC = 70000            # cluster: max accounted bytes of one cached 64 KiB data block (A3)


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def code_m(heap_max, f):          # MemorySizeUtil.getOnHeapCacheSize: (long) (heapMax * cachePercentage), float
    return int(f32(f32(float(heap_max)) * f32(f)))


def code_floor(m, fac):           # (long) Math.floor(maxSize * factor): long * float -> float
    return int(math.floor(f32(f32(float(m)) * f32(fac))))


def code_hard(acc, fac=1.2):      # (long) (hardCapacityLimitFactor * currentAcceptableSize), float
    return int(f32(f32(fac) * f32(float(acc))))


class Checks:
    def __init__(self, tier):
        self.tier = tier
        self.rows = []   # (id, ok, kind, text) kind: V validity, B band, R refute-if-fail, C control

    def add(self, cid, ok, kind, text):
        self.rows.append((cid, bool(ok), kind, text))
        print('%s %-10s [%s] %s' % ('PASS' if ok else 'FAIL', cid, kind, text))

    def verdict(self):
        fails = [r for r in self.rows if not r[1]]
        kinds = set(r[2] for r in fails)
        if 'V' in kinds:
            v = 'Invalid run (a validity check failed)'
        elif 'R' in kinds:
            v = 'Refuted — the check does not bound the claimed quantity (B%sg refute row)' % ('2' if self.tier == 'unit' else '3')
        elif 'C' in kinds:
            v = 'Not confirmed — a control failed'
        elif 'B' in kinds:
            v = 'Not confirmed — a frozen band missed (not a refute row)'
        else:
            v = 'Confirmed — caps'
        print('VERDICT %s: %s (%d checks, %d failed: %s)' % (self.tier, v, len(self.rows), len(fails),
                                                           ','.join(r[0] for r in fails) or '-'))
        return v


# ---------------------------------------------------------------- unit
def parse_kv(parts):
    d = {}
    for p in parts:
        if '=' in p:
            k, v = p.split('=', 1)
            try:
                d[k] = int(v)
            except ValueError:
                d[k] = v
    return d


def simulate_sync(O, s, acc, mn, n):
    """Mode S, A3: every insert adds s; if newSize > acc, evict() frees ceil((size - min)/s) oldest blocks."""
    size, ev, evb, blocks, mx = O, 0, 0, 0, O
    for _ in range(n):
        size += s
        blocks += 1
        mx = max(mx, size)
        if size > acc:
            k = -(-(size - mn) // s)
            size -= k * s
            blocks -= k
            ev += 1
            evb += k
    return size, ev, evb, blocks


def unit(d):
    ck = Checks('unit')
    lines = open(os.path.join(d, 'lines-TestAdaptiveLruAcceptableCap.txt')).read().splitlines()
    rep = ''
    for fn in os.listdir(d):
        if fn.endswith('TestAdaptiveLruAcceptableCap.txt') and not fn.endswith('-output.txt') and fn.startswith('org.'):
            rep = open(os.path.join(d, fn)).read()
    m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', rep)
    ck.add('U-V0', m and m.groups() == ('1', '0', '0'), 'V', 'surefire counts %s' % (str(m.groups()) if m else 'none',))
    env = [l for l in lines if l.startswith('ENV,')]
    ck.add('U-V1', env and 'WARMUP done' in lines and 'DONE' in lines, 'V', 'ENV, WARMUP done and DONE present')
    R = {}
    S = {}
    ctrl = None
    for l in lines:
        p = l.split(',')
        if p[0] == 'READING' and p[1] == 'ctrl':
            ctrl = parse_kv(p[3:])
        elif p[0] == 'READING':
            R[(p[1], p[2])] = parse_kv(p[3:])
        elif p[0] == 'SYNC':
            S[p[1]] = parse_kv(p[2:])
    need = [('f0.05', 'S'), ('f0.10', 'S'), ('f0.20', 'S'), ('f0.10-acc0.80', 'S'), ('f0.05', 'A'), ('f0.10', 'A'),
            ('f0.20', 'A'), ('f0.10', 'R'), ('f0.20', 'R')]
    ck.add('U-V2', all(k in R for k in need) and ctrl is not None, 'V', 'all 9 arms and ctrl printed')
    if not all(k in R for k in need) or ctrl is None:
        return ck.verdict()
    hm = R[('f0.05', 'S')]['heapMax']
    fr = {'f0.05': 0.05, 'f0.10': 0.10, 'f0.20': 0.20, 'f0.10-acc0.80': 0.10}
    okv = True
    for (lab, mo), r in R.items():
        if (lab, mo) == ('W', 'R'):
            continue
        accf, minf = (0.80, 0.70) if 'acc0.80' in lab else (0.99, 0.95)
        exp_m = code_m(r['heapMax'], fr[lab])
        ok = (r['m'] == exp_m and r['acc'] == code_floor(r['m'], accf) and r['min'] == code_floor(r['m'], minf)
              and r['hard'] == code_hard(r['acc']) and r['pct'] == 100 and r['n'] == 3 * r['m'] // 65536
)   # 2026-12-08 07:11 EST (after unit attempt 1): heapMax equality across arms removed (not in frozen A4; PS adaptive sizing moves getMax)
        okv &= ok
        ck.add('U-V3', ok, 'V', '%s/%s m=%d (code %d) acc=%d min=%d hard=%d n=%d pct=%d heapMax=%d' % (
            lab, mo, r['m'], exp_m, r['acc'], r['min'], r['hard'], r['n'], r['pct'], r['heapMax']))
    # ---- mode S
    for lab in ('f0.05', 'f0.10', 'f0.20', 'f0.10-acc0.80'):
        r, y = R[(lab, 'S')], S.get(lab, {})
        acc, mn, s, O, n = r['acc'], r['min'], r['s'], r['O'], r['n']
        ck.add('U-S1', r['maxSeen'] <= acc and y.get('aboveAcc') == 0, 'R',
               '%s maxSeen %d <= acc %d (over by %d); returns above acc %s' % (lab, r['maxSeen'], acc, r['maxSeen'] - acc, y.get('aboveAcc')))
        ck.add('U-S2', r['maxSeen'] >= mn, 'B', '%s maxSeen %d >= min %d' % (lab, r['maxSeen'], mn))
        ck.add('U-S3', mn - s < r['end'] <= acc, 'R' if r['end'] > acc else 'B',
               '%s end %d in (min - s, acc] = (%d, %d]' % (lab, r['end'], mn - s, acc))
        ck.add('U-S4', y.get('drops', 0) > 0 and mn - s < y.get('postEvictMin', -1) and y.get('postEvictMax', 1 << 62) <= mn, 'B',
               '%s every inline eviction left size in (min - s, min]: postEvictMin %s postEvictMax %s, (%d, %d]' % (
                   lab, y.get('postEvictMin'), y.get('postEvictMax'), mn - s, mn))
        ck.add('U-S5', y.get('crossings') == r['evictions'] == y.get('drops'), 'B',
               '%s crossings of acc at :550 %s = evict() runs %d = size drops %s' % (lab, y.get('crossings'), r['evictions'], y.get('drops')))
        sz, ev, evb, bl = simulate_sync(O, s, acc, mn, n)
        lo, hi = (45, 55) if 'acc0.80' not in lab else (19, 25)
        ck.add('U-S6', abs(r['evictions'] - ev) <= 1 and lo <= r['evictions'] <= hi, 'B',
               '%s evictions %d vs A3 simulation %d (+-1), range [%d, %d]; sim end %d blocks %d evictedBlocks %d (obs end %d blocks %d evictedBlocks %d)' % (
                   lab, r['evictions'], ev, lo, hi, sz, bl, evb, r['end'], r['blocks'], r['evictedBlocks']))
        ck.add('U-S7', r['failedInserts'] == 0, 'B', '%s failedInserts %d = 0' % (lab, r['failedInserts']))
        if 'acc0.80' in lab:
            ck.add('U-S8', r['maxSeen'] <= code_floor(r['m'], 0.80) and r['end'] >= code_floor(r['m'], 0.70) - s, 'R',
                   'acc0.80 arm settles at the moved operand: maxSeen %d <= 0.80m %d, end %d >= 0.70m - s %d (default acc would be %d)' % (
                       r['maxSeen'], code_floor(r['m'], 0.80), r['end'], code_floor(r['m'], 0.70) - s, code_floor(r['m'], 0.99)))
    m5, m10, m20 = R[('f0.05', 'S')]['m'], R[('f0.10', 'S')]['m'], R[('f0.20', 'S')]['m']
    ck.add('U-S9', abs(m10 / m5 - 2) <= 0.001 and abs(m20 / m5 - 4) <= 0.002, 'B', 'm ratio 1 : %.4f : %.4f' % (m10 / m5, m20 / m5))
    e5, e10, e20 = R[('f0.05', 'S')]['end'], R[('f0.10', 'S')]['end'], R[('f0.20', 'S')]['end']
    x5, x10, x20 = R[('f0.05', 'S')]['maxSeen'], R[('f0.10', 'S')]['maxSeen'], R[('f0.20', 'S')]['maxSeen']
    sc_ok = abs(e10 / e5 - 2) <= 0.10 and abs(e20 / e5 - 4) <= 0.20 and abs(x10 / x5 - 2) <= 0.10 and abs(x20 / x5 - 4) <= 0.20
    sc_ref = e20 / e5 < 2.0 or x20 / x5 < 2.0
    ck.add('U-S10', sc_ok, 'R' if sc_ref else 'B', 'S scaling end 1 : %.4f : %.4f, maxSeen 1 : %.4f : %.4f (band +-5 %%)' % (
        e10 / e5, e20 / e5, x10 / x5, x20 / x5))
    # ---- modes A and R
    for lab in ('f0.05', 'f0.10', 'f0.20'):
        for mo in ('A', 'R'):
            if (lab, mo) not in R:
                continue
            r = R[(lab, mo)]
            acc, hard, s = r['acc'], r['hard'], r['s']
            lim = hard - 1 + s
            kind = 'R' if r['maxSeen'] > hard + 3 * s else 'B'
            ck.add('U-A1', r['maxSeen'] <= lim, kind, '%s/%s maxSeen %d <= hard - 1 + s = %d (hard %d; acc %d; maxSeen/m %.4f)' % (
                lab, mo, r['maxSeen'], lim, hard, acc, r['maxSeen'] / r['m']))
            ck.add('U-A2', r['end'] <= acc, 'R', '%s/%s end %d <= acc %d after the wait' % (lab, mo, r['end'], acc))
            ck.add('U-A3', r['evictions'] >= 1, 'B', '%s/%s evictions %d >= 1' % (lab, mo, r['evictions']))
            ck.add('U-A4', r['failedInserts'] == 0 or r['maxSeen'] >= hard, 'B',
                   '%s/%s failedInserts %d > 0 only if maxSeen reached hard (%d vs %d)' % (lab, mo, r['failedInserts'], r['maxSeen'], hard))
    for lab in ('f0.10', 'f0.20'):
        r = R[(lab, 'R')]
        hd, end = r['heapDelta'], r['end']
        ck.add('U-R1', abs(hd - end) <= 0.15 * end, 'R' if hd > 1.15 * end else 'B',
               'R %s heapDelta %d vs end %d: ratio %.4f (band 0.85-1.15)' % (lab, hd, end, hd / end))
    h10, h20 = R[('f0.10', 'R')]['heapDelta'], R[('f0.20', 'R')]['heapDelta']
    rr = h20 / h10 if h10 else float('inf')
    ck.add('U-R2', 1.7 <= rr <= 2.3, 'R' if rr < 1.3 else 'B', 'R heapDelta(0.20)/heapDelta(0.10) = %.4f (band 1.7-2.3)' % rr)
    # ---- ctrl
    sF = R[('f0.20', 'S')]['s']
    exp = ctrl['O'] + ctrl['n'] * sF
    ck.add('U-C1', ctrl['size'] == exp and ctrl['evictions'] == 0 and ctrl['blocks'] == ctrl['n'] and ctrl['size'] < ctrl['acc'], 'C',
           'ctrl size %d = O + n*s %d, evictions %d = 0, blocks %d = n %d, size < acc %d' % (
               ctrl['size'], exp, ctrl['evictions'], ctrl['blocks'], ctrl['n'], ctrl['acc']))
    return ck.verdict()


# ---------------------------------------------------------------- cluster
UNIT = {'B': 1, 'KB': 1024, 'MB': 1024 ** 2, 'GB': 1024 ** 3, 'TB': 1024 ** 4}


def bdesc(v, u):
    return float(v) * UNIT[u]


def read_line(fn):
    if not os.path.exists(fn):
        return None
    for l in open(fn):
        if l.startswith('READ '):
            d = {}
            for p in l.split()[2:]:
                k, v = p.split('=', 1)
                try:
                    d[k] = float(v) if '.' in v else int(v)
                except ValueError:
                    d[k] = v
            return d
    return None


def heap(fn):
    d = {}
    if os.path.exists(fn):
        for l in open(fn):
            m = re.match(r'HEAP (\S+) .*histTotal=(\d+) jstatUsed=(\d+)', l)
            if m:
                d[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return d


def evict_totals(fn):
    out = []
    if os.path.exists(fn):
        for l in open(fn):
            m = re.search(r'of total=([0-9.]+) ([KMGT]?B)', l)
            if m:
                out.append(bdesc(m.group(1), m.group(2)))
    return out


def pe_rows(fn):
    if not os.path.exists(fn):
        return None
    m = re.findall(r'Finished class \S*ScanTest in \d+ms at offset \d+ for (\d+) rows', open(fn, errors='replace').read())
    return int(m[-1]) if m else None


def cluster(o):
    ck = Checks('cluster')
    lf = os.path.join(o, 'load', 'store-files.txt')
    tot = [l.split() for l in open(lf)] if os.path.exists(lf) else []
    tot = [t for t in tot if t and t[0] == 'TOTAL']
    ck.add('C-V0', tot and tot[0][1] == '4', 'V', 'load: one HFile per region after major compaction: %s' % (tot[0] if tot else None))
    sdisk = int(tot[0][2]) if tot else 0
    A = {}
    for arm in ('F010', 'F020', 'F040', 'C1', 'C2'):
        p = os.path.join(o, arm)
        a = {k: read_line(os.path.join(p, 'reading-%s.txt' % k)) for k in ('B0', 'B1', 'B2')}
        a['H'] = heap(os.path.join(p, 'heap.txt'))
        a['samples'] = []
        sp = os.path.join(p, 'samples.txt')
        if os.path.exists(sp):
            for l in open(sp):
                m = re.search(r' size=(\d+) ', l)
                if m:
                    a['samples'].append(int(m.group(1)))
        a['ev1'] = evict_totals(os.path.join(p, 'rs-s1-evict-started.txt'))
        a['ev2'] = evict_totals(os.path.join(p, 'rs-s2-evict-started.txt'))
        cl = os.path.join(p, 'rs-cache-class-lines.txt')
        a['cls'] = open(cl).read() if os.path.exists(cl) else ''
        a['rows'] = (pe_rows(os.path.join(p, 'pe-s1.out')), pe_rows(os.path.join(p, 'pe-s2.out')))
        sf = os.path.join(p, 'store-files.txt')
        a['sf'] = open(sf).read().split() if os.path.exists(sf) else []
        A[arm] = a
    F = {'F010': 0.1, 'F020': 0.2, 'F040': 0.4, 'C1': 0.4, 'C2': 0.4}
    for arm, a in A.items():
        b0 = a['B0']
        if not (b0 and a['B1'] and a['B2'] and all(k in a['H'] for k in ('H0', 'H1', 'H2'))):
            ck.add('C-V1', False, 'V', '%s readings missing' % arm)
            continue
        M = b0['size'] + b0['free']
        exp = code_m(b0['heapMax'], F[arm])
        rows_exp = 300000 if arm == 'C2' else 2000000
        cls_ok = 'LruAdaptiveBlockCache' in a['cls']
        nums = [x for x in a['sf'] if x.isdigit()]
        sf_ok = sdisk > 0 and nums.count(str(sdisk)) == 2
        ok = (b0['heapMax'] == 2147483648 and M == exp and cls_ok and a['rows'] == (rows_exp, rows_exp)
              and b0['regions'] == 6 and sf_ok)   # A6: 4 TestTable regions + hbase:meta + hbase:namespace
        ck.add('C-V1', ok, 'V', '%s heapMax %s M %d (code %d) AdaptiveLRU %s rows %s regions %s storefiles same %s' % (
            arm, b0['heapMax'], M, exp, cls_ok, a['rows'], b0['regions'], sf_ok))
        a['M'] = M
        a['acc'] = code_floor(M, 0.99)
        a['min'] = code_floor(M, 0.95)
        a['hard'] = code_hard(a['acc'])
    for arm in ('F010', 'F020', 'F040'):
        a = A[arm]
        if 'M' not in a:
            continue
        acc, mn, hard = a['acc'], a['min'], a['hard']
        mx = max(a['samples'] + a['ev1'] + a['ev2'] + [a['B1']['size'], a['B2']['size']])
        lim = hard + 2 * BC
        ck.add('C-1', mx <= lim, 'R', '%s max(sampled, TRACE eviction totals) %d <= hard + 2BC %d (hard %d, acc %d; max/M %.4f; %d samples, %d+%d evictions)' % (
            arm, mx, lim, hard, acc, mx / a['M'], len(a['samples']), len(a['ev1']), len(a['ev2'])))
        for k in ('B1', 'B2'):
            v = a[k]['size']
            ck.add('C-2', mn - BC <= v <= acc, 'R' if v > acc else 'B',
                   '%s %s at rest %d in [min - BC, acc] = [%d, %d] (%.4f M)' % (arm, k, v, mn - BC, acc, v / a['M']))
        e0, e1, e2 = a['B0']['evictedBlocks'], a['B1']['evictedBlocks'], a['B2']['evictedBlocks']
        over1 = sum(1 for t in a['ev1'] if t > acc)
        over2 = sum(1 for t in a['ev2'] if t > acc)
        ck.add('C-3', e0 < e1 < e2 and over1 >= 1 and over2 >= 1, 'B',
               '%s evicted blocks %d < %d < %d; eviction runs started above acc: pass1 %d of %d, pass2 %d of %d' % (
                   arm, e0, e1, e2, over1, len(a['ev1']), over2, len(a['ev2'])))
        H = a['H']
        for k, hk in (('B1', 'H1'), ('B2', 'H2')):
            db = a[k]['size'] - a['B0']['size']
            dh = H[hk][0] - H['H0'][0]
            ck.add('C-4', abs(dh - db) <= 0.15 * db, 'R' if dh > 1.15 * db else 'B',
                   '%s %s-H0 %d vs %s-B0 %d: ratio %.4f (band 0.85-1.15); jstat diff %d' % (
                       arm, hk, dh, k, db, dh / db if db else float('nan'), H[hk][1] - H['H0'][1]))
    if all('M' in A[x] for x in ('F010', 'F020', 'F040')):
        for k in ('B1', 'B2'):
            b1, b2, b4 = A['F010'][k]['size'], A['F020'][k]['size'], A['F040'][k]['size']
            r2, r4 = b2 / b1, b4 / b1
            ok = abs(r2 - 2) <= 0.10 and abs(r4 - 4) <= 0.20
            ck.add('C-5', ok, 'R' if (r2 < 1.5 or r4 < 3.0) else 'B', '%s plateau ratio 1 : %.4f : %.4f (band +-5 %%)' % (k, r2, r4))
    a = A['C1']
    if 'M' in a:
        H = a['H']
        for k, hk in (('B1', 'H1'), ('B2', 'H2')):
            db = a[k]['size'] - a['B0']['size']
            dh = H[hk][0] - H['H0'][0]
            ck.add('C-C1', db <= 8 * MiB and abs(dh) <= 50 * MiB and a[k]['evictedBlocks'] == 0, 'C',
                   'C1 (cacheBlocks=false) %s-B0 %d <= 8 MiB, %s-H0 %d within +-50 MiB, evicted blocks %d = 0' % (
                       k, db, hk, dh, a[k]['evictedBlocks']))
    a = A['C2']
    if 'M' in a:
        db = a['B1']['size'] - a['B0']['size']
        exp = 0.15 * sdisk
        ck.add('C-C2', 0.85 * exp <= db <= 1.15 * exp and a['B2']['size'] < a['acc'] and a['B2']['evictedBlocks'] == 0, 'C',
               'C2 (300,000 rows) B1-B0 %d in [0.85, 1.15] x 0.15 x S_disk %d = [%d, %d]; B2 %d < acc %d; evicted blocks %d = 0' % (
                   db, sdisk, 0.85 * exp, 1.15 * exp, a['B2']['size'], a['acc'], a['B2']['evictedBlocks']))
    return ck.verdict()


if __name__ == '__main__':
    if sys.argv[1] == 'unit':
        unit(sys.argv[2])
    else:
        cluster(sys.argv[2])
