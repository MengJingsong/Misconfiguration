#!/usr/bin/env python3
"""Frozen bands (A3) and verdict words (A4) of
hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous (order 31), both tiers.

  analyze.py unit    <dir with lines-rep1.txt lines-rep2.txt lines-rep3.txt and surefire-rep*.txt>
  analyze.py cluster <cluster out dir: load/ C1/ C2/ C3ctl/ C3/ C4/>

Prints one line per check (PASS/FAIL, class, values) and a final VERDICT line. Java float arithmetic of the code
(MemorySizeUtil.getOnHeapCacheSize :327, LruBlockCache.acceptableSize/minSize :1156-1162, hard limit :414) is
emulated with IEEE single precision.
"""
import glob, gzip, os, re, struct, sys

def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]

def jfloor_lf(l, f):   # (long) Math.floor(long * float)  (float arithmetic)
    import math
    return int(math.floor(f32(f32(float(l)) * f32(f))))

def jcast_lf(l, f):    # (long) (long * float)  (truncation toward zero)
    return int(f32(f32(float(l)) * f32(f)))

def M_of(H, f): return jcast_lf(H, f)
def A_of(M, a=0.99): return jfloor_lf(M, a)
def min_of(M, m=0.95): return jfloor_lf(M, m)
def hard_of(A, h=1.2): return int(f32(f32(h) * f32(float(A))))

def kv(line):
    return {k: v for k, v in re.findall(r'(\w+)=(\S+)', line)}

CHECKS = []
def check(cid, cls, ok, msg):
    """cls: V (validity), CAP (cap band: miss -> Refuted), REST (rest clause: miss -> Refuted - caps),
    OP (acceptable-factor operand: miss -> Refuted - caps), EV (limit reached: miss -> Not confirmed),
    CTL (control: miss -> Not confirmed), SIDE (other frozen band: miss -> Partial - caps)."""
    CHECKS.append((cid, cls, bool(ok), msg))
    print('%s %-10s %-4s %s' % ('PASS' if ok else 'FAIL', cid, cls, msg))

def verdict(tier):
    fails = [c for c in CHECKS if not c[2]]
    # A4: if C4 does not drop against C3 (C-O1), C4's own cap/rest misses are that operand finding, not a leak
    if any(c[0] == 'C-O1' for c in fails):
        fails = [(c[0], 'OP' if c[0].endswith('-C4') and c[1] in ('CAP', 'REST', 'SIDE') else c[1], c[2], c[3]) for c in fails]
    cls = set(c[1] for c in fails)
    if 'V' in cls:
        v = 'Invalid'
    elif 'CAP' in cls:
        v = 'Refuted - does not cap'
    elif 'EV' in cls or 'CTL' in cls:
        v = 'Not confirmed'
    elif 'REST' in cls or 'OP' in cls:
        v = 'Refuted - caps'
    elif 'SIDE' in cls:
        v = 'Partial - caps'
    else:
        v = 'Confirmed - caps'
    print('SUMMARY %s checks=%d failed=%d failedIds=%s' % (tier, len(CHECKS), len(fails), ','.join(c[0] for c in fails)))
    print('VERDICT %s %s' % (tier, v))
    return v

# ------------------------------------------------------------------ unit
def unit(d):
    reps = sorted(glob.glob(os.path.join(d, 'lines-rep*.txt')))
    check('U-V0', 'V', len(reps) == 3, 'repetitions with output: %d (B2e step 3: 3)' % len(reps))
    for rp in reps:
        rep = re.search(r'rep(\d+)', rp).group(1)
        L = open(rp).read().splitlines()
        sf = os.path.join(d, 'surefire-rep%s.txt' % rep)
        s = open(sf).read() if os.path.exists(sf) else ''
        m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', s)
        check('U%s-V1' % rep, 'V', m is not None and m.groups() == ('1', '0', '0'),
              'surefire %s' % ((m.groups(),) if m else 'missing'))
        env = [x for x in L if x.startswith('ENV')]
        check('U%s-V2' % rep, 'V', env and 'G1_Old_Generation' in env[0] and 'DONE' in L and 'WARMUP done' in L,
              'ENV G1, WARMUP done, DONE present')
        H = int(kv(env[0])['heapMax']) if env else 0
        R = [x[len('READING '):] for x in L if x.startswith('READING ')]
        # ---- U0
        u0 = [kv(x) for x in R if x.startswith('U0 ')]
        if u0:
            held, live = int(u0[0]['heldHeapSize']), int(u0[0]['liveDelta'])
            check('U%s-C0' % rep, 'CTL', abs(live - held) <= 0.10 * held,
                  'U0 liveDelta %d vs held %d (ratio %.4f; band +-10%%)' % (live, held, live / held))
        else:
            check('U%s-C0' % rep, 'V', False, 'U0 missing')
        # ---- U1
        u1 = {}
        for x in R:
            if x.startswith('U1 f=') and 'CONTROL' not in x:
                k = kv(x); u1[k['f']] = k
        ctl = {kv(x)['f']: kv(x) for x in R if x.startswith('U1 f=') and 'CONTROL' in x}
        check('U%s-V3' % rep, 'V', sorted(u1) == ['0.05', '0.10', '0.20'] and sorted(ctl) == sorted(u1),
              'U1 arms %s' % sorted(u1))
        for fs, k in sorted(u1.items()):
            g = {n: int(v) for n, v in k.items() if re.fullmatch(r'-?\d+', v)}
            hm, M, A, mn, hd, b = g['heapMax'], g['maxSize'], g['acceptable'], g['min'], g['hard'], g['b']
            ok = (M == M_of(hm, float(fs)) == g['refM'] and A == A_of(M) and mn == min_of(M) and hd == hard_of(A)
                  and hm == H)
            check('U%s-V4-%s' % (rep, fs), 'V', ok, 'U1 f=%s heapMax %d M %d (code %d) A %d min %d hard %d'
                  % (fs, hm, M, M_of(hm, float(fs)), A, mn, hd))
            c = {n: int(v) for n, v in ctl[fs].items() if re.fullmatch(r'-?\d+', v)}
            check('U%s-C1-%s' % (rep, fs), 'CTL', c['evicted'] == 0 and c['size'] == c['overhead'] + c['inserted'] * c['b'],
                  'U1 control f=%s size %d = O %d + n %d x b %d (%d), evicted %d, evictionRuns %d, %d ms'
                  % (fs, c['size'], c['overhead'], c['inserted'], c['b'], c['overhead'] + c['inserted'] * c['b'],
                     c['evicted'], c['evictions'], c['ms']))
            cap = hd - 1 + b
            check('U%s-P1-%s' % (rep, fs), 'CAP', g['peakAfterCall'] <= cap and g['peakSampled'] <= cap,
                  'U1 f=%s peakAfterCall %d peakSampled %d <= hard-1+b %d (%.4f M)'
                  % (fs, g['peakAfterCall'], g['peakSampled'], cap, max(g['peakAfterCall'], g['peakSampled']) / M))
            check('U%s-R1-%s' % (rep, fs), 'REST', g['settled'] <= mn,
                  'U1 f=%s settled %d <= min %d (%.5f M)' % (fs, g['settled'], mn, g['settled'] / M))
            check('U%s-S1-%s' % (rep, fs), 'SIDE', g['settled'] >= mn - 3 * b,
                  'U1 f=%s settled %d >= min-3b %d' % (fs, g['settled'], mn - 3 * b))
            check('U%s-D1-%s' % (rep, fs), 'SIDE', g['evictions'] >= 1 and g['evicted'] >= 1
                  and g['inserted'] - g['failedInserts'] - g['evicted'] == g['blockCount'],
                  'U1 f=%s evictionRuns %d evicted %d inserted %d failed %d blockCount %d (identity %d)'
                  % (fs, g['evictions'], g['evicted'], g['inserted'], g['failedInserts'], g['blockCount'],
                     g['inserted'] - g['failedInserts'] - g['evicted']))
            lv, st = g['liveDelta'], g['settled']
            check('U%s-H1-%s' % (rep, fs), 'CAP', lv <= 1.10 * st + 16 * 2**20,
                  'U1 f=%s liveDelta %d <= 1.10 settled + 16 MiB (%d); ratio %.4f' % (fs, lv, int(1.10 * st + 16 * 2**20), lv / st))
            check('U%s-H2-%s' % (rep, fs), 'SIDE', lv >= 0.90 * st - 16 * 2**20,
                  'U1 f=%s liveDelta %d >= 0.90 settled - 16 MiB' % (fs, lv))
        if sorted(u1) == ['0.05', '0.10', '0.20']:
            m05, m10, m20 = (int(u1[x]['maxSize']) for x in ('0.05', '0.10', '0.20'))
            s05, s10, s20 = (int(u1[x]['settled']) for x in ('0.05', '0.10', '0.20'))
            check('U%s-P2' % rep, 'SIDE', abs(m10 / m05 - 2) <= 0.01 and abs(m20 / m05 - 4) <= 0.01,
                  'M ratios %.5f %.5f (2.00, 4.00 +- 0.01)' % (m10 / m05, m20 / m05))
            check('U%s-P3' % rep, 'SIDE', abs(s10 / s05 - 2) <= 0.04 and abs(s20 / s05 - 4) <= 0.08,
                  'settled ratios %.5f %.5f (2, 4 +- 2%%)' % (s10 / s05, s20 / s05))
            check('U%s-P3g' % rep, 'CAP', 1.5 <= s10 / s05 <= 2.5 and 3.0 <= s20 / s05 <= 5.0,
                  'settled follows f at all (gross: 1.5-2.5, 3-5): %.4f %.4f' % (s10 / s05, s20 / s05))
        # ---- U2
        u2 = {kv(x)['a']: kv(x) for x in R if x.startswith('U2 a=')}
        check('U%s-V5' % rep, 'V', sorted(u2) == ['0.50', '0.75', '0.99'], 'U2 arms %s' % sorted(u2))
        for a_s, k in sorted(u2.items()):
            g = {n: int(v) for n, v in k.items() if re.fullmatch(r'-?\d+', v)}
            a = float(a_s); M, A, mn, b = g['maxSize'], g['acceptable'], g['min'], g['b']
            check('U%s-V6-%s' % (rep, a_s), 'V', M == M_of(g['heapMax'], 0.10) and A == A_of(M, a)
                  and mn == min_of(M, f32(f32(a) - f32(0.04))),
                  'U2 a=%s M %d A %d (code %d) min %d (code %d)' % (a_s, M, A, A_of(M, a), mn, min_of(M, f32(f32(a) - f32(0.04)))))
            check('U%s-O1-%s' % (rep, a_s), 'OP', g['violations'] == 0 and g['peakAfterCall'] <= A and g['final'] <= A,
                  'U2 a=%s violations %d peakAfterCall %d final %d <= A %d' % (a_s, g['violations'], g['peakAfterCall'], g['final'], A))
            check('U%s-S2-%s' % (rep, a_s), 'SIDE', g['peakAfterCall'] > A - b and g['failedInserts'] == 0,
                  'U2 a=%s peakAfterCall %d > A-b %d; failedInserts %d' % (a_s, g['peakAfterCall'], A - b, g['failedInserts']))
            check('U%s-D2-%s' % (rep, a_s), 'SIDE', g['crossings'] >= 1 and g['crossings'] == g['drops'] == g['evictions']
                  and g['postDropMax'] <= mn and g['postDropMin'] > mn - b,
                  'U2 a=%s crossings %d drops %d evictionRuns %d; post-drop sizes [%d, %d] in (min-b %d, min %d]'
                  % (a_s, g['crossings'], g['drops'], g['evictions'], g['postDropMin'], g['postDropMax'], mn - b, mn))
        if sorted(u2) == ['0.50', '0.75', '0.99']:
            A = {x: int(u2[x]['acceptable']) for x in u2}; P = {x: int(u2[x]['peakAfterCall']) for x in u2}
            r1, r2 = A['0.50'] / A['0.99'], A['0.75'] / A['0.99']
            q1, q2 = P['0.50'] / P['0.99'], P['0.75'] / P['0.99']
            e1, e2 = 0.50 / 0.99, 0.75 / 0.99
            check('U%s-O2' % rep, 'OP', abs(r1 - e1) <= 0.002 and abs(r2 - e2) <= 0.002 and abs(q1 - e1) <= 0.002
                  and abs(q2 - e2) <= 0.002,
                  'U2 A ratios %.5f %.5f, peak ratios %.5f %.5f (expected %.5f %.5f +- 0.002)' % (r1, r2, q1, q2, e1, e2))
        # ---- U3
        u3 = [kv(x) for x in R if x.startswith('U3 k=')]
        if u3:
            g = {n: int(v) for n, v in u3[0].items() if re.fullmatch(r'-?\d+', v)}
            b = int(u1['0.10']['b']) if '0.10' in u1 else 0
            M, A, mn, hd, k = g['maxSize'], g['acceptable'], g['min'], g['hard'], g['k']
            check('U%s-V7' % rep, 'V', M == M_of(g['heapMax'], 0.10) and A == A_of(M) and hd == hard_of(A) and mn == min_of(M) and b > 0,
                  'U3 M %d A %d hard %d min %d b %d' % (M, A, hd, mn, b))
            check('U%s-P4' % rep, 'CAP', g['peak'] <= hd - 1 + k * b,
                  'U3 peak %d <= hard-1+%d b %d (%.4f M); failed %d evictionRuns %d'
                  % (g['peak'], k, hd - 1 + k * b, g['peak'] / M, g['failedInserts'], g['evictions']))
            check('U%s-R3' % rep, 'REST', g['settled'] <= mn, 'U3 settled %d <= min %d' % (g['settled'], mn))
            check('U%s-D3' % rep, 'SIDE', g['offered'] - g['failedInserts'] - g['evicted'] == g['blockCount'] and g['evicted'] >= 1,
                  'U3 identity offered %d - failed %d - evicted %d = blockCount %d'
                  % (g['offered'], g['failedInserts'], g['evicted'], g['blockCount']))
        else:
            check('U%s-V7' % rep, 'V', False, 'U3 missing')
    return verdict('unit')

# ------------------------------------------------------------------ cluster
HJ = 2147483648
BC = 70000           # per-block heap allowance (A3)
RES = 5243           # byteDesc print resolution below 1 GiB (0.005 MiB)
ARMS = {'C1': (0.1, 0.99, 0.95), 'C2': (0.2, 0.99, 0.95), 'C3': (0.4, 0.99, 0.95), 'C4': (0.4, 0.5, 0.45)}

def readings(path):
    out = {}
    for x in open(path).read().splitlines():
        if x.startswith('READ '):
            k = kv(x); out = k
    return out

def ival(d, k):
    try: return int(float(d[k]))
    except Exception: return None

def bytes_of(s):
    m = re.match(r'(-?[0-9.]+) ?([KMGT]?)B', s.strip())
    v = float(m.group(1)); u = {'': 1, 'K': 2**10, 'M': 2**20, 'G': 2**30, 'T': 2**40}[m.group(2)]
    res = 0.005 * u if u > 1 else 0.5
    return v * u, res

def totals(path):
    out = []
    if not os.path.exists(path): return out
    for x in open(path).read().splitlines():
        m = re.search(r'total=([0-9.]+ [KMGT]?B)', x)
        if m: out.append(bytes_of(m.group(1)))
    return out

def rejects(path):
    out = []
    if not os.path.exists(path): return out
    for x in open(path).read().splitlines():
        p = x.split(' | ')
        if len(p) >= 3:
            out.append(bytes_of(p[1]))
    return out

def heap(path):
    h = {}
    if os.path.exists(path):
        for x in open(path).read().splitlines():
            m = re.match(r'HEAP (\w+) .*histTotal=(\d+)', x)
            if m: h[m.group(1)] = int(m.group(2))
    return h

def storefiles(path):
    t = [x for x in open(path).read().splitlines() if 'TOTAL' in x] if os.path.exists(path) else []
    return [tuple(x.split()[-2:]) for x in t]

def pe_ok(path, cls, rows, n):
    if not os.path.exists(path): return False, 0
    f = re.findall(r'Finished class \S*%s in \d+ms at offset \d+ for (\d+) rows' % cls, open(path, errors='replace').read())
    return (len(f) == n and all(int(x) == rows for x in f)), len(f)

def cluster(d):
    sd = storefiles(os.path.join(d, 'load', 'store-files.txt'))
    check('C-V0', 'V', len(sd) >= 1 and sd[-1][0] == '8', 'load: store files %s (8 HFiles)' % sd)
    S_disk = int(sd[-1][1]) if sd else 0
    res = {}
    for arm in ['C1', 'C2', 'C3ctl', 'C3', 'C4']:
        o = os.path.join(d, arm)
        f, af, mf = ARMS.get(arm, (0.4, 0.99, 0.95))
        M = M_of(HJ, f); A = A_of(M, af); mn = min_of(M, mf); hd = hard_of(A)
        B0 = readings(os.path.join(o, 'reading-B0.txt'))
        hp = heap(os.path.join(o, 'heap.txt'))
        sf = storefiles(os.path.join(o, 'store-files.txt'))
        alloc = open(os.path.join(o, 'allocating.txt')).read() if os.path.exists(os.path.join(o, 'allocating.txt')) else ''
        cmd = open(os.path.join(o, 'rs-cmdline.txt')).read() if os.path.exists(os.path.join(o, 'rs-cmdline.txt')) else ''
        cl = open(os.path.join(o, 'rs-cache-class-lines.txt')).read() if os.path.exists(os.path.join(o, 'rs-cache-class-lines.txt')) else ''
        tc = open(os.path.join(o, 'rs-total-counts.txt')).read() if os.path.exists(os.path.join(o, 'rs-total-counts.txt')) else ''
        # D1 (2026-12-08 08:57 EST, after C1's raw files existed, before any band was evaluated): the frozen text means an
        # actual java.lang.OutOfMemoryError; rs-total-counts.txt counts every 'OutOfMemoryError' string, which matches the
        # JVM flag -XX:OnOutOfMemoryError="kill -9 %p" echoed in the RS start-up line. Use rs-oom-count.txt (grep -c
        # 'java.lang.OutOfMemoryError' over the RS .log and .out, written by oom-count.sh) when present.
        oc = os.path.join(o, 'rs-oom-count.txt')
        if os.path.exists(oc):
            oom = sum(int(x) for x in re.findall(r':(\d+)$', open(oc).read(), re.M))
        else:
            oom = sum(int(x) for x in re.findall(r':(\d+)$', tc, re.M))
        mstr = '%.2f MB' % (M / 2**20)
        rd_names = ['B0', 'Bc'] if arm == 'C3ctl' else ['B0', 'Ba', 'B2']
        rds = {n: readings(os.path.join(o, 'reading-%s.txt' % n)) for n in rd_names}
        v_ok = (all(ival(r, 'heapMax') == HJ for r in rds.values())
                and all(ival(r, 'size') is not None and ival(r, 'size') + ival(r, 'free') == M for r in rds.values())
                and all(ival(r, 'regions') == 10 for r in rds.values())
                and all(ival(r, 'memstore') is not None and ival(r, 'memstore') <= 2**20 for r in rds.values())
                and mstr in alloc and 'LruBlockCache' in cl and not any(w in cl for w in ('Adaptive', 'TinyLfu', 'CombinedBlockCache', 'BucketCache'))
                and len(sf) == 2 and sf[0] == sf[1] == sd[-1] and oom == 0)
        check('C-V1-%s' % arm, 'V', v_ok, '%s heapMax/size+free=M %d (%s)/regions 10/memstore <= 1 MiB/class LRU/store files %s/oom %d: %s'
              % (arm, M, mstr, sf, oom, {n: (r.get('heapMax'), r.get('size'), r.get('free'), r.get('regions'), r.get('memstore')) for n, r in rds.items()}))
        if arm == 'C3ctl':
            okp, n = pe_ok(os.path.join(o, 'pe-ctl.out'), 'ScanTest', 500000, 1)
            check('C-V2-%s' % arm, 'V', okp, 'control scan read 500000 rows (%d finished lines)' % n)
            Bc = rds['Bc']; s0, sc = ival(B0, 'size'), ival(Bc, 'size')
            exp = S_disk * 500000 / 3000000
            check('C-K1', 'CTL', ival(Bc, 'evictedBlocks') == 0 and sc < A and 0.90 * exp <= sc - s0 <= 1.10 * exp,
                  'C3ctl Bc-B0 %d = %.4f x S_disk/6 (%d); evicted %s; Bc %d < A %d' % (sc - s0, (sc - s0) / exp, exp, Bc.get('evictedBlocks'), sc, A))
            if 'Hc' in hp and 'H0' in hp:
                dh, ds = hp['Hc'] - hp['H0'], sc - s0
                check('C-K2', 'SIDE', abs(dh - ds) <= 0.10 * ds + 30e6,
                      'C3ctl heap growth %d vs accounted %d (ratio %.4f; +-(10%% + 30 MB))' % (dh, ds, dh / ds if ds else 0))
            else:
                check('C-K2', 'V', False, 'C3ctl heap readings missing')
            continue
        oka, na = pe_ok(os.path.join(o, 'pe-a.out'), 'ScanTest', 3000000, 1)
        okb, nb = pe_ok(os.path.join(o, 'pe-b.out'), 'RandomReadTest', 375000, 8)
        check('C-V2-%s' % arm, 'V', oka and okb, '%s pass a 3,000,000 rows (%d) and pass b 8 x 375,000 gets (%d)' % (arm, na, nb))
        B0, Ba, B2 = rds['B0'], rds['Ba'], rds['B2']
        s0, sa, s2 = ival(B0, 'size'), ival(Ba, 'size'), ival(B2, 'size')
        e0, ea, e2 = ival(B0, 'evictedBlocks'), ival(Ba, 'evictedBlocks'), ival(B2, 'evictedBlocks')
        check('C-E1-%s' % arm, 'EV', e2 is not None and e2 > 0, '%s evicted blocks B0 %s Ba %s B2 %s (> 0: limit reached)' % (arm, e0, ea, e2))
        # peak: 1-s JMX samples, TRACE eviction-start totals and reject sizes (print resolution added)
        smp = [ival(kv(x), 'size') for x in open(os.path.join(o, 'samples.txt')).read().splitlines()
               if x.startswith('READ') and ival(kv(x), 'size') is not None] if os.path.exists(os.path.join(o, 'samples.txt')) else []
        tr = totals(os.path.join(o, 'rs-a-evict-started.txt')) + totals(os.path.join(o, 'rs-b-evict-started.txt'))
        rj = rejects(os.path.join(o, 'rs-a-rejects.txt')) + rejects(os.path.join(o, 'rs-b-rejects.txt'))
        smax = max(smp) if smp else -1
        tmax = max((v - r for v, r in tr), default=-1)
        rmax = max((v - r for v, r in rj), default=-1)
        bound = hd + 30 * BC
        check('C-P1-%s' % arm, 'CAP', len(smp) > 0 and smax <= bound and tmax <= bound and rmax <= bound,
              '%s peak: samples max %d (%d samples, %.4f M), TRACE eviction-start max %d (%d runs), reject sizes max %d (%d), <= hard + 30 BC %d (hard %d)'
              % (arm, smax, len(smp), smax / M, int(tmax), len(tr), int(rmax), len(rj), bound, hd))
        check('C-R1-%s' % arm, 'REST', s2 is not None and s2 <= mn + BC, '%s S2 %s <= min + BC %d (min %d; %.5f M)' % (arm, s2, mn + BC, mn, (s2 or 0) / M))
        check('C-S1-%s' % arm, 'SIDE', s2 is not None and s2 >= mn - 2**20, '%s S2 %s >= min - 1 MiB %d' % (arm, s2, mn - 2**20))
        ta = totals(os.path.join(o, 'rs-a-evict-started.txt')); tb = totals(os.path.join(o, 'rs-b-evict-started.txt'))
        na_ = sum(1 for v, r in ta if v - r > A); nb_ = sum(1 for v, r in tb if v - r > A)
        check('C-D1-%s' % arm, 'SIDE', ea is not None and e0 is not None and ea > e0 and e2 > ea and na_ >= 1 and nb_ >= 1,
              '%s disallow: evicted blocks grow in pass a (%s->%s) and b (->%s); eviction runs starting above A %d: pass a %d of %d, pass b %d of %d'
              % (arm, e0, ea, e2, A, na_, len(ta), nb_, len(tb)))
        if 'H0' in hp and 'H2' in hp:
            dh, ds = hp['H2'] - hp['H0'], s2 - s0
            check('C-H1-%s' % arm, 'CAP', dh <= 1.10 * ds + 30e6, '%s heap growth H2-H0 %d <= 1.10 (S2-S0 %d) + 30 MB; ratio %.4f' % (arm, dh, ds, dh / ds))
            check('C-H2-%s' % arm, 'SIDE', dh >= 0.90 * ds - 30e6, '%s heap growth %d >= 0.90 (S2-S0) - 30 MB' % (arm, dh))
            res[arm] = (s2, dh, ds)
        else:
            check('C-H1-%s' % arm, 'V', False, '%s heap readings missing' % arm)
    if all(a in res for a in ('C1', 'C2', 'C3', 'C4')):
        s = {a: res[a][0] for a in res}; h = {a: res[a][1] for a in res}
        r2, r3, r4 = s['C2'] / s['C1'], s['C3'] / s['C1'], s['C4'] / s['C3']
        e4 = min_of(M_of(HJ, 0.4), 0.45) / min_of(M_of(HJ, 0.4))
        check('C-P2', 'SIDE', abs(r2 - 2) <= 0.02 and abs(r3 - 4) <= 0.04, 'S2 ratios C2/C1 %.5f C3/C1 %.5f (2, 4 +- 1%%)' % (r2, r3))
        check('C-P2g', 'CAP', 1.5 <= r2 <= 2.5 and 3.0 <= r3 <= 5.0, 'S2 follows f at all (gross: 1.5-2.5, 3-5): %.4f %.4f' % (r2, r3))
        check('C-O1', 'OP', abs(r4 - e4) <= 0.01, 'S2 ratio C4/C3 %.5f (expected %.5f +- 0.01)' % (r4, e4))
        g2, g3, g4 = h['C2'] / h['C1'], h['C3'] / h['C1'], h['C4'] / h['C3']
        check('C-S2', 'SIDE', abs(g2 / 2 - 1) <= 0.15 and abs(g3 / 4 - 1) <= 0.15 and abs(g4 / e4 - 1) <= 0.15,
              'heap growth ratios C2/C1 %.4f C3/C1 %.4f C4/C3 %.4f (2, 4, %.4f +- 15%%)' % (g2, g3, g4, e4))
    else:
        check('C-P2', 'V', False, 'arms missing: %s' % sorted(res))
    return verdict('cluster')

if __name__ == '__main__':
    if sys.argv[1] == 'values':
        for arm, (f, af, mf) in ARMS.items():
            M = M_of(HJ, f); A = A_of(M, af); mn = min_of(M, mf); hd = hard_of(A)
            print('%s f=%s acc=%s min=%s M=%d A=%d min=%d hard=%d hard+30BC=%d min+BC=%d min-1MiB=%d'
                  % (arm, f, af, mf, M, A, mn, hd, hd + 30 * BC, mn + BC, mn - 2**20))
    elif sys.argv[1] == 'unit':
        unit(sys.argv[2])
    else:
        cluster(sys.argv[2])
