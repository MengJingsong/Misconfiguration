#!/usr/bin/env python3
"""Cluster tier analysis (B3f/B3g as amended A6/A7) for
hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.
Usage: analyze-cluster.py <runs dir>   (subdirs W K1 K2 K3 K4 C K5, written by cluster-run.sh)
Banded: (a) log counts, (e) count, (b) cache-held live byte[] >= 8 MiB (referrer LocalCache), RS alive.
Recorded only: (c) [B totals (except the claim-wrong threshold K3/K4 >= C + 48 MiB), (d) RSS, K5."""
import os, re, sys

MiB = 1024 * 1024
D = sys.argv[1]
L = 67108864

def kv(path):
    out = {}
    if os.path.exists(path):
        for line in open(path, errors='replace'):
            p = line.split()
            if len(p) >= 2 and p[1].lstrip('-').isdigit():
                out[p[0]] = int(p[1])
    return out

def text(path):
    return open(path, errors='replace').read() if os.path.exists(path) else ''

def oql(run):
    t = text(os.path.join(D, run, 'b-oql.txt'))
    if 'JHAT_FAILED' in t or not t:
        return None
    arr = []
    for line in t.splitlines():
        m = re.match(r'ARRAY (\d+) REFS (.*)$', line)
        if m:
            arr.append((int(m.group(1)), m.group(2)))
    return arr

def btotal(run):
    for line in text(os.path.join(D, run, 'c-byte-arrays.txt')).splitlines():
        p = line.split()
        if len(p) >= 4 and p[3] == '[B':
            return int(p[2])
    return None

refutes, misses = [], []
def check(name, ok, msg, refute=False):
    print(('PASS ' if ok else ('REFUTE ' if refute else 'MISS ')) + name + ': ' + msg)
    if not ok:
        (refutes if refute else misses).append(name)

def count_rows(run):
    t = text(os.path.join(D, run, 'e-count.txt'))
    m = re.search(r'ROWS (\d+) row', t)
    ex = re.search(r'(?:COUNT|LOAD)_EXIT (\d+)', t)
    return (int(m.group(1)) if m else None), (int(ex.group(1)) if ex else None), t.strip()

expect = {  # run: (kind, M)
    'W': ('accept', 134217728), 'K1': ('accept', 134217728), 'K2': ('accept', 67108864),
    'K3': ('refuse', 67108863), 'K4': ('refuse', 10485760), 'C': ('control', 10485760)}
bt = {}
for run, (kind, M) in expect.items():
    if not os.path.isdir(os.path.join(D, run)):
        check(run, False, 'run directory missing')
        continue
    a = kv(os.path.join(D, run, 'a-counts.txt'))
    alive = text(os.path.join(D, run, 'rs-alive.txt'))
    rows, ex, raw = count_rows(run)
    arr = oql(run)
    held = [x for x in (arr or []) if 'LocalCache' in x[1]]
    other = [x for x in (arr or []) if 'LocalCache' not in x[1]]
    bt[run] = btotal(run)
    print('RUN %s (%s, M=%d): a=%s | e=%s | b=%s | [B=%s | %s' % (run, kind, M, a, raw, arr, bt[run], alive.replace('\n', ' ')))
    check(run + ' RS alive', 'RS_ALIVE yes' in alive and 'RS_ALIVE_AFTER yes' in alive, alive.replace('\n', ' '))
    check(run + ' heap dump read', arr is not None, 'jhat OQL output present')
    if other:
        print('NOTE %s: live byte[] >= 8 MiB not held by the cache (recorded): %s' % (run, other))
    if kind == 'accept':
        lim = 'too_large_limit_%d' % M
        check(run + ' (a) Loaded size 67108864', a.get('Loaded_size_67108864', 0) >= 1, 'count %s' % a.get('Loaded_size_67108864'))
        check(run + ' (a) no refusal', a.get(lim, 0) == 0, '%s = %s' % (lim, a.get(lim)), refute=(run == 'K2' and a.get(lim, 0) > 0))
        check(run + ' (e) count 5000', rows == 5000, 'rows %s exit %s' % (rows, ex))
        check(run + ' (b) one cache-held byte[67108864]', len(held) == 1 and held[0][0] == L, 'held %s' % held,
              refute=(run == 'K2' and len(held) == 0 and a.get(lim, 0) > 0))
    elif kind == 'refuse':
        lim = 'too_large_limit_%d' % M
        check(run + ' (a) "is too large, limit=%d"' % M, a.get(lim, 0) >= 1, '%s = %s' % (lim, a.get(lim)))
        check(run + ' (a) no Loaded 67108864', a.get('Loaded_size_67108864', 0) == 0, 'count %s' % a.get('Loaded_size_67108864'),
              refute=a.get('Loaded_size_67108864', 0) > 0)
        check(run + ' (e) count fails', rows != 5000, 'rows %s exit %s' % (rows, ex), refute=rows == 5000)
        check(run + ' (b) no cache-held dictionary', len(held) == 0, 'held %s' % held, refute=any(x[0] >= M for x in held))
    else:
        check(run + ' (a) Loaded size 112640', a.get('Loaded_size_112640', 0) >= 1, 'count %s' % a.get('Loaded_size_112640'))
        check(run + ' (a) no refusal', sum(v for k, v in a.items() if k.startswith('too_large')) == 0, str(a))
        check(run + ' (e) count 5000', rows == 5000, 'rows %s exit %s' % (rows, ex))
        check(run + ' (b) no cache-held array >= 8 MiB', len(held) == 0, 'held %s' % held)

# (c) [B totals: recorded, with the file's +-10 MiB comparisons; claim-wrong threshold for K3/K4
c = bt.get('C')
if c is not None:
    for run in ['W', 'K1', 'K2', 'K3', 'K4']:
        if bt.get(run) is None:
            continue
        d = bt[run] - c
        target = L if expect[run][0] == 'accept' else 0
        print('RECORDED (c) %s [B %d, minus C %+d (%.1f MiB); filed band %s +-10 MiB: %s' % (
            run, bt[run], d, d / MiB, '64 MiB' if target else '0', abs(d - target) <= 10 * MiB))
        if expect[run][0] == 'refuse':
            check(run + ' (c) not >= C + 48 MiB', d < 48 * MiB, 'delta %+d' % d, refute=d >= 48 * MiB)
# K5 recorded
k5 = kv(os.path.join(D, 'K5', 'a-counts.txt'))
print('RECORDED K5 %s %s' % (k5, text(os.path.join(D, 'K5', 'rs-alive.txt')).strip()))
for run in ['W', 'K1', 'K2', 'K3', 'K4', 'C']:
    print('RECORDED (d) %s %s' % (run, text(os.path.join(D, run, 'd-rss.txt')).replace('\n', ' ').strip()))

if refutes:
    print('VERDICT Refuted (rows: %s)' % ', '.join(refutes))
elif misses:
    print('VERDICT Not confirmed (missed: %s)' % ', '.join(misses))
else:
    print('VERDICT Confirmed - caps')
