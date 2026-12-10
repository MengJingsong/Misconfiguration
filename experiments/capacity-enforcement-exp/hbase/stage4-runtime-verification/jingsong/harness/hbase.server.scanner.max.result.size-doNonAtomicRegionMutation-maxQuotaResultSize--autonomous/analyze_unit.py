#!/usr/bin/env python3
"""Order 82 unit-tier analysis (B2f/B2g as amended A1-A5, 2026-12-09). Frozen with the design.

Usage: analyze_unit.py <main readings.txt> <restart readings.txt> [--rows N]
Reads ARM / CALL / LL lines written by TestO82MultiResponseCap and checks every frozen band (B2f, amended table).
Prints one line per band (PASS/FAIL/NA) and a final 'VERDICT unit: <row>' line:
  Confirmed - caps   every band passes
  Refuted            a capped M/R arm has a call with cell bytes >= 2L, or M arms below the batch size all show the
                     same call count as the 100 MiB control (the key does not reach the check)
  Partial            anything else that fails or is missing (does not settle the tier)
"""
import math
import re
import sys

S = 65567          # estimatedSerializedSizeOf of an r%04d cell, 65,536 B value (B2c)
S_W = 65568        # the same for a 'wide' cell (qualifier c%02d)
B_MIN, B_MAX = 65564, 65574   # HFile data-block bytes per r%04d cell (A3: 8 + key 19 + value + tags 0|2 + mvcc 1..9)
PB_PER_ADMITTED = 64
PB_PER_REFUSED = 4096
PB_FIXED = 1024
KV = re.compile(r'(\w+)=(-?\w+)')


def parse(path):
    arms, cur = [], None
    try:
        lines = open(path).read().splitlines()
    except OSError as e:
        print('NA input missing: %s (%s)' % (path, e))
        return None
    for ln in lines:
        tag = ln.split(' ', 1)[0]
        if tag not in ('ARM', 'CALL', 'LL'):
            continue
        d = dict(KV.findall(ln))
        try:
            if tag == 'ARM':
                cur = {k: (v if k == 'phase' else int(v)) for k, v in d.items()}
                cur['calls_l'], cur['ll_l'] = [], []
                arms.append(cur)
            elif cur is not None and d.get('phase') == cur['phase'] and int(d.get('L', -1)) == cur['L']:
                rec = {k: (v if k == 'phase' else int(v)) for k, v in d.items()}
                (cur['calls_l'] if tag == 'CALL' else cur['ll_l']).append(rec)
            else:
                print('NOTE unmatched line ignored: %s' % ln[:120])
        except ValueError:
            print('NOTE malformed line ignored: %s' % ln[:120])
    return arms


def k_cell(L, n):
    return min(n, L // S + 1)


def k_blk_min(L, n):
    return min(n, L // (2 * B_MAX) + 1)


results = []


def band(name, ok, detail):
    st = 'NA' if ok is None else ('PASS' if ok else 'FAIL')
    results.append((name, st))
    print('%s %s: %s' % (st, name, detail))


def check_capped_arm(a, n):
    """M or R arm: exact chunking by the cell clause (memstore: block bytes 0)."""
    L, lab = a['L'], '%s L=%d' % (a['phase'], a['L'])
    k = k_cell(L, n)
    calls = math.ceil(n / k)
    band('U-B1 calls %s' % lab, a['calls'] == calls, 'calls=%d expected=%d (k=%d)' % (a['calls'], calls, k))
    adm = [c['admitted'] for c in a['calls_l']]
    exp = [k] * (calls - 1) + [n - (calls - 1) * k]
    cb = [c['cellBytes'] for c in a['calls_l']]
    mx = max(cb) if cb else -1
    if k < n:
        okmax = (L - S) < mx <= L + S
    else:
        okmax = mx == n * S
    before_ok = all(c['maxCellBefore'] <= L and c['maxBlockBefore'] <= L for c in a['calls_l'])
    band('U-B2 per-call admitted/cell bytes %s' % lab, adm == exp and okmax and before_ok and len(cb) > 0,
         'admitted=%s expected=%s maxCellBytes=%d bound=(%d,%d] operandsBeforeAdmitted<=L:%s'
         % (compact(adm), compact(exp), mx, (L - S) if k < n else n * S - 1, L + S if k < n else n * S, before_ok))
    band('U-B3 counter %s' % lab, a['dCounter'] == a['calls'] - 1,
         'dCounter=%d calls-1=%d' % (a['dCounter'], a['calls'] - 1))
    ll_ok, worst = a['ll'] == a['calls'] and len(a['ll_l']) == a['calls'], ''
    for r in a['ll_l']:
        ni = r['multiGets']
        ai = min(k, ni)
        lo, hi = ai * S, ai * S + PB_FIXED + PB_PER_ADMITTED * ai + PB_PER_REFUSED * (ni - ai)
        if not (lo <= r['responseSize'] <= hi):
            ll_ok, worst = False, 'record %d size %d not in [%d,%d]' % (r['i'], r['responseSize'], lo, hi)
    mxr = max([r['responseSize'] for r in a['ll_l']] or [-1])
    band('U-B4 large-log responseSize %s' % lab, ll_ok,
         'records=%d calls=%d maxResponseSize=%d %s' % (a['ll'], a['calls'], mxr, worst))


def compact(lst):
    if not lst:
        return '[]'
    if len(set(lst[:-1])) <= 1 and len(lst) > 2:
        return '[%d x%d, %d]' % (lst[0], len(lst) - 1, lst[-1])
    return str(lst)


def check_f_arm(a, n):
    L, lab = a['L'], 'F L=%d' % a['L']
    kc, kb = k_cell(L, n), k_blk_min(L, n)
    lo, hi = math.ceil(n / kc), math.ceil(n / kb)
    band('U-B5 F calls %s' % lab, lo <= a['calls'] <= hi, 'calls=%d range=[%d,%d]' % (a['calls'], lo, hi))
    cb = [c['cellBytes'] for c in a['calls_l']]
    mx = max(cb) if cb else -1
    madm = max([c['admitted'] for c in a['calls_l']] or [-1])
    before_ok = all(c['maxCellBefore'] <= L and c['maxBlockBefore'] <= L for c in a['calls_l'])
    band('U-B5 F per-call cell bytes %s' % lab, len(cb) > 0 and mx <= L + S and madm <= kc and before_ok,
         'maxCellBytes=%d <= L+s=%d; maxAdmitted=%d <= %d; operandsBeforeAdmitted<=L:%s'
         % (mx, L + S, madm, kc, before_ok))
    band('U-B3 counter %s' % lab, a['dCounter'] == a['calls'] - 1,
         'dCounter=%d calls-1=%d' % (a['dCounter'], a['calls'] - 1))
    ll_ok = a['ll'] == a['calls'] and len(a['ll_l']) == a['calls']
    for r in a['ll_l']:
        if r['responseSize'] > L + S + PB_FIXED + PB_PER_REFUSED * r['multiGets'] and kc < n:
            ll_ok = False
    mxr = max([r['responseSize'] for r in a['ll_l']] or [-1])
    band('U-B4 F large-log responseSize %s' % lab, ll_ok,
         'records=%d calls=%d maxResponseSize=%d <= L+s+1024+4096*N_i' % (a['ll'], a['calls'], mxr))


def check_w(a):
    c0 = a['calls_l'][0] if a['calls_l'] else None
    ok = a['calls'] == 2 and c0 is not None and c0['admitted'] == 1 and c0['cellBytes'] == 64 * S_W \
        and a['dCounter'] == 1
    band('U-B6 W overshoot by one action', ok, 'calls=%d call0 admitted=%s cellBytes=%s (expect 1, %d) dCounter=%d'
         % (a['calls'], c0 and c0['admitted'], c0 and c0['cellBytes'], 64 * S_W, a['dCounter']))
    ll0 = a['ll_l'][0] if a['ll_l'] else None
    lo, hi = 64 * S_W, 64 * S_W + PB_FIXED + PB_PER_ADMITTED + 2 * PB_PER_REFUSED
    band('U-B6 W large log', a['ll'] == 2 and ll0 is not None and lo <= ll0['responseSize'] <= hi,
         'records=%d first responseSize=%s in [%d,%d]' % (a['ll'], ll0 and ll0['responseSize'], lo, hi))


def validity(a, n):
    return a['results'] == a['expect'] and a['correct'] == a['expect'] and a['effL'] == a['L'] and a['noCall'] == 0


def main():
    args = sys.argv[1:]
    n = 400
    if '--rows' in args:
        i = args.index('--rows')
        n = int(args[i + 1])
        del args[i:i + 2]
    main_arms = parse(args[0])
    rst_arms = parse(args[1]) if len(args) > 1 else None
    if main_arms is None or rst_arms is None:
        band('inputs', None, 'missing input')
        print('VERDICT unit: Partial (missing input)')
        return
    allarms = [a for a in main_arms + rst_arms if a['phase'] != 'WARMUP']
    val = all(validity(a, n) for a in allarms)
    band('U-V validity (all rows correct, effective L = applied L, every Get inside an RPC call)', val,
         '; '.join('%s/%d: res=%d ok=%d effL=%d noCall=%d' % (a['phase'], a['L'], a['results'], a['correct'],
                                                              a['effL'], a['noCall']) for a in allarms))
    m = [a for a in main_arms if a['phase'] == 'M']
    f = [a for a in main_arms if a['phase'] == 'F']
    w = [a for a in main_arms if a['phase'] == 'W']
    r = [a for a in rst_arms if a['phase'] == 'R']
    expectedL = None
    for a in m + r:
        check_capped_arm(a, n)
    for a in w:
        check_w(a)
    for a in f:
        check_f_arm(a, n)
    present = len(m) >= 2 and len(f) >= 2 and len(w) == 1 and len(r) == 1
    band('U-arms present (M x>=2, F x>=2, W, R)', present, 'M=%d F=%d W=%d R=%d' % (len(m), len(f), len(w), len(r)))
    # refutation rows (B2g)
    refuted = []
    for a in m + r:
        if a['L'] < n * S:
            for c in a['calls_l']:
                if c['cellBytes'] >= 2 * a['L'] and c['admitted'] > 1:
                    refuted.append('%s L=%d call with %d cell bytes >= 2L' % (a['phase'], a['L'], c['cellBytes']))
    capped = [a for a in m if a['L'] < n * S]
    ctrl = [a for a in m if a['L'] >= n * S]
    if capped and ctrl and all(a['calls'] == ctrl[0]['calls'] for a in capped):
        refuted.append('every capped M arm has the control call count %d' % ctrl[0]['calls'])
    fails = [nm for nm, st in results if st != 'PASS']
    if refuted:
        print('VERDICT unit: Refuted (%s)' % '; '.join(refuted))
    elif not fails:
        print('VERDICT unit: Confirmed - caps')
    else:
        print('VERDICT unit: Partial (bands not passing: %s)' % ', '.join(fails))


if __name__ == '__main__':
    main()
