#!/usr/bin/env python3
"""Frozen unit-tier analysis for order 64 (B2f/B2g as amended, A3-A4).

usage: analyze_unit.py <dir> <instcheck|run1>
<dir> holds <tag>.out (probe stdout) and <tag>-{base0,base,held,closed}.json (measure-lib live-heap) per fill run.
Every expectation is computed from the run's own START parameters by the source formulas of B2c:
  fill: k = floor((C-4)/len), chunks = ceil(n/k), sumCapacity = chunks*C, sumOffset = n*len + 4*chunks
  loop: 4+L <= C -> COPIED, 1 chunk; L > maxAlloc -> NULL_BYPASS, 0 chunks; else OutOfMemoryError with
        mappedAtEnd >= 0.6 * 512 MiB / C and SAMPLE 'mapped' non-decreasing over >= 2 samples.
Prints one BAND line per band (PASS / FAIL / NA), then VERDICT and EFFECT lines.
"""
import json, math, os, re, sys

KIB, MIB = 1024, 1024 * 1024
OC = 'org.apache.hadoop.hbase.regionserver.OnheapChunk'
REQ = {
    'run1': {'F1': 'fill', 'F2': 'fill', 'F3': 'fill', 'F4': 'fill', 'P1': 'fill', 'P2': 'fill', 'P3': 'fill',
             'L65532': 'loop', 'L65533': 'loop', 'L65534': 'loop', 'L65536': 'loop', 'L65537': 'loop', 'LCTL': 'loop'},
    'instcheck': {'IF1': 'fill', 'IP1': 'fill', 'IL0': 'loop', 'IL1': 'loop', 'IL2': 'loop'},
}
bands = []  # (id, status, value, expected, group)


def band(bid, ok, value, expected, group):
    st = 'NA' if ok is None else ('PASS' if ok else 'FAIL')
    bands.append((bid, st, value, expected, group))


def kv(line):
    return dict(m.groups() for m in re.finditer(r'(\w+)=(\S+)', line))


def parse_out(path):
    """Only lines that START with the probe's own keywords count (an echoed line elsewhere is ignored)."""
    res = {'start': None, 'result': None, 'afterclose': None, 'samples': [], 'end': False}
    if not os.path.exists(path):
        return None
    for line in open(path, errors='replace'):
        line = line.rstrip('\n')
        if line.startswith('START '):
            res['start'] = kv(line)
        elif line.startswith('RESULT '):
            res['result'] = kv(line)
        elif line.startswith('AFTERCLOSE '):
            res['afterclose'] = kv(line)
        elif line.startswith('SAMPLE '):
            res['samples'].append(kv(line))
        elif line.startswith('END '):
            res['end'] = True
    return res


def live(d, tag, label):
    p = os.path.join(d, '%s-%s.json' % (tag, label))
    try:
        j = json.load(open(p))
        return int(j['live_bytes']), int(j['classes'][OC]['instances'])
    except Exception:
        return None


def num(x):
    try:
        return int(x)
    except Exception:
        return None


def main():
    d, mode = sys.argv[1], sys.argv[2]
    req = REQ[mode]
    fills, loops = {}, {}
    for tag, kind in req.items():
        o = parse_out(os.path.join(d, tag + '.out'))
        if o is None or o['start'] is None or o['result'] is None:
            band(tag + '.present', None, 'missing/malformed', 'START and RESULT lines', 'validity')
            continue
        band(tag + '.present', True, 'ok', 'START and RESULT lines', 'validity')
        s, r = o['start'], o['result']
        C, MA, L, n = num(s.get('C')), num(s.get('maxAlloc')), num(s.get('len')), num(s.get('n'))
        if kind == 'fill':
            k = (C - 4) // L
            ch = -(-n // k)
            cap, off = ch * C, n * L + 4 * ch
            grp = 'pos' if n == 1 else ('sens' if tag in ('F4',) else 'fill')
            for key, exp in (('copied', n), ('chunks', ch), ('mapped', ch), ('sumCapacity', cap),
                             ('sumOffset', off), ('overruns', 0)):
                v = num(r.get(key))
                band('%s.%s' % (tag, key), None if v is None else v == exp, v, exp, grp)
            v = num(r.get('sumCapacity'))
            if n > 1 and v is not None:
                band(tag + '.sumCapacity/dataBytes', 1.00 <= v / (n * L) <= 1.03, round(v / (n * L), 4), '[1.00,1.03]', grp)
            b, h, c = live(d, tag, 'base'), live(d, tag, 'held'), live(d, tag, 'closed')
            if b and h:
                dt, dc = h[0] - b[0], h[1] - b[1]
                lo, hi = cap - 16 * KIB, cap + 512 * ch + 64 * KIB
                band(tag + '.dLive(held-base)', lo <= dt <= hi, dt, '[%d,%d]' % (lo, hi), grp)
                band(tag + '.dOnheapChunk(held-base)', dc == ch, dc, ch, grp)
            else:
                band(tag + '.dLive(held-base)', None, 'NA', 'live-heap base/held', grp)
                band(tag + '.dOnheapChunk(held-base)', None, 'NA', 'live-heap base/held', grp)
            ac = o['afterclose']
            band(tag + '.mappedAfterClose', None if ac is None else num(ac.get('mapped')) == 0,
                 None if ac is None else ac.get('mapped'), 0, 'release')
            if b and c:
                dt, dc = c[0] - b[0], c[1] - b[1]
                lo, hi = C - 16 * KIB, C + 64 * KIB + 64 * ch
                band(tag + '.dLive(closed-base)', lo <= dt <= hi, dt, '[%d,%d]' % (lo, hi), 'release')
                band(tag + '.dOnheapChunk(closed-base)', dc == 1, dc, 1, 'release')
            else:
                band(tag + '.dLive(closed-base)', None, 'NA', 'live-heap base/closed', 'release')
                band(tag + '.dOnheapChunk(closed-base)', None, 'NA', 'live-heap base/closed', 'release')
            fills[tag] = {'C': C, 'n': n, 'cap': num(r.get('sumCapacity')), 'copied': num(r.get('copied')),
                          'dt': (h[0] - b[0]) if (b and h) else None}
        else:
            out, m = r.get('outcome'), num(r.get('mappedAtEnd'))
            if 4 + L <= C:
                exp_o, grp = 'COPIED', 'fits'
                band(tag + '.outcome', out == exp_o, out, exp_o, grp)
                band(tag + '.mappedAtEnd', m == 1, m, 1, grp)
            elif L > MA:
                exp_o, grp = 'NULL_BYPASS', 'bypass'
                band(tag + '.outcome', out == exp_o, out, exp_o, grp)
                band(tag + '.mappedAtEnd', m == 0, m, 0, grp)
            else:
                exp_o, grp = 'java.lang.OutOfMemoryError', 'loop'
                need = math.ceil(0.6 * 512 * MIB / C)
                band(tag + '.outcome', out == exp_o, out, exp_o, grp)
                band(tag + '.mappedAtEnd', None if m is None else m >= need, m, '>=%d' % need, grp)
                ms = [num(x.get('mapped')) for x in o['samples']]
                ms = [x for x in ms if x is not None]
                mono = len(ms) >= 2 and all(a <= b for a, b in zip(ms, ms[1:])) and ms[-1] > ms[0]
                band(tag + '.samplesRising', mono, '%d samples %s..%s' % (len(ms), ms[0] if ms else '-', ms[-1] if ms else '-'),
                     '>=2 samples, non-decreasing, last>first', grp)
            loops[tag] = {'outcome': out, 'mapped': m, 'grp': grp}
    # cross-run bands (run 1 only)
    if mode == 'run1':
        caps = [fills[t]['cap'] for t in ('F1', 'F2', 'F3') if t in fills and fills[t]['cap']]
        if len(caps) == 3:
            band('X.sumCapacity max/min over C', max(caps) / min(caps) <= 1.05, round(max(caps) / min(caps), 4), '<=1.05 (128 if it followed C)', 'fill')
        else:
            band('X.sumCapacity max/min over C', None, 'NA', '3 fill runs', 'fill')
        dts = [fills[t]['dt'] for t in ('F1', 'F3') if t in fills and fills[t]['dt']]
        if len(dts) == 2:
            band('X.dLive F3/F1', dts[1] / dts[0] <= 1.1, round(dts[1] / dts[0], 4), '<=1.1', 'fill')
        else:
            band('X.dLive F3/F1', None, 'NA', 'F1,F3 live-heap', 'fill')
        if 'F4' in fills and 'F2' in fills and fills['F4']['cap'] and fills['F2']['cap']:
            q = fills['F4']['cap'] / fills['F2']['cap']
            band('X.sumCapacity F4/F2', 0.24 <= q <= 0.26, round(q, 4), '[0.24,0.26]', 'sens')
        else:
            band('X.sumCapacity F4/F2', None, 'NA', 'F2,F4', 'sens')
        pd = [fills[t]['dt'] for t in ('P1', 'P3') if t in fills and fills[t]['dt']]
        if len(pd) == 2:
            band('X.dLive P3/P1 (positive control)', pd[1] / pd[0] >= 100, round(pd[1] / pd[0], 2), '>=100 (128 = C ratio)', 'pos')
        else:
            band('X.dLive P3/P1 (positive control)', None, 'NA', 'P1,P3 live-heap', 'pos')

    for bid, st, v, e, g in bands:
        print('BAND %-34s %-4s value=%s expected=%s group=%s' % (bid, st, v, e, g))
    npass = sum(1 for b in bands if b[1] == 'PASS')
    nfail = sum(1 for b in bands if b[1] == 'FAIL')
    nna = sum(1 for b in bands if b[1] == 'NA')
    print('SUMMARY pass=%d fail=%d na=%d' % (npass, nfail, nna))

    # B2g rows, refutation first
    ft = [t for t in fills if fills[t]['n'] > 1 and t != 'F4']
    ref1 = any(fills[t]['copied'] is not None and fills[t]['copied'] < fills[t]['n'] for t in ft) or \
        any(fills[t]['cap'] is not None and fills[t]['cap'] <= fills[t]['C'] for t in ft)
    if mode == 'run1':
        caps = [fills[t]['cap'] for t in ('F1', 'F2', 'F3') if t in fills and fills[t]['cap']]
        if len(caps) == 3 and max(caps) / min(caps) > 2:
            ref1 = True
    ref2 = any(v['grp'] == 'loop' and v['outcome'] in ('COPIED', 'NULL_BYPASS') for v in loops.values())
    overrun = any(b[0].endswith('.overruns') and b[1] == 'FAIL' for b in bands)
    stuck = any(v['outcome'] == 'STILL_LOOPING_30s' for v in loops.values())
    ctl_fail = any(b[1] != 'PASS' for b in bands if b[4] in ('sens', 'pos', 'release'))
    if ref1 or ref2:
        print('VERDICT Refuted (%s)' % ', '.join(x for x, f in (('part 1: usage follows/stops at C', ref1), ('part 2: edge path bounded', ref2)) if f))
        print('EFFECT %s' % ('caps' if ref1 else 'does not cap'))
    elif nna or stuck:
        print('VERDICT Not confirmed (missing/NA reading or worker stuck)')
        print('EFFECT undetermined')
    elif ctl_fail:
        print('VERDICT Not confirmed (a control did not move as predicted)')
        print('EFFECT undetermined')
    elif nfail:
        print('VERDICT Partial (%d band(s) missed outside the refutation rows%s)' % (nfail, '; check overrun' if overrun else ''))
        print('EFFECT undetermined')
    else:
        print('VERDICT Confirmed')
        print('EFFECT does not cap')


if __name__ == '__main__':
    main()
