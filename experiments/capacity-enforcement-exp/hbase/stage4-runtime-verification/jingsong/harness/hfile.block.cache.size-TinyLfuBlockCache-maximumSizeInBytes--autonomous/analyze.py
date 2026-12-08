#!/usr/bin/env python3
"""Frozen bands (A3/A4) for hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous, order 32.

  analyze.py unit <unit-dir>        reads lines-TestTinyLfuCapBound.txt and the surefire .txt reports
  analyze.py cluster <cluster-out>  reads <out>/load/ and <out>/{F010,F020,F040}/

Prints one line per check (PASS/FAIL, kind, numbers) and a VERDICT line per tier, with the verdict words of A4.
Kinds: V validity (fail -> Invalid), R refute row (fail -> Refuted), C control (fail -> Not confirmed),
B band (fail -> Not confirmed), I informational (recorded, no verdict effect).
The code's float arithmetic (MemorySizeUtil: (long) (heapMax * cachePercentage)) is emulated in IEEE single precision.
"""
import os, re, struct, sys

MiB = 1 << 20
A_NOISE = 1 * MiB            # unit heap-reading allowance (A3)
CLUSTER_HEAP_MAX = 4294967296
E_MIN = {'F010': 50000, 'F020': 45000, 'F040': 35000}   # B3f, filed
FR = {'F010': 0.1, 'F020': 0.2, 'F040': 0.4}


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def code_m(heap_max, f):
    return int(f32(f32(float(heap_max)) * f32(f)))


class Checks:
    def __init__(self, tier):
        self.tier = tier
        self.rows = []

    def add(self, cid, ok, kind, text):
        self.rows.append((cid, bool(ok), kind, text))
        print('%s %-8s [%s] %s' % ('PASS' if ok else 'FAIL', cid, kind, text))

    def verdict(self):
        fails = [r for r in self.rows if not r[1] and r[2] != 'I']
        kinds = set(r[2] for r in fails)
        if 'V' in kinds:
            v = 'Invalid run (a validity check failed)'
        elif 'R' in kinds:
            v = 'Refuted — a refute row of B%sg matched' % ('2' if self.tier == 'unit' else '3')
        elif 'C' in kinds:
            v = 'Not confirmed — a control failed'
        elif 'B' in kinds:
            v = 'Not confirmed — a frozen band missed (not a refute row)'
        else:
            v = 'Confirmed — caps'
        info = [r[0] for r in self.rows if not r[1] and r[2] == 'I']
        print('VERDICT %s: %s (%d checks, %d failed: %s; informational not met: %s)' % (
            self.tier, v, len(self.rows), len(fails), ','.join(r[0] for r in fails) or '-', ','.join(info) or '-'))
        return v


def kv(parts):
    d = {}
    for p in parts:
        if '=' in p:
            k, v = p.split('=', 1)
            try:
                d[k] = int(v)
            except ValueError:
                d[k] = v
    return d


# ---------------------------------------------------------------- unit
MAIN = ['A8F', 'A8S', 'A32F', 'A32S', 'A128F', 'A128S', 'B002', 'B005', 'B010', 'P']


def unit(d):
    ck = Checks('unit')
    lines = open(os.path.join(d, 'lines-TestTinyLfuCapBound.txt')).read().splitlines()
    reps = {}
    for fn in os.listdir(d):
        m = re.match(r'org\.apache\.hadoop\.hbase\.io\.hfile\.(TestTinyLfu\w+)\.txt$', fn)
        if m:
            reps[m.group(1)] = open(os.path.join(d, fn)).read()
    def counts(name):
        m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', reps.get(name, ''))
        return m.groups() if m else None
    c = counts('TestTinyLfuCapBound')
    ck.add('U-V0', c == ('1', '0', '0'), 'V', 'surefire TestTinyLfuCapBound counts (run, failures, errors) %s' % (c,))
    c2 = counts('TestTinyLfuBlockCache')
    ck.add('U-I0', c2 is not None and c2[1:] == ('0', '0'), 'I', 'upstream TestTinyLfuBlockCache sanity (B2e step 4) %s' % (c2,))
    ck.add('U-V1', any(l.startswith('ENV,') for l in lines) and 'WARMUP done' in lines and 'DONE' in lines, 'V',
           'ENV, WARMUP done and DONE present')
    R = {}
    for l in lines:
        p = l.split(',')
        if p[0] == 'READING':
            R[p[1]] = kv(p[2:])
    ck.add('U-V2', all(k in R for k in MAIN + ['CTRL']), 'V', 'all 10 main arms and CTRL printed (%s)' % ','.join(sorted(R)))
    if not all(k in R for k in MAIN + ['CTRL']):
        return ck.verdict()
    # validity per arm: w sane, insert counts, 4 x M driven
    for a in MAIN + ['CTRL']:
        r = R[a]
        ok = 65536 < r['w'] <= 66560
        if a == 'CTRL':
            ok &= r['inserts'] == r['n'] and r['inserts2'] == 0 and r['n'] * r['w'] <= r['size'] // 2
        else:
            ok &= r['inserts'] == r['n'] + r['n'] // 4 and r['inserts2'] == r['n'] // 4 and r['n'] * r['w'] >= 4 * r['size']
        ck.add('U-V3', ok, 'V', '%s w=%d (orig block heapSize %d) n=%d inserts=%d inserts2=%d n*w/size=%.3f' % (
            a, r['w'], r['origHeap'], r['n'], r['inserts'], r['inserts2'], r['n'] * r['w'] / r['size']))
    # per-arm bands
    for a in MAIN:
        r = R[a]
        size, cs, w, ev, bc = r['size'], r['cs'], r['w'], r['ev'], r['bc']
        if a.startswith('A'):
            exp = [int(re.match(r'A(\d+)', a).group(1)) * MiB]
        elif a == 'P':
            exp = [67108864]
        else:
            f = {'B002': 0.02, 'B005': 0.05, 'B010': 0.10}[a]
            exp = sorted({code_m(r['hmBefore'], f), code_m(r['hmAfter'], f)})
        ck.add('U-1', size in exp and r['m'] == size, 'B', '%s (i) size() %d in expected %s (heap max before/after %d/%d)' % (
            a, size, exp, r['hmBefore'], r['hmAfter']))
        ck.add('U-2', cs <= size, 'R', '%s (ii) after cleanUp currentSize %d <= size %d (margin %d)' % (a, cs, size, size - cs))
        ck.add('U-3', cs >= size - 2 * w and cs >= 0.9 * size, 'B',
               '%s (iii) currentSize %d >= size - 2w %d (cs/size %.5f)' % (a, cs, size - 2 * w, cs / size))
        ck.add('U-4', ev > 0 and abs(ev - (r['inserts'] - bc)) <= 0.01 * r['inserts'], 'B',
               '%s (iv) evictions %d > 0 and = inserts - blockCount = %d - %d = %d (+-1%%); evicted %d' % (
                   a, ev, r['inserts'], bc, r['inserts'] - bc, r['evicted']))
        if a.endswith('S'):
            ck.add('U-5', r['maxCs'] <= size and r['samplesOverM'] == 0, 'B',
                   '%s mid-run (sync) max currentSize %d <= size %d (%.5f); samples over M %d of %d' % (
                       a, r['maxCs'], size, r['maxCs'] / size, r['samplesOverM'], r['samples']))
        else:
            ck.add('U-5', r['maxCs'] <= 1.05 * size, 'I',
                   '%s mid-run (commonPool) max currentSize %d <= 1.05 size (%.5f); samples over M %d over 1.05M %d of %d' % (
                       a, r['maxCs'], r['maxCs'] / size, r['samplesOverM'], r['samplesOver105'], r['samples']))
        ck.add('U-I1', True, 'I', '%s map-count overshoot: max blockCount %d x w = %.4f size (end blockCount %d, floor(size/w) %d); cs = bc*w: %s' % (
            a, r['maxBc'], r['maxBc'] * w / size, bc, size // w, cs == bc * w))
        hd = r['heapDelta']
        hi, lo = 1.10 * size + A_NOISE, 0.90 * cs - A_NOISE
        kind = 'R' if hd > 1.2 * size + A_NOISE else 'B'
        ck.add('U-6', lo <= hd <= hi, kind, '%s (v) heapDelta %d in [0.90 cs - 1 MiB, 1.10 size + 1 MiB] = [%d, %d]; heapDelta/cs %.4f; byte[] delta %d (%.4f cs); freed on drop %d' % (
            a, hd, lo, hi, hd / cs, r['bytesDelta'], r['bytesDelta'] / cs, r['heapFreed']))
    # scaling
    for e in ('F', 'S'):
        c8, c32, c128 = R['A8' + e]['cs'], R['A32' + e]['cs'], R['A128' + e]['cs']
        r1, r2 = c32 / c8, c128 / c8
        ok = 3.92 <= r1 <= 4.08 and 15.68 <= r2 <= 16.32
        ck.add('U-S1', ok, 'R' if r2 < 2 else 'B', 'A%s currentSize 8:32:128 MiB = 1 : %.4f : %.4f (band 4 and 16 +-2%%)' % (e, r1, r2))
        h32, h128 = R['A32' + e]['heapDelta'], R['A128' + e]['heapDelta']
        rr = h128 / h32 if h32 else float('inf')
        ck.add('U-S2', 3.4 <= rr <= 4.6, 'B',  # kind per frozen A3 (attempt-1 analyzer had R below 1.5; D1)
                'A%s heapDelta(128)/heapDelta(32) = %.4f (band 3.4-4.6)' % (e, rr))
    # 2026-12-08 08:33 EST (after unit attempt 1, runbook defect D1): U-S3 aligned with the frozen A3 text
    # (per f: currentSize / (f x heap max) in [0.98, 1.0001]; currentSize(0.10)/currentSize(0.02) >= 2, else R);
    # attempt 1's analyzer applied the pre-amendment raw ratio band 1 : 2.5 : 5 +-5 %.
    for a, f in (('B002', 0.02), ('B005', 0.05), ('B010', 0.10)):
        r = R[a]
        q = r['cs'] / (f * r['hmBefore'])
        ck.add('U-S3', 0.98 <= q <= 1.0001, 'B', '%s currentSize / (f x heap max) = %d / (%.2f x %d) = %.5f (band 0.98-1.0001)' % (
            a, r['cs'], f, r['hmBefore'], q))
    b2, b10 = R['B002']['cs'], R['B010']['cs']
    ck.add('U-S3b', b10 / b2 >= 2, 'R', 'conf path currentSize(0.10)/currentSize(0.02) = %.4f >= 2 (raw ratio 0.05/0.02 = %.4f, recorded)' % (
        b10 / b2, R['B005']['cs'] / b2))
    p = R['P']
    ck.add('U-P', p['size'] == 67108864 and p['size'] != code_m(p['hmBefore'], 0.10), 'B',
           'precedence: size %d = hfile.block.cache.memory.size, not f*heap %d' % (p['size'], code_m(p['hmBefore'], 0.10)))
    # control
    c = R['CTRL']
    hd = c['heapDelta']
    ok = c['cs'] == c['n'] * c['w'] and c['ev'] == 0 and c['bc'] == c['n'] and \
        0.90 * c['cs'] - A_NOISE <= hd <= 1.10 * c['cs'] + A_NOISE
    ck.add('U-C1', ok, 'C', 'CTRL (0.5 M, M %d) cs %d = n*w %d, evictions %d = 0, blockCount %d = n %d, heapDelta %d (%.4f cs)' % (
        c['size'], c['cs'], c['n'] * c['w'], c['ev'], c['bc'], c['n'], hd, hd / c['cs']))
    return ck.verdict()


# ---------------------------------------------------------------- cluster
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


def samples(fn):
    out = []
    if os.path.exists(fn):
        for l in open(fn):
            m = re.search(r' size=(\d+) ', l)
            if l.startswith('READ sample') and m:
                out.append(int(m.group(1)))
    return out


def heap(fn):
    d = {}
    if os.path.exists(fn):
        for l in open(fn):
            m = re.match(r'HEAP (\S+) .*histTotal=(\d+) bytesB=(\d+)', l)
            if m:
                d[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return d


def pe_finished(fn, test):
    if not os.path.exists(fn):
        return []
    return [int(x) for x in re.findall(r'Finished class \S*%s in \d+ms at offset \d+ for (\d+) rows' % test,
                                       open(fn, errors='replace').read())]


def cluster(o):
    ck = Checks('cluster')
    lf = os.path.join(o, 'load', 'store-files.txt')
    tot = [l.split() for l in open(lf)] if os.path.exists(lf) else []
    tot = [t for t in tot if t and t[0] == 'TOTAL']
    ck.add('C-V0', tot and tot[0][1] == '4', 'V', 'load: one HFile per region after major compaction: %s' % (tot[0] if tot else None))
    sdisk = tot[0][2] if tot else None
    dl = {}
    for a in ('F010', 'F020', 'F040'):
        ad = os.path.join(o, a)
        f = FR[a]
        rd = {k: read_line(os.path.join(ad, 'reading-%s.txt' % k)) for k in ('start', 'b0', 'after-scan', 'S1', 'S2')}
        if not all(rd.values()) or any(v.get('size') == 'NA' for v in rd.values()):
            ck.add('C-V1', False, 'V', '%s readings missing' % a)
            continue
        hp = heap(os.path.join(ad, 'heap.txt'))
        sf = [l.split() for l in open(os.path.join(ad, 'store-files.txt'))] if os.path.exists(os.path.join(ad, 'store-files.txt')) else []
        sf_ok = len(sf) == 2 and all(len(x) == 4 and x[2] == '4' and x[3] == sdisk for x in sf)
        alloc = open(os.path.join(ad, 'allocating.txt')).read() if os.path.exists(os.path.join(ad, 'allocating.txt')) else ''
        cls = open(os.path.join(ad, 'rs-status-cache-class.txt')).read() if os.path.exists(os.path.join(ad, 'rs-status-cache-class.txt')) else ''
        hx = os.path.join(ad, 'heap-L0', 'histogram-excerpt.txt')
        hxt = open(hx).read() if os.path.exists(hx) else ''
        tl = re.search(r'^\s*\d+:\s+(\d+)\s+\d+\s+org\.apache\.hadoop\.hbase\.io\.hfile\.TinyLfuBlockCache$', hxt, re.M)
        other = re.search(r'(io\.hfile\.LruBlockCache|LruAdaptiveBlockCache|CombinedBlockCache|bucket\.BucketCache)$', hxt, re.M)
        cls_ok = 'TinyLfuBlockCache' in cls and tl is not None and tl.group(1) == '1' and other is None
        base = pe_finished(os.path.join(ad, 'pe-base.out'), 'ScanTest')
        scan = pe_finished(os.path.join(ad, 'pe-scan.out'), 'ScanTest')
        rr = pe_finished(os.path.join(ad, 'pe-rr.out'), 'RandomReadTest')
        hm = rd['b0']['heapMax']
        ok = (hm == CLUSTER_HEAP_MAX and all(v['regions'] == 6 for v in rd.values()) and 'Allocating BlockCache' in alloc
              and cls_ok and sf_ok
              and base == [1000000] * 4 and scan == [1000000] * 4 and rr == [250000] * 4
              and all(k in hp for k in ('L0', 'L1', 'L2')))
        ck.add('C-V1', ok, 'V', '%s heapMax %s regions %s alloc %r class %r (histogram: TinyLfuBlockCache instances %s, other cache class %s) storefiles %s PE base %s scan %s rr %s heap %s' % (
            a, hm, [v['regions'] for v in rd.values()], alloc.strip()[-60:], ' '.join(cls.split()), tl.group(1) if tl else None, other.group(1) if other else None, sf_ok, base, scan, rr, sorted(hp)))
        if not ok:
            continue
        C = code_m(hm, f)
        M = rd['S1']['size'] + rd['S1']['free']
        ck.add('C-1', M == C and rd['b0']['size'] + rd['b0']['free'] == C, 'B', '%s size()=size+free %d = (long)(heapMax*f) %d' % (a, M, C))
        S1, S2, E = rd['S1']['size'], rd['S2']['size'], rd['S1']['evictedBlocks']
        ck.add('C-2', E > E_MIN[a], 'B', '%s evictions E %d > %d (limit reached and passed)' % (a, E, E_MIN[a]))
        ck.add('C-3', S1 <= C and S2 <= C, 'R', '%s at rest S1 %d, S2 %d <= C %d (S1/C %.5f)' % (a, S1, S2, C, S1 / C))
        ck.add('C-4', S1 >= 0.97 * C and S2 >= 0.97 * C, 'B', '%s at rest S1, S2 >= 0.97 C %d' % (a, int(0.97 * C)))
        sm = samples(os.path.join(ad, 'samples.txt'))
        consec = any(sm[i] > C and sm[i + 1] > C for i in range(len(sm) - 1))
        mx = max(sm) if sm else -1
        ck.add('C-5a', not consec, 'R', '%s no two consecutive 1-s samples above C (%d samples, max %d = %.5f C)' % (a, len(sm), mx, mx / C))
        ck.add('C-5b', mx <= 1.05 * C, 'B', '%s max sample %d <= 1.05 C' % (a, mx))
        L0, L1, L2 = hp['L0'][0], hp['L1'][0], hp['L2'][0]
        d1, d2 = L1 - L0, L2 - L0
        lo, hi = 0.90 * C, 1.08 * C
        kind = 'R' if max(d1, d2) > 1.2 * C else 'B'
        ck.add('C-6', lo <= d1 <= hi and lo <= d2 <= hi, kind, '%s heap L1-L0 %d (%.4f C), L2-L0 %d (%.4f C) in [0.90 C, 1.08 C]; (L1-L0)/(S1-b0) %.4f' % (
            a, d1, d1 / C, d2, d2 / C, d1 / (S1 - rd['b0']['size'])))
        bd = hp['L1'][1] - hp['L0'][1]
        ck.add('C-7', lo <= bd <= hi, 'B', '%s byte[] growth L1-L0 %d (%.4f C) in [0.90 C, 1.08 C]' % (a, bd, bd / C))
        b0 = rd['b0']['size']
        ck.add('C-C1', b0 < 0.05 * C and rd['b0']['evictedBlocks'] == 0, 'C',
               '%s control: after the cacheBlocks=false scan b0 %d < 0.05 C (%d), evictions %d = 0' % (a, b0, int(0.05 * C), rd['b0']['evictedBlocks']))
        ck.add('C-8', abs(S2 - S1) <= 140000, 'B', '%s steady state |S2 - S1| = %d <= 2 blocks (140,000 B)' % (a, abs(S2 - S1)))
        ck.add('C-I1', True, 'I', '%s counts: S1 count %d (S1/count %.0f B), after scan size %d count %d E %d, misses %d hits %d, memstore %s, failed %s' % (
            a, rd['S1']['count'], S1 / max(1, rd['S1']['count']), rd['after-scan']['size'], rd['after-scan']['count'],
            rd['after-scan']['evictedBlocks'], rd['S1']['miss'], rd['S1']['hit'], rd['S1']['memstore'], rd['S1']['failed']))
        dl[a] = (C, d1, S1)
    if len(dl) == 3:
        (c1, d1, s1), (c2, d2, s2), (c4, d4, s4) = dl['F010'], dl['F020'], dl['F040']
        sl = (d4 - d1) / (c4 - c1)
        ck.add('C-9', 0.9 <= sl <= 1.1, 'R' if d4 / d1 < 1.5 else 'B',
               'heap slope (dL(0.4) - dL(0.1)) / (C(0.4) - C(0.1)) = (%d - %d) / %d = %.4f (band 0.9-1.1); dL ratio 1 : %.4f : %.4f' % (
                   d4, d1, c4 - c1, sl, d2 / d1, d4 / d1))
        ck.add('C-10', abs(s2 / s1 - 2) <= 0.06 and abs(s4 / s1 - 4) <= 0.12, 'R' if s4 / s1 < 1.5 else 'B',
               'S1 ratio 0.1:0.2:0.4 = 1 : %.4f : %.4f (band 2 and 4 +-3%%)' % (s2 / s1, s4 / s1))
    else:
        ck.add('C-V2', False, 'V', 'not all three arms valid')
    return ck.verdict()


if __name__ == '__main__':
    if sys.argv[1] == 'unit':
        unit(sys.argv[2])
    else:
        cluster(sys.argv[2])
