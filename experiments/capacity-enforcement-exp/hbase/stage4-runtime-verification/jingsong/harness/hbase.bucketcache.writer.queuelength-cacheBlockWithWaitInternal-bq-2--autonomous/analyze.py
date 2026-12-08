#!/usr/bin/env python3
"""Applies the frozen bands of A3 (unit) and A6 (cluster) of
hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous (order 38) and prints the matched row.
(Structure adapted from the order-37 analyzer; bands are this file's own.)
Usage: analyze.py unit <lines-file> [<surefire-txt>]   |   analyze.py cluster <out-dir>
Every check prints PASS/FAIL with the numbers; INFO lines are recorded-only items (no band)."""
import glob, os, re, sys

MiB = 1 << 20
# A3/A6: per-staged-block retained bytes and allowances (unit: generated 64-KiB blocks, one byte[65536] = 65,552 B each
# plus key/wrapper/context/entry/map-node objects; cluster: one heap array of the on-disk block + next header + checksum
# bytes, plus objects).
U_LO, U_HI, U_ALLOW_LO, U_ALLOW_HI = 65552, 67000, 1 * MiB, 2 * MiB
C_LO, C_HI, C_ALLOW_LO, C_ALLOW_HI = 65000, 68000, 24 * MiB, 40 * MiB
fails, results = [], []


def check(name, ok, detail, kind='band'):
    print('%s %s [%s] %s' % ('PASS' if ok else 'FAIL', name, kind, detail))
    results.append((name, ok, kind))
    if not ok:
        fails.append((name, kind))


def info(name, detail):
    print('INFO %s %s' % (name, detail))


def kv(line):
    d = {}
    for tok in line.split():
        if '=' in tok:
            k, v = tok.split('=', 1)
            d[k] = v
    return d


def ilist(v):
    return [int(x) for x in v.strip('[]').split(',') if x != '']


# ------------------------------------------------------------------------------------------------ unit
UNIT_ARMS = ((3, 1), (3, 16), (3, 64), (3, 256), (1, 64))


def unit(lines_file, surefire=None):
    L = [l.strip() for l in open(lines_file) if l.startswith('O38-')]
    env = [l for l in L if l.startswith('O38-ENV')]
    check('U-V env line', len(env) == 1, env[0][:200] if env else 'missing', 'validity')
    if surefire:
        s = open(surefire).read()
        m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', s)
        ok = bool(m) and m.groups() == ('1', '0', '0')
        check('U-V surefire', ok, m.group(0) if m else 'no counts', 'validity')
    check('U-V end line', any(l.startswith('O38-END') for l in L), 'O38-END present', 'validity')
    u1 = {kv(l)['arm']: kv(l) for l in L if l.startswith('O38-U1')}
    count_ok = True
    staged, dtot = {}, {}
    for t, q in UNIT_ARMS:
        arm = 'T%dQ%d' % (t, q)
        d = u1.get(arm)
        if d is None:
            check('U-V %s present' % arm, False, 'missing', 'validity')
            count_ok = False
            continue
        offers, exp, actual = ilist(d['offersPerQueue']), ilist(d['expPerQueue']), ilist(d['queuePerQueue'])
        att = int(d['attempts'])
        v = (d['init'] == 'true' and att > 0 and d['allFull'] == 'true' and len(offers) == t
             and all(o > q for o in offers))
        check('U-V %s limit passed' % arm, v, 'init=%s attempts=%d allFull=%s offersPerQueue=%s (each > Q=%d)'
              % (d['init'], att, d['allFull'], offers, q), 'validity')
        S = t * q
        a = (actual == [q] * t and exp == [q] * t and int(d['queued']) == S and int(d['staged']) == S
             and int(d['blockCount']) == S and int(d['expAdmitted']) == S)
        check('U1a %s staged = T*Q' % arm, a, 'perQueue=%s expected=%s queued=%s staged=%s blockCount=%s T*Q=%d'
              % (actual, exp, d['queued'], d['staged'], d['blockCount'], S))
        b = int(d['failed']) == att - S
        check('U1b %s rejected = attempts - T*Q' % arm, b, 'failed=%s attempts-T*Q=%d' % (d['failed'], att - S))
        c = int(d['heapSize']) == int(d['expHeapSize'])
        check('U1c %s heapSize()' % arm, c, 'heapSize=%s expected=%s (blockHeap min/max %s/%s)'
              % (d['heapSize'], d['expHeapSize'], d['blockHeapMin'], d['blockHeapMax']))
        rq = int(d['rqeH1']) - int(d['rqeH0'])
        dd = rq == S
        check('U1d %s live RAMQueueEntry' % arm, dd, 'rqeH1-rqeH0=%d T*Q=%d (rqeH0=%s)' % (rq, S, d['rqeH0']))
        lo, hi = S * U_LO - U_ALLOW_LO, S * U_HI + U_ALLOW_HI
        dt = int(d['dTotal'])
        check('U1e %s retained heap' % arm, lo <= dt <= hi, 'dTotal=%d band=[%d,%d] perStaged=%.0f'
              % (dt, lo, hi, dt / S))
        if dt > 2 * hi:
            fails.append(('U1e-2x %s heap above twice the band' % arm, 'refute-heap'))
        if int(d['staged']) > S or int(d['queued']) > S:
            fails.append(('U1 %s staged > T*Q' % arm, 'refute'))
        count_ok = count_ok and a and b and c and dd
        staged[(t, q)] = int(d['staged'])
        dtot[(t, q)] = dt
        info('U1 %s' % arm, 'dB=%s attempts=%d heapSize/S=%.0f' % (d['dB'], att, int(d['heapSize']) / S))
    if 'warmup' in u1:
        info('U1 warmup (discarded)', 'staged=%s failed=%s dTotal=%s' % (
            u1['warmup']['staged'], u1['warmup']['failed'], u1['warmup']['dTotal']))
    t3 = [staged.get((3, q)) for q in (1, 16, 64, 256)]
    if None not in t3 and len(set(t3)) == 1:
        fails.append(('U1 staged equal across Q', 'refute'))
    if (3, 256) in dtot and (3, 16) in dtot and dtot[(3, 256)] < dtot[(3, 16)] + 0.5 * (768 - 48) * U_LO:
        fails.append(('U1 retained heap flat across Q (blocks not retained)', 'refute-heap'))
    # U2
    l2 = [kv(l) for l in L if l.startswith('O38-U2')]
    if not l2:
        check('U-V U2 present', False, 'missing', 'validity')
        count_ok = False
    else:
        d = l2[0]
        q, t = int(d['Q']), int(d['T'])
        v = d['init'] == 'true' and int(d['attempts1']) > 0 and int(d['attempts2']) > 0
        check('U-V U2 limit passed', v, 'init=%s attempts1=%s attempts2=%s' % (d['init'], d['attempts1'], d['attempts2']),
              'validity')
        g = lambda k: int(d[k])
        ok = (g('staged1') == q and g('batch') == q and g('ramAfterTake') == q and g('queuedAfterTake') == 0
              and g('ramPeak') == 2 * q and g('queuedPeak') == q and g('ramAfterDrain') == q
              and g('queuedAfterDrain') == q and g('backingMap') == q)
        check('U2a counts', ok, 'staged1=%d batch=%d ramAfterTake=%d queuedAfterTake=%d ramPeak=%d (2Q=%d, cap T(2Q+1)=%d) '
              'queuedPeak=%d ramAfterDrain=%d queuedAfterDrain=%d backingMap=%d'
              % (g('staged1'), g('batch'), g('ramAfterTake'), g('queuedAfterTake'), g('ramPeak'), 2 * q,
                 t * (2 * q + 1), g('queuedPeak'), g('ramAfterDrain'), g('queuedAfterDrain'), g('backingMap')))
        rq = (g('rqePeak') - g('rqeH0'), g('rqeAfter') - g('rqeH0'))
        okr = rq == (2 * q, q)
        check('U2b live RAMQueueEntry', okr, 'peak-H0=%d after-H0=%d expected (%d,%d)' % (rq[0], rq[1], 2 * q, q))
        lo, hi = 2 * q * U_LO - U_ALLOW_LO, 2 * q * U_HI + U_ALLOW_HI
        check('U2c retained heap at peak', lo <= g('dPeak') <= hi, 'dPeak=%d band=[%d,%d]' % (g('dPeak'), lo, hi))
        lo2, hi2 = q * U_LO - U_ALLOW_LO, q * U_HI + U_ALLOW_HI
        check('U2d retained heap after drain', lo2 <= g('dAfter') <= hi2, 'dAfter=%d band=[%d,%d]' % (g('dAfter'), lo2, hi2))
        if g('ramPeak') > t * (2 * q + 1):
            fails.append(('U2 ramPeak > T(2Q+1)', 'refute'))
        if g('dPeak') > 2 * hi:
            fails.append(('U2 heap above twice the band', 'refute-heap'))
        count_ok = count_ok and ok and okr
        info('U2', 'heapSizePeak=%s heapSizeAfter=%s failed=%s realCacheSize=%s'
             % (d['heapSizePeak'], d['heapSizeAfter'], d['failed'], d['realCacheSize']))
    verdict('unit', count_ok)


# --------------------------------------------------------------------------------------------- cluster
def read_kv(path, prefix):
    out = {}
    if not os.path.exists(path):
        return out
    for l in open(path):
        if l.startswith(prefix):
            out[l.split()[1]] = kv(l)
    return out


def num(v):
    try:
        return float(v)
    except Exception:
        return float('nan')


T = 3
CL_ARMS = (('Q16', 16, True), ('Q64', 64, True), ('Q1024', 1024, True), ('Q4096', 4096, True),
           ('CTL4096', 4096, False))


def cluster(out):
    count_ok = True
    hend = {}
    for arm, q, stall in CL_ARMS:
        O = os.path.join(out, arm)
        if not os.path.isdir(O):
            check('C-V %s present' % arm, False, 'missing', 'validity')
            count_ok = False
            continue
        heap = read_kv(os.path.join(O, 'heap.txt'), 'HEAP')
        rd = {}
        for f in glob.glob(os.path.join(O, 'reading-*.txt')):
            rd.update(read_kv(f, 'READ'))
        txt = lambda f: open(os.path.join(O, f)).read() if os.path.exists(os.path.join(O, f)) else ''
        bcl, knob, cmd, pe, marks = (txt('rs-bucketcache-lines.txt'), txt('rs-conf-knob.txt'), txt('rs-cmdline.txt'),
                                     txt('pe-read.out'), txt('marks.txt'))
        holds = [l for l in txt('rs-hold-lines.txt').splitlines() if l.startswith('O38 ')]
        fin = len([l for l in pe.splitlines() if 'Finished class' in l and 'for 100000 rows' in l])
        perc = re.search(r'PE read rc=(\d+)', marks)
        regions = num(rd.get('B0', {}).get('regionCount'))
        sf = re.findall(r'TOTAL (\d+)', txt('store-files.txt'))
        v = ('ioengine=file:' in bcl and 'writerThreadNum=3, writerQLen=%d,' % q in bcl
             and '<value>%d</value>' % q in knob and '-Xmx4g' in cmd and 'byteman' in cmd and fin == 16
             and perc is not None and perc.group(1) == '0' and regions == 8 and sf == ['6', '6'])
        begins = [l for l in holds if 'HOLD begin' in l]
        threads = sorted(set(re.search(r'thread=(\S+)', l).group(1) for l in begins)) if begins else []
        if stall:
            l2b, l2e = rd.get('B0', {}).get('l2CacheSize'), rd.get('S_end', {}).get('l2CacheSize')
            v = v and len(begins) == 3 and len(threads) == 3 and l2b is not None and l2b == l2e
        else:
            v = v and len(begins) == 0
        check('C-V %s validity' % arm, v, 'file-engine=%s writerQLen line=%s knob=%s Xmx4g=%s byteman=%s finished=%d '
              'peRc=%s regions=%s storeFiles=%s holdBegin=%d threads=%s l2CacheSize B0/S_end=%s/%s'
              % ('ioengine=file:' in bcl, 'writerQLen=%d,' % q in bcl, '<value>%d</value>' % q in knob, '-Xmx4g' in cmd,
                 'byteman' in cmd, fin, perc.group(1) if perc else None, regions, sf, len(begins), threads,
                 rd.get('B0', {}).get('l2CacheSize'), rd.get('S_end', {}).get('l2CacheSize')), 'validity')
        if not v:
            count_ok = False
        cap = T * (2 * q + 1)
        mids = sorted([k for k in heap if k.startswith('mid')], key=lambda k: int(k[3:]))
        ends = [k for k in ('Hend1', 'Hend2') if k in heap]
        H0 = heap.get('H0')
        if H0 is None or len(ends) < 2:
            check('C-V %s heap readings' % arm, False, 'H0=%s ends=%s' % (H0 is not None, ends), 'validity')
            count_ok = False
            continue
        fl_b0 = num(rd.get('B0', {}).get('blockCacheFailedInsertionCount'))
        fl_end = num(rd.get('S_end', {}).get('blockCacheFailedInsertionCount'))
        allr = [(k, int(heap[k]['rqe'])) for k in mids + ends]
        info('%s rqe' % arm, 'H0=%s %s %s' % (H0['rqe'], ' '.join('%s=%s' % (k, r) for k, r in allr),
                                              ('Hdrain=%s' % heap['Hdrain']['rqe']) if 'Hdrain' in heap else ''))
        if stall:
            c1 = all(r <= cap for _, r in allr)
            check('C1 %s cap' % arm, c1, 'max rqe=%d cap T(2Q+1)=%d' % (max(r for _, r in allr), cap))
            if not c1:
                fails.append(('C1 %s exceeded T(2Q+1)' % arm, 'refute'))
            lo = T * q + T
            e = [int(heap[k]['rqe']) for k in ends]
            c2 = all(lo <= r <= cap for r in e)
            check('C2 %s at limit' % arm, c2, 'Hend rqe=%s band=[%d,%d]' % (e, lo, cap))
            c3 = fl_end - fl_b0 >= 1000
            check('C3 %s disallow' % arm, c3, 'failed S_end-B0=%d (>= 1000)' % (fl_end - fl_b0))
            best = min(ends, key=lambda k: int(heap[k]['histTotal']))
            r = int(heap[best]['rqe'])
            rise = int(heap[best]['histTotal']) - int(H0['histTotal'])
            lo4, hi4 = r * C_LO - C_ALLOW_LO, r * C_HI + C_ALLOW_HI
            check('C4 %s staged memory' % arm, lo4 <= rise <= hi4, 'rise=%d (%s) rqe=%d band=[%d,%d] rise/rqe=%.0f'
                  % (rise, best, r, lo4, hi4, rise / r if r else 0))
            if rise > 2 * hi4:
                fails.append(('C4 %s heap above twice the band' % arm, 'refute-heap'))
            dr = heap.get('Hdrain')
            check('C5 %s drain' % arm, dr is not None and int(dr['rqe']) <= 3, 'Hdrain rqe=%s (<= 3)'
                  % (dr['rqe'] if dr else None))
            if not c2 and not c3:
                fails.append(('C2/C3 %s limit not reached' % arm, 'notreached'))
            count_ok = count_ok and c1 and c2 and c3
            hend[q] = r
            l2c = num(rd.get('S_end', {}).get('l2CacheCount')) - num(rd.get('B0', {}).get('l2CacheCount'))
            held = sum(int(re.search(r'entries=(\d+)', l).group(1)) for l in begins)
            info('%s recorded' % arm, 'l2CacheCount S_end-B0=%d; T*Q+sum(HOLD begin entries)=%d; l2CacheSize '
                 'S_drain-S_end=%s; [B rise=%d; Hdrain Total-H0=%s; misses S_end-B0=%d'
                 % (l2c, T * q + held, num(rd.get('S_drain', {}).get('l2CacheSize')) - num(rd.get('S_end', {}).get('l2CacheSize')),
                    int(heap[best]['bytesB']) - int(H0['bytesB']),
                    (int(dr['histTotal']) - int(H0['histTotal'])) if dr else None,
                    num(rd.get('S_end', {}).get('l2CacheMissCount')) - num(rd.get('B0', {}).get('l2CacheMissCount'))))
        else:
            e = [int(heap[k]['rqe']) for k in ends]
            c6 = all(r <= cap for _, r in allr) and all(r <= 3 for r in e)
            check('C6 %s control staged' % arm, c6, 'rqe readings=%s (each <= %d), Hend=%s (each <= 3)' % (allr, cap, e))
            if not all(r <= cap for _, r in allr):
                fails.append(('C6 %s exceeded T(2Q+1)' % arm, 'refute'))
            info('%s recorded (C7)' % arm, 'failed S_end-B0=%d l2CacheCount S_end-B0=%d misses S_end-B0=%d max mid rqe=%s'
                 % (fl_end - fl_b0, num(rd.get('S_end', {}).get('l2CacheCount')) - num(rd.get('B0', {}).get('l2CacheCount')),
                    num(rd.get('S_end', {}).get('l2CacheMissCount')) - num(rd.get('B0', {}).get('l2CacheMissCount')),
                    max([r for k, r in allr if k.startswith('mid')] or [None])))
    if 16 in hend and 4096 in hend and hend[4096] <= 1.1 * hend[16]:
        fails.append(('staged count does not follow Q (Q4096 within 10% of Q16)', 'refute'))
    verdict('cluster', count_ok)


def verdict(tier, count_ok):
    kinds = [k for _, k in fails]
    names = [n for n, _ in fails]
    if any(k == 'validity' for k in kinds):
        v = 'Invalid / Not confirmed (validity failed: %s)' % [n for n, k in fails if k == 'validity']
    elif any(k in ('refute', 'refute-heap') for k in kinds):
        v = 'Refuted — does not cap (%s)' % [n for n, k in fails if k in ('refute', 'refute-heap')]
    elif any(k == 'notreached' for k in kinds):
        v = 'Not confirmed (limit not reached: %s)' % [n for n, k in fails if k == 'notreached']
    elif not fails:
        v = 'Confirmed — caps'
    elif count_ok:
        v = 'Partial — caps (bands missed: %s)' % names
    else:
        v = 'Not confirmed (count bands missed: %s)' % names
    print('CHECKS %d, FAILED %d' % (len(results), len([r for r in results if not r[1]])))
    print('VERDICT %s: %s' % (tier, v))


if __name__ == '__main__':
    if sys.argv[1] == 'unit':
        unit(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    else:
        cluster(sys.argv[2])
