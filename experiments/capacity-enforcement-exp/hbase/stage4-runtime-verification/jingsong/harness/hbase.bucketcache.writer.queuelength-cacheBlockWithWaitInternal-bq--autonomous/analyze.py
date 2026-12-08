#!/usr/bin/env python3
"""Applies the frozen bands of A3 (unit) and A4 (cluster) of
hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous (order 37) and prints the matched row.
Usage: analyze.py unit <lines-file> [<surefire-txt>]   |   analyze.py cluster <out-dir>
Every check prints PASS/FAIL with the numbers; INFO lines are recorded-only items."""
import glob, os, re, sys

T = 3
MiB = 1 << 20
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
def unit(lines_file, surefire=None):
    L = [l.strip() for l in open(lines_file) if l.startswith('O37-')]
    env = [l for l in L if l.startswith('O37-ENV')]
    check('U-V env line', len(env) == 1, env[0][:160] if env else 'missing', 'validity')
    if surefire:
        s = open(surefire).read()
        m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', s)
        ok = bool(m) and m.groups() == ('1', '0', '0')
        check('U-V surefire', ok, m.group(0) if m else 'no counts', 'validity')
    u1 = {kv(l)['arm']: kv(l) for l in L if l.startswith('O37-U1')}
    count_ok = True
    staged_by_q = {}
    for q in (16, 64, 1024, 4096):
        d = u1.get('Q%d' % q)
        if d is None:
            check('U-V test1 Q=%d present' % q, False, 'missing', 'validity')
            count_ok = False
            continue
        n = int(d['N'])
        offers, exp = ilist(d['offersPerQueue']), ilist(d['expPerQueue'])
        actual = ilist(d['queuePerQueue'])
        S = int(d['expAdmitted'])
        check('U-V test1 Q=%d every n_i > Q' % q, all(o > q for o in offers) and n == 4 * T * q + 64,
              'N=%d offersPerQueue=%s' % (n, offers), 'validity')
        exp_min = [min(q, o) for o in offers]
        a = (actual == exp_min == exp and int(d['queued']) == S and int(d['staged']) == S
             and int(d['blockCount']) == S and S == sum(exp_min))
        check('U1a Q=%d staged' % q, a, 'perQueue=%s expected=%s queued=%s staged=%s blockCount=%s S=%d (T*Q=%d)'
              % (actual, exp_min, d['queued'], d['staged'], d['blockCount'], S, T * q))
        b = int(d['failed']) == n - S
        check('U1b Q=%d rejected' % q, b, 'failed=%s N-S=%d' % (d['failed'], n - S))
        c = int(d['heapSize']) == int(d['expHeapSize'])
        check('U1c Q=%d heapSize' % q, c, 'heapSize=%s expected=%s' % (d['heapSize'], d['expHeapSize']))
        rq = int(d['rqeH1']) - int(d['rqeH0'])
        dd = rq == S
        check('U1d Q=%d live RAMQueueEntry' % q, dd, 'rqeH1-rqeH0=%d S=%d (rqeH0=%s)' % (rq, S, d['rqeH0']))
        lo, hi = S * 65552 - MiB, S * 67000 + 2 * MiB
        dt = int(d['dTotal'])
        check('U1e Q=%d retained heap' % q, lo <= dt <= hi, 'dTotal=%d band=[%d,%d] perStaged=%.0f'
              % (dt, lo, hi, dt / S if S else 0))
        if dt > 2 * hi:
            fails.append(('U1e-2x Q=%d' % q, 'refute-heap'))
        if int(d['staged']) > S:
            fails.append(('U1 staged>S Q=%d' % q, 'refute'))
        count_ok = count_ok and a and b and dd
        staged_by_q[q] = int(d['staged'])
        info('U1 Q=%d' % q, 'dB=%s offerMs=%s heapSize/S=%.0f' % (d['dB'], d['offerMs'],
                                                                 int(d['heapSize']) / S if S else 0))
    if 'warmup' in u1:
        info('U1 warmup (discarded)', 'staged=%s dTotal=%s' % (u1['warmup']['staged'], u1['warmup']['dTotal']))
    if len(set(staged_by_q.values())) == 1 and len(staged_by_q) == 4:
        fails.append(('U1 staged equal across Q', 'refute'))
    # test 2
    l2 = [kv(l) for l in L if l.startswith('O37-U2')]
    if not l2:
        check('U-V test2 present', False, 'missing', 'validity')
        count_ok = False
    else:
        d = l2[0]
        q = int(d['Q'])
        e1, e2 = int(d['exp1']), int(d['exp2'])
        sg = int(d['stagedGated'])
        ok = (int(d['queuedAfterTake']) == 0 and sg == e1 + e2 and sg <= T * (2 * q + 1)
              and int(d['queuedGated']) == e2 and int(d['staged1']) == e1)
        check('U2 in-flight counts', ok, 'staged1=%s exp1=%d queuedAfterTake=%s stagedGated=%d exp1+exp2=%d '
              'cap T(2Q+1)=%d queuedGated=%s exp2=%d' % (d['staged1'], e1, d['queuedAfterTake'], sg, e1 + e2,
                                                          T * (2 * q + 1), d['queuedGated'], e2))
        check('U2 drain', int(d['stagedAfterRelease']) == 0 and int(d['drainMs']) < 30000,
              'stagedAfterRelease=%s drainMs=%s' % (d['stagedAfterRelease'], d['drainMs']))
        if sg > T * (2 * q + 1):
            fails.append(('U2 staged > T(2Q+1)', 'refute'))
        count_ok = count_ok and ok
        info('U2', 'heapSizeGated=%s expHeap=%s blockCountEnd=%s realCacheSize=%s failedGated=%s'
             % (d['heapSizeGated'], d['expHeapSize'], d['blockCountEnd'], d['realCacheSize'], d['failedGated']))
    # test 3
    l3 = [kv(l) for l in L if l.startswith('O37-U3')]
    if not l3:
        check('U-V test3 present', False, 'missing', 'validity')
        count_ok = False
    else:
        d = l3[0]
        q, n = int(d['Q']), int(d['N'])
        offers = ilist(d['offersPerQueue'])
        exp_min = [min(q, o) for o in offers]
        S = sum(exp_min)
        ok = (ilist(d['queuePerQueue']) == exp_min and int(d['staged']) == S and int(d['failed']) == n - S
              and int(d['expAdmitted']) == S)
        check('U3 wait-path counts', ok, 'perQueue=%s expected=%s staged=%s failed=%s N-S=%d'
              % (d['queuePerQueue'], exp_min, d['staged'], d['failed'], n - S))
        f = int(d['failed'])
        el = int(d['elapsedMs'])
        check('U3 elapsed', f * 100 - 50 <= el <= f * 100 + 5000, 'elapsedMs=%d band=[%d,%d]'
              % (el, f * 100 - 50, f * 100 + 5000))
        if int(d['staged']) > S:
            fails.append(('U3 staged>S', 'refute'))
        count_ok = count_ok and ok
    # test 4
    l4 = [kv(l) for l in L if l.startswith('O37-U4')]
    if not l4:
        check('U-V test4 present', False, 'missing', 'validity')
        count_ok = False
    else:
        d = l4[0]
        ok = int(d['staged']) == 768 and int(d['failed']) == 0
        check('U4 below-limit counts', ok, 'staged=%s failed=%s' % (d['staged'], d['failed']))
        check('U4 heapSize', int(d['heapSize']) == int(d['expHeapSize']),
              'heapSize=%s expected=%s' % (d['heapSize'], d['expHeapSize']))
        count_ok = count_ok and ok
    verdict('unit', count_ok)


# --------------------------------------------------------------------------------------------- cluster
def read_kv(path, prefix):
    out = {}
    if not os.path.exists(path):
        return out
    for l in open(path):
        if l.startswith(prefix):
            d = kv(l)
            out[l.split()[1]] = d
    return out


def num(v):
    try:
        return float(v)
    except Exception:
        return float('nan')


def cluster(out):
    count_ok = True
    hend = {}
    for arm, q, stall in (('Q64', 64, True), ('Q1024', 1024, True), ('Q4096', 4096, True), ('CTL4096', 4096, False)):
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
        # validity
        bcl = txt('rs-bucketcache-lines.txt')
        knob = txt('rs-conf-knob.txt')
        cmd = txt('rs-cmdline.txt')
        pe = txt('pe-read.out')
        marks = txt('marks.txt')
        holds = [l for l in txt('rs-hold-lines.txt').splitlines() if l.startswith('O37 ')]
        fin = len([l for l in pe.splitlines() if 'Finished class' in l and 'for 10000 rows' in l])
        perc = re.search(r'PE read rc=(\d+)', marks)
        regions = num(rd.get('B0', {}).get('regionCount'))
        sf = re.findall(r'TOTAL (\d+)', txt('store-files.txt'))
        v = ('writerThreadNum=3, writerQLen=%d,' % q in bcl and '<value>%d</value>' % q in knob
             and '-Xmx4g' in cmd and 'byteman' in cmd and fin == 8 and perc is not None and perc.group(1) == '0'
             and regions == 8 and sf == ['6', '6'])
        begins = [l for l in holds if 'HOLD begin' in l]
        threads = sorted(set(re.search(r'thread=(\S+)', l).group(1) for l in begins)) if begins else []
        if stall:
            l2b, l2e = rd.get('B0', {}).get('l2CacheSize'), rd.get('S_end', {}).get('l2CacheSize')
            v = v and len(begins) == 3 and len(threads) == 3 and l2b is not None and l2b == l2e
        else:
            v = v and len(begins) == 0
        check('C-V %s validity' % arm, v, 'writerQLen line=%s knob=%s Xmx4g=%s byteman=%s finished=%d peRc=%s '
              'regions=%s storeFiles=%s holdBegin=%d threads=%s l2CacheSize B0/S_end=%s/%s'
              % ('writerQLen=%d,' % q in bcl, '<value>%d</value>' % q in knob, '-Xmx4g' in cmd, 'byteman' in cmd,
                 fin, perc.group(1) if perc else None, regions, sf, len(begins), threads,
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
        info('%s rqe' % arm, 'H0=%s %s Hend1=%s Hend2=%s %s' % (
            H0['rqe'], ' '.join('%s=%s' % (k, heap[k]['rqe']) for k in mids), heap['Hend1']['rqe'],
            heap['Hend2']['rqe'], ('Hdrain=%s' % heap['Hdrain']['rqe']) if 'Hdrain' in heap else ''))
        if stall:
            allr = [(k, int(heap[k]['rqe'])) for k in mids + ends]
            c1 = all(r <= cap for _, r in allr)
            check('C1 %s cap' % arm, c1, 'max rqe=%d cap T(2Q+1)=%d readings=%s' % (max(r for _, r in allr), cap, allr))
            if not c1:
                fails.append(('C1 %s exceeded' % arm, 'refute'))
            lo = T * q + T
            e = [int(heap[k]['rqe']) for k in ends]
            c2 = all(lo <= r <= cap for r in e)
            check('C2 %s at limit' % arm, c2, 'Hend rqe=%s band=[%d,%d]' % (e, lo, cap))
            c3 = fl_end - fl_b0 >= 1000
            check('C3 %s disallow' % arm, c3, 'failed S_end-B0=%d' % (fl_end - fl_b0))
            best = min(ends, key=lambda k: int(heap[k]['histTotal']))
            r = int(heap[best]['rqe'])
            rise = int(heap[best]['histTotal']) - int(H0['histTotal'])
            lo4, hi4 = r * 65000 - 24 * MiB, r * 68000 + 40 * MiB
            check('C4 %s staged memory' % arm, lo4 <= rise <= hi4, 'rise=%d (%s) rqe=%d band=[%d,%d] (rise-other)/rqe=%.0f'
                  % (rise, best, r, lo4, hi4, rise / r if r else 0))
            if rise > 2 * hi4:
                fails.append(('C4 %s 2x' % arm, 'refute-heap'))
            dr = heap.get('Hdrain')
            check('C5 %s drain' % arm, dr is not None and int(dr['rqe']) <= 3, 'Hdrain rqe=%s' % (dr['rqe'] if dr else None))
            if not c2 and not c3:
                fails.append(('C2/C3 %s limit not reached' % arm, 'notreached'))
            count_ok = count_ok and c1 and c2
            hend[q] = r
            l2c = num(rd.get('S_end', {}).get('l2CacheCount')) - num(rd.get('B0', {}).get('l2CacheCount'))
            held = sum(int(re.search(r'entries=(\d+)', l).group(1)) for l in begins)
            info('%s recorded' % arm, 'l2CacheCount S_end-B0=%d (rqe Hend1=%s); T*Q+sum(HOLD begin entries)=%d; '
                 'l2CacheSize S_drain-S_end=%s; bytesB rise=%d; Hdrain Total-H0=%s; misses S_end-B0=%d'
                 % (l2c, heap['Hend1']['rqe'], T * q + held,
                    num(rd.get('S_drain', {}).get('l2CacheSize')) - num(rd.get('S_end', {}).get('l2CacheSize')),
                    int(heap[best]['bytesB']) - int(H0['bytesB']),
                    (int(dr['histTotal']) - int(H0['histTotal'])) if dr else None,
                    num(rd.get('S_end', {}).get('l2CacheMissCount')) - num(rd.get('B0', {}).get('l2CacheMissCount'))))
        else:
            allr = [(k, int(heap[k]['rqe'])) for k in mids + ends]
            check('C6 %s control staged' % arm, all(r <= 1229 for _, r in allr), 'rqe readings=%s limit 1229' % allr)
            check('C7 %s control failed' % arm, fl_end - fl_b0 <= 100, 'failed S_end-B0=%d' % (fl_end - fl_b0))
            info('%s recorded' % arm, 'l2CacheCount S_end-B0=%d misses S_end-B0=%d' % (
                num(rd.get('S_end', {}).get('l2CacheCount')) - num(rd.get('B0', {}).get('l2CacheCount')),
                num(rd.get('S_end', {}).get('l2CacheMissCount')) - num(rd.get('B0', {}).get('l2CacheMissCount'))))
    if 64 in hend and 4096 in hend and hend[4096] <= 1.1 * hend[64]:
        fails.append(('Q does not govern', 'refute'))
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
