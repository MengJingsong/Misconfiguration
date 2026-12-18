#!/usr/bin/env python3
"""B10-r2 post-hoc reporting helper, written after the readings (NOT frozen, not a verdict input).
Per run: mean/min/max live QueryMessage over the load histograms, client send rate, the implied residence time
(mean QM / send rate), the send rate the predicted failure count (263,475 = 0.83 x 317,440) would need at that residence
time, Full-GC causes and their mean duration. Also A1's runs (loopback) for comparison when given with --a1.
usage: posthoc.py <run dir> <id>... [--a1 <A1 run dir> <id>...]"""
import gzip, json, re, sys

M = 125074
FAIL_QM = 263475


def one(d, rid, label):
    r = json.load(open(f'{d}/{rid}/run.json'))
    qs = [h['qm'] for h in r.get('histos') or [] if h['qm'] > 0]
    end = r.get('load_end_t_s') or 1200
    sent = (r.get('client') or {}).get('sent', 0)
    rate = sent / end
    mean = sum(qs) / len(qs) if qs else 0
    res_s = mean / rate if rate else None
    causes, dur = {}, {}
    try:
        for l in gzip.open(f'{d}/{rid}/gc.pauses.gz', 'rt', errors='replace'):
            m = re.search(r'Pause Full \(([^)]*)\).* ([\d.]+)ms\s*$', l)
            if m:
                causes[m.group(1)] = causes.get(m.group(1), 0) + 1
                dur[m.group(1)] = dur.get(m.group(1), 0) + float(m.group(2))
    except OSError:
        pass
    fc = ', '.join(f'{k} {v} (mean {dur[k] / v:.0f} ms)' for k, v in sorted(causes.items(), key=lambda x: -x[1]))
    need = FAIL_QM / res_s if res_s else None
    print(f'| {label} {rid} | {len(qs)} | {min(qs) if qs else 0:,} / {mean:,.0f} / {max(qs) if qs else 0:,} | '
          f'{rate:,.0f} ({rate * M / 1e9:.2f} GB/s) | {res_s:.1f} s | {need:,.0f} /s ({need * M / 1e9:.2f} GB/s) | {fc or "–"} |')


a = sys.argv[1:]
a1 = a.index('--a1') if '--a1' in a else len(a)
print('| Run | histograms | live QM min / mean / max | client send rate | residence = mean QM / rate | rate needed for 263,475 resident | Full GCs (cause, n, mean) |')
print('|---|---|---|---|---|---|---|')
for rid in a[1:a1]:
    one(a[0], rid, 'r2')
if a1 < len(a):
    for rid in a[a1 + 2:]:
        one(a[a1 + 1], rid, 'A1')
