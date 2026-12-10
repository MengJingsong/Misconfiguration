#!/usr/bin/env python3
"""Order 72: build known-answer inputs for analyze_unit.py and analyze_cluster.py and check each verdict branch.

Usage: known_answer.py <unit-instcheck-readings.txt> <cluster-instcheck-phase-dir>
Writes harness/known-answer/{unit,cluster}/<name>/ and prints '<name> expected <v> actual <v> MATCH|MISMATCH'.
Unit inputs: synthetic full-size (N=60000) lines computed from the B2f formulas (pass and every failure branch), plus the
real pre-freeze instcheck (N=12000). Cluster inputs: copies of the real instcheck phase folder (pass) with one file edited
per failure branch.
"""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KA = os.path.join(HERE, 'known-answer')
C = 1052
FLUSH = 268435456
CASES = [('u1', None, None, 1, 1, False), ('u2', None, 1048576, 1, 1, False), ('u3', 0.005, None, 1, 1, False),
         ('u4', 0.02, None, 1, 1, False), ('u5', 0.1, None, 1, 1, False), ('u6', 0.5, None, 1, 1, False),
         ('u7', 0.02, None, 2, 1, False), ('u8', 0.02, None, 1, 8, False), ('u9', 0.02, None, 1, 1, True)]


def unit_lines(N=60000, j_left=1):
    out = ['IMF-BEGIN jvm=synthetic']
    W = N * C
    for lab, fac, ch, cfs, thr, rep in CASES:
        T = int(fac * FLUSH) // cfs if fac else (ch or 2097152) - 4
        n = T // C + 1; s = n * C; k = N // n; r = N - k * n
        if rep:
            fl, pushed, mx, aal, ae, rd = 1, [W], W, W, C, W + C
            segs = 'MutableSegment:1:1052,CellChunkImmutableSegment:%d:%d,CSLMImmutableSegment:0:0' % (N, W); skip = 1; cs = 0
        elif k == 0:
            fl, pushed, mx, aal, ae, rd = 0, [], W, W, W, W
            segs = 'MutableSegment:%d:%d,CSLMImmutableSegment:0:0' % (N, W); skip = N; cs = 0
        else:
            fl, pushed, mx, aal, ae, rd = k, [s], s, r * C, r * C, W
            j = j_left if k >= 2 else 0
            segs = 'MutableSegment:%d:%d' % (r, r * C) + ''.join(',CSLMImmutableSegment:%d:%d' % (n, s) for _ in range(j)) \
                + ',CellChunkImmutableSegment:%d:%d,CSLMImmutableSegment:0:0' % ((k - j) * n, (k - j) * s)
            skip = r + j * n; cs = j
        out.append('IMF-RESULT %s N=%d threads=%d T=%d cell=1052 flushes=%d flushedSizes(distinct)=[%s] maxActive=%d '
                   'activeAfterLoad=%d activeEnd=%d regionDataSize=%d storeHeap=1 regionHeap=1 segs=%s skipListCells=%d '
                   'cslmSegs=%d liveCellsBefore=0 liveCellsAfter=%d liveCslmSegBefore=1 liveCslmSegAfter=%d liveNodeBefore=0 '
                   'liveNodeAfter=%d liveTotalBefore=1 liveTotalAfter=2 loadMs=1 cms=RecordingCMS' % (
                       lab, N, thr, T, fl, ','.join(map(str, pushed)), mx, aal, ae, rd, segs, skip, cs, skip, 1 + cs, skip))
    out.append('IMF-END')
    return out


def sub(lines, lab, key, val):
    res = []
    for ln in lines:
        if ln.startswith('IMF-RESULT %s ' % lab):
            ln = re.sub(r'\b%s=\S+' % re.escape(key), '%s=%s' % (key, val), ln)
        res.append(ln)
    return res


def last(out, tag):
    m = re.findall(r'^%s: (.*)$' % tag, out, re.M)
    return m[-1] if m else 'NONE'


def main():
    unit_real, cl_real = sys.argv[1], sys.argv[2]
    shutil.rmtree(KA, ignore_errors=True)
    results = []
    # ---- unit
    base = unit_lines()
    ucases = {
        'u-pass': (base, 'Confirmed — caps', 60000),
        'u-pass-j0': (unit_lines(j_left=0), 'Confirmed — caps', 60000),
        'u-real-instcheck': (None, 'Confirmed — caps', 12000),
        'u-refute-over': (sub(sub(base, 'u3', 'maxActive', 1342177 + 1052 * 6), 'u3', 'flushedSizes(distinct)', '[1342352,1348664]'),
                          'Refuted — does not cap', 60000),
        'u-refute-noflush': (sub(sub(sub(base, 'u4', 'flushes', 0), 'u4', 'flushedSizes(distinct)', '[]'), 'u4', 'activeEnd', 63120000),
                             'Refuted — does not cap', 60000),
        'u-missing-line': ([l for l in base if not l.startswith('IMF-RESULT u5 ')], 'Not confirmed', 60000),
        'u-malformed': (sub(base, 'u2', 'T', 'abc'), 'Not confirmed', 60000),
        'u-error-line': (base + ['IMF-ERROR u7 java.io.IOException: boom'], 'Not confirmed', 60000),
        'u-T-mismatch': (sub(base, 'u1', 'T', 2097152), 'Not confirmed', 60000),
        'u-control-fail': (sub(base, 'u6', 'liveCellsAfter', 100), 'Not confirmed', 60000),
        'u-heap-miss': (sub(base, 'u4', 'liveCellsAfter', 3856 + 5104 + 50), 'Not confirmed', 60000),
        'u-replay-miss': (sub(base, 'u9', 'flushes', 11), 'Partial', 60000),
        'u-echoed-line': ([('  ' + l if l.startswith('IMF-RESULT u8 ') else l) for l in base], 'Not confirmed', 60000),
    }
    for name, (lines, exp, N) in ucases.items():
        d = os.path.join(KA, 'unit', name); os.makedirs(d)
        p = os.path.join(d, 'readings.txt')
        if lines is None:
            shutil.copy(unit_real, p)
        else:
            open(p, 'w').write('\n'.join(lines) + '\n')
        out = subprocess.run([sys.executable, os.path.join(HERE, 'analyze_unit.py'), p, str(N)], capture_output=True, text=True).stdout
        open(os.path.join(d, 'analyze.out'), 'w').write(out)
        results.append((name, exp, last(out, 'UNIT-VERDICT')))
    # ---- cluster
    specs = ['W:BASIC:0.02:6000', 'C1:BASIC:-:12000', 'C0:NONE:-:6000', 'C3:BASIC:0.02:12000']

    def mk(name):
        d = os.path.join(KA, 'cluster', name)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        os.makedirs(d)
        for arm in ['W', 'C1', 'C0', 'C3']:
            shutil.copytree(os.path.join(cl_real, arm), os.path.join(d, arm),
                            ignore=shutil.ignore_patterns('log-slice.txt', 'jmx-server.json'))
        return d

    def edit_heap(d, arm, which, dcells=0, dseg=0):
        p = os.path.join(d, arm, 'heap-%s.json' % which)
        h = json.load(open(p))
        h['classes']['org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue']['instances'] += dcells
        h['classes']['org.apache.hadoop.hbase.regionserver.CSLMImmutableSegment']['instances'] += dseg
        json.dump(h, open(p, 'w'))

    ccases = {}
    d = mk('c-real-instcheck'); ccases['c-real-instcheck'] = (d, 'Confirmed — caps')
    d = mk('c-refute-noflush')
    tb = re.search(r'TRACE before \(after B\): (\d+)', open(os.path.join(d, 'C1', 'trace-before.txt')).read()).group(1)
    open(os.path.join(d, 'C1', 'trace-after.txt'), 'w').write('TRACE after: %s\n' % tb)
    a2 = json.load(open(os.path.join(d, 'C1', 'heap-A2.json')))
    b = json.load(open(os.path.join(d, 'C1', 'heap-B.json')))
    cur = a2['classes']['org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue']['instances'] - \
        b['classes']['org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue']['instances']
    for w in ('A1', 'A2'):
        edit_heap(d, 'C1', w, dcells=12000 - cur)
    ccases['c-refute-noflush'] = (d, 'Refuted — does not cap')
    d = mk('c-control-fail'); edit_heap(d, 'C0', 'A1', dcells=-5950); edit_heap(d, 'C0', 'A2', dcells=-5950)
    ccases['c-control-fail'] = (d, 'Not confirmed')
    d = mk('c-malformed-heap'); open(os.path.join(d, 'C3', 'heap-A2.json'), 'w').write('{"error": "jcmd failed"}\n')
    ccases['c-malformed-heap'] = (d, 'Not confirmed')
    d = mk('c-na-jmx'); open(os.path.join(d, 'C1', 'jmx-regions.json'), 'w').write('{"beans": []}\n')
    ccases['c-na-jmx'] = (d, 'Not confirmed')
    d = mk('c-missing-file'); os.remove(os.path.join(d, 'C3', 'trace-after.txt'))
    ccases['c-missing-file'] = (d, 'Not confirmed')
    d = mk('c-echoed-create')  # describe line removed: only the echoed create command names the policy
    p = os.path.join(d, 'C0', 'create.out')
    open(p, 'w').write(''.join(l for l in open(p) if not l.startswith("{NAME => 'info0'")))
    ccases['c-echoed-create'] = (d, 'Not confirmed')
    d = mk('c-unstable'); edit_heap(d, 'C3', 'A1', dcells=500)
    ccases['c-unstable'] = (d, 'Not confirmed')
    d = mk('c-extra-seg-band'); edit_heap(d, 'C3', 'A2', dcells=5104, dseg=1); edit_heap(d, 'C3', 'A1', dcells=5104, dseg=1)
    ccases['c-extra-seg-band'] = (d, 'Confirmed — caps')   # one unflattened segment left: r + 1*n, still inside B2
    d = mk('c-flushcount'); 
    t = open(os.path.join(d, 'C3', 'trace-after.txt')).read()
    open(os.path.join(d, 'C3', 'trace-after.txt'), 'w').write(re.sub(r'(\d+)', lambda m: str(int(m.group(1)) + 1), t))
    ccases['c-flushcount'] = (d, 'Not confirmed')
    for name, (d, exp) in ccases.items():
        out = subprocess.run([sys.executable, os.path.join(HERE, 'analyze_cluster.py'), d] + specs,
                             capture_output=True, text=True).stdout
        open(os.path.join(d, 'analyze.out'), 'w').write(out)
        results.append((name, exp, last(out, 'CLUSTER-VERDICT')))
    ok = 0
    for name, exp, act in results:
        m = exp == act
        ok += m
        print('%s expected %s actual %s %s' % (name, exp, act, 'MATCH' if m else 'MISMATCH'))
    print('%d/%d MATCH' % (ok, len(results)))


if __name__ == '__main__':
    main()
