#!/usr/bin/env python3
"""Known-answer tests for analyze_unit.py and analyze_cluster.py (order 101, pre-freeze).
Usage: known_answer.py <unit-real-readings.txt> <cluster-real-dir> <workdir>
Builds one input per verdict branch from the real pre-freeze instcheck output (plus a synthetic run-mode unit file),
runs the analyzers and compares the verdict line with the expected one. Prints a table; exit 1 on any mismatch."""
import os, re, shutil, subprocess, sys

H = os.path.dirname(os.path.abspath(__file__))
MIB = 1024 * 1024


def run(script, arg):
    out = subprocess.run([sys.executable, os.path.join(H, script), arg], capture_output=True, text=True).stdout
    m = re.search(r'(UNIT|CLUSTER)_TIER: (.*)', out)
    return m.group(2).strip() if m else 'NO-VERDICT', out


def synth_unit_run():
    """run-mode lines (V = 4 MiB, N = 12) built from the source arithmetic: per block read V + 46 KiB, alloc 2V + 230 KiB"""
    V, N, d = 4 * MIB, 12, 30
    Ls = [1, 8388608, 8388808, 10485760, 27262976, 50331648, 1073741824]
    out = [f'ROWSIZE CONFIG part=A V={V} N={N} mode=run']
    def k_of(L):
        for k in range(1, N + 1):
            if k * (V + d) >= L:
                return k
        return N
    for L in Ls:
        k = k_of(L)
        ctor = 'RowTooBigException@seekScanners' if k < N else 'none'
        out.append(f'ROWSIZE A L={L} k={k} Sk={k * (V + d)} Skm1={(k - 1) * (V + d)} delta={d} ctor={ctor} next=x seeks=[] msg=')
    out.append(f'ROWSIZE CONFIG part=B V={V} N={N} mode=run Xmx=1 gc=x')
    for arm, L in [('whole', L) for L in Ls] + [('lazy', 10485760)]:
        k = N if arm == 'lazy' else k_of(L)
        out.append(f'ROWSIZE BSETUP arm={arm} L={L} files={N} memstore=0 blockcache=null')
        if arm == 'lazy' or (k == N and L < N * (V + d)):
            o, s, c = 'RowTooBigException', 'next', -1
        elif k < N:
            o, s, c = 'RowTooBigException', 'seekScanners', -1
        else:
            o, s, c = 'OK', 'none', N
        for rep in range(6):
            r = '0(warmup)' if rep == 0 else str(rep)
            out.append(f'ROWSIZE B arm={arm} L={L} rep={r} outcome={o} site={s} cells={c} bytesRead={k * (V + 46 * 1024)} '
                       f'alloc={k * (2 * V + 230 * 1024) + 6000} files={N} msg=')
    return out


def main(ureal, cdir, work):
    os.makedirs(work, exist_ok=True)
    rows = []
    real = open(ureal).read().splitlines()
    cases = []
    p = os.path.join(work, 'u-real.txt'); open(p, 'w').write('\n'.join(real) + '\n'); cases.append(('unit', 'real instcheck (pass)', p, 'Confirmed'))
    syn = synth_unit_run()
    p = os.path.join(work, 'u-synth-run.txt'); open(p, 'w').write('\n'.join(syn) + '\n'); cases.append(('unit', 'synthetic run-mode, all bands (pass, incl. next() arm)', p, 'Confirmed'))
    bad = [re.sub(r'alloc=(\d+)', lambda m: 'alloc=' + str(int(m[1]) * 3), l) if ' L=1 rep=' in l else l for l in real]
    p = os.path.join(work, 'u-fail-alloc.txt'); open(p, 'w').write('\n'.join(bad) + '\n'); cases.append(('unit', 'alloc out of band (fail)', p, 'Not confirmed'))
    ref = [re.sub(r'k=1 ', 'k=4 ', l).replace('ctor=RowTooBigException@seekScanners', 'ctor=none') if l.startswith('ROWSIZE A L=1 ') else l for l in real]
    p = os.path.join(work, 'u-refuted.txt'); open(p, 'w').write('\n'.join(ref) + '\n'); cases.append(('unit', 'seek check not binding (refuted)', p, 'Refuted'))
    inv = [l.replace('files=4 memstore', 'files=3 memstore') if 'BSETUP arm=whole L=1 ' in l else l for l in real]
    p = os.path.join(work, 'u-invalid.txt'); open(p, 'w').write('\n'.join(inv) + '\n'); cases.append(('unit', 'store file count != N (invalid)', p, 'Invalid'))
    mal = [re.sub(r'bytesRead=\d+', 'bytesRead=NA', l) if ' L=2097152 rep=' in l and 'whole' in l else l for l in real]
    mal.append('ROWSIZE B arm=whole garbage line without numbers')
    p = os.path.join(work, 'u-malformed.txt'); open(p, 'w').write('\n'.join(mal) + '\n'); cases.append(('unit', 'NA / malformed readings', p, 'Not confirmed'))
    p = os.path.join(work, 'u-empty.txt'); open(p, 'w').write('nothing\n'); cases.append(('unit', 'missing config (empty)', p, 'Invalid'))

    def cl(name, mut, exp):
        d = os.path.join(work, 'c-' + name)
        shutil.rmtree(d, ignore_errors=True); shutil.copytree(cdir, d)
        mut(d); cases.append(('cluster', name, d, exp))

    def edit(d, f, a, b):
        q = os.path.join(d, f); s = open(q).read(); open(q, 'w').write(s.replace(a, b))

    cl('real', lambda d: None, 'Confirmed')
    cl('warn-in-seek-arm', lambda d: edit(d, 'warncount.txt', 'tag=run2 warn=0', 'tag=run2 warn=3'), 'Not confirmed')
    def refute(d):
        q = os.path.join(d, 'get-run2.out'); s = open(q).read()
        s = re.sub(r'GETRESULT n=20 rchar_total=\d+ rchar_per_get=\d+', 'GETRESULT n=20 rchar_total=83900000 rchar_per_get=4195000', s)
        open(q, 'w').write(s)
    cl('throw-arm-reads-all', refute, 'Refuted')
    cl('hfiles-changed', lambda d: edit(d, 'hfiles.txt', 'tag=run2 phase=after-get n=4', 'tag=run2 phase=after-get n=1'), 'Invalid')
    cl('missing-alloc', lambda d: os.remove(os.path.join(d, 'alloc-run2-after.tsv')), 'Not confirmed')
    def noctrl(d):
        q = os.path.join(d, 'alloc-run5-after.tsv'); s = open(q).read(); open(q, 'w').write(s.replace('RS_PARALLEL_SEEK', 'XS_PARALLEL_SEEK'))
    cl('control-did-not-run', noctrl, 'Not confirmed')
    def jsna(d):
        q = os.path.join(d, 'alloc-run1-after.tsv'); open(q, 'w').write('')
    cl('empty-alloc-snapshot', jsna, 'Not confirmed')
    ok = True
    print('| analyzer | known-answer input | expected | actual | match |')
    print('|---|---|---|---|---|')
    for kind, name, path, exp in cases:
        got, out = run('analyze_unit.py' if kind == 'unit' else 'analyze_cluster.py', path)
        m = got == exp; ok &= m
        print(f'| {kind} | {name} | {exp} | {got} | {"yes" if m else "NO"} |')
        open(path.rstrip('/') + ('.out' if os.path.isdir(path) else '.analysis.txt'), 'w').write(out)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
