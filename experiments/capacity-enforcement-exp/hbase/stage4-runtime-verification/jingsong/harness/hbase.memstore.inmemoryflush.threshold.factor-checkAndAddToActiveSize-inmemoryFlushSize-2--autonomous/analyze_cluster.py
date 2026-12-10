#!/usr/bin/env python3
"""Order 72 cluster-tier analyzer (B3f/B3g as amended A5-A6, 2026-12-10).

Usage: analyze_cluster.py <phase-dir> <arm-spec> [<arm-spec> ...]
  arm-spec = <label>:<NONE|BASIC>:<factor or ->:<rows>, in the order cluster-run.sh ran them; label W = discarded warm-up.
Per arm (files written by cluster-run.sh in <phase-dir>/<label>/) it checks the frozen bands and prints
'CLUSTER-VERDICT: ...' at the end.
  V1 PE rc=0 and its 'Finished ... for <rows> rows' line;   V2 the describe line ({NAME => 'info0', ...}) shows the policy
     (and the factor, or no factor when unset)
  V3 store-open threshold line: one new line for BASIC (value within the log's 2-decimal resolution of T), none for
     NONE, and none during PE (no region reopen);                    V4 JMX region memStoreSize of IMF = W +- 204,800 B
  B1 in-memory flushes (TRACE lines during the arm, after B) = k (BASIC), 0 (NONE)
  B2 live NoTagByteBufferChunkKeyValue delta (A2 - B) = r + j*n +- A, j = live CSLMImmutableSegment delta (A2 - B) >= 0;
     NONE / non-binding arms: delta = rows +- A and j = 0
  B3 A1 and A2 agree: cells within +- A, CSLMImmutableSegment equal
Recorded only: ConcurrentSkipListMap$Node delta, live bytes, PE elapsed, JMX memStoreHeapSize.
"""
import json
import os
import re
import sys

C = 1052
FLUSH = 268435456
CHUNK = 2097152
A = 100        # allowance in cell objects for system stores (master:store, hbase:meta) written in the window
JMX_TOL = 204800
CELL = 'org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue'
SEG = 'org.apache.hadoop.hbase.regionserver.CSLMImmutableSegment'
NODE = 'java.util.concurrent.ConcurrentSkipListMap$Node'
UNITS = {'B': 1, 'KB': 1024, 'MB': 1024 ** 2, 'GB': 1024 ** 3}


def t_of(fac):
    if fac in ('-', '', None) or float(fac) == 0.0:
        return CHUNK - 4
    return int(float(fac) * FLUSH) // 1


def rd(p):
    with open(p, errors='replace') as f:
        return f.read()


def heap(p):
    d = json.loads(rd(p))
    cl = d['classes']
    return {'cells': int(cl[CELL]['instances']), 'seg': int(cl[SEG]['instances']), 'node': int(cl[NODE]['instances']),
            'bytes': int(d['live_bytes'])}


def first_int(p, pat, idx=0):
    vals = [int(m.group(1)) for m in re.finditer(pat, rd(p))]
    if not vals:
        raise ValueError('no %r in %s' % (pat, p))
    return vals[idx]


def main():
    base = sys.argv[1]
    specs = [s.split(':') for s in sys.argv[2:]]
    fails, refute, missing, ctrl_fail = [], [], [], []
    prev_after = None
    for lab, pol, fac, rows in specs:
        rows = int(rows)
        d = os.path.join(base, lab)
        W = rows * C
        T = t_of(fac) if pol == 'BASIC' else None
        try:
            thr_b = int(rd(os.path.join(d, 'thr-count-before.txt')).strip())
            thr_a = int(rd(os.path.join(d, 'thr-count-after.txt')).strip())
            tr_b = first_int(os.path.join(d, 'trace-before.txt'), r'TRACE before \(after B\): (\d+)')
            tr_a = first_int(os.path.join(d, 'trace-after.txt'), r'TRACE after: (\d+)')
            hB = heap(os.path.join(d, 'heap-B.json')); h1 = heap(os.path.join(d, 'heap-A1.json'))
            h2 = heap(os.path.join(d, 'heap-A2.json'))
            pe_rc = first_int(os.path.join(d, 'pe-elapsed.txt'), r'PE rc=(\d+)')
            pe = rd(os.path.join(d, 'pe.out'))
            cr = rd(os.path.join(d, 'create.out'))
            jm = json.loads(rd(os.path.join(d, 'jmx-regions.json')))
            ms = []
            for b in jm.get('beans', []):
                for k, v in b.items():
                    if re.fullmatch(r'Namespace_default_table_IMF_region_[0-9a-f]+_metric_memStoreSize', k):
                        ms.append(int(v))
            thr_line = rd(os.path.join(d, 'threshold-line.txt')).strip()
        except (OSError, ValueError, KeyError, TypeError) as e:
            print('%s MISSING/MALFORMED %s' % (lab, e))
            missing.append(lab)
            prev_after = None
            continue
        chk = []
        fin = re.search(r'Finished class \S+ in \d+ms at offset 0 for (\d+) rows', pe)
        chk.append(('V1 PE rc=0 and Finished for %d rows' % rows, (pe_rc, fin.group(1) if fin else None),
                    (0, str(rows)), pe_rc == 0 and fin is not None and int(fin.group(1)) == rows))
        # only the describe output line (starts with {NAME => 'info0'), never the echoed create command (lesson o15)
        desc = [ln for ln in cr.splitlines() if ln.startswith("{NAME => 'info0'")]
        pol_ok = len(desc) == 1 and ("'IN_MEMORY_COMPACTION' => '%s'" % pol) in desc[0]
        if pol == 'BASIC' and fac != '-':
            pol_ok = pol_ok and ("CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '%s'}" % fac) in desc[0]
        elif pol_ok:
            pol_ok = 'inmemoryflush' not in desc[0]
        chk.append(('V2 describe policy/factor', pol, pol, pol_ok))
        new_lines = None if prev_after is None else thr_b - prev_after
        if pol == 'BASIC':
            m = re.search(r'in-memory flush size threshold=([0-9.]+) ([KMG]?B)', thr_line)
            val = float(m.group(1)) * UNITS[m.group(2)] if m else None
            ok3 = (m is not None and abs(val - T) <= 0.005 * UNITS[m.group(2)] + 1 and thr_a == thr_b
                   and (new_lines is None or new_lines == 1))
            chk.append(('V3 threshold line (new=%s, during PE=%d)' % (new_lines, thr_a - thr_b),
                        m.group(0) if m else thr_line, T, ok3))
        else:
            ok3 = thr_a == thr_b and (new_lines is None or new_lines == 0)
            chk.append(('V3 no CompactingMemStore line for NONE (new=%s, during PE=%d)' % (new_lines, thr_a - thr_b),
                        new_lines, 0, ok3))
        prev_after = thr_a
        chk.append(('V4 JMX IMF region memStoreSize', ms, W, len(ms) == 1 and abs(ms[0] - W) <= JMX_TOL))
        validity_ok = all(c[3] for c in chk)
        fl = tr_a - tr_b
        dcells = h2['cells'] - hB['cells']
        j = h2['seg'] - hB['seg']
        if pol == 'BASIC':
            n = T // C + 1
            k = rows // n
            r = rows - k * n
        else:
            n, k, r = None, 0, rows
        binding = k > 0
        chk.append(('B1 in-memory flushes', fl, k, fl == k))
        if binding:
            chk.append(('B2 live cells delta = r + j*n +- %d (j=%d, n=%d, r=%d)' % (A, j, n, r), dcells, r + j * n,
                        j >= 0 and abs(dcells - (r + j * n)) <= A))
        else:
            chk.append(('B2 live cells delta = rows +- %d, j = 0 (j=%d)' % (A, j), dcells, rows,
                        j == 0 and abs(dcells - rows) <= A))
        chk.append(('B3 A1 vs A2 stable', (h1['cells'], h1['seg']), (h2['cells'], h2['seg']),
                    abs(h1['cells'] - h2['cells']) <= A and h1['seg'] == h2['seg']))
        for name, got, exp, ok in chk:
            print('%s %s: got %s expected %s -> %s' % (lab, name, got, exp, 'PASS' if ok else 'FAIL'))
        print('%s recorded: T=%s n=%s k=%s r=%s nodeDelta=%d liveBytesDelta=%d j=%d PE=%s thr=%r' % (
            lab, T, n, k, r, h2['node'] - hB['node'], h2['bytes'] - hB['bytes'], j,
            rd(os.path.join(d, 'pe-elapsed.txt')).strip(), thr_line[-120:]))
        if lab == 'W':
            print('%s discarded warm-up (bands printed for information, not judged)' % lab)
            continue
        bad = [c[0].split()[0] for c in chk if not c[3]]
        if bad:
            fails.append('%s:%s' % (lab, ','.join(bad)))
            if not binding:
                ctrl_fail.append(lab)
        if binding and validity_ok:
            if fl < k and dcells - max(j, 0) * n > n + A:
                refute.append('%s: flushes %d < k=%d with %d skip-list cells beyond j*n (> n + A)' % (
                    lab, fl, k, dcells - max(j, 0) * n))
    print('SUMMARY fails=%s missing=%s refute=%s control-fails=%s' % (fails, missing, refute, ctrl_fail))
    if missing:
        v = 'Not confirmed'
    elif refute and not ctrl_fail:
        v = 'Refuted — does not cap'
    elif fails:
        v = 'Not confirmed'
    else:
        v = 'Confirmed — caps'
    print('CLUSTER-VERDICT: %s' % v)


if __name__ == '__main__':
    main()
