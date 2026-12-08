#!/usr/bin/env python3
"""Frozen bands of amendments A4 (unit) and A6 (cluster) for
hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous (order 30). Written before the freeze; run unchanged.

usage: analyze.py unit <lines-TestLruSetMaxSizeCap.txt>
       analyze.py cluster <out-dir containing main/ and pc/>
Prints one CHECK line per band (PASS/FAIL), then VERDICT <tier> <row>.
"""
import math, os, re, struct, sys, datetime

M = 104_857_600
BC = 70_000          # A3: accounted heap of one cluster data block, upper allowance (64 KiB + one cell + overheads)
FEW = 16 * BC        # A3/A6: "a few blocks" allowance under load
SLACK64K = 65_536    # B3f: "+ 64 KB" on the idle plateau

fails = []


def chk(name, ok, detail):
    print("CHECK %-28s %s  %s" % (name, "PASS" if ok else "FAIL", detail))
    if not ok:
        fails.append(name)
    return ok


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def jfloor_mul(max_bytes, factor):
    """(long) Math.floor(max * factorf) as Java computes it: long * float -> float product, then floor."""
    return int(math.floor(f32(f32(float(max_bytes)) * f32(factor))))


def kv(line):
    return dict(re.findall(r'(\w+)=(\S+)', line))


# ------------------------------------------------------------------ unit
def unit(path):
    rows, posts, tbs, pc, env = {}, {}, {}, None, None
    done = set()
    for ln in open(path):
        ln = ln.strip()
        if ln.startswith('ROW '):
            rows[ln.split()[1]] = kv(ln)
        elif ln.startswith('POST '):
            posts[ln.split()[1]] = kv(ln)
        elif ln.startswith('TB '):
            tbs[ln.split()[1]] = kv(ln)
        elif ln.startswith('PCTRL '):
            pc = kv(ln)
        elif ln.startswith('ENV '):
            env = ln
        elif ln.startswith('DONE '):
            done.add(ln.split()[1])
    I = lambda d, k: int(d[k])
    print("UNIT input %s: %d ROW, %d POST, %d TB, PCTRL=%s" % (path, len(rows), len(posts), len(tbs), pc is not None))
    # validity
    valid = chk('U-V0 all-methods-done', done >= {'fullCacheShrink', 'boundary', 'asyncThread', 'insertControl'},
                'DONE=%s' % sorted(done))
    full = ['F1.00', 'F0.98', 'F0.75', 'F0.50', 'F0.25', 'F0.10']
    bnd = ['B0.71', 'B0.705']
    have = all(k in rows for k in full + bnd) and pc is not None and len(tbs) == 10 and 'F0.50' in posts
    valid &= chk('U-V1 all-readings-present', have, 'rows=%s tbs=%d' % (sorted(rows), len(tbs)))
    if not have:
        print("VERDICT unit INVALID (readings missing)")
        return
    for k in full + bnd:
        r = rows[k]
        valid &= chk('U-V2 fill-no-evict %s' % k, I(r, 'fillRuns') == 0 and I(r, 'fillEvicted') == 0
                     and I(r, 'fillFail') == 0, 'fillRuns=%s fillEvicted=%s fillFail=%s' % (r['fillRuns'], r['fillEvicted'], r['fillFail']))
        S0, b = I(r, 'S0'), I(r, 'b')
        if k.startswith('F'):
            ok = I(r, 'acc0') - b < S0 <= I(r, 'acc0')
            valid &= chk('U-V3 fill-full %s' % k, ok, 'S0=%d in (acc0-b, acc0] = (%d, %d]' % (S0, I(r, 'acc0') - b, I(r, 'acc0')))
        else:
            lo = int(0.70 * M)
            valid &= chk('U-V3 fill-70 %s' % k, lo <= S0 < lo + b, 'S0=%d in [%d, %d)' % (S0, lo, lo + b))
    for k, t in tbs.items():
        valid &= chk('U-V4 async-fill-no-evict %s' % k, I(t, 'evictedFill') == 0, 'evictedFill=%s' % t['evictedFill'])
    # positive control (B2g last row): discard the run if it fails
    pcok = chk('U-PC insertControl', I(pc, 'finalS') <= I(pc, 'acc') and I(pc, 'maxS') <= I(pc, 'acc'),
               'finalS=%s maxS=%s acc=%s runs=%s failIns=%s' % (pc['finalS'], pc['maxS'], pc['acc'], pc['runs'], pc['failIns']))
    refuted, partial, notconf = [], [], []
    # gate rows
    r = rows['F1.00']
    if not chk('U-G1 r=1.00 no evict', I(r, 'runsDelta') == 0 and I(r, 'evictedBlocks') == 0 and I(r, 'S1') == I(r, 'S0'),
               'runsDelta=%s evicted=%s S1=%s S0=%s' % (r['runsDelta'], r['evictedBlocks'], r['S1'], r['S0'])):
        partial.append('gate r=1.00')
    r = rows['B0.71']
    if not chk('U-G2 r=0.71 no evict', r['fire'] == 'false' and I(r, 'runsDelta') == 0 and I(r, 'S1') == I(r, 'S0')
               and I(r, 'S1later') == I(r, 'S0') and I(r, 'runsLater') == 0,
               'fire=%s runsDelta=%s S0=%s S1=%s S1later=%s runsLater=%s' % (r['fire'], r['runsDelta'], r['S0'], r['S1'], r['S1later'], r['runsLater'])):
        partial.append('gate r=0.71')
    # shrinks
    for k in ['F0.98', 'F0.75', 'F0.50', 'F0.25', 'F0.10', 'B0.705']:
        r = rows[k]
        S0, S1, b, acc, mn = I(r, 'S0'), I(r, 'S1'), I(r, 'b'), I(r, 'acc'), I(r, 'min')
        runs = I(r, 'runsDelta')
        if runs == 0 or S1 > acc:
            refuted.append(k)
        ok = runs == 1 and mn - b < S1 <= mn
        chk('U-S1 shrink %s' % k, ok, 'fire=%s runsDelta=%d S1=%d in (min-b, min] = (%d, %d]; acc=%d' % (r['fire'], runs, S1, mn - b, mn, acc))
        if runs == 1 and mn < S1 <= acc:
            partial.append('S1 between min and acc %s' % k)
        if k.startswith('F'):
            pred = math.ceil((S0 - mn) / b)
            if not chk('U-S2 evicted %s' % k, abs(I(r, 'evictedBlocks') - pred) <= 1,
                       'evicted=%s pred ceil((S0-min)/b)=%d (+-1)' % (r['evictedBlocks'], pred)):
                partial.append('evicted count %s' % k)
    # heap (A2/A4)
    r = rows['F0.50']
    ratio = I(r, 'heapDrop') / I(r, 'freed') if I(r, 'freed') > 0 else float('nan')
    if not chk('U-H1 heap drop/freed F0.50', 0.85 <= ratio <= 1.15, 'heapDrop=%s freed=%s ratio=%.4f band [0.85,1.15]' % (r['heapDrop'], r['freed'], ratio)):
        (notconf if (ratio == ratio and ratio < 0.5) else partial).append('heap ratio %.3f' % ratio)
    # post-shrink load (A2/A4)
    p = posts['F0.50']
    hard = int(p['hard'])
    if I(p, 'maxS') > hard:
        refuted.append('post-shrink above hard limit')
    if not chk('U-P1 post-shrink max<=acc', I(p, 'maxS') <= I(p, 'acc') and I(p, 'failIns') == 0 and I(p, 'evictInserts') > 0
               and I(p, 'maxAfterEvict') <= I(p, 'min'),
               'maxS=%s acc=%s failIns=%s evictInserts=%s maxAfterEvict=%s min=%s hard=%s' % (p['maxS'], p['acc'], p['failIns'], p['evictInserts'], p['maxAfterEvict'], p['min'], p['hard'])):
        partial.append('post-shrink')
    # async (A2/A4)
    tslow = []
    for i in range(1, 6):
        t = tbs['T%d' % i]
        ok = t['fire'] == 'true' and t['reached'] == 'true' and float(t['delayMs']) <= 1000.0
        chk('U-A1 treatment T%d' % i, ok, 'fire=%s reached=%s delayMs=%s phaseMs=%s' % (t['fire'], t['reached'], t['delayMs'], t['phaseMs']))
        if not ok:
            tslow.append(i)
    if tslow:
        partial.append('async treatment slow %s' % tslow)
    cbad = []
    for i in range(1, 6):
        t = tbs['C%d' % i]
        ok = t['fire'] == 'false' and t['reached'] == 'true' and float(t['delayMs']) > 1000.0
        chk('U-A2 control C%d' % i, ok, 'fire=%s reached=%s delayMs=%s phaseMs=%s' % (t['fire'], t['reached'], t['delayMs'], t['phaseMs']))
        if not ok:
            cbad.append(i)
    if cbad:
        partial.append('async control %s' % cbad)
    print("SUMMARY unit refuted=%s partial=%s notconf=%s" % (refuted, partial, notconf))
    if not valid or not pcok:
        print("VERDICT unit INVALID (validity or positive control failed: discard the run)")
    elif refuted:
        print("VERDICT unit REFUTED (B2g row 3: the resize does not cap the cache)")
    elif notconf:
        print("VERDICT unit NOT CONFIRMED (counter capped, real heap not freed)")
    elif partial:
        print("VERDICT unit PARTIAL (caps; %s)" % '; '.join(partial))
    else:
        print("VERDICT unit CONFIRMED (B2g rows 1, 2; async row: check's notify; positive control holds)")


# ------------------------------------------------------------------ cluster
TS = re.compile(r'^(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d:\d\d),(\d{3})')


def logt(line):
    m = TS.match(line)
    if not m:
        return None
    d = datetime.datetime.strptime(m.group(1) + ' ' + m.group(2), '%Y-%m-%d %H:%M:%S')
    return d.replace(tzinfo=datetime.timezone.utc).timestamp() + int(m.group(3)) / 1000.0


def mb(s):
    """StringUtils.byteDesc value -> bytes (binary prefixes)."""
    m = re.match(r'(-?[\d.]+)\s*([KMGT]?)B', s)
    v = float(m.group(1))
    return v * {'': 1, 'K': 2 ** 10, 'M': 2 ** 20, 'G': 2 ** 30, 'T': 2 ** 40}[m.group(2)]


def reading(path):
    for ln in open(path):
        if ln.startswith('READ '):
            d = kv(ln)
            return {k: (int(v) if re.fullmatch(r'-?\d+', v) else v) for k, v in d.items()}
    return None


def hist(path):
    out = {'B': None, 'hfb': 0, 'lcb': None, 'total': None}
    for ln in open(path):
        p = ln.split()
        if ln.startswith('Total'):
            out['total'] = int(p[2])
        elif len(p) == 4 and p[3] == '[B':
            out['B'] = int(p[2])
        elif len(p) == 4 and p[3].endswith('HFileBlock'):
            out['hfb'] += int(p[1])
        elif len(p) == 4 and p[3].endswith('.LruCachedBlock'):
            out['lcb'] = int(p[1])
    return out


def samples(path, t0=None, t1=None):
    out = []
    for ln in open(path):
        if not ln.startswith('READ sample'):
            continue
        d = kv(ln)
        if not re.fullmatch(r'\d+', d.get('size', 'NA')) or not re.fullmatch(r'-?\d+', d.get('free', 'NA')):
            continue
        e = float(d['epoch'])
        if (t0 is None or e >= t0) and (t1 is None or e <= t1):
            out.append((e, int(d['size']), int(d['free'])))
    return out


def marks(path):
    mk = {}
    for ln in open(path):
        p = ln.split()
        if p and p[0] == 'MARK':
            mk[p[1]] = float(kv(ln)['epoch'])
    return mk


def evlines(lines):
    """(t, toFree_bytes, total_bytes) for every 'eviction started' TRACE line."""
    out = []
    for ln in lines:
        if 'eviction started' in ln:
            m = re.search(r'Attempting to free (-?[\d.]+ ?[KMGT]?B) of total=([\d.]+ ?[KMGT]?B)', ln)
            if m:
                out.append((logt(ln), mb(m.group(1)), mb(m.group(2))))
    return out


def resizes(lines):
    out = []
    for ln in lines:
        m = re.search(r'Setting block cache heap size to (\d+) and memstore heap size to (\d+)', ln)
        if m:
            out.append((logt(ln), int(m.group(1)), int(m.group(2))))
    return out


def cluster(outdir):
    main, pcd = os.path.join(outdir, 'main'), os.path.join(outdir, 'pc')
    valid = True
    refuted, partial, notconf = [], [], []
    start = reading(os.path.join(main, 'reading-start.txt'))
    H = start['heapMax'] if start else None
    alllog = open(os.path.join(main, 'rslog-cache-lines.txt')).read().splitlines()
    alloc = [l for l in alllog if 'Allocating BlockCache' in l]
    valid &= chk('C-V1 start', start is not None and isinstance(H, int) and bool(alloc) and any('tuneOn=true' in l for l in alllog)
                 and not any('Adaptive' in l for l in alloc),
                 'heapMax=%s alloc=%s tuneOn=%s' % (H, alloc[:1], any('tuneOn=true' in l for l in alllog)))
    M0 = int(f32(f32(float(H)) * f32(0.4))) if isinstance(H, int) else None   # (long)(heapMax * 0.4f)
    pre = reading(os.path.join(main, 'reading-pre.txt'))
    Mpre = pre['size'] + pre['free']
    near0 = abs(Mpre - M0) <= 0.001 * M0      # A6: H from JMX may differ slightly from the RS's own max; M0 := size + free
    M0 = Mpre
    valid &= chk('C-V2 filled before shrink', near0 and jfloor_mul(M0, 0.95) - BC <= pre['size'] <= jfloor_mul(M0, 0.99),
                 'size=%d in [min(M0)-BC, acc(M0)] = [%d, %d]; size+free=%d M0=%s' % (pre['size'], jfloor_mul(M0, 0.95) - BC, jfloor_mul(M0, 0.99), Mpre, M0))
    mk = marks(os.path.join(main, 'marks.txt'))
    # Phase A control 0.40
    d = os.path.join(main, 'A-0.40')
    b4, af = reading(os.path.join(d, 'reading-before.txt')), reading(os.path.join(d, 'reading-after.txt'))
    rl = open(os.path.join(d, 'rslog.txt')).read().splitlines()
    rz = resizes(rl)
    evpos = [e for e in evlines(rl) if e[1] > 0]
    if not chk('C-N1 control 0.40 no eviction', af['evicted'] == b4['evicted'] and af['size'] == b4['size'] and not evpos
               and all(abs(x[1] - M0) <= 0.001 * M0 for x in rz),
               'evicted %s->%s size %s->%s positive-evictions=%d resize=%s' % (b4['evicted'], af['evicted'], b4['size'], af['size'], len(evpos), [x[1] for x in rz])):
        partial.append('control 0.40')
    # Phase A steps
    unamb_fast, slow = 0, []
    prevhist = hist(os.path.join(main, 'A-0.40', 'histogram-excerpt.txt'))   # taken right before the 0.30 step
    for t in ['0.30', '0.20', '0.10']:
        d = os.path.join(main, 'A-' + t)
        b4, af = reading(os.path.join(d, 'reading-before.txt')), reading(os.path.join(d, 'reading-after.txt'))
        rl = open(os.path.join(d, 'rslog.txt')).read().splitlines()
        rz = resizes(rl)
        Mexp = int(f32(f32(float(H)) * f32(float(t))))
        if not chk('C-A0 resize %s' % t, len(rz) == 1 and abs(rz[0][1] - Mexp) <= 0.001 * Mexp,
                   'resize=%s expected (long)(H*%sf)=%d (+-0.1%%)' % ([x[1] for x in rz], t, Mexp)):
            valid = False
            continue
        Mf = rz[0][1]                             # A6: the logged newBlockCacheSize is M(f)
        tr = rz[0][0]
        evs = evlines(rl)
        first = next((e for e in evs if e[0] >= tr and e[1] > 0), None)
        prev_all = [e for e in evlines(open(os.path.join(main, 'rslog-cache-lines.txt')).read().splitlines()) if e[0] < (first[0] if first else tr)]
        gap = (first[0] - prev_all[-1][0]) if (first and prev_all) else None
        dt = (first[0] - tr) if first else None
        amb = gap is not None and 9.8 <= gap <= 10.3
        fast = dt is not None and dt <= 1.0
        chk('C-A1 trigger %s' % t, fast, 'resize %.3f -> first positive eviction-start dt=%s s (toFree=%s total=%s); gap from previous start=%s s ambiguous=%s'
            % (tr, None if dt is None else round(dt, 3), first[1] if first else None, first[2] if first else None, None if gap is None else round(gap, 3), amb))
        if fast and not amb:
            unamb_fast += 1
        if not fast:
            slow.append(t)
        acc, mn = jfloor_mul(Mf, 0.99), jfloor_mul(Mf, 0.95)
        if af['size'] > acc:
            refuted.append('plateau above acc at %s' % t)
        if not chk('C-A2 plateau %s' % t, af['size'] <= mn + SLACK64K and af['size'] + af['free'] == Mf,
                   'size=%d <= min+64K=%d (min %d, acc %d); size+free=%d Mf=%d' % (af['size'], mn + SLACK64K, mn, acc, af['size'] + af['free'], Mf)):
            partial.append('plateau %s' % t)
        if not chk('C-A3 evictions rose %s' % t, af['evicted'] > b4['evicted'], 'evicted %s->%s' % (b4['evicted'], af['evicted'])):
            partial.append('eviction count %s' % t)
        h = hist(os.path.join(d, 'histogram-excerpt.txt'))
        D = b4['size'] - af['size']
        dB = prevhist['B'] - h['B']
        ratio = dB / D if D > 0 else float('nan')
        if not chk('C-H1 [B drop %s' % t, D > 0 and 0.90 <= ratio <= 1.10,
                   '[B %d -> %d drop %d; D=size_before-size_after=%d; ratio %.4f band [0.90,1.10]' % (prevhist['B'], h['B'], dB, D, ratio)):
            (notconf if (D > 0 and ratio < 0.5) else partial).append('[B ratio %s %.3f' % (t, ratio))
        cr = h['hfb'] / af['count'] if af['count'] else float('nan')
        if not chk('C-H2 HFileBlock count %s' % t, 0.95 <= cr <= 1.10,
                   'HFileBlock-family %d / blockCacheCount %d = %.4f band [0.95,1.10]; LruCachedBlock %s' % (h['hfb'], af['count'], cr, h['lcb'])):
            partial.append('block count ratio %s' % t)
        prevhist = h
    if slow and len(slow) == 3:
        partial.append('trigger: eviction not within 1 s of any resize (periodic wake-up)')
    elif slow:
        partial.append('trigger slow at %s' % slow)
    elif unamb_fast == 0:
        partial.append('trigger: all steps ambiguous')
    # Phase B (A6): per sample with Mcur = size + free of the same sample
    t0, t1 = mk.get('B-start'), mk.get('B-end')
    ss = samples(os.path.join(main, 'samples.txt'), t0, t1)
    allrl = open(os.path.join(main, 'rslog-cache-lines.txt')).read().splitlines()
    evB = [e for e in evlines(allrl) if e[0] is not None]
    rzB = resizes(allrl)
    over_few, over_hard, trans = [], [], []
    for (e, s, f) in ss:
        Mc = s + f
        acc = jfloor_mul(Mc, 0.99)
        hard = int(f32(f32(1.2) * f32(float(acc))))
        if s > acc + FEW or s > hard:
            # transition rule (A6): the sample equals, within 10 KB, the total of an eviction start <= 1 s after a resize
            tr_ok = any(abs(s - ev[2]) <= 10_240 + 5_243 and any(0 <= ev[0] - r[0] <= 1.0 for r in rzB) for ev in evB)
            if tr_ok:
                trans.append((e, s, Mc))
                continue
            (over_hard if s > hard else over_few).append((e, s, Mc))
    mx = max(((s - jfloor_mul(s + f, 0.99)) for (e, s, f) in ss), default=None)
    if over_hard:
        refuted.append('Phase B sample above 1.2 x acc')
    if not chk('C-B1 Phase B samples', bool(ss) and not over_few and not over_hard,
               'n=%d max(size-acc(Mcur))=%s B allowance %d; over-allowance=%s over-hard=%s transition=%s'
               % (len(ss), mx, FEW, over_few[:3], over_hard[:3], trans[:3])):
        if not over_hard:
            partial.append('Phase B allowance')
    # eviction-start totals in Phase B against acc of the max in force (starts <= 1 s after a resize excluded)
    tb = []
    bad = []
    # log-clock offset (A6): log wall time parsed as UTC; offset = resize line of A-0.30 minus its write mark,
    # rounded to 30 min (the resize follows the write within one 5-s tuner period)
    rz030 = resizes(open(os.path.join(main, 'A-0.30', 'rslog.txt')).read().splitlines())
    tzoff = round((rz030[0][0] - mk['A-0.30-write']) / 1800.0) * 1800 if rz030 else 0
    print("INFO log clock offset vs epoch: %d s" % tzoff)
    for (te, tf, tot) in evB:
        if te - tzoff < t0 or te - tzoff > t1:
            continue
        cur = [r for r in rzB if r[0] <= te]
        if not cur:
            continue
        if any(0 <= te - r[0] <= 1.0 for r in rzB):
            continue
        Mc = cur[-1][1]
        acc = jfloor_mul(Mc, 0.99)
        tb.append(tot - acc)
        if tot > acc + FEW + 5_243:
            bad.append((te, tot, Mc))
    if not chk('C-B2 Phase B eviction-start totals', bool(tb) and not bad,
               'n=%d max(total-acc)=%s allowance %d (+5243 B log resolution); over=%s' % (len(tb), max(tb) if tb else None, FEW, bad[:3])):
        partial.append('Phase B eviction totals')
    refus = int(open(os.path.join(main, 'refusal-count.txt')).read().strip() or 0)
    if not chk('C-B3 hard-limit refusals', refus == 0, 'refusals=%d' % refus):
        partial.append('refusals')
    # positive control (B3g last row)
    pcvalid = True
    pst = reading(os.path.join(pcd, 'reading-start.txt'))
    pcl = open(os.path.join(pcd, 'rslog-cache-lines.txt')).read().splitlines()
    Mpc = pst['size'] + pst['free']
    Mexp = int(f32(f32(float(pst['heapMax'])) * f32(0.1)))
    pcvalid &= chk('C-PC0 start', abs(Mpc - Mexp) <= 0.001 * Mexp and not resizes(pcl) and not any('tuneOn=true' in l for l in pcl),
                   'size+free=%d expected (long)(H*0.1f)=%d; resize lines=%d' % (Mpc, Mexp, len(resizes(pcl))))
    pss = samples(os.path.join(pcd, 'samples.txt'))
    acc, mn = jfloor_mul(Mpc, 0.99), jfloor_mul(Mpc, 0.95)
    hard = int(f32(f32(1.2) * f32(float(acc))))
    mxs = max((s for (e, s, f) in pss), default=0)
    pcvalid &= chk('C-PC1 samples <= acc+FEW', bool(pss) and all(s <= acc + FEW and s <= hard for (e, s, f) in pss),
                   'n=%d max=%d acc=%d acc+FEW=%d' % (len(pss), mxs, acc, acc + FEW))
    pcvalid &= chk('C-PC2 cache reached the cap', mxs >= mn - BC, 'max=%d >= min-BC=%d' % (mxs, mn - BC))
    fin = reading(os.path.join(pcd, 'reading-PC.txt'))
    pcvalid &= chk('C-PC3 idle plateau', fin['size'] <= mn + SLACK64K, 'size=%d <= min+64K=%d' % (fin['size'], mn + SLACK64K))
    print("SUMMARY cluster refuted=%s partial=%s notconf=%s" % (refuted, partial, notconf))
    if not valid:
        print("VERDICT cluster NOT CONFIRMED (setup: resize not issued or cache not filled; B3g row 5)")
    elif not pcvalid:
        print("VERDICT cluster INVALID (positive control failed: discard the run; B3g row 6)")
    elif refuted:
        print("VERDICT cluster REFUTED (B3g row 4)")
    elif notconf:
        print("VERDICT cluster NOT CONFIRMED (B3g row 3: accounting drops but [B does not)")
    elif partial:
        print("VERDICT cluster PARTIAL (caps; %s)" % '; '.join(partial))
    else:
        print("VERDICT cluster CONFIRMED (B3g row 1; positive control holds)")


if __name__ == '__main__':
    {'unit': unit, 'cluster': cluster}[sys.argv[1]](sys.argv[2])
