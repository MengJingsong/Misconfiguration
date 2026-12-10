#!/usr/bin/env python3
"""Order 76 unit-tier analysis (B2f/B2g as amended A3, 2026-12-09; frozen with case-amended.md).

Usage: analyze_unit.py <dir with readings.txt and the surefire *.txt report> [--d 1000] [--max 400]
Prints one line per band and arm, then 'UNIT VERDICT: <row>' and 'UNIT EFFECT: <effect>'.

Arms (label: effective maxCellSize L): u0 0, u1 4096, u2 65536, u3 262144, u4 65536 (site path), u5 0 (table 0 over
site 65536), u6 10485760 (default). K = floor((L-27)/d) for L > 0, capped at max; arm is 'capped' when L > 0 and
floor((L-27)/d) < max. Bands per arm:
  B0 maxCellSize == L                         (knob reached the operand; exact)
  B1 ok == K                                  (exact count)
  B2 valueLen == d*ok and storedSize == valueLen + 27   (exact bytes)
  B3 capped: fail == 'DoNotRetryIOException: Cell with size S exceeds limit of L bytes in region ...' with
     S == 27 + d*(K+1); not capped: fail == 'none'
  B4 memstore == sum_{k=1..ok} (23 + d*k)     (exact; MemStoreSize data size = KeyValue length per version)
  B5 nfiles == 1 and valueLen <= storefiles <= valueLen + 65536   (HFile bytes; fixed overhead < 64 KiB)
Validity: surefire report 'Tests run: n, Failures: 0, Errors: 0' with n >= 1; every arm line present and parsable.
The 'put' line is recorded only (scope control, A2).
Mapping (B2g as amended A3), first match wins:
  1 validity fails or an arm line is missing/malformed/NA         -> Not confirmed (invalid run)
  2 B0 fails for any arm                                          -> Not confirmed (knob did not reach the operand)
  3 a capped arm (u1-u4) stores valueLen > L - 27, or ok > K, or no rejection (fail == none)
                                                                  -> Refuted (effect: does not cap)
  4 a capped arm rejects earlier than K (ok < K)                  -> Refuted (effect: caps)
  5 a control arm (u0, u5, u6) stops before max                   -> Not confirmed (something else limits the cell)
  6 a capped arm's failure text is not the HRegion message        -> Not confirmed (another check fired)
  7 any other band (B2, B3 value mismatch, B4, B5) fails          -> Not confirmed
  8 all bands pass                                                -> Confirmed (effect: caps)
"""
import argparse
import glob
import os
import re
import sys

ARMS = [('u0', 0), ('u1', 4096), ('u2', 65536), ('u3', 262144), ('u4', 65536), ('u5', 0), ('u6', 10485760)]
CAPPED_LABELS = {'u1', 'u2', 'u3', 'u4'}
CONTROL_LABELS = {'u0', 'u5', 'u6'}
INT_FIELDS = ['d', 'max', 'maxCellSize', 'ok', 'storedSize', 'valueLen', 'memstore', 'storefiles', 'nfiles']
MSG = re.compile(r'^DoNotRetryIOException: Cell with size (\d+) exceeds limit of (\d+) bytes in region ')


def parse_cap(line):
    if not line.startswith('CAP '):
        return None
    body, _, fail = line.rstrip('\n').partition(' fail=')
    kv = {}
    for tok in body.split()[1:]:
        if '=' in tok:
            k, v = tok.split('=', 1)
            kv[k] = v
    kv['fail'] = fail
    return kv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dir')
    ap.add_argument('--d', type=int, default=1000)
    ap.add_argument('--max', type=int, default=400)
    a = ap.parse_args()
    out = []
    flags = set()

    def rec(band, label, ok, msg):
        out.append('%s %-3s %-4s %s' % (band, label, 'PASS' if ok else 'FAIL', msg))
        return ok

    # validity: surefire
    rep = glob.glob(os.path.join(a.dir, 'org.*TestAppendCellSizeCap.txt'))
    sf = None
    if rep:
        m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+)', open(rep[0]).read())
        if m:
            sf = tuple(int(x) for x in m.groups())
    if not rec('V0', '-', sf is not None and sf[0] >= 1 and sf[1] == 0 and sf[2] == 0, 'surefire %s' % (sf,)):
        flags.add('invalid')
    lines = {}
    rp = os.path.join(a.dir, 'readings.txt')
    if os.path.exists(rp):
        for ln in open(rp):
            kv = parse_cap(ln)
            if kv and 'label' in kv:
                lines[kv['label']] = kv
    for label, L in ARMS:
        kv = lines.get(label)
        good = kv is not None
        if good:
            try:
                for f in INT_FIELDS:
                    kv[f] = int(kv[f])
            except (KeyError, ValueError):
                good = False
        if good and (kv['d'] != a.d or kv['max'] != a.max):
            good = False
        if not rec('V1', label, good, 'line present, parsable, d=%d max=%d' % (a.d, a.max)):
            flags.add('invalid')
            continue
        d, mx = a.d, a.max
        kfree = (L - 27) // d if L > 0 else None
        capped = L > 0 and kfree < mx
        K = min(mx, kfree) if L > 0 else mx
        if not rec('B0', label, kv['maxCellSize'] == L, 'maxCellSize=%d expect %d' % (kv['maxCellSize'], L)):
            flags.add('knob')
            continue
        rec('B1', label, kv['ok'] == K, 'ok=%d expect K=%d (capped=%s)' % (kv['ok'], K, capped))
        b2 = kv['valueLen'] == d * kv['ok'] and kv['storedSize'] == kv['valueLen'] + 27
        if not rec('B2', label, b2, 'valueLen=%d storedSize=%d expect %d/%d' % (
                kv['valueLen'], kv['storedSize'], d * kv['ok'], d * kv['ok'] + 27)):
            flags.add('other')
        m = MSG.match(kv['fail'])
        if capped:
            if kv['valueLen'] > L - 27 or kv['ok'] > K or kv['fail'] == 'none':
                flags.add('refute_nocap')
            elif kv['ok'] < K:
                flags.add('refute_early')
            if m is None:
                rec('B3', label, False, 'fail text not the HRegion message: %s' % kv['fail'][:160])
                if kv['fail'] != 'none':
                    flags.add('othercheck')
            else:
                S, LL = int(m.group(1)), int(m.group(2))
                if not rec('B3', label, S == 27 + d * (K + 1) and LL == L,
                           'S=%d L=%d expect S=%d L=%d' % (S, LL, 27 + d * (K + 1), L)):
                    flags.add('other')
        else:
            if kv['ok'] < mx:
                flags.add('control')
            if not rec('B3', label, kv['fail'] == 'none', 'fail=%s expect none' % kv['fail'][:160]):
                flags.add('other')
        sigma = sum(23 + d * k for k in range(1, kv['ok'] + 1))
        if not rec('B4', label, kv['memstore'] == sigma, 'memstore=%d expect %d' % (kv['memstore'], sigma)):
            flags.add('other')
        b5 = kv['nfiles'] == 1 and kv['valueLen'] <= kv['storefiles'] <= kv['valueLen'] + 65536
        if not rec('B5', label, b5, 'nfiles=%d storefiles=%d window [%d, %d]' % (
                kv['nfiles'], kv['storefiles'], kv['valueLen'], kv['valueLen'] + 65536)):
            flags.add('other')
    p = lines.get('put')
    out.append('REC put recorded-only %s' % ({k: p.get(k) for k in ('maxCellSize', 'valueLen', 'fail')} if p else 'MISSING'))
    if 'invalid' in flags:
        v, e = 'Not confirmed (invalid run: missing/malformed reading or surefire failure)', 'undetermined'
    elif 'knob' in flags:
        v, e = 'Not confirmed (knob did not reach the operand)', 'undetermined'
    elif 'refute_nocap' in flags:
        v, e = 'Refuted (a capped arm stored a cell larger than the limit or was never rejected)', 'does not cap'
    elif 'refute_early' in flags:
        v, e = 'Refuted (appends rejected earlier than predicted)', 'caps'
    elif 'control' in flags:
        v, e = 'Not confirmed (a control arm stopped early)', 'undetermined'
    elif 'othercheck' in flags:
        v, e = 'Not confirmed (another check fired)', 'undetermined'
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
