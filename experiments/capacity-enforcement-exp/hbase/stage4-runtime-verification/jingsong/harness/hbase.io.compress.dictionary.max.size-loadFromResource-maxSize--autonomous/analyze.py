#!/usr/bin/env python3
"""Frozen bands of amendments A4 (unit) and A8 (cluster), order 21,
hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous.
Usage: analyze.py unit <dir with unit-<method>.txt and counts-<method>.txt>
       analyze.py cluster <dir with <label>/summary.txt>
Prints one line per check (CLAIM = decides the verdict, SEC = recorded only) and a VERDICT line."""
import re, sys, os

MiB = 1048576
CHUNK = 8192
ALLOW = MiB  # A3: allowance for small objects in one loadFromResource call


def model(D, M):
    """Exact bytes of the byte[] arrays one loadFromResource(D-byte resource, M) allocates (A3):
    the 8 KiB read buffer, the ByteArrayOutputStream's initial byte[32], every growth array (capacity doubles from
    8192, JDK 8 ByteArrayOutputStream.grow), and the toByteArray copy if loaded. 16-byte array header, 8-byte align."""
    a = lambda n: (n + 16 + 7) // 8 * 8
    total = a(CHUNK) + a(32)
    loaded = D <= M
    W = D if loaded else CHUNK * (M // CHUNK)  # bytes written before EOF / before the rejecting read
    cap, w = 32, 0
    while w < W:
        w += CHUNK
        if w > cap:
            cap = max(cap << 1, w)
            total += a(cap)
    if loaded:
        total += a(D)
    return total, loaded


def unit(d):
    rows, res = [], {}
    def lines(m):
        p = os.path.join(d, 'unit-%s.txt' % m)
        return open(p).read().splitlines() if os.path.exists(p) else []
    def counts(m):
        p = os.path.join(d, 'counts-%s.txt' % m)
        s = open(p).read() if os.path.exists(p) else ''
        return re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)', s)
    claim_miss, refute = [], []
    def chk(kind, name, ok, detail, refuted=False):
        print('%s %-44s %s  %s' % (kind, name, 'PASS' if ok else ('REFUTE' if refuted else 'MISS'), detail))
        if kind == 'CLAIM' and not ok:
            (refute if refuted else claim_miss).append(name)
    size = {'dictcap-4m.dict': 4194304, 'dictcap-16m.dict': 16777216}
    A = {}
    for l in lines('testA_boundary'):
        m = re.match(r'DICTCAP-A res=(\S+) max=(\d+) outcome=(\w+) len=(-?\d+) allocB=(\d+)(?: msg=(.*))?$', l)
        if m:
            A[(m.group(1), int(m.group(2)))] = (m.group(3), int(m.group(4)), int(m.group(5)), m.group(6) or '')
    exp = [('dictcap-4m.dict', 4194303), ('dictcap-4m.dict', 4194304), ('dictcap-4m.dict', 8388608),
           ('dictcap-4m.dict', 10485760), ('dictcap-16m.dict', 4194304), ('dictcap-16m.dict', 10485760),
           ('dictcap-16m.dict', 33554432)]
    for k in exp:
        D, M = size[k[0]], k[1]
        pred, loaded = model(D, M)
        name = 'A %s M=%d' % (k[0], M)
        if k not in A:
            chk('CLAIM', name, False, 'row missing'); continue
        oc, ln, al, msg = A[k]
        if loaded:
            ok = oc == 'LOADED' and ln == D
            chk('CLAIM', name + ' outcome', ok, 'outcome=%s len=%d (expect LOADED len=%d)' % (oc, ln, D),
                refuted=(not ok and (oc == 'REJECTED' or ln > M)))
            chk('SEC', name + ' alloc', pred <= al < pred + ALLOW, 'alloc=%d band [%d, %d)' % (al, pred, pred + ALLOW))
        else:
            ok = oc == 'REJECTED' and msg.endswith('is too large, limit=%d' % M)
            chk('CLAIM', name + ' outcome', ok, 'outcome=%s msg=%s (expect REJECTED limit=%d)' % (oc, msg, M),
                refuted=(oc == 'LOADED'))
            chk('CLAIM', name + ' alloc', pred <= al < pred + ALLOW, 'alloc=%d band [%d, %d)' % (al, pred, pred + ALLOW),
                refuted=False)
    a1 = A.get(('dictcap-4m.dict', 4194303)); a2 = A.get(('dictcap-16m.dict', 4194304))
    if a1 and a2:
        chk('CLAIM', 'A D16@4194304 vs D4@4194303 alloc', a2[2] < a1[2] + ALLOW,
            'D16=%d D4=%d diff=%d (< 1 MiB: set by M, not by the file)' % (a2[2], a1[2], a2[2] - a1[2]),
            refuted=(a2[2] >= a1[2] + 4 * MiB))
    else:
        chk('CLAIM', 'A D16@4194304 vs D4@4194303 alloc', False, 'row missing')
    for m in ('testA_boundary', 'testC_withinLimitRetained', 'testE_defaultRejects'):
        c = counts(m)
        chk('CLAIM', 'surefire ' + m, bool(c) and c.group(1) == '1' and c.group(2) == '0' and c.group(3) == '0',
            c.group(0) if c else 'no counts')
    C = ' '.join(lines('testC_withinLimitRetained'))
    m = re.search(r'DICTCAP-C len=(\d+) same=(\w+) contains=(\w+) retainedB=(-?\d+)', C)
    if m:
        ln, same, cont, r = int(m.group(1)), m.group(2), m.group(3), int(m.group(4))
        chk('CLAIM', 'C len/same/contains', ln == 16777216 and same == 'true' and cont == 'true',
            'len=%d same=%s contains=%s' % (ln, same, cont), refuted=(ln > 16777216))
        chk('CLAIM', 'C retained', 15 * MiB <= r <= 18 * MiB, 'retainedB=%d band [%d, %d]' % (r, 15 * MiB, 18 * MiB))
    else:
        chk('CLAIM', 'C', False, 'line missing')
    E = ' '.join(lines('testE_defaultRejects'))
    m1 = re.search(r'DICTCAP-E msg=(.*?is too large, limit=\d+)', E)
    m2 = re.search(r'DICTCAP-E contains=(\w+) retainedB=(-?\d+)', E)
    if m1 and m2:
        cont, r = m2.group(1), int(m2.group(2))
        chk('CLAIM', 'E message', m1.group(1).endswith('limit=10485760'), m1.group(1))
        chk('CLAIM', 'E contains', cont == 'false', 'contains=%s' % cont, refuted=(cont == 'true'))
        chk('CLAIM', 'E retained', abs(r) < 2 * MiB, 'retainedB=%d band |d| < %d' % (r, 2 * MiB),
            refuted=(r >= 15 * MiB))
    else:
        chk('CLAIM', 'E', False, 'lines missing')
    Bl = ' '.join(lines('testB_firstConfFreezesLimit'))
    chk('SEC', 'B both messages limit=4194304', Bl.count('limit=4194304') == 2 and 'contains=false' in Bl, Bl[:300])
    Dl = ' '.join(lines('testD_closureControl'))
    chk('SEC', 'D closure control first=second=4194304', 'first=4194304 second=4194304' in Dl, Dl[:200])
    v = 'Refuted' if refute else ('Not confirmed' if claim_miss else 'Confirmed — caps')
    print('VERDICT unit -> %s (claimMisses=%d refuting=%d: %s)' % (v, len(claim_miss), len(refute), claim_miss + refute))


def cluster(d):
    S = {}
    for lab in ('M50331647', 'M50331648', 'Munset', 'M67108864'):
        p = os.path.join(d, lab, 'summary.txt')
        if os.path.exists(p):
            S[lab] = dict(l.split('=', 1) for l in open(p).read().splitlines() if '=' in l)
    claim_miss, refute = [], []
    def chk(kind, name, ok, detail, refuted=False):
        print('%s %-40s %s  %s' % (kind, name, 'PASS' if ok else ('REFUTE' if refuted else 'MISS'), detail))
        if kind == 'CLAIM' and not ok:
            (refute if refuted else claim_miss).append(name)
    if len(S) != 4:
        chk('CLAIM', 'four runs present', False, sorted(S))
    Bb = int(S['M50331647']['hist_B']) if 'M50331647' in S and S['M50331647'].get('hist_B', '').isdigit() else None
    for lab, s in sorted(S.items()):
        M = s['M']; acc = M in ('50331648', '67108864'); lim = '10485760' if M == 'unset' else M
        ld, tl, cnt, hx = int(s['loaded_D']), int(s['toolarge']), s['count'], int(s['hprof_exact_D'] or -1)
        lims = s['toolarge_limits']
        hb = int(s['hist_B']) if s['hist_B'].isdigit() else None
        if acc:
            chk('CLAIM', lab + ' log loaded once, no rejection', ld == 1 and tl == 0, 'loaded_D=%d toolarge=%d %s' % (ld, tl, lims),
                refuted=(tl > 0 and 'limit=%s' % M in lims))
            chk('CLAIM', lab + ' region open, count', cnt == '10000 row(s)', 'count=%s rc=%s' % (cnt, s['count_rc']))
            chk('CLAIM', lab + ' hprof one byte[D]', hx == 1, 'exact=%d big=%s' % (hx, s['hprof_big']))
            if hb is not None and Bb is not None:
                chk('CLAIM', lab + ' [B - B', 42 * MiB <= hb - Bb <= 60 * MiB,
                    'delta=%d (%.2f MiB) band [42, 60] MiB' % (hb - Bb, (hb - Bb) / MiB))
            else:
                chk('CLAIM', lab + ' [B - B', False, 'histogram missing')
        else:
            only = re.findall(r'limit=(\d+)', lims)
            chk('CLAIM', lab + ' log rejected, never loaded', tl >= 1 and ld == 0 and set(only) == {lim},
                'loaded_D=%d toolarge=%d %s' % (ld, tl, lims), refuted=(ld >= 1))
            chk('CLAIM', lab + ' region not open', cnt != '10000 row(s)', 'count=%s rc=%s' % (cnt, s['count_rc']),
                refuted=(cnt == '10000 row(s)'))
            chk('CLAIM', lab + ' hprof no byte[D]', hx == 0, 'exact=%d big=%s' % (hx, s['hprof_big']), refuted=(hx >= 1))
            if M == 'unset':
                if hb is not None and Bb is not None:
                    chk('CLAIM', lab + ' [B - B', abs(hb - Bb) <= 8 * MiB,
                        'delta=%d (%.2f MiB) band |d| <= 8 MiB' % (hb - Bb, (hb - Bb) / MiB),
                        refuted=(hb - Bb >= 42 * MiB))
                else:
                    chk('CLAIM', lab + ' [B - B', False, 'histogram missing')
        chk('SEC', lab + ' recorded', True, 'rss=%s retry_lines=%s failed_open=%s corrupt=%s codec=%s abort=%s loaded_any=%s' % (
            s.get('rss'), s.get('retry_lines'), s.get('failed_open'), s.get('corrupt_hfile'), s.get('codec_lines'),
            s.get('aborting'), s.get('loaded_any')))
    v = 'Refuted' if refute else ('Not confirmed' if claim_miss else 'Confirmed — caps')
    print('VERDICT cluster -> %s (claimMisses=%d refuting=%d: %s)' % (v, len(claim_miss), len(refute), claim_miss + refute))


if __name__ == '__main__':
    {'unit': unit, 'cluster': cluster}[sys.argv[1]](sys.argv[2])
