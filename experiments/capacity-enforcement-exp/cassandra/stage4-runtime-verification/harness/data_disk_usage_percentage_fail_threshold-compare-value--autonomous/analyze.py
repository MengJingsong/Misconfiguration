#!/usr/bin/env python3
"""Readings summary for the order-158 cluster tier (B3f/B3g). Usage: analyze.py <dir with samples-*.csv, stress-*.out, cluster-driver.typescript>"""
import sys, os, re, glob
MiB = 1 << 20
TOTAL = 2048 * MiB
RUNS = {'C50': (40, 50), 'C80': (70, 80), 'C50-fast': (40, 50), 'CDIS': (-1, -1), 'CALLOW': (40, 50)}
d = sys.argv[1]
drv = open(os.path.join(d, 'cluster-driver.typescript'), errors='replace').read()

def grab(run, pat):
    a, b = drv.find(f'=== RUN {run} warn'), drv.rfind(f'=== RUN {run} end')
    blk = drv[a:b] if a >= 0 and b > a else ''
    m = re.findall(pat, blk)
    return list(dict.fromkeys(x.rstrip("'") if isinstance(x, str) else x for x in m))

for run, (warn, fail) in RUNS.items():
    f = os.path.join(d, f'samples-{run}.csv')
    if not os.path.exists(f):
        continue
    rows = []
    for line in open(f):
        p = line.strip().split(',')
        if len(p) < 4 or not p[1].isdigit():
            continue
        mem = int(p[2]) if p[2].isdigit() else 0
        rows.append((int(p[0]), int(p[1]), mem, p[3].split(':')[-1] if p[3] else ''))
    print(f'== {run} (warn {warn}, fail {fail}); {len(rows)} samples')
    t0 = rows[0][0]
    states = []
    for t, du, mem, st in rows:
        if not states or states[-1][1] != st:
            states.append((t, st, du, mem))
    for t, st, du, mem in states:
        print(f'  state {st:<14} first at +{t-t0:5d}s  du={du/MiB:8.1f} MiB  mem={mem/MiB:7.1f} MiB  du+mem={(du+mem)/MiB:8.1f} MiB')
    for pct, name in ((warn, 'warn'), (fail, 'fail')):
        if pct <= 0:
            continue
        lim = pct / 100 * TOTAL
        cross = next((r for r in rows if r[1] + r[2] > lim), None)
        if cross:
            print(f'  first sample with du+mem > {name} {pct}% ({lim/MiB:.0f} MiB): +{cross[0]-t0}s du+mem={(cross[1]+cross[2])/MiB:.1f} MiB state={cross[3]}')
    peak = max(rows, key=lambda r: r[1] + r[2])
    print(f'  peak du+mem {(peak[1]+peak[2])/MiB:.1f} MiB at +{peak[0]-t0}s; last sample du={rows[-1][1]/MiB:.1f} mem={rows[-1][2]/MiB:.1f} state={rows[-1][3]}')
    fd = grab(run, r'FINAL-DU data/data (\d+)  data/data/cap (\d+)  data/data/keyspace1 (\d+)')
    if fd:
        a, c, k = map(int, fd[0])
        print(f'  FINAL du after flush: data/data {a/MiB:.1f} MiB  cap {c/MiB:.2f} MiB  keyspace1 {k/MiB:.1f} MiB')
    so = os.path.join(d, f'stress-{run}.out')
    txt = open(so, errors='replace').read() if os.path.exists(so) else ''
    for pat in (r'Total partitions\s*:\s*([\d,]+)', r'Total errors\s*:\s*([\d,]+)', r'Op rate\s*:\s*([\d,]+)'):
        m = re.findall(pat, txt)
        if m:
            print(f'  stress {pat.split(chr(92))[0]}: {m[-1]}')
    for pat in (r'STDERR-GREP-COUNT \d+  STDERR-LINES \d+', r'LWT applied True: \d+  False: \d+', r'plain \w+ rc=\d+', r'GOSSIP-AFTER-STRESS \S*'):
        for m in grab(run, pat):
            print('  ' + m)
