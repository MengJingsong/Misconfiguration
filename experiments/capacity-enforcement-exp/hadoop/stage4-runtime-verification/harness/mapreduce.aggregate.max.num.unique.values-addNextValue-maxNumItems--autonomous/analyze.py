#!/usr/bin/env python3
"""A6 readings for the sweep/D10 arms: E, H, ParOldGen at the final pause; max E overall; R, O.
Usage: python3 -I analyze.py <logs/cluster dir>"""
import glob, os, re, sys
L = sys.argv[1]
K = 1024
pred = {  # arm: (O, R, s, Elo, Ehi, dHlo_MB, dHhi_MB)
 'c1000': (1001, 8008, 1001, 1001, 11001, None, None),
 'c100000': (100001, 800008, 100001, 100001, 110001, 4.4, 16.6),
 'c1M': (1000001, 4000000, 1000001, 1000001, 1010001, 71.9, 140.4),
 'c3M': (3000001, 4000000, 3000001, 3000001, 3010001, 221.9, 415.4),
 'unset': (4000000, 4000000, 3999998, 3999998, 4009998, 300.0, 550.0),
 'D10': (10, 80, 10, 10, 10010, -3.0, 3.0),
}
fullre = re.compile(r'Full GC \(Heap Inspection Initiated GC\).*\[ParOldGen: (\d+)K->(\d+)K\(\d+K\)\] (\d+)K->(\d+)K\(\d+K\)')
res = {}
for arm in pred:
    outs = [p for p in glob.glob(f'{L}/{arm}.containers/*/stdout') if 'S4PAUSE-CONF' in open(p, errors='replace').read()]
    if len(outs) != 1:
        print(arm, 'reduce stdout candidates', outs); continue
    lines = open(outs[0], errors='replace').read().splitlines()
    starts = [(i, int(re.search(r'k=(\d+) t=(\d+)', l).group(1)), int(re.search(r't=(\d+)', l).group(1))) for i, l in enumerate(lines) if l.startswith('S4PAUSE-START')]
    ends = [(i, int(re.search(r'k=(\d+) t=(\d+)', l).group(1)), int(re.search(r't=(\d+)', l).group(1))) for i, l in enumerate(lines) if l.startswith('S4PAUSE-END')]
    si, sk, st = starts[-1]; ei, ek, et = ends[-1]
    gcs = [fullre.search(l) for l in lines[si:ei]]
    gcs = [g for g in gcs if g]
    H = int(gcs[-1].group(4)) * K if gcs else None
    OG = int(gcs[-1].group(2)) * K if gcs else None
    samp = []
    for l in open(f'{L}/{arm}.samples'):
        f = l.split()
        if l.startswith('#') or len(f) < 5 or f[3] == 'NA': continue
        samp.append((int(f[0]), int(f[1]), int(f[3]), int(f[4])))
    inwin = [s for s in samp if s[0] >= st and s[1] <= et]
    E = max(s[2] for s in inwin) if inwin else None
    Emax = max(s[2] for s in samp) if samp else None
    O = open(f'{L}/{arm}.out').read().split()[1]
    cl = open(f'{L}/{arm}.client.log').read()
    R = int(re.search(r'Reduce input records=(\d+)', cl).group(1))
    res[arm] = dict(stdout=os.path.relpath(outs[0], L), pauses=[(k, t) for _, k, t in starts], final=(sk, st, et), ngc=len(gcs),
                    nsamp_win=len(inwin), E=E, Emax=Emax, H=H, OG=OG, O=int(O), R=R)
base = res.get('c1000', {}).get('H')
print('arm\tO\tR\tfinalk\tsamples_in_win\tE\tEmax_all\tH_bytes\tParOldGen_after_bytes\tdH_MB\tchecks')
for arm, r in res.items():
    p = pred[arm]
    dH = (r['H'] - base) / 1e6 if (r['H'] is not None and base is not None) else None
    chk = []
    chk.append('O ok' if r['O'] == p[0] else 'O MISS')
    chk.append('R ok' if r['R'] == p[1] else 'R MISS')
    chk.append('E ok' if r['E'] is not None and p[3] <= r['E'] <= p[4] else 'E MISS')
    if p[5] is not None:
        chk.append('dH ok' if dH is not None and p[5] <= dH <= p[6] else 'dH MISS')
    print(f"{arm}\t{r['O']}\t{r['R']}\t{r['final'][0]}\t{r['nsamp_win']}\t{r['E']}\t{r['Emax']}\t{r['H']}\t{r['OG']}\t{dH if dH is None else round(dH, 3)}\t{', '.join(chk)}\tgc_in_win={r['ngc']} stdout={r['stdout']} pauses={r['pauses']}")
if 'D10' in res and base is not None:
    print('H(c1000)-H(D10) MB =', round((base - res['D10']['H']) / 1e6, 3))
