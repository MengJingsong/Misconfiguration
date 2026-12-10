#!/usr/bin/env python3
"""Order 82 cluster-tier analysis (B3f/B3g as amended A6-A9, 2026-12-09). Frozen with the design.

Usage: analyze_cluster.py <cluster mode dir, e.g. .../cluster/run> [--instcheck]
Reads <dir>/out/: probe-*.txt (GET/LL/LLSUM lines), heap-{base,held}-L*.json, jmx-ipc-c{0,1}-L*.json,
rs-conf-*.txt, load.txt. Checks every frozen band, prints PASS/FAIL/NA per band and 'VERDICT cluster: <row>':
  Confirmed - caps   every band passes
  Refuted            a capped arm returns a response whose cell part is >= 2L (responseSize - 4096 per refused
                     action - 1 KiB >= 2L), or every arm shows one Multi RPC per get, or the held heap of a capped arm
                     is >= 50 % of the uncapped arm's (operand capped, actual usage not)
  Partial            anything else failing or missing
Recorded only (printed, no band): VmHWM, NMT, live Total delta, direct delta, GC logs.
"""
import glob
import json
import math
import os
import re
import sys

S = 1048607        # estimatedSerializedSizeOf of an r%04d cell with a 1,048,576 B value (B3c)
S_W = 1048608      # the same for a 'wide' cell (qualifier c%02d)
B_MAX = 1048614    # HFile data-block bytes per cell, upper end (A3: 8 + key 19 + value + tags 0|2 + mvcc 1..9)
PB_FIXED, PB_PER_ADMITTED, PB_PER_REFUSED = 1024, 64, 4096
MIB = 1 << 20
KV = re.compile(r'(\w+)=(-?[\w.\-]+)')

results = []


def band(name, ok, detail):
    st = 'NA' if ok is None else ('PASS' if ok else 'FAIL')
    results.append((name, st))
    print('%s %s: %s' % (st, name, detail))


def k_cell(L, n):
    return min(n, L // S + 1)


def k_blk_min(L, n):
    return min(n, L // (2 * B_MAX) + 1)


def cap(n):
    """ByteBufferOutputStream capacity after n cells of stride S from 16 KiB (A7): S * 2^ceil(log2 n)."""
    return S * (1 << max(0, math.ceil(math.log2(n))))


def read_probe(path):
    out = {'get': None, 'll': [], 'llsum': None, 'err': []}
    try:
        lines = open(path).read().splitlines()
    except OSError:
        return None
    for ln in lines:
        body = ln.split(' ', 1)[1] if ln.startswith('t=') and ' ' in ln else ln
        head = body.split(' ', 1)[0]
        d = dict(KV.findall(body))
        try:
            if head == 'GET':
                out['get'] = {k: (v if k == 'tag' else int(v)) for k, v in d.items()}
            elif head == 'LL':
                out['ll'].append({k: (v if k == 'tag' else int(v)) for k, v in d.items()})
            elif head == 'LLSUM':
                out['llsum'] = {k: (v if k == 'tag' else int(v)) for k, v in d.items()}
            elif head == 'GETERR':
                out['err'].append(body)
        except ValueError:
            print('NOTE malformed line ignored: %s' % ln[:120])
    return out


def jload(path):
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return None


def counter(path):
    j = jload(path)
    try:
        return int(j['beans'][0]['exceptions.multiResponseTooLarge'])
    except (TypeError, KeyError, IndexError, ValueError):
        return None


def main():
    args = sys.argv[1:]
    inst = '--instcheck' in args
    args = [a for a in args if a != '--instcheck']
    O = os.path.join(args[0], 'out')
    if inst:
        NBIG, NSMALL, REPS, ARMS, CONC_L, WIDE_L, ONLINE_L = 40, 20, 2, [2147483648, 4194304], 4194304, 4194304, 4194304
    else:
        NBIG, NSMALL, REPS = 600, 200, 5
        ARMS, CONC_L, WIDE_L, ONLINE_L = [2147483648, 104857600, 67108864, 16777216], 16777216, 16777216, 16777216
    load = open(os.path.join(O, 'load.txt')).read() if os.path.exists(os.path.join(O, 'load.txt')) else ''
    band('C-V load: %d rows, 1 region after major compaction' % NBIG,
         ('LOADED %d' % NBIG) in load and 'COMPACTED regions=1' in load, load.strip().replace('\n', ' | ')[:200])
    held = {}
    for L in ARMS:
        lab = 'L%d' % L
        unc = L >= NBIG * 2 * B_MAX  # neither clause binds
        conf = open(os.path.join(O, 'rs-conf-%s.txt' % lab)).read() if L != ARMS[0] else \
            (open(glob.glob(os.path.join(O, 'rs-conf-start-*.txt'))[0]).read() if glob.glob(os.path.join(O, 'rs-conf-start-*.txt')) else '')
        band('C-V %s RS /conf shows L' % lab, ('<value>%d</value>' % L) in conf, conf.strip().replace('\n', ' ')[:160])
        subs = [('hold-%s' % lab, NBIG, 1, 1), ('g%d-%s' % (NBIG, lab), NBIG, 1, REPS),
                ('g%d-%s' % (NSMALL, lab), NSMALL, 1, REPS)]
        if L == CONC_L:
            subs.append(('g%dc4-%s' % (NBIG, lab), NBIG, 4, REPS))
        exp_delta, total_ok = 0, True
        for tag, n, c, r in subs:
            p = read_probe(os.path.join(O, 'probe-%s.txt' % tag))
            if p is None or p['get'] is None or p['llsum'] is None:
                band('C-B1 RPCs %s' % tag, None, 'probe output missing')
                total_ok = False
                continue
            calls = c * r
            valid = p['get']['validCalls'] == calls and p['get']['badCalls'] == 0 and not p['err']
            band('C-V %s all results valid' % tag, valid, 'validCalls=%d badCalls=%d of %d'
                 % (p['get']['validCalls'], p['get']['badCalls'], calls))
            kc, kb = k_cell(L, n), k_blk_min(L, n)
            lo, hi = math.ceil(n / kc), math.ceil(n / kb)
            m = p['llsum']['multi']
            band('C-B1 RPCs %s' % tag, calls * lo <= m <= calls * hi and len(p['ll']) == m,
                 'Multi records=%d for %d get calls, range=[%d,%d] (k_cell=%d, k_blk=%d)'
                 % (m, calls, calls * lo, calls * hi, kc, kb))
            exp_delta += m - calls
            ok, worst = True, ''
            sizes = [x['responseSize'] for x in p['ll']]
            for x in p['ll']:
                ni = x['multiGets']
                if unc:
                    blo, bhi = ni * S, ni * S + PB_FIXED + PB_PER_ADMITTED * ni
                else:
                    blo, bhi = 0, L + S + PB_FIXED + PB_PER_REFUSED * ni
                if not (blo <= x['responseSize'] <= bhi):
                    ok, worst = False, 'record %d size %d not in [%d,%d]' % (x['i'], x['responseSize'], blo, bhi)
            if not unc and sizes:
                need = min(kc, kb) * S
                if max(sizes) < need:
                    ok, worst = False, 'max %d < %d (cap never reached)' % (max(sizes), need)
            band('C-B2 per-RPC responseSize %s' % tag, ok and bool(sizes),
                 'max=%s min=%s %s' % (max(sizes) if sizes else None, min(sizes) if sizes else None, worst))
        c0 = counter(os.path.join(O, 'jmx-ipc-c0-%s.json' % lab))
        c1 = counter(os.path.join(O, 'jmx-ipc-c1-%s.json' % lab))
        if c0 is None or c1 is None:
            band('C-B3 counter %s' % lab, None, 'counter read missing c0=%s c1=%s' % (c0, c1))
        else:
            band('C-B3 counter %s' % lab, total_ok and c1 - c0 == exp_delta,
                 'delta=%d expected (records - get calls)=%d' % (c1 - c0, exp_delta))
        hb = jload(os.path.join(O, 'heap-base-%s.json' % lab))
        hh = jload(os.path.join(O, 'heap-held-%s.json' % lab))
        try:
            d = hh['classes']['[B']['bytes'] - hb['classes']['[B']['bytes']
            dt = hh['live_bytes'] - hb['live_bytes']
        except (TypeError, KeyError):
            d = dt = None
        kc, kb = k_cell(L, NBIG), k_blk_min(L, NBIG)
        klo, khi = min(kc, kb), max(kc, kb)
        lo = cap(klo) - 2 * MIB
        hi = cap(khi) + 8 * MIB + 2 * PB_PER_REFUSED * (NBIG - klo)
        held[L] = d
        band('C-B4 held response heap [B delta %s' % lab, None if d is None else lo <= d <= hi,
             'delta=%s band=[%d,%d] (k in {%d,%d}); recorded: live Total delta=%s' % (d, lo, hi, klo, khi, dt))
    # W
    p = read_probe(os.path.join(O, 'probe-wide-L%d.txt' % WIDE_L))
    if p is None or p['llsum'] is None:
        band('C-B5 W', None, 'missing')
    else:
        x0 = p['ll'][0] if p['ll'] else None
        lo, hi = 64 * S_W, 64 * S_W + PB_FIXED + PB_PER_ADMITTED + PB_PER_REFUSED
        band('C-B5 W one-action overshoot', p['llsum']['multi'] == 2 and x0 is not None and lo <= x0['responseSize'] <= hi
             and p['get'] is not None and p['get']['validCalls'] == 1,
             'records=%d first responseSize=%s in [%d,%d]' % (p['llsum']['multi'], x0 and x0['responseSize'], lo, hi))
    # online
    pre = read_probe(os.path.join(O, 'probe-online-pre.txt'))
    post = read_probe(os.path.join(O, 'probe-online-post.txt'))
    kc, kb = k_cell(ONLINE_L, NBIG), k_blk_min(ONLINE_L, NBIG)
    lo, hi = math.ceil(NBIG / kc), math.ceil(NBIG / kb)
    pc = open(os.path.join(O, 'rs-conf-online-post.txt')).read() if os.path.exists(os.path.join(O, 'rs-conf-online-post.txt')) else ''
    if pre is None or post is None or pre['llsum'] is None or post['llsum'] is None:
        band('C-B6 online update_config', None, 'missing')
    else:
        band('C-B6 online update_config', pre['llsum']['multi'] == 1 and lo <= post['llsum']['multi'] <= hi
             and ('<value>%d</value>' % ONLINE_L) in pc,
             'pre=%d (expect 1) post=%d range=[%d,%d] conf=%s' % (pre['llsum']['multi'], post['llsum']['multi'], lo,
                                                               hi, pc.strip()[:100]))
    # refutation rows (B3g)
    refuted = []
    for f in glob.glob(os.path.join(O, 'probe-*.txt')):
        tag = os.path.basename(f)[6:-4]
        m = re.search(r'L(\d+)$', tag)
        if not m or tag.startswith(('warm', 'wide', 'online')):
            continue
        L = int(m.group(1))
        p = read_probe(f)
        if p is None:
            continue
        for x in p['ll']:
            cellpart = x['responseSize'] - PB_FIXED - PB_PER_REFUSED * x['multiGets']
            if L < NBIG * S and cellpart >= 2 * L:
                refuted.append('%s record %d cell part >= 2L' % (tag, x['i']))
    capped = [L for L in ARMS if L < NBIG * S]
    ones = []
    for L in capped:
        p = read_probe(os.path.join(O, 'probe-g%d-L%d.txt' % (NBIG, L)))
        ones.append(p is not None and p['llsum'] is not None and p['llsum']['multi'] == REPS)
    if capped and all(ones):
        refuted.append('every capped arm shows one Multi RPC per get')
    if held.get(ARMS[0]) and all(held.get(L) is not None and held[L] >= 0.5 * held[ARMS[0]] for L in capped):
        refuted.append('held heap of every capped arm >= 50% of uncapped')
    fails = [nm for nm, st in results if st != 'PASS']
    if refuted:
        print('VERDICT cluster: Refuted (%s)' % '; '.join(refuted[:5]))
    elif not fails:
        print('VERDICT cluster: Confirmed - caps')
    else:
        print('VERDICT cluster: Partial (bands not passing: %s)' % ', '.join(fails))


if __name__ == '__main__':
    main()
