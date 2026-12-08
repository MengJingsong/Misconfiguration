#!/usr/bin/env python3
"""Frozen bands (A4 unit, A7 cluster) for
hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous, order 20.

usage: analyze.py unit <lines-TestMaxBufferCountCap.txt>
       analyze.py cluster <cluster/out dir>
Prints one CHECK line per band (PASS/FAIL, kind CLAIM or REC), then a VERDICT line.
"""
import os
import re
import sys

BS = 66560
MIB = 1024 * 1024
KV = re.compile(r'(\w+)=(\S+)')


def num(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None


out = []


def check(kind, name, ok, detail):
    out.append((kind, name, bool(ok)))
    print('CHECK %-5s %-4s %s :: %s' % (kind, 'PASS' if ok else 'FAIL', name, detail))


# ------------------------------------------------------------------ unit
def unit(path):
    rows = {}
    seen_done = False
    warm_before_first = None
    order = []
    for line in open(path):
        line = line.strip()
        if line == 'DONE':
            seen_done = True
        if line == 'WARMUP done':
            warm_before_first = (len([t for t in order if t != 'WARMUP']) == 0)
        if not line.startswith('ROW '):
            continue
        parts = line.split()
        tag = parts[1]
        if tag not in order:
            order.append(tag)
        d = dict(KV.findall(line))
        rows.setdefault(tag, {})[d.get('phase')] = d
    check('REC', 'DONE line present', seen_done, 'DONE=%s' % seen_done)
    check('REC', 'warm-up arm ran before the first measured case', warm_before_first, 'order=%s' % order)
    exp = {'U0': 0, 'U1': 1, 'U2': 10, 'U3': 100, 'U4': 620, 'U5': 1860, 'U6': 37}
    trace_wrong = []
    refuted = []
    for tag, n_exp in exp.items():
        r = rows.get(tag)
        if not r or not all(p in r for p in ('created', '1', '2', '3')):
            check('CLAIM', '%s all phases printed' % tag, False, 'phases=%s' % (sorted(r) if r else None))
            continue
        n = num(r['created']['N'])
        # A4 (row 5): total vs expected is a trace check; the cap bands use the actual total N.
        ok = (n == n_exp)
        check('REC', '%s total == expected %d (A1 trace)' % (tag, n_exp), ok, 'total=%s' % n)
        if not ok:
            trace_wrong.append(tag)
        p1, p2, p3 = r['1'], r['2'], r['3']
        k = n + 50
        for ph, d in (('1', p1), ('2', p2), ('3', p3)):
            used = num(d['used'])
            check('CLAIM', '%s phase %s used <= N' % (tag, ph), used <= n, 'used=%s N=%s' % (used, n))
            if used > n:
                refuted.append('%s p%s used>N' % (tag, ph))
            check('CLAIM', '%s phase %s used == N' % (tag, ph), used == n, 'used=%s N=%s' % (used, n))
            dd = num(d['dD'])
            check('CLAIM', '%s phase %s |dD - N*BS| <= 1 MiB' % (tag, ph), abs(dd - n * BS) <= MIB,
                  'dD=%s N*BS=%s diff=%s' % (dd, n * BS, dd - n * BS))
            if dd > n * BS + MIB and used <= n:
                refuted.append('%s p%s dD>cap+1MiB' % (tag, ph))
        check('CLAIM', '%s phase 1 heldDirect == N, heldHeap == 50' % tag,
              num(p1['heldDirect']) == n and num(p1['heldHeap']) == 50,
              'heldDirect=%s heldHeap=%s K=%s' % (p1['heldDirect'], p1['heldHeap'], p1['K']))
        check('CLAIM', '%s phase 1 heapBytes == 50*BS' % tag, num(p1['heapBytes']) == 50 * BS,
              'heapBytes=%s' % p1['heapBytes'])
        if num(p1['heapBytes']) == 0 and n == num(p1['used']):
            refuted.append('%s heap fallback absent' % tag)
        check('CLAIM', '%s phase 1 poolBytes == N*BS' % tag, num(p1['poolBytes']) == n * BS,
              'poolBytes=%s' % p1['poolBytes'])
        check('CLAIM', '%s phase 2 no direct buffer, heapDelta == 5*10*BS' % tag,
              num(p2['p2Direct']) == 0 and num(p2['heapDelta']) == 50 * BS,
              'p2Direct=%s p2Heap=%s heapDelta=%s shapes=%s' % (p2['p2Direct'], p2['p2Heap'], p2['heapDelta'],
                                                               p2['shapes']))
        check('CLAIM', '%s phase 3 heldDirect == N, poolDelta == N*BS, heapDelta == 50*BS' % tag,
              num(p3['heldDirect']) == n and num(p3['poolDelta']) == n * BS and num(p3['heapDelta']) == 50 * BS,
              'heldDirect=%s poolDelta=%s heapDelta=%s' % (p3['heldDirect'], p3['poolDelta'], p3['heapDelta']))
        if 'clean' in r:
            check('REC', '%s after clean |dD| <= 1 MiB' % tag, abs(num(r['clean']['dD'])) <= MIB,
                  'dD=%s dCount=%s' % (r['clean']['dD'], r['clean']['dCount']))
        check('REC', '%s phase 1 dCount' % tag, True, 'dCount=%s (N=%s)' % (p1['dCount'], n))
    for tag, n in (('CU2', 10), ('CU3', 100)):
        r = rows.get(tag, {}).get('conc')
        if not r:
            check('CLAIM', '%s printed' % tag, False, '')
            continue
        used, dd = num(r['used']), num(r['dD'])
        check('CLAIM', '%s used <= N' % tag, used <= n and num(r['maxUsedSeen']) <= n,
              'used=%s maxUsedSeen=%s N=%s' % (used, r['maxUsedSeen'], n))
        if used > n or num(r['maxUsedSeen']) > n:
            refuted.append('%s used>N' % tag)
        check('CLAIM', '%s dD <= N*BS + 1 MiB' % tag, dd <= n * BS + MIB, 'dD=%s cap=%s' % (dd, n * BS))
        if dd > n * BS + MIB:
            refuted.append('%s dD>cap' % tag)
        check('CLAIM', '%s no thread error' % tag, num(r['errors']) == 0, 'errors=%s' % r['errors'])
        check('REC', '%s used (U2 expected == 10; U3 expected <= 48)' % tag, True,
              'used=%s heapBytes=%s poolBytes=%s dD=%s' % (used, r['heapBytes'], r['poolBytes'], dd))
    r = rows.get('PC', {}).get('1')
    if r:
        ok = (num(r['used']) == 200 and num(r['N']) == 1000 and num(r['heldDirect']) == 200
              and num(r['heapBytes']) == 0 and abs(num(r['dD']) - 200 * BS) <= MIB)
        check('CLAIM', 'PC (cap 1000, demand 200): used == 200, 200 direct, heap 0, |dD-200*BS| <= 1 MiB', ok,
              'N=%s used=%s heldDirect=%s heapBytes=%s dD=%s' % (r['N'], r['used'], r['heldDirect'],
                                                                r['heapBytes'], r['dD']))
    else:
        check('CLAIM', 'PC printed', False, '')
    claim_fail = [n for k, n, ok in out if k == 'CLAIM' and not ok]
    if refuted:
        v = 'Refuted (B2g rows 2/3/6: %s)' % refuted
    elif claim_fail:
        v = 'Not confirmed (frozen claim band missed: %d)' % len(claim_fail)
    else:
        v = 'Confirmed - caps (B2g row 1%s)' % (
            '; A1 trace wrong for %s (row 5, recorded)' % trace_wrong if trace_wrong else '')
    print('SUMMARY claimChecks=%d claimFails=%d recFails=%d' % (
        len([1 for k, n, ok in out if k == 'CLAIM']), len(claim_fail),
        len([1 for k, n, ok in out if k == 'REC' and not ok])))
    print('VERDICT unit -> %s' % v)


# ------------------------------------------------------------------ cluster
def parse_reading(line):
    d = dict(KV.findall(line))
    d['epoch'] = num(line.split()[0]) if line.strip() else None
    return {k: num(v) if k != 'epoch' else v for k, v in d.items()}


def read_file(p):
    if not os.path.exists(p):
        return []
    return [parse_reading(l) for l in open(p) if re.match(r'^\d+ used=', l)]


def cluster(base):
    caps = {'C0': 0, 'C1': 64, 'C2': 512, 'C3': 1860, 'C4': 8192, 'C2x': 512, 'C4x': 8192}
    runs = {}
    for t in caps:
        d = os.path.join(base, t)
        fin = read_file(os.path.join(d, 'final-reading.txt'))
        if not fin:
            continue
        idle = read_file(os.path.join(d, 'idle-reading.txt'))
        samples = read_file(os.path.join(d, 'samples.txt'))
        lines = open(os.path.join(d, 'poolfull-log-lines.txt')).read().splitlines() \
            if os.path.exists(os.path.join(d, 'poolfull-log-lines.txt')) else []
        runs[t] = dict(final=fin[-1], idle=idle[-1] if idle else None, samples=samples, log=lines)
    for t in ('C0', 'C1', 'C2', 'C3', 'C4'):
        check('CLAIM', '%s run present' % t, t in runs, '')
    if 'C0' not in runs:
        print('VERDICT cluster -> Not confirmed (no C0)')
        return
    B = runs['C0']['final']['memUsed']
    print('INFO B (C0 final MemoryUsed) = %s' % B)
    refuted, trace = [], []
    for t, r in runs.items():
        f = r['final']
        total = f['total']
        ok = total == caps[t]
        check('REC', '%s TotalBufferCount == %d (A1 trace)' % (t, caps[t]), ok, 'total=%s' % total)
        if not ok:
            trace.append(t)
        valid = [s for s in r['samples'] if isinstance(s.get('used'), int) and isinstance(s.get('total'), int)]
        over = [s for s in valid + [f] if s['used'] > s['total']]
        umax = max([s['used'] for s in valid] + [f['used']])
        check('CLAIM', '%s used <= total at every sample and final' % t, not over,
              'samples=%d maxUsed=%s final used=%s total=%s' % (len(valid), umax, f['used'], total))
        if over:
            refuted.append('%s used>total' % t)
        mono = all(valid[i]['used'] <= valid[i + 1]['used'] for i in range(len(valid) - 1))
        check('REC', '%s used monotone over samples' % t, mono, '')
        dm = f['memUsed'] - B
        if t != 'C0':
            check('CLAIM', '%s final MemoryUsed - B <= total*BS + 16 MiB' % t, dm <= total * BS + 16 * MIB,
                  'dM=%s total*BS=%s' % (dm, total * BS))
            check('CLAIM', '%s |final MemoryUsed - B - used*BS| <= 16 MiB' % t, abs(dm - f['used'] * BS) <= 16 * MIB,
                  'dM=%s used*BS=%s diff=%s' % (dm, f['used'] * BS, dm - f['used'] * BS))
            if dm > total * BS + 16 * MIB and f['used'] <= total:
                refuted.append('%s dM>cap+16MiB (B3g row 3: repeat C0 first)' % t)
        if r['idle']:
            i = r['idle']
            check('REC', '%s within-run: dCount vs dUsed, dMem vs dUsed*BS' % t, True,
                  'dUsed=%s dCount=%s dMem=%s dUsed*BS=%s' % (f['used'] - i['used'], f['count'] - i['count'],
                                                              f['memUsed'] - i['memUsed'],
                                                              (f['used'] - i['used']) * BS))
        tot_alloc = (f['pool'] or 0) + (f['heap'] or 0)
        check('REC', '%s heap/pool allocation bytes' % t, True,
              'heap=%s pool=%s heapShare=%.3f' % (f['heap'], f['pool'], (f['heap'] / tot_alloc) if tot_alloc else 0))
        nlog = len(r['log'])
        capstr = [re.search(r'max capacity : (\d+)', l).group(1) for l in r['log'] if 'max capacity : ' in l]
        check('REC', '%s pool-full log lines' % t, True, 'n=%d values=%s' % (nlog, capstr))
        if nlog:
            check('CLAIM', '%s log line present => used == total == logged value' % t,
                  f['used'] == total and all(int(c) == total for c in capstr),
                  'used=%s total=%s logged=%s' % (f['used'], total, capstr))
    c0 = runs['C0']['final']
    check('CLAIM', 'C0 total == 0 and used == 0 (pool disabled)', c0['total'] == 0 and c0['used'] == 0,
          'total=%s used=%s' % (c0['total'], c0['used']))
    # binding / positive control; escalation runs replace C2/C4 for these checks (A7)
    c2 = 'C2x' if 'C2x' in runs else 'C2'
    c4 = 'C4x' if 'C4x' in runs else 'C4'
    binding_fail = []
    for t, cap in (('C1', 64), (c2, 512)):
        if t not in runs:
            continue
        f = runs[t]['final']
        ok = f['used'] == cap
        check('CLAIM', '%s binding: final used == %d' % (t, cap), ok, 'used=%s' % f['used'])
        okl = len(runs[t]['log']) >= 1
        check('CLAIM', '%s disallow evidence: pool-full log line present' % t, okl, 'n=%d' % len(runs[t]['log']))
        if not (ok and okl):
            binding_fail.append(t)
    if c4 in runs:
        f = runs[c4]['final']
        ok = 512 < f['used'] < 8192
        check('CLAIM', '%s positive control: 512 < final used < 8192' % c4, ok, 'used=%s' % f['used'])
        check('CLAIM', '%s no pool-full log line' % c4, len(runs[c4]['log']) == 0, 'n=%d' % len(runs[c4]['log']))
        if not ok:
            binding_fail.append(c4)
    if 'C3' in runs:
        f = runs['C3']['final']
        check('REC', 'C3 used vs min(D, 1860)', True,
              'used=%s D(%s)=%s' % (f['used'], c4, runs[c4]['final']['used'] if c4 in runs else None))
    claim_fail = [n for k, n, ok in out if k == 'CLAIM' and not ok]
    if refuted:
        v = 'Refuted (B3g rows 2/3: %s)' % refuted
    elif binding_fail:
        v = 'Not confirmed (B3g rows 5-7: %s)' % binding_fail
    elif claim_fail:
        v = 'Not confirmed (frozen claim band missed: %d)' % len(claim_fail)
    else:
        v = 'Confirmed - caps (B3g row 1%s)' % ('; A1 trace wrong for %s (row 4, recorded)' % trace if trace else '')
    print('SUMMARY claimChecks=%d claimFails=%d recFails=%d' % (
        len([1 for k, n, ok in out if k == 'CLAIM']), len(claim_fail),
        len([1 for k, n, ok in out if k == 'REC' and not ok])))
    print('VERDICT cluster -> %s' % v)


if __name__ == '__main__':
    {'unit': unit, 'cluster': cluster}[sys.argv[1]](sys.argv[2])
