#!/usr/bin/env python3
"""Frozen cluster-tier analysis (B3f/B3g as amended, A5-A6) for
hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous (queue order 80).

usage: analyze_cluster.py <cluster/<mode> dir> <run1|instcheck>

Per arm it reads: readings.txt (only lines that START with 'READING label='), live-{B,N1,F}.json (measure-lib
live-heap: histogram Total after full GC + per-class instances), jmx-{B,N1,F}.json (measure-lib jmx by attach),
pe-TestTable.out (PE's 'Finished TestClient-0 in ... over <n> rows' line; 'Table will be recreated' must be absent),
rs-conf.xml (the RegionServer's /conf value of the knob) and poll-memstore.tsv (recorded only).
Every band is CORE (needed by the claim) or SIDE (a missed SIDE band makes the tier Partial).
"""
import json
import math
import os
import re
import sys

S_SRV = 102452                  # serialized cell size at the server (B3c: 8 + 44 + 102,400)
CHUNK_ARR = 2097152 + 16
CELLS_PER_CHUNK = 20            # floor((2,097,152 - 4) / 102,452)
BYPASS_ARR = 102472             # byte[102,452] + 16-B header, aligned to 8 (NoTagsByteBufferKeyValue.deepClone)
LIVE_LO, LIVE_HI = 2 * 1048576, 6 * 1048576   # RS allowance (A6): histogram resolution + RS background objects
RATIO_LO, RATIO_HI = 0.93, 1.03
MIB = 1048576
ONHEAPCHUNK = 'org.apache.hadoop.hbase.regionserver.OnheapChunk'

SPECS = {
    'run1': [  # arm, role, knob, rows, flush
        ('K262144', 'MSLAB', 262144, 1000, None), ('K102452', 'MSLAB-B', 102452, 1000, None),
        ('K102451', 'BYPASS', 102451, 1000, None), ('K4096', 'BYPASS', 4096, 1000, None),
        ('PC', 'PC', 4096, 1000, 33554432)],
    'instcheck': [
        ('IC262144', 'MSLAB', 262144, 200, None), ('IC4096', 'BYPASS', 4096, 200, None),
        ('ICPC', 'PC', 4096, 200, 8388608)],
}
KV = re.compile(r'(\w+)=(\S+)')


def readings(a):
    out = {}
    p = os.path.join(a, 'readings.txt')
    if not os.path.exists(p):
        return out
    for line in open(p, errors='replace'):
        if line.startswith('READING label='):
            d = dict(KV.findall(line))
            out[d['label']] = d
    return out


def jload(p):
    try:
        return json.load(open(p))
    except Exception:
        return None


def live(a, lab):
    j = jload(os.path.join(a, 'live-%s.json' % lab))
    if not j or j.get('live_bytes') is None:
        return None, None
    try:
        ch = int(j['classes'][ONHEAPCHUNK]['instances'])
    except Exception:
        ch = None
    return int(j['live_bytes']), ch


def jmx(a, lab):
    j = jload(os.path.join(a, 'jmx-%s.json' % lab))
    try:
        return int(j['memStoreSize'])
    except Exception:
        return None


def pe_rows(a):
    p = os.path.join(a, 'pe-TestTable.out')
    if not os.path.exists(p):
        return None, None
    txt = open(p, errors='replace').read()
    m = re.findall(r'^\S+ INFO  \[TestClient-0\] hbase\.PerformanceEvaluation: Finished TestClient-0 in \d+ms over (\d+) rows',
                   txt, re.M)
    recreated = bool(re.search(r'^\S+ INFO .*Table will be recreated', txt, re.M))
    return (int(m[-1]) if m else 0), recreated   # log present but no finish line -> 0 rows (FAIL, not NA)


def conf_knob(a):
    p = os.path.join(a, 'rs-conf.xml')
    if not os.path.exists(p):
        return None
    m = re.search(r'<name>hbase\.hregion\.memstore\.mslab\.max\.allocation</name><value>(\d+)</value>',
                  open(p, errors='replace').read())
    return int(m.group(1)) if m else None


def poll_max(a):
    p = os.path.join(a, 'poll-memstore.tsv')
    vals = []
    if os.path.exists(p):
        for line in open(p):
            f = line.rstrip('\n').split('\t')
            if len(f) == 2 and f[0].isdigit():
                try:
                    vals.append(int(f[1]))
                except ValueError:
                    pass
    return (max(vals) if vals else None), len(vals)


def main():
    d, mode = sys.argv[1], sys.argv[2]
    rows = []

    def add(kind, name, value, lo, hi, text=None):
        ok = None if value is None else (lo <= value <= hi)
        rows.append((kind, name, value, text or '[%s, %s]' % (lo, hi), ok))
        return ok

    def rec(name, value):
        rows.append(('RECORDED', name, value, 'recorded only', True))

    A = {}
    invalid = False
    pe_fail = {}
    A_ok = {}
    for arm, role, knob, n, fl in SPECS[mode]:
        a = os.path.join(d, arm)
        r = readings(a)
        lb, cb = live(a, 'B')
        l1, c1 = live(a, 'N1')
        lf, cf = live(a, 'F')
        mb, m1, mf = jmx(a, 'B'), jmx(a, 'N1'), jmx(a, 'F')
        dl = (l1 - lb) if (l1 is not None and lb is not None) else None
        dc = (c1 - cb) if (c1 is not None and cb is not None) else None
        dm = (m1 - mb) if (m1 is not None and mb is not None) else None
        A[arm] = dict(role=role, dl=dl)
        chunks = math.ceil(n / CELLS_PER_CHUNK)
        # validity
        add('CORE-VALID', '%s RS /conf max.allocation' % arm, conf_knob(a), knob, knob)
        rows_done, recreated = pe_rows(a)
        ok = add('CORE-VALID', '%s PE rows finished' % arm, rows_done, n, n)
        A_ok[arm] = ok is True
        # a put failure counts only when PE's log exists, the RS is alive and PE did not finish its rows;
        # a missing PE log is NA (Not confirmed), never a refutation
        alive0 = r.get('N1', {}).get('rs_alive')
        pe_fail[arm] = (ok is False) and os.path.exists(os.path.join(a, 'pe-TestTable.out')) and alive0 == '1'
        add('CORE-VALID', '%s PE did not recreate the table (0 = not recreated)' % arm,
            None if rows_done is None else int(recreated), 0, 0)
        alive = r.get('N1', {}).get('rs_alive')
        add('CORE-VALID', '%s RS alive at N1' % arm, None if alive is None else int(alive), 1, 1)
        fln = r.get('N1', {}).get('flushes_TestTable')
        fln = None if fln is None else int(fln)
        flb = r.get('B', {}).get('flushes_TestTable')
        flb = None if flb is None else int(flb)
        add('CORE-VALID', '%s TestTable flushes at B' % arm, flb, 0, 0)
        if role != 'PC':
            add('CORE-VALID', '%s TestTable flushes during load (B->N1)' % arm, fln, 0, 0)
            add('CORE-REFUTE', '%s dMemStoreSize N1-B (pred %d)' % (arm, n * S_SRV), dm,
                int(n * S_SRV * 0.99), int(n * S_SRV * 1.01))
        if role in ('MSLAB', 'MSLAB-B'):
            k = 'CORE-VALID' if role == 'MSLAB' else 'SIDE'
            ok = add(k, '%s dOnheapChunk N1-B (pred %d)' % (arm, chunks), dc, chunks - 2, chunks + 1)
            if role == 'MSLAB' and dc is not None and dc <= 1:
                invalid = True
            p = chunks * CHUNK_ARR
            add('SIDE', '%s dLive N1-B (pred %d)' % (arm, p), dl, p - LIVE_LO, p + LIVE_HI)
        elif role == 'BYPASS':
            add('CORE-FIRED', '%s dOnheapChunk N1-B' % arm, dc, -1, 1)
            p = n * BYPASS_ARR
            add('SIDE', '%s dLive N1-B (pred %d)' % (arm, p), dl, p - LIVE_LO, p + LIVE_HI)
        else:  # PC
            add('CORE-PC', '%s TestTable flushes during load (B->N1) >= 2' % arm, fln, 2, 10 ** 6)
            add('CORE-PC', '%s dMemStoreSize N1-B < flush + 8 MiB' % arm, dm, -MIB, fl + 8 * MIB - 1)
            add('CORE-PC', '%s dLive N1-B < flush + 13 MiB' % arm, dl, -LIVE_LO, fl + 13 * MIB - 1)
            add('SIDE', '%s dOnheapChunk N1-B' % arm, dc, -1, 1)
        pm, ns = poll_max(a)
        rec('%s memStoreSize 1 s poll max during load (%d samples)' % (arm, ns), pm)
        rec('%s dMemStoreSize N1-B' % arm, dm)
        rec('%s dLive F-B (after flush)' % arm, (lf - lb) if (lf is not None and lb is not None) else None)
        rec('%s dOnheapChunk F-B (after flush)' % arm, (cf - cb) if (cf is not None and cb is not None) else None)
        rec('%s memStoreSize at F' % arm, mf)
        rec('%s flushes TestTable at F' % arm, r.get('F', {}).get('flushes_TestTable'))

    ms = [x for x, v in A.items() if v['role'] in ('MSLAB', 'MSLAB-B')]
    bp = [x for x, v in A.items() if v['role'] == 'BYPASS']
    ratios = []
    for b in bp:
        for m in ms:
            r = None
            if A[b]['dl'] is not None and A[m]['dl']:
                r = round(A[b]['dl'] / A[m]['dl'], 5)
            ratios.append(r)
            add('CORE-RATIO', 'ratio dLive %s / %s' % (b, m), r, RATIO_LO, RATIO_HI)

    for kind, name, value, b, ok in rows:
        st = 'REC' if kind == 'RECORDED' else ('NA' if ok is None else ('PASS' if ok else 'FAIL'))
        print('%-4s %-11s %-62s value=%s band=%s' % (st, kind, name, value, b))

    def failed(prefix):
        return [r for r in rows if r[0].startswith(prefix) and r[4] is False]
    na = [r for r in rows if r[0].startswith('CORE') and r[4] is None]
    lows = [r for r in ratios if r is not None and r < RATIO_LO]
    highs = [r for r in ratios if r is not None and r > RATIO_HI]
    ms_ok = all(A_ok[x] for x in ms)
    bypass_refused = [x for x in bp if pe_fail[x]] if (ms and ms_ok) else []
    if invalid:
        v = 'Invalid run (B3g: no MSLAB chunks at 262144; the MSLAB route was never taken)'
    elif failed('CORE-REFUTE') or lows or bypass_refused:
        v = 'Refuted (B3g rows 2/3: lowering the key cut memstore size or heap, or puts failed only below S)'
    elif failed('CORE-VALID') or failed('CORE-FIRED') or failed('CORE-PC') or na:
        v = 'Not confirmed (B3g rows 5/6: check never fired, control did not move, flush in a knob run, or a core reading missing)'
    elif highs or failed('SIDE'):
        v = 'Partial (a side band or the upper ratio bound missed; core bands hold)'
    else:
        v = 'Confirmed (B3g rows 1 and 4: flat across maxAlloc, OnheapChunk +50 -> 0, flush-size control bounds the same memory)'
    n_pass = sum(1 for r in rows if r[4] is True and r[0] != 'RECORDED')
    n_fail = sum(1 for r in rows if r[4] is False)
    n_na = sum(1 for r in rows if r[4] is None)
    print('SUMMARY pass=%d fail=%d na=%d' % (n_pass, n_fail, n_na))
    print('VERDICT ' + v)


if __name__ == '__main__':
    main()
