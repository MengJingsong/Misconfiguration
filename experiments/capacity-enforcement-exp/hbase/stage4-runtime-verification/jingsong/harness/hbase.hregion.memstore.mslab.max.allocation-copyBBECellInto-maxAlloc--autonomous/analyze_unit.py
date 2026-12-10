#!/usr/bin/env python3
"""Frozen unit-tier analysis (B2f/B2g as amended, A2-A3) for
hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous (queue order 80).

usage: analyze_unit.py <dir with <tag>.out and <tag>-{base,held,flushed}.json> <run1|instcheck>

Reads only lines that START with 'RESULT ' / 'AFTERFLUSH ' (an echoed or indented line is ignored) and the
measure-lib live-heap JSON files (live_bytes = histogram Total after full GC). Every band is CORE (needed by the
claim) or SIDE (a missed SIDE band makes the tier Partial). Prints one line per band and a final VERDICT line.
"""
import json
import math
import os
import re
import sys

S = 102432                      # serialized cell size (B2c)
CHUNK_ARR = 2097152 + 16        # byte[2 MiB] incl. 16-B array header (OnheapChunk -> ByteBuffer.allocate)
CELLS_PER_CHUNK = 20            # floor((2,097,152 - 4) / 102,432)
BYPASS_ARR = 102432 + 16        # byte[S] incl. header (ByteBufferKeyValue.deepClone)
ALLOW_LO, ALLOW_HI = 524288, 1048576   # -512 KiB / +1 MiB: histogram resolution + per-cell objects (A3)
AFTERFLUSH_MAX = 5 * 1048576
RATIO_LO, RATIO_HI = 0.93, 1.02
MIB = 1048576

SPECS = {
    'run1': [  # tag, role, knob, N, flush
        ('K262144', 'MSLAB', '262144', 1000, 0), ('K102432', 'MSLAB', '102432', 1000, 0),
        ('K102431', 'BYPASS', '102431', 1000, 0), ('K4096', 'BYPASS', '4096', 1000, 0),
        ('KOFF', 'OFF', 'off', 1000, 0), ('K4194304', 'IAE', '4194304', 1000, 0),
        ('N500', 'NSWEEP', '262144', 500, 0), ('N2000', 'NSWEEP', '262144', 2000, 0),
        ('PC', 'PC', '4096', 1000, 33554432),
        ('R262144', 'REPEAT', '262144', 1000, 0), ('R102432', 'REPEAT', '102432', 1000, 0),
        ('R102431', 'REPEAT', '102431', 1000, 0), ('R4096', 'REPEAT', '4096', 1000, 0),
        ('ROFF', 'REPEAT', 'off', 1000, 0)],
    'instcheck': [
        ('IK262144', 'MSLAB', '262144', 300, 0), ('IK4096', 'BYPASS', '4096', 300, 0),
        ('IKOFF', 'OFF', 'off', 300, 0), ('IPC', 'PC', '4096', 400, 10485760),
        ('IK4194304', 'IAE', '4194304', 300, 0)],
}
REF = {'run1': 'K262144', 'instcheck': 'IK262144'}

KV = re.compile(r'(\w+)=(\S+)')


def parse_out(d, tag):
    p = os.path.join(d, tag + '.out')
    res, aft = None, None
    if not os.path.exists(p):
        return None, None
    for line in open(p, errors='replace'):
        if line.startswith('RESULT '):
            res = dict(KV.findall(line))
        elif line.startswith('AFTERFLUSH '):
            aft = dict(KV.findall(line))
    return res, aft


def live(d, tag, label):
    p = os.path.join(d, '%s-%s.json' % (tag, label))
    try:
        j = json.load(open(p))
        v = j.get('live_bytes')
        return int(v) if v is not None else None
    except Exception:
        return None


def num(res, k):
    try:
        return int(res[k])
    except Exception:
        return None


def main():
    d, mode = sys.argv[1], sys.argv[2]
    spec = SPECS[mode]
    rows = []   # (kind, name, value, band, ok)  ok: True/False/None(NA)

    def band(kind, name, value, lo, hi, text=None):
        ok = None if value is None else (lo <= value <= hi)
        rows.append((kind, name, value, text or '[%s, %s]' % (lo, hi), ok))
        return ok

    def eq(kind, name, value, want):
        ok = None if value is None else (value == want)
        rows.append((kind, name, value, '== %s' % want, ok))
        return ok

    A = {}
    for tag, role, knob, n, fl in spec:
        res, aft = parse_out(d, tag)
        b, h, f = live(d, tag, 'base'), live(d, tag, 'held'), live(d, tag, 'flushed')
        A[tag] = dict(role=role, knob=knob, n=n, fl=fl, res=res, aft=aft,
                      dheld=(h - b) if (b is not None and h is not None) else None,
                      dflush=(f - b) if (b is not None and f is not None) else None)

    invalid = False
    for tag, a in A.items():
        role, n, res = a['role'], a['n'], a['res']
        if role == 'IAE':
            txt = None if res is None else '%s root=%s msg=%s' % (res.get('construct'), res.get('root'), res.get('rootMsg'))
            rows.append(('RECORDED', '%s construct (knob > chunksize)' % tag, txt, 'recorded only', True))
            continue
        if res is None:
            rows.append(('CORE', '%s RESULT line' % tag, None, 'present', None))
            continue
        chunks = math.ceil(n / CELLS_PER_CHUNK)
        if role == 'REPEAT':
            base = A.get(tag.replace('R', 'K', 1))
            r = None
            if base and base['dheld'] and a['dheld'] is not None:
                r = round(a['dheld'] / base['dheld'], 5)
            rows.append(('RECORDED', '%s dHeld / first sweep' % tag, r, 'recorded only', True))
            rows.append(('RECORDED', '%s labChunks' % tag, num(res, 'labChunks'), 'recorded only', True))
            continue
        # data size and refusals: CORE (B2g row 2 refutes)
        eq('CORE-REFUTE', '%s dataSize' % tag, num(res, 'dataSize'), n * S)
        eq('CORE-REFUTE', '%s rejected' % tag, num(res, 'rejected'), 0)
        eq('SIDE', '%s S (serialized size)' % tag, num(res, 'S'), S)
        if role in ('MSLAB', 'NSWEEP'):
            lc = num(res, 'labChunks')
            ok = eq('CORE-VALID', '%s labChunks' % tag, lc, chunks)
            if tag == REF[mode] and lc == 0:
                invalid = True
            eq('SIDE', '%s mappedDelta' % tag, num(res, 'mappedDelta'), chunks)
            p = chunks * CHUNK_ARR
            band('SIDE', '%s dHeld (pred %d)' % (tag, p), a['dheld'], p - ALLOW_LO, p + ALLOW_HI)
        elif role in ('BYPASS', 'OFF', 'PC'):
            want = -1 if role == 'OFF' else 0
            eq('CORE-FIRED' if role == 'BYPASS' else 'SIDE', '%s labChunks' % tag, num(res, 'labChunks'), want)
            eq('SIDE', '%s mappedDelta' % tag, num(res, 'mappedDelta'), 0)
            if role != 'PC':
                p = n * BYPASS_ARR
                band('SIDE', '%s dHeld (pred %d)' % (tag, p), a['dheld'], p - ALLOW_LO, p + ALLOW_HI)
        if role == 'PC':
            fls = num(res, 'flushes')
            band('CORE-PC', '%s emulated flushes' % tag, fls, 2, 4)
            band('CORE-PC', '%s dHeld <= flush + 1 MiB' % tag, a['dheld'], -ALLOW_LO, a['fl'] + MIB)
        band('CORE-PC', '%s dAfterFlush <= 5 MiB' % tag, a['dflush'], -ALLOW_LO, AFTERFLUSH_MAX)

    # heap accounting equal across the N-equal arms (SIDE, +-1 %)
    ref = A[REF[mode]]
    rh = num(ref['res'], 'heapSizeAcct') if ref['res'] else None
    for tag, a in A.items():
        if a['role'] in ('MSLAB', 'BYPASS', 'OFF') and tag != REF[mode]:
            v = num(a['res'], 'heapSizeAcct') if a['res'] else None
            r = None if (v is None or not rh) else round(v / rh, 5)
            band('SIDE', '%s heapSizeAcct / %s' % (tag, REF[mode]), r, 0.99, 1.01)

    # route ratio bypass/MSLAB (CORE): every bypass/off arm against every MSLAB arm
    ms = [t for t, a in A.items() if a['role'] == 'MSLAB']
    bp = [t for t, a in A.items() if a['role'] in ('BYPASS', 'OFF')]
    ratios = []
    for b in bp:
        for m in ms:
            r = None
            if A[b]['dheld'] is not None and A[m]['dheld']:
                r = round(A[b]['dheld'] / A[m]['dheld'], 5)
            ratios.append(r)
            band('CORE-RATIO', 'ratio dHeld %s / %s' % (b, m), r, RATIO_LO, RATIO_HI)

    # N sweep (CORE positive control: the instrument resolves usage that follows the data)
    if mode == 'run1':
        k = A['K262144']['dheld']
        for tag, f in (('N500', 0.5), ('N2000', 2.0)):
            v = A[tag]['dheld']
            r = None if (v is None or not k) else round(v / k, 5)
            band('CORE-PC', 'N sweep %s dHeld / K262144' % tag, r, f * 0.95, f * 1.05)

    for kind, name, value, b, ok in rows:
        st = 'NA' if ok is None else ('PASS' if ok else 'FAIL')
        if kind == 'RECORDED':
            st = 'REC'
        print('%-4s %-11s %-48s value=%s band=%s' % (st, kind, name, value, b))

    def failed(prefix):
        return [r for r in rows if r[0].startswith(prefix) and r[4] is False]
    na = [r for r in rows if r[0].startswith('CORE') and r[4] is None]
    lows = [r for r in ratios if r is not None and r < RATIO_LO]
    highs = [r for r in ratios if r is not None and r > RATIO_HI]
    if invalid:
        v = 'Invalid run (B2g: labChunks 0 at 262144)'
    elif failed('CORE-REFUTE') or lows:
        v = 'Refuted (B2g rows 2/3: data not stored, writes refused, or bypass heap < 0.93 x MSLAB heap)'
    elif failed('CORE-VALID') or failed('CORE-FIRED') or failed('CORE-PC') or na:
        v = 'Not confirmed (B2g row 5: check never fired, control did not move, or a core reading missing)'
    elif highs or failed('SIDE'):
        v = 'Partial (a side band or the upper ratio bound missed; core bands hold)'
    else:
        v = 'Confirmed (B2g rows 1 and 4: flat across maxAlloc, route 50 -> 0 chunks, controls move)'
    n_pass = sum(1 for r in rows if r[4] is True and r[0] != 'RECORDED')
    n_fail = sum(1 for r in rows if r[4] is False)
    n_na = sum(1 for r in rows if r[4] is None)
    print('SUMMARY pass=%d fail=%d na=%d' % (n_pass, n_fail, n_na))
    print('VERDICT ' + v)


if __name__ == '__main__':
    main()
