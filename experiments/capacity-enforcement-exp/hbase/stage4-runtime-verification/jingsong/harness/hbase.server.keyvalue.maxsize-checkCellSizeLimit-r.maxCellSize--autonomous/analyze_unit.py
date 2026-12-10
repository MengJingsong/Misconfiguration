#!/usr/bin/env python3
"""Order 74 unit-tier analysis (B2f/B2g as amended A3, 2026-12-10; frozen with case-amended.md).

Usage: analyze_unit.py <dir with readings.txt and the surefire report> [--lsmall 65536 --lmid 1048576
       --lover 4194304 --n 5]
Prints one line per band, then 'UNIT VERDICT: <row>' and 'UNIT EFFECT: <effect>'.

Tables (label: effective L, work L): TS LSMALL/LSMALL, TM LMID/LMID, T0 0/LMID, TSITE LMID (site)/LMID,
TOVER LOVER/LMID. Capped = effective L > 0 and some workload operand > L (TS, TM, TSITE); controls = T0, TOVER.
Workload per table: V in {W/2, W-32, W-31, W-30, 2W} x n puts; operand = V + 31 (R=5, F=Q=1).
Bands:
  V0 surefire 'Tests run: k, Failures: 0, Errors: 0' with k >= 1; START/END present; START echoes the parameters
  V1 per table: TABLE line, regions == 1, 5n PUT lines, BATCH and FLUSH lines (TM: 2 APPEND lines), memDropped false
  K  maxCellSize == effective L                                                   (exact)
  P1 per put: operand == V + 31; accepted == (L <= 0 or operand <= L)            (exact)
  P2 per accepted put: memDelta == V + 27; per rejected put: memDelta == 0       (exact, 1 B)
  P3 per rejected put: msg has 'Cell[<row>/f:q/...] with size <V+31> exceeds limit of <L> bytes'
  B  batch (3 x (W-31) + 1 x (W-30), rows r8000-r8003): capped: r8003 not readable; all tables:
     memDelta == sum over readable rows of (valueLen + 27); every readable valueLen equals its put's V.
     (Which of r8000-r8002 are stored is recorded only; source predicts all four rejected in capped tables.)
  A  TM append steps (a600 = W*600/1024, a400 = W*400/1024): r9000 putMemDelta == a600+27, accepted 0,
     appendMemDelta 0, valueLen a600, msg 'Cell with size <2*a600+31> exceeds limit of <L> bytes in region';
     r9001 putMemDelta a600+27, accepted 1, appendMemDelta a600+a400+27, valueLen a600+a400
  F  after flush: rows == accepted puts + readable batch rows (+2 for TM); maxValueLen == largest stored V;
     nfiles == 1; S <= storefiles <= S + S/1000 + 65536 + 256*rows, S = sum of stored value lengths (ROW lines)
Mapping (B2g as amended A3), first match wins:
  1 V0/V1 fail or a line is missing/malformed                             -> Not confirmed (invalid run)
  2 K fails                                                               -> Not confirmed (knob)
  3 capped table: a put with operand > L accepted, maxValueLen > L-31, r8003 readable, a rejected put with
    memDelta > 0, or batch memDelta above the stored rows                 -> Refuted (does not cap)
  4 capped table: a put with operand <= L rejected                        -> Refuted (caps; boundary shifted)
  5 a control table rejects a put or a batch row                         -> Not confirmed (something else caps)
  6 a rejection text is not the RPC check's (puts) or HRegion's (append)  -> Not confirmed (another check)
  7 TM append r9000 accepted (merged cell > L stored)                     -> Refuted (caps only on some paths)
  8 any other band fails                                                  -> Not confirmed (a band failed)
  9 all pass                                                              -> Confirmed (caps)
"""
import argparse
import glob
import os
import re
import sys

PUTMSG = r'Cell\[%s/f:q/[^\]]*\] with size %d exceeds limit of %d bytes'
APPMSG = r'Cell with size %d exceeds limit of %d bytes in region'


def kv(line):
    body, _, msg = line.rstrip('\n').partition(' msg=')
    d = {}
    for tok in body.split()[1:]:
        if '=' in tok:
            k, v = tok.split('=', 1)
            d[k] = v
    d['msg'] = msg
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dir')
    ap.add_argument('--lsmall', type=int, default=65536)
    ap.add_argument('--lmid', type=int, default=1048576)
    ap.add_argument('--lover', type=int, default=4194304)
    ap.add_argument('--n', type=int, default=5)
    a = ap.parse_args()
    tables = [('TS', a.lsmall, a.lsmall), ('TM', a.lmid, a.lmid), ('T0', 0, a.lmid), ('TSITE', a.lmid, a.lmid),
              ('TOVER', a.lover, a.lmid)]
    out, flags = [], set()

    def rec(band, label, ok, msg, flag='other'):
        out.append('%-3s %-6s %-4s %s' % (band, label, 'PASS' if ok else 'FAIL', msg))
        if not ok and flag:
            flags.add(flag)
        return ok

    rep = glob.glob(os.path.join(a.dir, 'org.*TestCellSizeLimitVerification.txt'))
    sf = None
    if rep:
        m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', open(rep[0]).read())
        if m:
            sf = tuple(int(x) for x in m.groups())
    rec('V0', '-', sf is not None and sf[0] >= 1 and sf[1] == 0 and sf[2] == 0, 'surefire %s' % (sf,), 'invalid')
    lines = []
    rp = os.path.join(a.dir, 'readings.txt')
    if os.path.exists(rp):
        lines = [ln for ln in open(rp) if re.match(r'^(START|END|TABLE|PUT|BATCH|APPEND|ROW|FLUSH) ', ln)]
    start = [ln for ln in lines if ln.startswith('START ')]
    sok = len(start) == 1 and ('lsmall=%d lmid=%d lover=%d n=%d site=%d ' % (
        a.lsmall, a.lmid, a.lover, a.n, a.lmid)) in start[0] and any(ln.startswith('END ') for ln in lines)
    rec('V0', '-', sok, 'START/END present, parameters echoed', 'invalid')
    by = {}
    cur = None
    for ln in lines:
        if ln.startswith('TABLE '):
            cur = kv(ln).get('label')
            by[cur] = {'TABLE': kv(ln), 'PUT': [], 'BATCH': [], 'APPEND': [], 'ROW': [], 'FLUSH': []}
        elif cur and ln.split()[0] in ('PUT', 'BATCH', 'APPEND', 'ROW', 'FLUSH'):
            d = kv(ln)
            if d.get('label') == cur:
                by[cur][ln.split()[0]].append(d)
    for label, L, W in tables:
        t = by.get(label)
        try:
            good = (t is not None and len(t['PUT']) == 5 * a.n and len(t['BATCH']) == 1 and len(t['FLUSH']) == 1
                    and len(t['APPEND']) == (2 if label == 'TM' else 0) and int(t['TABLE']['regions']) == 1
                    and int(t['TABLE']['workL']) == W and t['FLUSH'][0]['memDropped'] == 'false')
            if good:
                for p in t['PUT']:
                    for f in ('V', 'operand', 'accepted', 'memDelta'):
                        int(p[f])
                for f in ('failed', 'memDelta'):
                    int(t['BATCH'][0][f])
                for f in ('rows', 'maxValueLen', 'storefiles', 'nfiles'):
                    int(t['FLUSH'][0][f])
                for r in t['ROW']:
                    int(r['valueLen'])
                for x in t['APPEND']:
                    for f in ('putMemDelta', 'accepted', 'appendMemDelta', 'valueLen', 'first', 'delta'):
                        int(x[f])
        except (KeyError, ValueError, TypeError):
            good = False
        if not rec('V1', label, good, 'lines present, parsable, regions=1, memstore never dropped', 'invalid'):
            continue
        capped = L > 0 and 2 * W + 31 > L
        if not rec('K', label, int(t['TABLE']['maxCellSize']) == L,
                   'maxCellSize=%s expect %d' % (t['TABLE']['maxCellSize'], L), 'knob'):
            continue
        stored = []
        for p in t['PUT']:
            V, op, acc, md = int(p['V']), int(p['operand']), int(p['accepted']), int(p['memDelta'])
            exp = 1 if (L <= 0 or op <= L) else 0
            rec('P1', label, op == V + 31 and acc == exp,
                '%s V=%d operand=%d accepted=%d expect %d' % (p['row'], V, op, acc, exp), None)
            if op != V + 31:
                flags.add('other')
            if acc != exp:
                if capped and acc == 1:
                    flags.add('refute_nocap')
                elif capped and acc == 0:
                    flags.add('refute_early')
                elif not capped:
                    flags.add('control')
            if acc:
                stored.append(V)
                rec('P2', label, md == V + 27, '%s memDelta=%d expect %d' % (p['row'], md, V + 27))
            else:
                if not rec('P2', label, md == 0, '%s memDelta=%d expect 0 (rejected)' % (p['row'], md), None):
                    flags.add('refute_nocap' if capped else 'other')
                ok = re.search(PUTMSG % (re.escape(p['row']), V + 31, L), p['msg']) is not None
                rec('P3', label, ok, '%s rejection text %s' % (p['row'], 'RPC check' if ok else p['msg'][:160]),
                    'othercheck')
        b = t['BATCH'][0]
        lens = [int(x) for x in b['readableValueLens'].strip(',').split(',')]
        bv = [W - 31] * 3 + [W - 30]
        readable = [(i, ln) for i, ln in enumerate(lens) if ln >= 0]
        if capped and lens[3] >= 0:
            flags.add('refute_nocap')
        rec('B', label, not capped or lens[3] < 0, 'r8003 (V=W-30) readable=%s capped=%s' % (lens[3] >= 0, capped),
            None)
        sigma = sum(ln + 27 for _, ln in readable)
        bmd = int(b['memDelta'])
        if bmd > sigma and capped:
            flags.add('refute_nocap')
        rec('B', label, bmd == sigma, 'memDelta=%d expect sum(stored+27)=%d' % (bmd, sigma))
        rec('B', label, all(ln == bv[i] for i, ln in readable), 'readable lens %s equal their V' % lens)
        if not capped and len(readable) != 4:
            flags.add('control')
            rec('B', label, False, 'control batch stored %d of 4' % len(readable), None)
        out.append('REC %-6s batch failed=%s failedRows=%s readable=%s (source predicts %s)' % (
            label, b['failed'], b['failedRows'], lens, 'all 4 rejected' if capped else 'all 4 stored'))
        if capped and b['failed'] != '0':
            ok = re.search(r'Cell\[r800\d/f:q/[^\]]*\] with size %d exceeds limit of %d bytes' % (W + 1, L),
                           b['msg']) is not None
            rec('P3', label, ok, 'batch rejection text %s' % ('RPC check' if ok else b['msg'][:160]), 'othercheck')
        stored += [ln for _, ln in readable]
        extra = 0
        if label == 'TM':
            a600, a400 = W * 600 // 1024, W * 400 // 1024
            x0, x1 = t['APPEND']
            if int(x0['accepted']) == 1:
                flags.add('append_bypass')
            ok0 = (int(x0['putMemDelta']) == a600 + 27 and int(x0['accepted']) == 0 and
                   int(x0['appendMemDelta']) == 0 and int(x0['valueLen']) == a600)
            rec('A', label, ok0, 'r9000 %s' % {k: x0[k] for k in ('putMemDelta', 'accepted', 'appendMemDelta',
                                                                  'valueLen')})
            ok = re.search(APPMSG % (2 * a600 + 31, L), x0['msg']) is not None
            if int(x0['accepted']) == 0:
                rec('A', label, ok, 'r9000 rejection text %s' % ('HRegion check' if ok else x0['msg'][:160]),
                    'othercheck')
            ok1 = (int(x1['putMemDelta']) == a600 + 27 and int(x1['accepted']) == 1 and
                   int(x1['appendMemDelta']) == a600 + a400 + 27 and int(x1['valueLen']) == a600 + a400)
            rec('A', label, ok1, 'r9001 %s' % {k: x1[k] for k in ('putMemDelta', 'accepted', 'appendMemDelta',
                                                                  'valueLen')})
            stored += [int(x0['valueLen']), int(x1['valueLen'])]
            extra = 2
        fl = t['FLUSH'][0]
        rows = int(fl['rows'])
        maxv = int(fl['maxValueLen'])
        exp_rows = sum(1 for p in t['PUT'] if int(p['accepted'])) + len(readable) + extra
        rec('F', label, rows == exp_rows, 'rows=%d expect %d' % (rows, exp_rows))
        exp_max = max(stored) if stored else -1
        if capped and maxv > L - 31 and not (label == 'TM' and 'append_bypass' in flags and
                                              maxv == int(t['APPEND'][0]['valueLen'])):
            flags.add('refute_nocap')  # an over-limit cell stored by a Put (the Append case is row 7)
        rec('F', label, maxv == exp_max, 'maxValueLen=%d expect %d (L-31=%d)' % (maxv, exp_max, L - 31))
        S = sum(int(r['valueLen']) for r in t['ROW'])
        sfb, nf = int(fl['storefiles']), int(fl['nfiles'])
        hi = S + S // 1000 + 65536 + 256 * rows
        rec('F', label, nf == 1 and S <= sfb <= hi, 'nfiles=%d storefiles=%d window [%d, %d]' % (nf, sfb, S, hi))
    if 'invalid' in flags:
        v, e = 'Not confirmed (invalid run: missing/malformed reading or surefire failure)', 'undetermined'
    elif 'knob' in flags:
        v, e = 'Not confirmed (knob did not reach the operand)', 'undetermined'
    elif 'refute_nocap' in flags:
        v, e = 'Refuted (an over-limit cell was stored or rejected bytes were retained)', 'does not cap'
    elif 'refute_early' in flags:
        v, e = 'Refuted (boundary shifted: a put with operand <= L was rejected)', 'caps'
    elif 'control' in flags:
        v, e = 'Not confirmed (a control table rejected a write)', 'undetermined'
    elif 'othercheck' in flags:
        v, e = 'Not confirmed (another check fired)', 'undetermined'
    elif 'append_bypass' in flags:
        v, e = 'Refuted (merged Append cell above L stored: the cap holds only for Put)', \
            'caps only on some paths (bypass)'
    elif 'other' in flags:
        v, e = 'Not confirmed (a band failed)', 'undetermined'
    else:
        v, e = 'Confirmed', 'caps'
    print('\n'.join(out))
    print('FLAGS %s' % (sorted(flags) or ['none']))
    print('UNIT VERDICT: %s' % v)
    print('UNIT EFFECT: %s' % e)


if __name__ == '__main__':
    sys.exit(main())
