#!/usr/bin/env python3
"""Unit-tier analyzer, order 101 (frozen with the design). Usage: analyze_unit.py <readings.txt> [surefire.txt]

Reads the 'ROWSIZE ...' lines the test wrote and checks the frozen unit bands (case-amended.md, B2f/A4):
 U1 Part A, per L: k == k(L); constructor throws RowTooBigException@seekScanners iff k(L) < N, else none;
    for a throw arm S_{k-1} < L <= S_k; delta in (0, 200).
 U2 Part B whole-row, per L: median over the measured reps (rep>=1) of
    bytesRead in [k*V, k*(V+64KiB)+64KiB]; alloc in [2*k*V, k*(2V+320KiB)+2MiB] (A5: two heap copies per block);
    outcome: throw arms RowTooBigException site seekScanners; L with k==N and L < N*(V+delta)
    -> RowTooBigException site next; L >= N*(V+delta) -> OK cells=N.
 U3 lazy control (explicit columns, L=LAZY): outcome RowTooBigException site next; bytesRead and alloc in the
    k=N band.
 V  validity: every BSETUP files == N, memstore == 0, blockcache null; every B line files == N.
Prints one line per check: PASS/FAIL/NA, then 'UNIT_TIER: Confirmed|Not confirmed|Refuted|Invalid'.
Refuted = some throw arm (k(L) < N) has Part A k == N or Part B bytesRead in the k=N band (seek check not binding).
"""
import re, statistics, sys

KIB = 1024; MIB = 1024 * 1024


def kv(line):
    return dict(re.findall(r'(\w+)=(\S*)', line))


def k_of(L, V, N, delta):
    s = V + delta
    for k in range(1, N + 1):
        if k * s >= L:
            return k
    return N


def main(path):
    lines = [l.strip() for l in open(path, errors='replace') if l.startswith('ROWSIZE ')]
    cfgA = [kv(l) for l in lines if l.startswith('ROWSIZE CONFIG part=A')]
    cfgB = [kv(l) for l in lines if l.startswith('ROWSIZE CONFIG part=B')]
    res = []  # (id, status, note)
    if not cfgA or not cfgB:
        print('NA config line missing'); print('UNIT_TIER: Invalid'); return 2
    V = int(cfgA[0]['V']); N = int(cfgA[0]['N'])
    A = [kv(l) for l in lines if l.startswith('ROWSIZE A ')]
    B = [kv(l) for l in lines if l.startswith('ROWSIZE B ')]
    S = [kv(l) for l in lines if l.startswith('ROWSIZE BSETUP ')]
    refuted = False
    # delta from Part A (all arms report the same cell size)
    deltas = {int(a['delta']) for a in A if a.get('delta', '-1').lstrip('-').isdigit() and int(a['delta']) >= 0}
    delta = min(deltas) if deltas else None
    res.append(('U1-delta', 'PASS' if delta is not None and len(deltas) == 1 and 0 < delta < 200 else 'FAIL',
                f'delta={sorted(deltas)}'))
    if delta is None:
        delta = 30
    for a in A:
        try:
            L = int(a['L']); k = int(a['k']); sk = int(a['Sk']); skm1 = int(a['Skm1'])
        except (KeyError, ValueError):
            res.append(('U1', 'NA', f'malformed A line {a}')); continue
        ke = k_of(L, V, N, delta)
        throw_expected = ke < N
        ctor = a.get('ctor', '?')
        ok = (k == ke)
        if throw_expected:
            ok = ok and ctor == 'RowTooBigException@seekScanners' and skm1 < L <= sk
            if k == N:
                refuted = True
        else:
            ok = ok and ctor == 'none'
        res.append((f'U1 L={L}', 'PASS' if ok else 'FAIL',
                    f'k={k} expect {ke}; ctor={ctor}; S_k-1={skm1} S_k={sk}; next={a.get("next")} (recorded only)'))
    seen = set()
    for s in S:
        ok = s.get('files') == str(N) and s.get('memstore') == '0' and s.get('blockcache') == 'null'
        res.append((f'V setup {s.get("arm")} L={s.get("L")}', 'PASS' if ok else 'FAIL',
                    f'files={s.get("files")} memstore={s.get("memstore")} blockcache={s.get("blockcache")}'))
    groups = {}
    for b in B:
        if '(warmup)' in b.get('rep', ''):
            continue
        groups.setdefault((b.get('arm'), b.get('L')), []).append(b)
    if not groups:
        res.append(('U2', 'NA', 'no Part B lines'))
    for (arm, Ls), bs in groups.items():
        if arm not in ('whole', 'lazy') or not (Ls or '').isdigit():
            res.append(('U2 malformed', 'NA', f'line(s) without arm/L: {len(bs)}')); continue
        L = int(Ls)
        if any(b.get('files') != str(N) for b in bs):
            res.append((f'V files {arm} L={L}', 'FAIL', 'store file count changed'))
        try:
            br = statistics.median(int(b['bytesRead']) for b in bs)
            al = statistics.median(int(b['alloc']) for b in bs)
        except (KeyError, ValueError):
            res.append((f'U2 {arm} L={L}', 'NA', 'non-numeric reading')); continue
        outs = {(b.get('outcome'), b.get('site'), b.get('cells')) for b in bs}
        if arm == 'whole':
            ke = k_of(L, V, N, delta)
            if ke < N:
                exp = ('RowTooBigException', 'seekScanners')
            elif L < N * (V + delta):
                exp = ('RowTooBigException', 'next')
            else:
                exp = ('OK', 'none', str(N))
            tag = 'U2'
        else:
            ke = N; exp = ('RowTooBigException', 'next'); tag = 'U3'
        ok_out = all(o[:len(exp)] == exp for o in outs)
        lo_b, hi_b = ke * V, ke * (V + 64 * KIB) + 64 * KIB
        lo_a, hi_a = 2 * ke * V, ke * (2 * V + 320 * KIB) + 2 * MIB
        ok_b = lo_b <= br <= hi_b
        ok_a = lo_a <= al <= hi_a
        if arm == 'whole' and ke < N and N * V <= br:
            refuted = True
        res.append((f'{tag} {arm} L={L} outcome', 'PASS' if ok_out else 'FAIL', f'{sorted(outs)} expect {exp}'))
        res.append((f'{tag} {arm} L={L} bytesRead', 'PASS' if ok_b else 'FAIL',
                    f'median={int(br)} band=[{lo_b},{hi_b}] k={ke} n={len(bs)}'))
        res.append((f'{tag} {arm} L={L} alloc', 'PASS' if ok_a else 'FAIL',
                    f'median={int(al)} band=[{lo_a},{hi_a}] k={ke} n={len(bs)}'))
    for r in res:
        print(f'{r[1]:4} {r[0]}: {r[2]}')
    stat = [r[1] for r in res]
    validity_fail = any(r[1] != 'PASS' for r in res if r[0].startswith('V'))
    if validity_fail or 'NA' in stat or len(A) == 0 or len(groups) == 0:
        verdict = 'Invalid' if validity_fail else 'Not confirmed'
    elif refuted:
        verdict = 'Refuted'
    elif all(s == 'PASS' for s in stat):
        verdict = 'Confirmed'
    else:
        verdict = 'Not confirmed'
    print(f'UNIT_TIER: {verdict}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
