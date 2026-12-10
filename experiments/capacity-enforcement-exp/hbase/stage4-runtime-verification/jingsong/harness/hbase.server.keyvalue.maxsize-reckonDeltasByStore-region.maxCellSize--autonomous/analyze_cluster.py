#!/usr/bin/env python3
"""Order 76 cluster-tier analysis (B3f/B3g as amended A6, 2026-12-09; frozen with case-amended.md).

Usage: analyze_cluster.py <cluster out dir (…/cluster/<mode>/out)> --mode run|instcheck
Prints one line per band and step, the recorded-only observations, then 'CLUSTER VERDICT: <row>' and
'CLUSTER EFFECT: <effect>'.

Steps (tag, table, descriptor value expected, effective L, max appends):
  run:       p1 t_256k '262144' 262144 150 | p1 t_1m '1048576' 1048576 150 | p1 t_def None 10485760 150 |
             p1 t_off '0' 0 150 | alter t_1m '262144' 262144 5 (stored before: 1,040,000) |
             p2 t_site None 262144 (site) 150 | p2 t_off '0' 0 150
  instcheck: p1 i_64k '65536' 65536 12 | p1 i_def None 10485760 12 | p1 i_off '0' 0 12 |
             alter i_64k '32768' 32768 3 (stored before: 60,000) | p2 i_site None 32768 12 | p2 i_off '0' 0 12
d = 10000. K = floor((L-27)/d) for L > 0, capped at max; a step is 'capped' when L > 0 and floor((L-27)/d) < max.
For the alter step the stored value before is V0 and the first compared size is 27 + V0 + d, so K = 0 when that
exceeds L. Bands per step:
  C0 DESC value == descriptor value expected (the knob as set; exact string, None = not set)
  C1 ok == K
  C2 valueLen == d*ok (alter step: valueLen == V0 + d*ok)
  C3 capped: fail contains 'org.apache.hadoop.hbase.DoNotRetryIOException', 'Cell with size S exceeds limit of L
     bytes in region' with S == 27 + stored-before + d*(K+1) and L exact, and the server frame 'reckonDeltasByStore';
     not capped: fail == 'none'
  C4 (phase steps only, not alter) after flush: nfiles == 1, HFile 'Val length' max == valueLen, and
     valueLen <= file bytes <= valueLen + 65536
Validity: every step's DESC and APPEND lines present and parsable; leftovers.json reports clean.
Recorded only: memstore samples (region metric, 45 s refresh), WAL du, RS DEBUG 'Cell with size' lines.
Mapping (B3g as amended A6), first match wins:
  1 validity fails (missing/malformed/NA)                             -> Not confirmed (invalid run)
  2 C0 fails                                                          -> Not confirmed (knob not as set)
  3 a capped step stores valueLen > L - 27 (client get or HFile max; alter step: valueLen > V0), ok > K, or is
    never rejected
                                                                      -> Refuted (effect: does not cap)
  4 a capped step rejects earlier than K                              -> Refuted (effect: caps)
  5 a control step (t_def, t_off p1/p2) stops before max              -> Not confirmed (something else limits)
  6 a capped step's failure is not the HRegion message (e.g. 'Cell[')  -> Not confirmed (another check fired)
  7 any other band fails                                              -> Not confirmed
  8 all bands pass                                                    -> Confirmed (effect: caps)
"""
import argparse
import json
import os
import re
import sys

D = 10000
PLANS = {
    'run': [('p1', 't_256k', '262144', 262144, 150, 0), ('p1', 't_1m', '1048576', 1048576, 150, 0),
            ('p1', 't_def', None, 10485760, 150, 0), ('p1', 't_off', '0', 0, 150, 0),
            ('alter', 't_1m', '262144', 262144, 5, 1040000),
            ('p2', 't_site', None, 262144, 150, 0), ('p2', 't_off', '0', 0, 150, 0)],
    'instcheck': [('p1', 'i_64k', '65536', 65536, 12, 0), ('p1', 'i_def', None, 10485760, 12, 0),
                  ('p1', 'i_off', '0', 0, 12, 0), ('alter', 'i_64k', '32768', 32768, 3, 60000),
                  ('p2', 'i_site', None, 32768, 12, 0), ('p2', 'i_off', '0', 0, 12, 0)],
}
MSG = re.compile(r'Cell with size (\d+) exceeds limit of (\d+) bytes in region ')


def client_lines(path, tag):
    desc = app = None
    if not os.path.exists(path):
        return None, None
    for ln in open(path, errors='replace'):
        ln = ln.rstrip('\n')
        if ln.startswith('DESC '):
            m = re.match(r'DESC table=(\S+) value=(\S+) ', ln)
            desc = m.group(2) if m else 'MALFORMED'
        elif ln.startswith('APPEND '):
            body, _, fail = ln.partition(' fail=')
            kv = dict(t.split('=', 1) for t in body.split()[1:] if '=' in t)
            kv['fail'] = fail
            app = kv
    return desc, app


def hfile_valmax(path):
    """'Val length' block of `hbase hfile -s`: the first 'max = N' line after the 'Val length' header."""
    if not os.path.exists(path):
        return None
    txt = open(path, errors='replace').read()
    i = txt.find('Val length')
    if i < 0:
        return None
    m = re.search(r'max\s*=\s*([0-9.]+)', txt[i:])
    return int(float(m.group(1))) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--mode', default='run', choices=sorted(PLANS))
    a = ap.parse_args()
    res, flags = [], set()

    def rec(band, step, ok, msg):
        res.append('%s %-14s %-4s %s' % (band, step, 'PASS' if ok else 'FAIL', msg))
        return ok

    sf = {}
    sp = os.path.join(a.out, 'storefiles.txt')
    if os.path.exists(sp):
        for ln in open(sp):
            p = ln.split()
            if len(p) >= 3 and p[0] in ('STOREDIR', 'STOREFILE'):
                kv = dict(t.split('=', 1) for t in p[2:] if '=' in t)
                sf.setdefault(p[1], {}).setdefault(p[0], []).append(kv)
    for tag, t, dexp, L, mx, v0 in PLANS[a.mode]:
        step = '%s-%s' % (tag, t)
        desc, app = client_lines(os.path.join(a.out, 'client-%s.log' % step), step)
        good = desc is not None and app is not None
        if good:
            try:
                for f in ('d', 'max', 'ok', 'valueLen'):
                    app[f] = int(app[f])
                good = app['d'] == D and app['max'] == mx and app.get('table') == t
            except (KeyError, ValueError):
                good = False
        if not rec('V1', step, good, 'DESC/APPEND lines present and parsable (d=%d max=%d)' % (D, mx)):
            flags.add('invalid')
            continue
        if not rec('C0', step, (desc if desc != 'null' else None) == dexp, 'desc=%s expect %s' % (desc, dexp)):
            flags.add('knob')
            continue
        first = 27 + v0 + D
        if L > 0 and first > L:
            kfree = 0
        else:
            kfree = (L - 27 - v0) // D if L > 0 else None
        capped = L > 0 and kfree < mx
        K = min(mx, kfree) if L > 0 else mx
        rec('C1', step, app['ok'] == K, 'ok=%d expect K=%d (capped=%s)' % (app['ok'], K, capped))
        vexp = v0 + D * app['ok']
        if not rec('C2', step, app['valueLen'] == vexp, 'valueLen=%d expect %d' % (app['valueLen'], vexp)):
            flags.add('other')
        hmax = None
        if tag != 'alter':
            st = sf.get(step, {})
            n = int(st.get('STOREDIR', [{}])[0].get('nfiles', -1)) if st.get('STOREDIR') else -1
            files = st.get('STOREFILE', [])
            hmax = hfile_valmax(os.path.join(a.out, 'hfile-%s.txt' % step))
            if n != 1 or len(files) != 1 or hmax is None:
                rec('C4', step, False, 'nfiles=%s files=%d hfileValMax=%s (missing/NA)' % (n, len(files), hmax))
                flags.add('invalid')
            else:
                b = int(files[0]['bytes'])
                ok4 = hmax == app['valueLen'] and app['valueLen'] <= b <= app['valueLen'] + 65536
                if not rec('C4', step, ok4, 'nfiles=1 hfileValMax=%d bytes=%d window [%d, %d]' % (
                        hmax, b, app['valueLen'], app['valueLen'] + 65536)):
                    flags.add('other')
        stored_max = max(app['valueLen'], hmax or 0)
        fail = app['fail']
        if capped:
            # alter step: the stored value before (V0) already exceeds the new L by design (no retroactive
            # shrink); there the cap is broken only if the cell grew past V0.
            over = (app['valueLen'] > v0) if tag == 'alter' else (stored_max > L - 27)
            if over or app['ok'] > K or fail == 'none':
                flags.add('refute_nocap')
            elif app['ok'] < K:
                flags.add('refute_early')
            m = MSG.search(fail)
            if m is None or 'Cell[' in fail:
                rec('C3', step, False, 'fail text not the HRegion message: %s' % fail[:200])
                if fail != 'none':
                    flags.add('othercheck')
            else:
                S, LL = int(m.group(1)), int(m.group(2))
                Sexp = 27 + v0 + D * (K + 1)
                ok3 = (S == Sexp and LL == L and 'org.apache.hadoop.hbase.DoNotRetryIOException' in fail
                       and 'reckonDeltasByStore' in fail)
                if not rec('C3', step, ok3, 'S=%d L=%d expect S=%d L=%d; DNRIOE=%s reckonDeltasByStore=%s' % (
                        S, LL, Sexp, L, 'org.apache.hadoop.hbase.DoNotRetryIOException' in fail,
                        'reckonDeltasByStore' in fail)):
                    flags.add('other')
        else:
            if app['ok'] < mx:
                flags.add('control')
            if not rec('C3', step, fail == 'none', 'fail=%s expect none' % fail[:200]):
                flags.add('other')
    # validity: leftovers
    lp = os.path.join(a.out, 'leftovers.json')
    try:
        lo = json.load(open(lp))
        clean = bool(lo.get('clean'))
    except Exception as e:  # noqa
        lo, clean = str(e), False
    if not rec('V2', '-', clean, 'leftovers clean=%s' % clean):
        flags.add('invalid')
    # recorded only
    mp = os.path.join(a.out, 'memstore.txt')
    if os.path.exists(mp):
        last = {}
        for ln in open(mp):
            p = ln.split()
            if len(p) >= 5 and p[0] == 'MEMSTORE':
                last[p[1]] = p[4]
        for k, v in last.items():
            res.append('REC memstore %s last-sample %s' % (k, v))
    wp = os.path.join(a.out, 'wal.txt')
    if os.path.exists(wp):
        for ln in open(wp):
            res.append('REC ' + ln.strip())
    rp = os.path.join(a.out, 'rs-cellsize-lines.txt')
    if os.path.exists(rp):
        lines = open(rp, errors='replace').read().splitlines()
        res.append('REC RS DEBUG "Cell with size" lines: %d; "Cell[" lines: %d' % (
            sum('Cell with size' in x for x in lines), sum('Cell[' in x for x in lines)))
    if 'invalid' in flags:
        v, e = 'Not confirmed (invalid run: missing/malformed reading or leftovers)', 'undetermined'
    elif 'knob' in flags:
        v, e = 'Not confirmed (knob not as set)', 'undetermined'
    elif 'refute_nocap' in flags:
        v, e = 'Refuted (a capped table stored a cell larger than the limit or was never rejected)', 'does not cap'
    elif 'refute_early' in flags:
        v, e = 'Refuted (appends rejected earlier than predicted)', 'caps'
    elif 'control' in flags:
        v, e = 'Not confirmed (a control table stopped early)', 'undetermined'
    elif 'othercheck' in flags:
        v, e = 'Not confirmed (another check fired)', 'undetermined'
    elif 'other' in flags:
        v, e = 'Not confirmed (a band failed)', 'undetermined'
    else:
        v, e = 'Confirmed', 'caps'
    print('\n'.join(res))
    print('FLAGS %s' % (sorted(flags) or ['none']))
    print('CLUSTER VERDICT: %s' % v)
    print('CLUSTER EFFECT: %s' % e)


if __name__ == '__main__':
    sys.exit(main())
