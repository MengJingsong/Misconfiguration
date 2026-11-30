#!/usr/bin/env python3
"""Order 45 cluster tier: apply A7 phases to each arm's samples.tsv and the PAUSE markers in clchk.csv; print A8 cells."""
import csv, math, re, sys, pathlib
L = pathlib.Path(sys.argv[1])          # logs/cluster directory
arms = {'C0': (0, 2000), 'C1': (1048576, 2000), 'C2': (2400000, 2000), 'C3': (2147483647, 2000),
        'C4': (1048576, 1000), 'C5': (1048576, 10000)}
marks = {}
for line in open(L / 'clchk.csv'):
    f = line.strip().split(',')
    lab = f[1]
    b = re.search(r'IDXCAP-PAUSE-BEGIN (\d+) records=(\d+) limit=(\S+) reduces=(\d+)', line)
    e = re.search(r'IDXCAP-PAUSE-END (\d+)', line)
    kv = dict(x.split('=', 1) for x in f[2:] if '=' in x and not x.startswith('-D'))
    marks[lab] = dict(begin=int(b.group(1)) if b else None, end=int(e.group(1)) if e else None,
                      records=b.group(2) if b else None, limit=b.group(3) if b else None,
                      reduces=b.group(4) if b else None, tooLarge=kv.get('tooLarge'),
                      merging=kv.get('merging100'), done=kv.get('done'))
out = {}
for lab, (lim, red) in arms.items():
    p = L / f'{lab}.samples.tsv'
    if not p.exists() or lab not in marks:
        continue
    m = marks[lab]
    rows = list(csv.DictReader(open(p), delimiter='\t'))
    c = 0 if lim == 0 else min(100, math.ceil(lim / (24 * red)))
    def sel(cond): return [r for r in rows if cond(int(r['t0_ms']), int(r['t1_ms']))]
    pause = sel(lambda t0, t1: m['begin'] and t0 >= m['begin'] and t1 <= m['end'])
    coll = sel(lambda t0, t1: m['end'] and t1 < m['end'])
    merge = sel(lambda t0, t1: m['end'] and t0 > m['end'])
    sr = lambda rs: [int(r['SpillRecord_n']) for r in rs]
    idxmax = max((int(r['idxFiles']) for r in rows), default=None)
    idxb = max((int(r['idxBytes']) for r in rows), default=None)
    mm = max(sr(merge), default=None)
    print(f"{lab} L={lim} reduces={red} c={c} rows={len(rows)} pauseRows={len(pause)} collectRows={len(coll)} mergeRows={len(merge)}"
          f" pauseSR=[{min(sr(pause), default=None)}..{max(sr(pause), default=None)}] collectMax={max(sr(coll), default=None)}"
          f" mergeMax={mm} mergeMaxBytes={mm * 24 * red if mm is not None else None} idxFilesMax={idxmax} idxBytesMax={idxb}"
          f" perFile={idxb // idxmax if idxmax else None} markers: records={m['records']} limit={m['limit']} reduces={m['reduces']}"
          f" tooLarge={m['tooLarge']} merging100={m['merging']} done={m['done']}"
          f" mergeWindowMs={(int(merge[-1]['t1_ms']) - m['end']) if merge else None}")
    out[lab] = mm
if 'C1' in out and 'C4' in out and out['C1'] and out['C4']:
    print(f"C4/C1 merge-phase bytes ratio = {out['C4'] * 24 * 1000 / (out['C1'] * 24 * 2000):.4f}")
