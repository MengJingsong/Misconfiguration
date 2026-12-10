#!/usr/bin/env python3
"""Order 75 cluster-tier analyzer (frozen bands B5, cluster part). Usage: analyze_cluster.py <phase dir>
<phase dir> = $R/cluster/<phase>, one subfolder per arm (m2 m4 m8 pc ns), each written by cluster-run.sh.
ARMS (env) overrides the arm list for the pre-freeze end-to-end check (default: the frozen five arms).
Prints one line per band and a VERDICT line."""
import json
import os
import re
import sys

MB = 1024 * 1024
ARM_SPEC = {'m2': (2, 8 * MB, True), 'm4': (4, 8 * MB, True), 'm8': (8, 8 * MB, True), 'pc': (4, 4 * MB, True),
            'ns': (2, 8 * MB, False)}
ARMS = os.environ.get('ARMS', 'm2,m4,m8,pc,ns').split(',')


def human(size):
    for shift, unit in ((40, 'T'), (30, 'G'), (20, 'M'), (10, 'K')):
        if size >= (1 << shift):
            return '%.1f %s' % (size / float(1 << shift), unit)
    return '%.0f' % size


def rd(p):
    try:
        return open(p, errors='replace').read()
    except OSError:
        return None


def live(p):
    t = rd(p)
    if not t:
        return None
    try:
        v = json.loads(t).get('live_bytes')
        return int(v) if v is not None else None
    except ValueError:
        return None


def arm_data(d):
    w = rd(os.path.join(d, 'shell-writer.out')) or ''
    x = {}
    x['start'] = re.search(r'^START table=blk epoch=([\d.]+)', w, re.M)
    fb = re.search(r'^FIRSTBUSY epoch=([\d.]+) t=([\d.]+) ok=(\d+) (Over memstore limit=[^,\n]*)', w, re.M)
    x['fb'] = fb
    r = re.search(r'^RESULT ok=(\d+) busy=(\d+) other=(\d+)', w, re.M)
    x['result'] = tuple(int(v) for v in r.groups()) if r else None
    s = rd(os.path.join(d, 'readings', 'storefiles-after-seed.txt')) or ''
    m = re.search(r'^FILES blk store files after seeding: (\d+)', s, re.M)
    x['seedfiles'] = int(m.group(1)) if m else None
    c = rd(os.path.join(d, 'readings', 'rs-key-counts.txt')) or ''
    x['counts'] = {k: int(v) for k, v in re.findall(r'^([A-Za-z ]+): (\d+)$', c, re.M)}
    j = rd(os.path.join(d, 'readings', 'jmx-regions-plateau.json')) or ''
    m = re.search(r'"(?:Namespace_default_)?table_blk_region_([0-9a-f]+)_metric_memStoreHeapSize"\s*:\s*(-?\d+)', j)
    x['enc'] = m.group(1) if m else None
    x['region_heap'] = int(m.group(2)) if m else None
    x['base2'] = live(os.path.join(d, 'readings', 'heap-base2.json'))
    x['p1'] = live(os.path.join(d, 'readings', 'heap-p1.json'))
    x['p2'] = live(os.path.join(d, 'readings', 'heap-p2.json'))
    kl = rd(os.path.join(d, 'readings', 'rs-key-lines.txt')) or ''
    x['blk_flushes_big'] = 0
    if x['enc']:
        for line in kl.splitlines():
            m = re.search(r'Finished flush of dataSize ~[^/]*/(\d+),.* for ' + x['enc'], line)
            if m and int(m.group(1)) > MB and 'RS_CLOSE_REGION' not in line:
                x['blk_flushes_big'] += 1
    return x


def main(pd):
    res, refute, invalid = [], [], []
    data = {}
    for a in ARMS:
        mult, fs, stall = ARM_SPEC[a]
        B = mult * fs
        x = arm_data(os.path.join(pd, a))
        data[a] = (B, x)
        if not stall:
            continue
        valid = x['start'] is not None and x['seedfiles'] == 2 and x['counts'].get('too many store files', 0) >= 1 \
            and x['region_heap'] is not None and x['base2'] is not None and x['p2'] is not None \
            and x['counts'].get('Blocking updates', -1) == 0 and x['result'] is not None
        res.append(('C0 %s validity' % a, valid and x['fb'] is not None,
                    'start=%s FIRSTBUSY=%s seedfiles=%s counts=%s region_heap=%s base2=%s p2=%s result=%s' % (
                        x['start'] is not None, x['fb'] is not None, x['seedfiles'], x['counts'], x['region_heap'],
                        x['base2'], x['p2'], x['result'])))
        if not valid:
            invalid.append('%s readings missing or stall/global-limit condition not met' % a)
            continue
        if x['fb'] is None:
            if x['region_heap'] > B + 2048:
                refute.append('%s: region memstore %d above B with no rejection' % (a, x['region_heap']))
            else:
                invalid.append('%s: limit never reached (no FIRSTBUSY)' % a)
            continue
        msg = x['fb'].group(4)
        okm = msg == 'Over memstore limit=%s' % human(B)
        res.append(('C1 %s message' % a, okm, '%r expected %r' % (msg, 'Over memstore limit=%s' % human(B))))
        if not okm:
            refute.append('%s: message limit not F x m' % a)
        rh = x['region_heap']
        res.append(('C2 %s plateau region memStoreHeapSize' % a, B < rh <= B + 2048,
                    '%d (B=%d, over=%d, band (B, B+2048])' % (rh, B, rh - B)))
        if rh > B + 2048:
            refute.append('%s: region memstore above B + 2 KiB' % a)
        okfb = int(x['fb'].group(3))
        ok3 = x['result'][0] == okfb and x['result'][1] >= 10
        res.append(('C3 %s no write accepted after the cap' % a, ok3,
                    'ok at FIRSTBUSY=%d ok at end=%d busy=%d other=%d' % (okfb, x['result'][0], x['result'][1],
                                                                          x['result'][2])))
        if x['result'][0] > okfb:
            refute.append('%s: writes accepted after the first rejection' % a)
        dh = x['p2'] - x['base2']
        lo, hi = 0.95 * B - 7 * MB, 1.02 * B + 5 * MB
        res.append(('C4 %s live-heap delta' % a, lo <= dh <= hi,
                    'p2-base2=%d (%.2f MiB), band [%.2f, %.2f] MiB; p1-base2=%s' % (
                        dh, dh / MB, lo / MB, hi / MB, (x['p1'] - x['base2']) if x['p1'] else 'NA')))
    # cross-arm
    st = [a for a in ('m2', 'm4', 'm8') if a in data and data[a][1]['p2'] and data[a][1]['base2']]
    if len(st) == 3 and not invalid:
        pts = [(data[a][0] / float(MB), (data[a][1]['p2'] - data[a][1]['base2']) / float(MB)) for a in st]
        n = len(pts)
        mx = sum(p[0] for p in pts) / n
        my = sum(p[1] for p in pts) / n
        slope = sum((p[0] - mx) * (p[1] - my) for p in pts) / sum((p[0] - mx) ** 2 for p in pts)
        d82 = pts[2][1] - pts[0][1]
        res.append(('X1 dose-response of live heap', 0.85 <= slope <= 1.2 and 40 <= d82 <= 56,
                    'slope=%.3f (band 0.85-1.2), delta(m8)-delta(m2)=%.2f MiB (band 40-56)' % (slope, d82)))
        if slope < 0.5:
            refute.append('live heap does not follow B (slope %.3f)' % slope)
        rhs = [data[a][1]['region_heap'] for a in st]
        if None not in rhs and not (rhs[0] < rhs[1] < rhs[2]):
            refute.append('plateau does not move with m')
    if 'pc' in data and 'm2' in data and data['pc'][1]['p2'] and data['m2'][1]['p2'] and not invalid:
        dpc = data['pc'][1]['p2'] - data['pc'][1]['base2']
        dm2 = data['m2'][1]['p2'] - data['m2'][1]['base2']
        res.append(('X2 product control vs m2 live heap', abs(dpc - dm2) <= 4 * MB,
                    'delta pc=%.2f MiB m2=%.2f MiB diff=%.2f (band +-4)' % (dpc / MB, dm2 / MB, (dpc - dm2) / MB)))
    if 'ns' in data:
        B, x = data['ns']
        nsvalid = x['start'] is not None and x['result'] is not None and x['region_heap'] is not None
        if not nsvalid:
            invalid.append('ns readings missing')
            res.append(('N0 ns validity', False, 'start=%s result=%s region_heap=%s' % (
                x['start'] is not None, x['result'], x['region_heap'])))
        else:
            busy = x['result'][1]
            tb = x['counts'].get('Region is too busy', -1)
            okn = busy == 0 and x['fb'] is None and tb == 0
            res.append(('N1 ns never blocks', okn, 'busy=%d FIRSTBUSY=%s too-busy WARN=%d ok=%d' % (
                busy, x['fb'] is not None, tb, x['result'][0])))
            if not okn:
                invalid.append('no-stall control blocked')
            res.append(('N2 ns region memStoreHeapSize <= 10 MiB', x['region_heap'] <= 10 * MB,
                        '%d (%.2f MiB)' % (x['region_heap'], x['region_heap'] / float(MB))))
            res.append(('N3 ns flushes keep up (>= 3 blk flushes > 1 MB)', x['blk_flushes_big'] >= 3,
                        'blk flushes > 1 MB: %d' % x['blk_flushes_big']))
            if x['p2'] and x['base2']:
                print('recorded only: ns live-heap delta p2-base2 = %.2f MiB' % ((x['p2'] - x['base2']) / float(MB)))
    for b, ok, t in res:
        print('%s: %s  %s' % (b, 'PASS' if ok else 'FAIL', t))
    if invalid:
        print('VERDICT: Not confirmed (%s)' % '; '.join(invalid))
        return
    if refute:
        print('VERDICT: Refuted (%s)' % '; '.join(refute))
        return
    failed = [b for b, ok, _ in res if not ok]
    if not failed:
        print('VERDICT: Confirmed — caps')
    else:
        print('VERDICT: Partial (failed: %s)' % ', '.join(failed))


if __name__ == '__main__':
    main(sys.argv[1])
