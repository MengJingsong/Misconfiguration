#!/usr/bin/env python3
"""Frozen bands (A4 unit, A6 cluster) for hfile.block.cache.size-setMaxSize-acceptableSize--autonomous (order 25).

Usage:
  analyze.py unit <dir with lines-TestAdaptiveLruSetMaxSizeCap.txt and the surefire report .txt>
  analyze.py cluster <cluster out dir holding main/ and pc/>
Prints one line per check (CHECK <id> PASS|FAIL|REC ...), then the matched B2g/B3g row and the verdict words.
REC lines are recorded, not banded. Float arithmetic follows Java (long * float done in float).
"""
import glob, math, os, re, struct, sys
from datetime import datetime

def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]

def jmul(l, f):  # Java: (long value) * (float value) evaluated in float
    return f32(f32(float(l)) * f32(f))

def jfloor_mul(l, f):  # (long) Math.floor(l * f)
    return int(math.floor(jmul(l, f)))

def jcast_mul(l, f):  # (long) (l * f)
    return int(jmul(l, f))

RES = []
def check(cid, ok, msg, rec=False):
    tag = 'REC' if rec else ('PASS' if ok else 'FAIL')
    RES.append((cid, tag, msg))
    print('CHECK %s %s %s' % (cid, tag, msg))
    return ok

def kv(line):
    return dict(re.findall(r'(\w+)=(\S+)', line))

def num(x):
    if x in ('true', 'false'):
        return x == 'true'
    try:
        return int(x)
    except ValueError:
        return float(x)

# ------------------------------------------------------------------------------------------------ unit
def unit(d):
    lines = open(glob.glob(os.path.join(d, 'lines-*.txt'))[0]).read().splitlines()
    rows, post, tb = {}, {}, {}
    npe = 0
    done = set()
    for l in lines:
        p = l.split()
        if not p:
            continue
        if p[0] == 'ROW':
            rows[p[1]] = {k: num(v) for k, v in kv(l).items()}
        elif p[0] == 'POST':
            post[p[1]] = {k: num(v) for k, v in kv(l).items()}
        elif p[0] == 'TB':
            tb[p[1]] = {k: num(v) for k, v in kv(l).items()}
        elif p[0] == 'SHUTDOWN_NPE':
            npe += 1
        elif p[0] == 'DONE':
            done.add(p[1])
    rep = glob.glob(os.path.join(d, 'org.apache*TestAdaptiveLruSetMaxSizeCap.txt'))
    sf = open(rep[0]).read() if rep else ''
    m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)', sf)
    valid = True
    valid &= check('U-V0', m is not None and m.group(1) == '2' and m.group(2) == '0' and m.group(3) == '0',
                   'surefire counts %s' % (m.group(0) if m else 'missing'))
    valid &= check('U-V1', done >= {'caseA', 'caseB'}, 'DONE lines %s' % sorted(done))
    ks = ['K0', 'K1', 'K2', 'K3', 'K4', 'K5', 'K6']
    valid &= check('U-V2', all(k in rows for k in ks) and 'K4' in post and len(tb) == 10,
                   'rows %s post %s tb %d' % (sorted(rows), sorted(post), len(tb)))
    if not valid:
        return verdict_unit(valid, {})
    M0 = 67108864
    for k in ks:
        r = rows[k]
        lo = int(0.94 * M0)
        valid &= check('U-V3-' + k, r['fillEvRuns'] == 0 and r['fillEvicted'] == 0 and r['fillFail'] == 0
                       and lo <= r['F'] < lo + r['b'] and r['bRem'] == 0,
                       'fill: F=%d n=%d b=%d bRem=%d evRuns=%d evicted=%d fail=%d (F in [%d, %d))'
                       % (r['F'], r['n'], r['b'], r['bRem'], r['fillEvRuns'], r['fillEvicted'], r['fillFail'],
                          lo, lo + r['b']))
    ref = {}
    for k in ['K0', 'K1', 'K6']:
        r = rows[k]
        acc = jfloor_mul(r['Mp'], 0.99)
        ok = (r['accP'] == acc and r['fire'] is False and r['evRuns'] == 0 and r['evicted'] == 0
              and r['sizeAfter'] == r['F'] and r['maxAfter'] == r['Mp'])
        check('U-B1-' + k, ok, "Mp=%d accP=%d (expect %d) F=%d fire=%s evRuns=%d evicted=%d sizeAfter=%d maxAfter=%d"
              % (r['Mp'], r['accP'], acc, r['F'], r['fire'], r['evRuns'], r['evicted'], r['sizeAfter'], r['maxAfter']))
        if k == 'K1' and r['evRuns'] > 0:
            ref['boundary'] = True
    for k in ['K2', 'K3', 'K4', 'K5']:
        r = rows[k]
        minP = jfloor_mul(r['Mp'], 0.95)
        acc = jfloor_mul(r['Mp'], 0.99)
        lo, hi = minP - r['b'], minP + r['ov'] + r['b']
        ok = (r['minP'] == minP and r['accP'] == acc and r['fire'] is True and r['evRuns'] == 1
              and lo <= r['sizeAfter'] <= hi and r['maxAfter'] == r['Mp'])
        check('U-B2-' + k, ok, 'Mp=%d accP=%d minP=%d F=%d evRuns=%d sizeAfter=%d band [%d, %d] count=%d evicted=%d'
              % (r['Mp'], r['accP'], r['minP'], r['F'], r['evRuns'], r['sizeAfter'], lo, hi, r['count'], r['evicted']))
        exp_ev = -(-(r['F'] - minP) // r['b'])
        check('U-R2-' + k, r['evicted'] == exp_ev and r['sizeAfter'] == r['F'] - exp_ev * r['b']
              and r['sizeAfter'] <= minP,
              'exact source relation: evicted=%d (ceil((F-minP)/b)=%d), sizeAfter=%d (F-evicted*b=%d) <= minP=%d'
              % (r['evicted'], exp_ev, r['sizeAfter'], r['F'] - exp_ev * r['b'], minP), rec=True)
        if r['evRuns'] == 0 or r['sizeAfter'] > r['accP'] + r['b']:
            ref['size'] = True
    r = rows['K4']
    freed = r['freed']
    drop = r['heapDrop']
    check('U-B4', 0.85 * freed <= drop <= 1.15 * freed and drop >= 0.6 * freed,
          'K4 heapBefore=%d heapAfter=%d drop=%d freed(F-sizeAfter)=%d ratio=%.4f band [0.85, 1.15]'
          % (r['heapBefore'], r['heapAfter'], drop, freed, drop / freed))
    if drop < 0.6 * freed:
        ref['heap'] = True
    w = rows.get('W1')
    if w:
        check('U-W', True, 'warm-up W1 (discarded): drop=%d freed=%d ratio=%.4f'
              % (w['heapDrop'], w['freed'], w['heapDrop'] / w['freed']), rec=True)
    p = post['K4']
    ok = (p['maxSize'] <= p['accP'] + p['b'] and p['maxAfterEvict'] <= p['minP'] + p['ov'] + p['b']
          and p['failIns'] == 0 and p['evRuns'] >= 1)
    check('U-B5', ok, 'K4 post-load: maxSize=%d <= accP+b=%d; maxAfterEvict=%d <= minP+ov+b=%d; failIns=%d; '
          'evRuns=%d evictInserts=%d finalSize=%d hard=%d'
          % (p['maxSize'], p['accP'] + p['b'], p['maxAfterEvict'], p['minP'] + p['ov'] + p['b'], p['failIns'],
             p['evRuns'], p['evictInserts'], p['finalSize'], p['hard']))
    if p['maxSize'] > p['hard']:
        ref['inserts'] = True
    T = [tb['T%d' % i] for i in range(1, 6)]
    Cc = [tb['C%d' % i] for i in range(1, 6)]
    okT = all(t['fire'] is True and t['reached'] is True and t['delayMs'] < 1000 for t in T)
    check('U-B6T', okT, 'treatment delays ms %s (all < 1000, fire=true)'
          % [(t['delayMs'], t['phaseMs']) for t in T])
    nslow = sum(1 for c in Cc if c['delayMs'] > 1000)
    okC = all(c['fire'] is False and c['reached'] is True and c['delayMs'] <= 10500 for c in Cc) and nslow >= 3
    check('U-B6C', okC, 'control delays ms %s (fire=false, all <= 10500, >=3 of 5 > 1000: %d)'
          % ([(c['delayMs'], c['phaseMs']) for c in Cc], nslow))
    if sum(1 for t in T if t['delayMs'] > 1000 or not t['reached']) >= 3:
        ref['immediate'] = True
    check('U-NPE', True, 'SHUTDOWN_NPE lines: %d (evictionThread=false caches)' % npe, rec=True)
    return verdict_unit(valid, ref)

def verdict_unit(valid, ref):
    fails = [c for c, t, _ in RES if t == 'FAIL']
    if not valid:
        print('ROW B2g "Fill evicts / setup wrong" -> VERDICT unit: Not confirmed (setup invalid: %s)' % fails)
    elif ref:
        eff = 'caps' if set(ref) == {'immediate'} else 'does not cap'
        print('ROW B2g refuted rows %s -> VERDICT unit: Refuted — %s (failed: %s)' % (sorted(ref), eff, fails))
    elif not fails:
        print('ROW B2g "K2-K5 one eviction run, sizeAfter in band" + "K0, K1, K6 no eviction" + '
              '"Test B treatment <= 1 s; control spread" -> VERDICT unit: Confirmed — caps')
    else:
        print('ROW B2g none fully -> VERDICT unit: Partial (bands missed: %s)' % fails)

# ------------------------------------------------------------------------------------------------ cluster
UNITS = {'': 1, 'K': 1024, 'M': 1024 ** 2, 'G': 1024 ** 3, 'T': 1024 ** 4}
def bdesc(s):
    m = re.match(r'(-?\d+(?:\.\d+)?)\s*([KMGT]?)B', s.strip())
    return float(m.group(1)) * UNITS[m.group(2)]

def logts(line):
    m = re.match(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d),(\d{3})', line)
    if not m:
        return None
    t = datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M:%S')
    return t.timestamp() * 1000 + int(m.group(2))

def events(path):
    ev = []
    if not os.path.exists(path):
        return ev
    for l in open(path, errors='replace'):
        t = logts(l)
        if t is None:
            continue
        m = re.search(r'Setting block cache heap size to (\d+) and memstore heap size to (\d+)', l)
        if m:
            ev.append(('resize', t, int(m.group(1)), int(m.group(2))))
            continue
        m = re.search(r'eviction started; Attempting to free (.+?) of total=(.+)$', l)
        if m:
            ev.append(('start', t, bdesc(m.group(1)), bdesc(m.group(2))))
            continue
        m = re.search(r'eviction completed; freed=(.+?), total=(.+?), single', l)
        if m:
            ev.append(('done', t, bdesc(m.group(1)), bdesc(m.group(2))))
            continue
        m = re.search(r'BlockCache evicted \(MB\): (-?\d+)', l)
        if m:
            ev.append(('periodic', t, int(m.group(1)), 0))
            continue
        if 'No changes made by HeapMemoryTuner' in l:
            ev.append(('nochange', t, 0, 0))
        elif 'exceeded acceptable size' in l:
            ev.append(('refused', t, 0, 0))
        elif 'above heap occupancy alarm watermark' in l:
            ev.append(('alarm', t, 0, 0))
    return ev

def reading(path):
    l = open(path).read().strip().splitlines()[-1]
    return {k: num(v) if v != 'NA' else None for k, v in kv(l).items()}

def heapinfo(path):
    s = open(path).read()
    m = re.search(r'garbage-first heap\s+total (\d+)K, used (\d+)K', s)
    return int(m.group(2)) * 1024 if m else None

def histo(path):
    lru = None
    for l in open(path):
        p = l.split()
        if len(p) >= 4 and p[3] == 'org.apache.hadoop.hbase.io.hfile.LruCachedBlock':
            lru = int(p[1])
    return lru

BC = 70000          # one cached data block, accounted (A6: 64 KiB block + one 1 KB cell + header + object overhead)
OV = 1048576        # allowance for the cache's fixed 'overhead' (A6: ~0.6-0.7 MiB at 0.4 x 2 GiB)

def cluster(d):
    mn, pcd = os.path.join(d, 'main'), os.path.join(d, 'pc')
    runlog = open(os.path.join(d, '..', 'cluster-run-all.log'), errors='replace').read() \
        if os.path.exists(os.path.join(d, '..', 'cluster-run-all.log')) else ''
    valid = True
    ref = {}
    ctl_fail = False
    r0 = reading(os.path.join(mn, 'reading-start.txt'))
    H = r0.get('heapMax')
    valid &= check('C-V1', H == 2147483648, 'RS HeapMemoryUsage.max=%s (expect 2147483648, G1 -Xmx2g)' % H)
    if not H:
        return verdict_cluster(False, ref, False)
    M = {t: jcast_mul(H, t) for t in (0.4, 0.3, 0.2, 0.1)}
    mins = {t: jfloor_mul(M[t], 0.95) for t in M}
    acc = {t: jfloor_mul(M[t], 0.99) for t in M}
    print('INFO H=%d M=%s minS=%s acc=%s' % (H, M, mins, acc))
    allev = events(os.path.join(mn, 'rslog-cache-lines.txt'))
    alloc = re.findall(r'Allocating BlockCache size=([\d.]+ \w+)', open(os.path.join(mn, 'rslog-cache-lines.txt')).read())
    tune = 'Starting, tuneOn=true' in open(os.path.join(mn, 'rslog-cache-lines.txt')).read()
    valid &= check('C-V2', alloc[:1] == ['819.20 MB'] and tune and r0['size'] is not None
                   and r0['size'] + r0['free'] == M[0.4],
                   'Allocating BlockCache size=%s (expect 819.20 MB), tuneOn=true %s, size+free=%s (M0.4=%d)'
                   % (alloc[:1], tune, (r0['size'] or 0) + (r0['free'] or 0), M[0.4]))
    marks = {}
    for l in open(os.path.join(mn, 'marks.txt')):
        p = l.split()
        if p[0] == 'MARK':
            marks[p[1]] = float(kv(l)['epoch']) * 1000
        elif p[0] == 'SCAN':
            marks['scan-' + p[1]] = (float(kv(l)['start']) * 1000, float(kv(l)['end']) * 1000)
    # fill reached the limit: a positive eviction during the fill scan and a sample >= minS(0.4)
    samples = [kv(l) for l in open(os.path.join(mn, 'samples.txt')) if l.startswith('READ')]
    samples = [{k: num(v) for k, v in s.items() if v != 'NA'} for s in samples]
    fs, fe = marks['scan-fill']
    fill_s = [s['size'] for s in samples if 'size' in s and fs <= s['epoch'] * 1000 <= fe + 15000]
    rP = reading(os.path.join(mn, 'reading-P0.4.txt'))
    valid &= check('C-V3', len(fill_s) > 0 and max(fill_s) >= mins[0.4] and (rP['evicted'] or 0) > 0,
                   'fill: max sample during fill %s >= minS(0.4)=%d; blocks evicted by P0.4 (JMX) %s'
                   % (max(fill_s) if fill_s else None, mins[0.4], rP['evicted']))
    # negative control
    ncev = events(os.path.join(mn, 'P0.4', 'rslog-nc.txt'))
    nres = sum(1 for e in ncev if e[0] == 'resize')
    npos = sum(1 for e in ncev if e[0] == 'start' and e[2] > 0)
    nnoch = sum(1 for e in ncev if e[0] == 'nochange')
    ok = (nres == 0 and npos == 0 and nnoch >= 2 and mins[0.4] - BC <= rP['size'] <= mins[0.4] + OV
          and rP['size'] + rP['free'] == M[0.4])
    if not check('C-NC', ok, 'NC window: resize lines=%d, positive eviction starts=%d, no-change tunes=%d; P0.4 '
                 'size=%d in [%d, %d], size+free=%d' % (nres, npos, nnoch, rP['size'], mins[0.4] - BC,
                                                         mins[0.4] + OV, rP['size'] + rP['free'])):
        ctl_fail = True
    B0 = heapinfo(os.path.join(mn, 'P0.4', 'heap_info.txt'))
    L0 = histo(os.path.join(mn, 'P0.4', 'histogram-excerpt.txt'))
    check('C-NC-heap', True, 'P0.4 heap used after GC B0=%s, live LruCachedBlock=%s, blockCacheCount=%s'
          % (B0, L0, rP['count']), rec=True)
    unamb, fast = 0, 0
    for t in (0.3, 0.2, 0.1):
        S = os.path.join(mn, 'step-%s' % t)
        ev = events(os.path.join(S, 'rslog.txt'))
        rz = [e for e in ev if e[0] == 'resize']
        if not rz:
            check('C-S%s-resize' % t, False, 'no resize line (tuner did not act)')
            valid = False
            continue
        check('C-S%s-resize' % t, rz[0][2] == M[t], 'resize to %d (expect %d = (long)(H*%sf))' % (rz[0][2], M[t], t))
        tr = rz[0][1]
        st = [e for e in ev if e[0] == 'start' and e[1] >= tr and e[2] > 0]
        if not st:
            check('C-S%s-timing' % t, False, 'no positive eviction start after the resize line')
            ref['immediate'] = True
            continue
        te = st[0][1]
        prev = [e for e in allev if e[0] == 'start' and e[1] < te]
        tp = prev[-1][1] if prev else None
        dprev = (te - tp) if tp else None
        aligned = dprev is not None and 9900 <= dprev <= 10500
        dl = te - tr
        if not aligned:
            unamb += 1
            if dl <= 1000:
                fast += 1
            else:
                ref['immediate'] = True
        check('C-S%s-timing' % t, dl <= 1000, 'eviction start %.0f ms after the resize line; %s ms after the previous '
              'eviction-start line (%s); Attempting to free %.0f of total=%.0f (total-minS=%d)'
              % (dl, dprev, 'ALIGNED (ambiguous)' if aligned else 'not aligned', st[0][2], st[0][3],
                 st[0][3] - mins[t]))
        dn = [e for e in ev if e[0] == 'done' and e[1] >= te]
        rp = reading(os.path.join(mn, 'reading-P%s.txt' % t))
        ok = rp['size'] <= mins[t] + OV and rp['size'] + rp['free'] == M[t]
        check('C-S%s-plateau' % t, ok, 'JMX size=%d <= minS+OV=%d (minS=%d); size+free=%d (M=%d); completed total=%s'
              % (rp['size'], mins[t] + OV, mins[t], rp['size'] + rp['free'], M[t], dn[0][3] if dn else None))
        if rp['size'] > acc[t] + 16 * BC:
            ref['size'] = True
        Bt = heapinfo(os.path.join(S, 'heap_info.txt'))
        pred = 0.95 * (M[0.4] - M[t])
        drop = B0 - Bt
        check('C-S%s-heap' % t, abs(drop - pred) <= 0.15 * pred,
              'heap after GC %d; drop B0-Bt=%d vs predicted 0.95*(M0.4-M)=%.0f ratio %.3f (band 0.85-1.15)'
              % (Bt, drop, pred, drop / pred))
        if drop < 0.6 * pred:
            ref['heap'] = True
        Lt = histo(os.path.join(S, 'histogram-excerpt.txt'))
        ratio = (Lt / L0) / (mins[t] / mins[0.4])
        check('C-S%s-live' % t, abs(ratio - 1) <= 0.05 and abs(Lt - rp['count']) <= max(10, 0.01 * rp['count']),
              'live LruCachedBlock=%d (P0.4 %d), JMX count=%d; (Lt/L0)/(minS_t/minS_0.4)=%.3f (band 0.95-1.05)'
              % (Lt, L0, rp['count'], ratio))
        check('C-S%s-periodic' % t, True, 'periodic "BlockCache evicted (MB)" lines in the step window: %s'
              % [e[2] for e in ev if e[0] == 'periodic'], rec=True)
    check('C-timing-count', unamb >= 2 and fast == unamb, 'unambiguous steps %d, of which <= 1 s: %d' % (unamb, fast))
    # post-shrink scan at 0.1
    ev = events(os.path.join(mn, 'scan-0.1', 'rslog.txt'))
    ss, se = marks['scan-scan01']
    sc_s = [s['size'] for s in samples if 'size' in s and ss <= s['epoch'] * 1000 <= se + 10000]
    tot = [e[3] for e in ev if e[0] == 'start']
    pos = [e for e in ev if e[0] == 'start' and e[2] > 0]
    mx = max(sc_s + tot) if (sc_s or tot) else None
    hard = 1.2 * acc[0.1]
    nref = sum(1 for e in ev if e[0] == 'refused')
    check('C-P-hard', mx is not None and mx <= hard and len(pos) > 0,
          'scan at 0.1: max(samples %d, eviction-start totals %d) = %s <= 1.2*acc=%.0f; positive evictions %d; '
          'refusals %d' % (len(sc_s), len(tot), mx, hard, len(pos), nref))
    if mx is not None and mx > hard:
        ref['inserts'] = True
    check('C-P-acc', True, 'max eviction-start total %s vs acc(0.1)+16 blocks %d; max sample %s'
          % (max(tot) if tot else None, acc[0.1] + 16 * BC, max(sc_s) if sc_s else None), rec=True)
    rs = reading(os.path.join(mn, 'reading-P0.1-after-scan.txt'))
    check('C-P-plateau', rs['size'] <= mins[0.1] + OV and rs['size'] + rs['free'] == M[0.1],
          'after scan + 25 s: size=%d <= minS+OV=%d; size+free=%d' % (rs['size'], mins[0.1] + OV, rs['size'] + rs['free']))
    # growth
    ev = events(os.path.join(mn, 'grow-0.4', 'rslog.txt'))
    rz = [e for e in ev if e[0] == 'resize']
    gpos = [e for e in ev if e[0] == 'start' and e[2] > 0]
    rg = reading(os.path.join(mn, 'reading-P-grow.txt'))
    ok = (len(rz) == 1 and rz[0][2] == M[0.4] and not gpos and abs(rg['size'] - rs['size']) <= BC
          and rg['size'] + rg['free'] == M[0.4])
    if not check('C-G', ok, 'growth: resize %s (expect %d); positive evictions %d; size %d vs before %d; size+free=%d'
                 % ([e[2] for e in rz], M[0.4], len(gpos), rg['size'], rs['size'], rg['size'] + rg['free'])):
        ctl_fail = True
    # positive control
    if os.path.isdir(pcd):
        pl = open(os.path.join(pcd, 'rslog-cache-lines.txt')).read()
        pev = events(os.path.join(pcd, 'rslog-cache-lines.txt'))
        rpc = reading(os.path.join(pcd, 'reading-PC.txt'))
        palloc = re.findall(r'Allocating BlockCache size=([\d.]+ \w+)', pl)
        ok = (palloc[:1] == ['204.80 MB'] and not any(e[0] == 'resize' for e in pev)
              and any(e[0] == 'start' and e[2] > 0 for e in pev)
              and rpc['size'] <= mins[0.1] + OV and abs(rpc['size'] - rs['size']) <= OV + BC
              and rpc['size'] + rpc['free'] == M[0.1])
        if not check('C-PC', ok, 'PC: Allocating %s (expect 204.80 MB); resize lines %d; plateau %d <= %d; |PC - '
                     'step-0.1 after scan %d| = %d <= %d; size+free=%d'
                     % (palloc[:1], sum(1 for e in pev if e[0] == 'resize'), rpc['size'], mins[0.1] + OV,
                        rs['size'], abs(rpc['size'] - rs['size']), OV + BC, rpc['size'] + rpc['free'])):
            ctl_fail = True
        Bp = heapinfo(os.path.join(pcd, 'PC', 'heap_info.txt'))
        Lp = histo(os.path.join(pcd, 'PC', 'histogram-excerpt.txt'))
        check('C-PC-heap', True, 'PC heap after GC %s (main B0 - 0.95*(M0.4-M0.1) = %.0f); live LruCachedBlock %s'
              % (Bp, B0 - 0.95 * (M[0.4] - M[0.1]), Lp), rec=True)
    else:
        check('C-PC', False, 'positive control not run')
        ctl_fail = True
    al = sum(1 for e in allev if e[0] == 'alarm')
    check('C-alarm', True, 'heap occupancy alarm lines in main run: %d' % al, rec=True)
    return verdict_cluster(valid, ref, ctl_fail)

def verdict_cluster(valid, ref, ctl_fail):
    fails = [c for c, t, _ in RES if t == 'FAIL']
    if not valid:
        print('ROW B3g "No resize line / tuner did not act" or setup -> VERDICT cluster: Not confirmed (%s)' % fails)
    elif ref:
        eff = 'caps' if set(ref) == {'immediate'} else 'does not cap'
        print('ROW B3g refuted rows %s -> VERDICT cluster: Refuted — %s (failed: %s)' % (sorted(ref), eff, fails))
    elif ctl_fail:
        print('ROW B3g "controls fail" -> VERDICT cluster: Not confirmed (failed: %s)' % fails)
    elif not fails:
        print('ROW B3g "Each step: resize line, eviction start within 1 s, plateau <= 0.95 M\' + ov" + "Heap-after-GC '
              'and live LruCachedBlock fall" + controls -> VERDICT cluster: Confirmed — caps')
    else:
        print('ROW B3g none fully -> VERDICT cluster: Partial (bands missed: %s)' % fails)

if __name__ == '__main__':
    {'unit': unit, 'cluster': cluster}[sys.argv[1]](sys.argv[2])
