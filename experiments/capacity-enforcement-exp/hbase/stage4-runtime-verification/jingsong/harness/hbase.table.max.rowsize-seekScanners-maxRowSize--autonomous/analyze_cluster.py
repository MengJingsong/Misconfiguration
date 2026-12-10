#!/usr/bin/env python3
"""Cluster-tier analyzer, order 101 (frozen with the design). Usage: analyze_cluster.py <cluster-out-dir>

Inputs written by cluster-run.sh: cluster-run.log (header CELLS/VSIZE/ARMS/PL/N), get-<tag>.out (GETRESULT line),
alloc-<tag>-before.tsv / -after.tsv (ThreadAlloc), warncount.txt, hfiles.txt, alive.txt, logs-P*/ (RS logs),
jstat-<tag>.txt and conc-<tag>.out (recorded only).
Tags: base-PA, base-PB (small-row baselines), run1..run4 (ARMS in order, parallel seek off), run5 (PL, on).

Frozen bands (case-amended.md B3f, A7), V = VSIZE, N = CELLS, delta = 30, k(L) = min(N, min{k: k(V+delta) >= L}):
 C1 rchar per Get minus the baseline b of the same phase in [k*V - 256 KiB, k*(V + 8 KiB) + 1 MiB]; run5 k = N.
 C2 client outcome over the n Gets: arm with L >= N(V+delta): ok == n, okcells == N;
    throw arm: rtbe == n and site_seekScanners == n; run5: rtbe == n and site_next == n; other == 0 always.
 C3 RS-log WARN 'Max row size allowed' lines in the get window: runs 1-4 == 0; run5 >= 1.
 C4 RS heap allocated per Get (threads 'RpcServer.*port=<RS port>' handlers + 'RS_PARALLEL_SEEK*'), minus the
    baseline of the same phase: throw arms and run5 in [2kV - 512 KiB, 2k(V + 16 KiB) + 2 MiB]; no-throw arm
    >= 2NV - 512 KiB. (warm-PA / warm-PB batches are discarded warm-ups, not read.)
 Validity: HFILES == N at every line; ALIVE for every arm; GETRESULT present with n == 20; no OutOfMemoryError /
    ABORTING in the RS logs; run5: RS_PARALLEL_SEEK threads seen in the after-snapshot (else control did not run);
    run1 (default L) rchar >= N*V - 256 KiB (else blocks came from a cache: invalid).
Recorded only: jstat heap max (OU, EU+S0U+S1U+OU) during conc, conc gets, alter/describe output.
Verdict: Invalid (validity) > Refuted (a throw arm reads all N files: C1 r >= N*V - 256 KiB) > Not confirmed
(run5 control did not run, NA, or any other FAIL) > Confirmed (all PASS).
"""
import glob, os, re, sys

KIB = 1024; MIB = 1024 * 1024; DELTA = 30


def kvs(s):
    return dict(re.findall(r'(\w+)=(\S*)', s))


def k_of(L, V, N):
    for k in range(1, N + 1):
        if k * (V + DELTA) >= L:
            return k
    return N


def read(p):
    try:
        return open(p, errors='replace').read()
    except OSError:
        return None


def alloc_sel(d, tag, rsport):
    """per-thread delta summed over selected threads; returns (sum, nthreads, died) or None"""
    def load(p):
        t = read(p)
        if t is None or not t.startswith('T\t'):
            return None
        m = {}
        for line in t.splitlines()[1:]:
            f = line.split('\t')
            if len(f) >= 3 and f[0].isdigit() and f[1].lstrip('-').isdigit():
                m[int(f[0])] = (int(f[1]), f[2])
        return m
    b = load(os.path.join(d, f'alloc-{tag}-before.tsv')); a = load(os.path.join(d, f'alloc-{tag}-after.tsv'))
    if b is None or a is None or not a:
        return None
    pat = re.compile(r'(RpcServer\..*handler=\d+.*port=%s\b)|(^RS_PARALLEL_SEEK)' % rsport)
    tot = 0; n = 0; died = 0; psk = 0
    for tid, (v, name) in a.items():
        if pat.search(name):
            tot += v - (b[tid][0] if tid in b else 0); n += 1
            if name.startswith('RS_PARALLEL_SEEK'):
                psk += 1
    for tid, (v, name) in b.items():
        if tid not in a and pat.search(name):
            died += 1
    return tot, n, died, psk


def main(d):
    res = []
    hdr = read(os.path.join(d, 'cluster-run.log')) or ''
    m = re.search(r'CELLS=(\d+) VSIZE=(\d+) ARMS=([\d ]+?) PL=(\d+) D=\d+ N=(\d+)', hdr)
    if not m:
        print('NA header'); print('CLUSTER_TIER: Invalid'); return 2
    N, V, arms, PL, n = int(m[1]), int(m[2]), [int(x) for x in m[3].split()], int(m[4]), int(m[5])
    rsport = 16020
    tags = {f'run{i + 1}': (L, False) for i, L in enumerate(arms)}
    tags['run5'] = (PL, True)
    invalid = False; refuted = False; ctrl_ran = True; na = False

    def gr(tag):
        t = read(os.path.join(d, f'get-{tag}.out'))
        if t is None:
            return None
        g = [l for l in t.splitlines() if l.startswith('GETRESULT')]
        return kvs(g[-1]) if g else None

    base = {}
    for ph, bt in (('A', 'base-PA'), ('B', 'base-PB')):
        g = gr(bt); al = alloc_sel(d, bt, rsport)
        if g is None or 'rchar_per_get' not in g or al is None:
            res.append((f'V baseline {bt}', 'NA', 'missing')); na = True; base[ph] = (0, 0)
        else:
            base[ph] = (int(g['rchar_per_get']), al[0] / int(g['n']))
            res.append((f'V baseline {bt}', 'PASS' if g.get('ok') == str(n) else 'FAIL',
                        f'rchar_per_get={g["rchar_per_get"]} alloc_per_get={int(base[ph][1])} ok={g.get("ok")}'))
    hf = read(os.path.join(d, 'hfiles.txt')) or ''
    bad = [l for l in hf.splitlines() if l.startswith('HFILES') and kvs(l).get('n') != str(N)]
    res.append(('V hfiles', 'PASS' if hf and not bad else 'FAIL', f'{len(hf.splitlines())} lines; bad={bad}'))
    alive = read(os.path.join(d, 'alive.txt')) or ''
    logs = ''.join(read(p) or '' for p in glob.glob(os.path.join(d, 'logs-P*', '*.log')))
    oom = len(re.findall(r'OutOfMemoryError|ABORTING region server', logs))
    res.append(('V no OOM/abort', 'PASS' if oom == 0 and logs else 'FAIL', f'matches={oom} logbytes={len(logs)}'))
    wc = {kvs(l)['tag']: int(kvs(l)['warn']) for l in (read(os.path.join(d, 'warncount.txt')) or '').splitlines()
          if l.startswith('WARNCOUNT') and kvs(l).get('warn', '').isdigit()}
    for tag, (L, par) in tags.items():
        res.append((f'V alive {tag}', 'PASS' if f'ALIVE tag={tag} ' in alive else 'FAIL', ''))
        g = gr(tag)
        if g is None or g.get('n') != str(n):
            res.append((f'V getresult {tag}', 'FAIL', f'{g}')); invalid = True; continue
        ph = 'B' if par else 'A'
        k = N if par else k_of(L, V, N)
        nothrow = (not par) and L >= N * (V + DELTA)
        r = int(g['rchar_per_get']) - base[ph][0]
        lo, hi = k * V - 256 * KIB, k * (V + 8 * KIB) + MIB
        res.append((f'C1 {tag} L={L} rchar', 'PASS' if lo <= r <= hi else 'FAIL', f'r={r} band=[{lo},{hi}] k={k}'))
        if not par and not nothrow and r >= N * V - 256 * KIB:
            refuted = True
        if tag == 'run1' and r < N * V - 256 * KIB:
            invalid = True; res.append(('V run1 full read', 'FAIL', f'r={r}'))
        if nothrow:
            ok = g.get('ok') == str(n) and g.get('okcells') == str(N); exp = f'ok={n} okcells={N}'
        elif par:
            ok = g.get('rtbe') == str(n) and g.get('site_next') == str(n); exp = f'rtbe={n} site_next={n}'
        else:
            ok = g.get('rtbe') == str(n) and g.get('site_seekScanners') == str(n); exp = f'rtbe={n} site_seekScanners={n}'
        ok = ok and g.get('other') == '0'
        res.append((f'C2 {tag} outcome', 'PASS' if ok else 'FAIL',
                    f'ok={g.get("ok")} okcells={g.get("okcells")} rtbe={g.get("rtbe")} seek={g.get("site_seekScanners")} next={g.get("site_next")} other={g.get("other")}; expect {exp}'))
        w = wc.get(tag)
        if w is None:
            res.append((f'C3 {tag} warn', 'NA', 'missing')); na = True
        else:
            ok = (w >= 1) if par else (w == 0)
            res.append((f'C3 {tag} warn', 'PASS' if ok else 'FAIL', f'warn={w} expect {">=1" if par else "0"}'))
        al = alloc_sel(d, tag, rsport)
        if al is None:
            res.append((f'C4 {tag} alloc', 'NA', 'missing snapshot')); na = True
        else:
            a = al[0] / n - base[ph][1]
            if nothrow:
                lo, hi = 2 * N * V - 512 * KIB, float('inf')
            else:
                lo, hi = 2 * k * V - 512 * KIB, 2 * k * (V + 16 * KIB) + 2 * MIB
            res.append((f'C4 {tag} L={L} alloc', 'PASS' if lo <= a <= hi else 'FAIL',
                        f'a={int(a)} band=[{lo},{hi}] k={k} threads={al[1]} died={al[2]} parallelSeekThreads={al[3]}'))
            if par and al[3] == 0:
                ctrl_ran = False; res.append(('V run5 parallel seek ran', 'FAIL', 'no RS_PARALLEL_SEEK thread'))
        js = read(os.path.join(d, f'jstat-{tag}.txt'))
        if js:
            rows = [l.split() for l in js.splitlines() if re.match(r'^\s*[\d.]+\s', l)]
            hdrl = [l.split() for l in js.splitlines() if 'EU' in l]
            if rows and hdrl:
                h = hdrl[0]; ix = {c: h.index(c) for c in ('S0U', 'S1U', 'EU', 'OU') if c in h}
                try:
                    ou = max(float(x[ix['OU']]) for x in rows)
                    tot = max(sum(float(x[ix[c]]) for c in ('S0U', 'S1U', 'EU', 'OU')) for x in rows)
                    res.append((f'R {tag} heap', 'REC', f'max OU={ou / 1024:.1f} MiB, max used={tot / 1024:.1f} MiB, samples={len(rows)}'))
                except (KeyError, ValueError, IndexError):
                    res.append((f'R {tag} heap', 'REC', 'unparsable'))
        cg = read(os.path.join(d, f'conc-{tag}.out')) or ''
        mm = re.search(r'gets=(\d+)', cg)
        res.append((f'R {tag} conc', 'REC', f'gets={mm[1] if mm else "NA"}'))
    for r in res:
        print(f'{r[1]:4} {r[0]}: {r[2]}')
    st = [r[1] for r in res if r[1] != 'REC']
    if invalid or any(r[1] == 'FAIL' for r in res if r[0].startswith('V') and 'parallel seek ran' not in r[0]):
        v = 'Invalid'
    elif refuted:
        v = 'Refuted'
    elif not ctrl_ran or na or any(s != 'PASS' for s in st):
        v = 'Not confirmed'
    else:
        v = 'Confirmed'
    print(f'CLUSTER_TIER: {v}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
