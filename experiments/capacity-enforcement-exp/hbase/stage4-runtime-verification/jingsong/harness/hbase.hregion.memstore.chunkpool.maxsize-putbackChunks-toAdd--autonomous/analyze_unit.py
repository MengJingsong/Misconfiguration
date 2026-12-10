#!/usr/bin/env python3
"""Order 67 unit tier (B2 as amended A1-A4, 2026-12-10): frozen band check of the probe's CAP/OOR lines.
Usage: analyze_unit.py <readings.txt>
chunk = 262144 B, global = 256 MiB, index percent 0: m = (int)(256 MiB x p / 256 KiB) = p x 1024
(ChunkCreator.java:95-97, 482). Arms: P0000/P0125/P0500/P1000 (m = 0/128/512/1024, n from the line), C200 (m = 1024,
n = 200), TUNE / NOTUNE (m = 1024, n = nt; TUNE lowers maxCount to 256 = 64 MiB / 256 KiB before put-back).
e = min(n, m) for the loaded and fixed-maxCount flushed stages; e = 256 for TUNE flushed. OV = 1024 B of objects per
chunk allowed above the 262,144-B array (pre-freeze instcheck: see results). MiB = 1048576.
 U0 maxCount == m at loaded and flushed (TUNE: 256 at tuned and flushed)
 U1 loaded: created == fromPool == min(n, m) and held == n (n - min(n, m) chunks made on demand)
 U2 loaded (usage passes the cap, positive control): live OnheapChunk delta in [n, n+1] and Total delta in
    [n*CHUNK - 2 MiB, n*(CHUNK+OV) + 4 MiB]
 U3 flushed: poolSize == e, mapped == e, live OnheapChunk delta in [e, e+1], rejected == n_pool - e
    (0 at a fixed maxCount; 768 for TUNE)
 U4 flushed heap: Total delta in [e*CHUNK - 2 MiB, e*(CHUNK+OV) + 2 MiB]
 U5 OOR: p = 1.5 threw java.lang.IllegalArgumentException
 U6 TUNE tuned: maxCount == 256, poolSize == 0, mapped == nt (nothing trimmed while all chunks are in use)
Verdict (B2g as amended A4): any missing/malformed reading -> Not confirmed. Refuted if: created > m (row 2); a
flushed poolSize/mapped > e or chunks > e + 1 (row 2; for TUNE row 7: line 392 does not enforce the tune-down); the
flushed Total deltas of P0125, P0500, P1000 within 16 MiB of each other (row 3: memory does not follow the key).
Else U2 fails -> Not confirmed (limit not reached); else U4 fails -> Not confirmed (heap not explained by the
pool, row 9); else any other band fails -> Not confirmed; all pass -> Confirmed - caps (rows 1, 4, 6 with control
row 8 (n=200), p=0 and the no-tune control).
"""
import re
import sys

MIB = 1048576
CHUNK = 262144
OV = 1024
ARMS = {'P0000': 0, 'P0125': 128, 'P0500': 512, 'P1000': 1024, 'C200': 1024, 'TUNE': 1024, 'NOTUNE': 1024}
FIELDS = ['n', 'maxCount', 'created', 'fromPool', 'held', 'mapped', 'poolSize', 'rejected', 'chunks', 'totalDelta']


def parse(path):
    rows, oor, bad = {}, None, []
    for ln in open(path, errors='replace'):
        ln = ln.rstrip('\n')
        if ln.startswith('OOR '):
            oor = ln
            continue
        if not ln.startswith('CAP '):
            continue
        kv = dict(re.findall(r'(\w+)=(\S+)', ln))
        try:
            arm, st = kv['arm'], kv['stage']
            vals = {f: int(kv[f]) for f in FIELDS}
        except (KeyError, ValueError):
            bad.append(ln)
            continue
        rows[(arm, st)] = vals
    return rows, oor, bad


def main():
    rows, oor, bad = parse(sys.argv[1])
    out, fails, refute, missing = [], [], [], []
    if bad:
        missing.append('malformed CAP line(s): %d' % len(bad))
    for arm in ARMS:
        sts = ['loaded', 'flushed'] + (['tuned'] if arm == 'TUNE' else [])
        for st in sts:
            if (arm, st) not in rows:
                missing.append('%s %s missing' % (arm, st))
    if oor is None:
        missing.append('OOR line missing')
    if missing:
        out.append('MISSING/MALFORMED: ' + '; '.join(missing))
        out.append('VERDICT: Not confirmed (missing or malformed readings)')
        print('\n'.join(out))
        return 0

    def band(name, arm, st, ok, text):
        out.append('%-3s %-6s %-8s %s  %s' % (name, arm, st, 'PASS' if ok else 'FAIL', text))
        if not ok:
            fails.append(name)

    for arm, m in ARMS.items():
        L = rows[(arm, 'loaded')]
        n = L['n']
        e0 = min(n, m)
        band('U0', arm, 'loaded', L['maxCount'] == m, 'maxCount=%d (m=%d)' % (L['maxCount'], m))
        band('U1', arm, 'loaded', L['created'] == e0 and L['fromPool'] == e0 and L['held'] == n,
             'created=%d fromPool=%d held=%d onDemand=%d (min(n,m)=%d n=%d)' % (L['created'], L['fromPool'], L['held'], L['held'] - L['fromPool'], e0, n))
        if L['created'] > m:
            refute.append('%s created %d > maxCount %d' % (arm, L['created'], m))
        lo, hi = n * CHUNK - 2 * MIB, n * (CHUNK + OV) + 4 * MIB
        band('U2', arm, 'loaded', n <= L['chunks'] <= n + 1 and lo <= L['totalDelta'] <= hi,
             'chunks=%d in [%d,%d]; totalDelta=%.3f MiB in [%.3f,%.3f]' % (L['chunks'], n, n + 1, L['totalDelta'] / MIB, lo / MIB, hi / MIB))
        mf = 256 if arm == 'TUNE' else m
        e = min(n, mf)
        if arm == 'TUNE':
            T = rows[(arm, 'tuned')]
            band('U6', arm, 'tuned', T['maxCount'] == 256 and T['poolSize'] == 0 and T['mapped'] == n,
                 'maxCount=%d poolSize=%d mapped=%d (want 256/0/%d)' % (T['maxCount'], T['poolSize'], T['mapped'], n))
        F = rows[(arm, 'flushed')]
        band('U0', arm, 'flushed', F['maxCount'] == mf, 'maxCount=%d (want %d)' % (F['maxCount'], mf))
        rej = L['fromPool'] - e
        band('U3', arm, 'flushed', F['poolSize'] == e and F['mapped'] == e and e <= F['chunks'] <= e + 1 and F['rejected'] == rej,
             'poolSize=%d mapped=%d chunks=%d rejected=%d (e=%d, chunks in [%d,%d], rejected want %d)' % (F['poolSize'], F['mapped'], F['chunks'], F['rejected'], e, e, e + 1, rej))
        if F['poolSize'] > e or F['mapped'] > e or F['chunks'] > e + 1:
            refute.append('%s flushed retained poolSize=%d mapped=%d chunks=%d > e=%d%s' % (
                arm, F['poolSize'], F['mapped'], F['chunks'], e, ' (line 392 does not enforce the tune-down)' if arm == 'TUNE' else ''))
        lo, hi = e * CHUNK - 2 * MIB, e * (CHUNK + OV) + 2 * MIB
        band('U4', arm, 'flushed', lo <= F['totalDelta'] <= hi,
             'totalDelta=%.3f MiB in [%.3f,%.3f]' % (F['totalDelta'] / MIB, lo / MIB, hi / MIB))
    ok5 = 'threw=java.lang.IllegalArgumentException' in oor
    band('U5', 'OOR', '-', ok5, oor)
    td = [rows[(a, 'flushed')]['totalDelta'] for a in ('P0125', 'P0500', 'P1000')]
    if max(td) - min(td) <= 16 * MIB:
        refute.append('flushed heap flat across p = 0.125/0.5/1.0: %s' % td)
    if refute:
        verdict = 'Refuted (%s)' % '; '.join(refute)
    elif 'U2' in fails:
        verdict = 'Not confirmed (B2g: loaded usage did not pass the limit)'
    elif 'U4' in fails:
        verdict = 'Not confirmed (B2g row 9: retained heap not explained by the pool)'
    elif fails:
        verdict = 'Not confirmed (bands failed: %s)' % ','.join(sorted(set(fails)))
    else:
        verdict = 'Confirmed - caps (B2g rows 1, 4, 6 with control row 8 (n=200), p=0 and no-tune)'
    out.append('FAILED BANDS: %s' % (','.join(sorted(set(fails))) or 'none'))
    out.append('VERDICT: ' + verdict)
    print('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
