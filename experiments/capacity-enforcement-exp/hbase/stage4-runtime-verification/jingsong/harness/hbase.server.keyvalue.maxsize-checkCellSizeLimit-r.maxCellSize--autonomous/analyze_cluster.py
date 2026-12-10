#!/usr/bin/env python3
"""Order 74 cluster-tier analysis (B3f/B3g as amended A7, 2026-12-10; frozen with case-amended.md).

Usage: analyze_cluster.py <cluster out dir> [--mode run|instcheck]
Prints one line per band, then 'CLUSTER VERDICT: <row>' and 'CLUSTER EFFECT: <effect>'.

run:       Lb = 1048576, N = 20, NFG = 3; tables cs1m (site 1048576), cs4m (site 4194304), cs0 (site 0),
           csalt (site 0, table value 1048576 set by online alter), csdef (no site key: default 10485760)
instcheck: Lb = 262144, N = 4, NFG = 1; i1 (site 262144), i4 (site 1048576), i0 (0), ialt (alter 262144), idef
Classes A=Lb/2, B=Lb-31, C=Lb-30, D=2Lb, E=3Lb (N each); csdef/idef also F=10485729, G=10485730 (NFG each).
operand = V + 31; a class is accepted iff L <= 0 or operand <= L. Capped tables: cs1m, csalt, csdef (G only);
controls: cs4m, cs0 and every class of csdef but G.
Bands:
  V  validity: each phase's site file has the expected site value (or none); master ready (wait-log json ok);
     every client log has DESC and CLASS lines; regions == 1; leftovers clean (no process, no port);
     exactly one store file per table after the flush (no automatic flush, A6) and a parsable 'Val length' block
  K  DESC value == expected table value ('null' where none; csalt the altered value)
  C1 per class: operand == V + 31; accepted/rejected == N/0 or 0/N as predicted                 (exact)
  C2 per rejected class: first message has 'Cell[r<row>/f:q/...] with size <V+31> exceeds limit of <L> bytes'
  C3 per class: readable == accepted; when readable > 0, maxLen == minLen == V                  (exact)
  C4 WAL (WALs + oldWALs, du -sb) per class: rejected: delta <= 65536 B (allowance: non-workload WAL
     entries, none expected); accepted: N(V+27) <= delta <= N(V+27+2048) + 1048576 (entry headers, a roll)
  C5 HFile after flush: Val length count == accepted cells, max == largest accepted V;
     S <= file bytes <= S + S/1000 + 65536 + 256*cells, S = sum of accepted V
  memstore (/jmx), RS DEBUG lines: recorded only
Mapping (B3g as amended A7), first match wins:
  1 V fails (missing/NA/leftover/second store file)                       -> Not confirmed (invalid run)
  2 K or the site value fails                                             -> Not confirmed (knob)
  3 capped table: over-limit class accepted or readable, HFile Val max > L-31, HFile count > accepted, or a
    rejected class's WAL delta above the allowance                        -> Refuted (does not cap)
     (if only csalt fails this way and cs1m passes: the online-alter path of A1 is wrong -> row 6)
  4 capped table: a class with operand <= L rejected                      -> Refuted (caps; boundary shifted)
  5 a control class rejected or not stored                                -> Not confirmed (another cap binds)
  6 only csalt behaves as uncapped                                        -> Confirmed (site path); A1 alter wrong
  7 rejection text is not the RPC check's                                 -> Not confirmed (another check)
  8 any other band fails                                                  -> Not confirmed (a band failed)
  9 all pass                                                              -> Confirmed (caps)
"""
import argparse
import json
import os
import re
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dir')
    ap.add_argument('--mode', default='run', choices=['run', 'instcheck'])
    a = ap.parse_args()
    D = a.dir
    if a.mode == 'run':
        LB, N, NFG = 1048576, 20, 3
        T = [('cs1m', 1048576, 'null', 1048576), ('cs4m', 4194304, 'null', 4194304), ('cs0', 0, 'null', 0),
             ('csalt', 1048576, '1048576', 0), ('csdef', 10485760, 'null', None)]
    else:
        LB, N, NFG = 262144, 4, 1
        T = [('i1', 262144, 'null', 262144), ('i4', 1048576, 'null', 1048576), ('i0', 0, 'null', 0),
             ('ialt', 262144, '262144', 0), ('idef', 10485760, 'null', None)]
    CL = [('A', LB // 2, N, 0), ('B', LB - 31, N, 100), ('C', LB - 30, N, 200), ('D', 2 * LB, N, 300),
          ('E', 3 * LB, N, 400)]
    FG = [('F', 10485729, NFG, 500), ('G', 10485730, NFG, 600)]
    out, flags = [], set()
    tflags = {}

    def rec(band, label, ok, msg, flag='other', table=None):
        out.append('%-3s %-6s %-4s %s' % (band, label, 'PASS' if ok else 'FAIL', msg))
        if not ok and flag:
            flags.add(flag)
            if table:
                tflags.setdefault(table, set()).add(flag)
        return ok

    def read(name):
        p = os.path.join(D, name)
        return open(p).read() if os.path.exists(p) else None

    # validity: site files, readiness, leftovers
    for site in sorted(set(t[3] for t in T), key=lambda x: (x is None, x)):
        txt = read('site-%s.txt' % ('-' if site is None else site))
        if txt is None:
            rec('V', 'site', False, 'site file for %s missing' % site, 'invalid')
            continue
        flat = txt.replace(' ', '').replace('\t', '')
        has = re.findall(r'<name>hbase\.server\.keyvalue\.maxsize</name><value>(-?\d+)</value>', flat)
        ok = has == ([] if site is None else [str(site)])
        rec('V', 'site', ok, 'site file %s: keyvalue.maxsize %s' % (site, has or 'absent'), 'knob')
    for ph in ('p1', 'p2', 'p3', 'p4'):
        txt = read('wait-log-%s.json' % ph)
        ok = False
        try:
            ok = txt is not None and isinstance(json.loads(txt).get('seconds'), (int, float))
        except ValueError:
            ok = False
        rec('V', ph, ok, 'master ready (wait-log)', 'invalid')
    lo = read('leftovers.json')
    lok = False
    try:
        j = json.loads(lo) if lo else None
        lok = j is not None and j.get('clean') is True
    except ValueError:
        lok = False
    rec('V', 'end', lok, 'leftovers clean', 'invalid')
    wal = {}
    for ln in (read('wal.txt') or '').splitlines():
        m = re.match(r'WAL (before|after) (\S+) ([A-G]) WALs=\S+ oldWALs=\S+ sum=(\d+) ', ln + ' ')
        if m and 'NA' not in ln:
            wal[(m.group(2), m.group(3), m.group(1))] = int(m.group(4))
    sf = read('storefiles.txt') or ''
    for t, L, desc, site in T:
        classes = CL + (FG if t.endswith('def') else [])
        capped_cls = {c for c, V, n, r in classes if L > 0 and V + 31 > L}
        acc_cells, acc_bytes, acc_max = 0, 0, -1
        for c, V, n, r0 in classes:
            txt = read('client-%s-%s.log' % (t, c))
            dl = re.search(r'^DESC table=(\S+) class=(\S+) value=(\S+) regions=(\d+) ', txt or '', re.M)
            cl = re.search(r'^CLASS table=\S+ class=\S+ V=(\d+) N=(\d+) operand=(\d+) accepted=(\d+) rejected=(\d+) '
                           r'readable=(\d+) maxLen=(-?\d+) minLen=(-?\d+) epoch=\d+ first=(.*)$', txt or '', re.M)
            ok = (dl is not None and cl is not None and dl.group(1) == t and int(dl.group(4)) == 1 and
                  int(cl.group(1)) == V and int(cl.group(2)) == n)
            if not rec('V', '%s.%s' % (t, c), ok, 'client DESC/CLASS present, regions=1, V=%d N=%d' % (V, n),
                       'invalid', t):
                continue
            rec('K', '%s.%s' % (t, c), dl.group(3) == desc, 'DESC value=%s expect %s' % (dl.group(3), desc), 'knob',
                t)
            op, acc, rej, rd, mx, mn = (int(cl.group(i)) for i in (3, 4, 5, 6, 7, 8))
            exp_acc = L <= 0 or V + 31 <= L
            if op != V + 31:
                rec('C1', '%s.%s' % (t, c), False, 'operand=%d expect %d' % (op, V + 31), 'other', t)
            ok = (acc, rej) == ((n, 0) if exp_acc else (0, n))
            rec('C1', '%s.%s' % (t, c), ok, 'accepted=%d rejected=%d expect %s' % (
                acc, rej, 'all accepted' if exp_acc else 'all rejected'), None)
            if not ok:
                if c in capped_cls and acc > 0:
                    flags.add('refute_nocap'); tflags.setdefault(t, set()).add('refute_nocap')
                elif c not in capped_cls and L > 0 and V + 31 <= L and t not in ('cs4m', 'i4') and \
                        not t.endswith('def'):
                    flags.add('refute_early'); tflags.setdefault(t, set()).add('refute_early')
                else:
                    flags.add('control'); tflags.setdefault(t, set()).add('control')
            if rej > 0:
                m = re.search(r'Cell\[r%04d/f:q/[^\]]*\] with size %d exceeds limit of %d bytes' % (r0, V + 31, L),
                              cl.group(9))
                rec('C2', '%s.%s' % (t, c), m is not None, 'rejection text %s' % (
                    'RPC check' if m else cl.group(9)[:160]), 'othercheck', t)
            ok = rd == acc and (rd == 0 or (mx == V and mn == V))
            if rd > 0 and c in capped_cls:
                flags.add('refute_nocap'); tflags.setdefault(t, set()).add('refute_nocap')
            rec('C3', '%s.%s' % (t, c), ok, 'readable=%d maxLen=%d minLen=%d (accepted %d, V %d)' % (
                rd, mx, mn, acc, V), 'other', t)
            b, af = wal.get((t, c, 'before')), wal.get((t, c, 'after'))
            if b is None or af is None:
                rec('C4', '%s.%s' % (t, c), False, 'WAL reading missing', 'invalid', t)
            else:
                d = af - b
                if acc == 0:
                    ok = d <= 65536
                    if not ok and c in capped_cls:
                        flags.add('refute_nocap'); tflags.setdefault(t, set()).add('refute_nocap')
                    rec('C4', '%s.%s' % (t, c), ok, 'WAL delta=%d (rejected; allowance 65536)' % d, None if (
                        not ok and c in capped_cls) else 'other', t)
                else:
                    lo_, hi = acc * (V + 27), acc * (V + 27 + 2048) + 1048576
                    rec('C4', '%s.%s' % (t, c), lo_ <= d <= hi, 'WAL delta=%d window [%d, %d]' % (d, lo_, hi), 'other',
                        t)
            acc_cells += acc
            acc_bytes += acc * V
            if acc:
                acc_max = max(acc_max, V)
        m = re.search(r'^STOREDIR %s dir=\S* nfiles=(\d+)' % re.escape(t), sf, re.M)
        fb = re.findall(r'^STOREFILE %s bytes=(\d+) ' % re.escape(t), sf, re.M)
        hf = read('hfile-%s-1.txt' % t) or ''
        vm = re.search(r'Val length:\s*\n\s*min = (\d+)\s*\n\s*max = (\d+)(?:.*\n)*?\s*count = (\d+)', hf)
        ok = m is not None and int(m.group(1)) == 1 and len(fb) == 1 and vm is not None
        if not rec('V', t, ok, 'one store file after flush, Val length block parsable', 'invalid', t):
            continue
        vmax, vcount, fbytes = int(vm.group(2)), int(vm.group(3)), int(fb[0])
        if L > 0 and vmax > L - 31:
            flags.add('refute_nocap'); tflags.setdefault(t, set()).add('refute_nocap')
        if vcount > acc_cells and L > 0 and capped_cls:
            flags.add('refute_nocap'); tflags.setdefault(t, set()).add('refute_nocap')
        rec('C5', t, vcount == acc_cells and vmax == acc_max, 'HFile Val count=%d max=%d expect %d / %d' % (
            vcount, vmax, acc_cells, acc_max), 'other', t)
        hi = acc_bytes + acc_bytes // 1000 + 65536 + 256 * acc_cells
        rec('C5', t, acc_bytes <= fbytes <= hi, 'HFile bytes=%d window [%d, %d]' % (fbytes, acc_bytes, hi), 'other', t)
    for ln in (read('memstore.txt') or '').splitlines():
        if ' i=12 ' in ln:
            out.append('REC memstore %s' % ln)
    rs = read('rs-cellsize-lines.txt')
    out.append('REC RS DEBUG exceeds-limit lines: %s' % (len(rs.splitlines()) if rs is not None else 'NA'))
    alt = 'csalt' if a.mode == 'run' else 'ialt'
    only_alt = 'refute_nocap' in flags and set(t for t, f in tflags.items() if 'refute_nocap' in f) == {alt}
    if 'invalid' in flags:
        v, e = 'Not confirmed (invalid run)', 'undetermined'
    elif 'knob' in flags:
        v, e = 'Not confirmed (knob)', 'undetermined'
    elif 'refute_nocap' in flags and not only_alt:
        v, e = 'Refuted (an over-limit cell was stored or rejected writes grew the WAL)', 'does not cap'
    elif 'refute_early' in flags:
        v, e = 'Refuted (boundary shifted: a class with operand <= L was rejected)', 'caps'
    elif 'control' in flags:
        v, e = 'Not confirmed (a control class was rejected or not stored)', 'undetermined'
    elif only_alt:
        v, e = 'Confirmed (site path); online alter path not effective (A1 to correct)', 'caps'
    elif 'othercheck' in flags:
        v, e = 'Not confirmed (another check fired)', 'undetermined'
    elif 'other' in flags:
        v, e = 'Not confirmed (a band failed)', 'undetermined'
    else:
        v, e = 'Confirmed', 'caps'
    print('\n'.join(out))
    print('FLAGS %s' % (sorted(flags) or ['none']))
    print('CLUSTER VERDICT: %s' % v)
    print('CLUSTER EFFECT: %s' % e)


if __name__ == '__main__':
    sys.exit(main())
