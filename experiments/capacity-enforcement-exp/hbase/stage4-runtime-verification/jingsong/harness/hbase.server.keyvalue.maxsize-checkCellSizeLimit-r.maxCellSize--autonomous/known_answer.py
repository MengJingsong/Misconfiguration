#!/usr/bin/env python3
"""Order 74: build known-answer inputs from the REAL pre-freeze instcheck outputs (one per verdict branch, plus a
marker line, a missing line, an NA sample and a surefire failure) and run the frozen analyzers on them.
Usage: known_answer.py <unit instcheck dir> <cluster instcheck out dir> <work dir>
Prints one line per input: name, expected verdict prefix, actual verdict, MATCH/MISMATCH."""
import os
import re
import shutil
import subprocess
import sys

UNIT, CLU, W = sys.argv[1], sys.argv[2], sys.argv[3]
HERE = os.path.dirname(os.path.abspath(__file__))
UARGS = ['--lsmall', '8192', '--lmid', '262144', '--lover', '1048576', '--n', '2']


def mk(src, name, edits):
    d = os.path.join(W, name)
    if os.path.exists(d):
        shutil.rmtree(d)
    shutil.copytree(src, d)
    for fn, f in edits:
        p = os.path.join(d, fn)
        txt = open(p).read() if os.path.exists(p) else ''
        new = f(txt)
        if new is None:
            os.remove(p)
        else:
            open(p, 'w').write(new)
    return d


def sub_line(prefix, pat, rep, count=1):
    """replace pat in the first line(s) starting with prefix"""
    def f(txt):
        out, n = [], 0
        for ln in txt.split('\n'):
            if n < count and ln.startswith(prefix):
                ln2 = re.sub(pat, rep, ln)
                assert ln2 != ln, (prefix, pat)
                ln, n = ln2, n + 1
            out.append(ln)
        assert n == count, (prefix, n)
        return '\n'.join(out)
    return f


def drop_line(prefix):
    def f(txt):
        ls = txt.split('\n')
        k = [i for i, ln in enumerate(ls) if ln.startswith(prefix)]
        assert k, prefix
        del ls[k[0]]
        return '\n'.join(ls)
    return f


R = 'readings.txt'
SF = 'org.apache.hadoop.hbase.regionserver.TestCellSizeLimitVerification.txt'
TSB = 'BATCH label=TS '


def batch_partial(txt):
    txt = sub_line(TSB, r'failed=4 failedRows=\S+ memDelta=0 readableValueLens=\S+',
                   'failed=1 failedRows=r8003, memDelta=24564 readableValueLens=8161,8161,8161,-1,')(txt)
    txt = sub_line('FLUSH label=TS ', r'rows=6', 'rows=9')(txt)
    txt = sub_line('FLUSH label=TS ', r'storefiles=(\d+)', lambda m: 'storefiles=%d' % (int(m.group(1)) + 24483))(txt)
    return txt.replace('FLUSH label=TS ', 'ROW label=TS row=r8000 valueLen=8161\nROW label=TS row=r8001 valueLen=8161\n'
                       'ROW label=TS row=r8002 valueLen=8161\nFLUSH label=TS ', 1)


UCASES = [
    ('u-pass', [], 'Confirmed'),
    ('u-refute-nocap', [(R, sub_line('PUT label=TS row=r0006 ', r'accepted=0 (memBefore=\d+) memDelta=0',
                                     r'accepted=1 \1 memDelta=8189'))], 'Refuted (an over-limit'),
    ('u-refute-maxv', [(R, sub_line('FLUSH label=TM ', r'maxValueLen=262113', 'maxValueLen=262114'))],
     'Refuted (an over-limit'),
    ('u-refute-retained', [(R, sub_line('PUT label=TS row=r0008 ', r'memDelta=0', 'memDelta=16411'))],
     'Refuted (an over-limit'),
    ('u-early', [(R, sub_line('PUT label=TM row=r0004 ', r'accepted=1 (memBefore=\d+) memDelta=262140',
                              r'accepted=0 \1 memDelta=0'))], 'Refuted (boundary shifted'),
    ('u-knob', [(R, sub_line('TABLE label=TSITE ', r'maxCellSize=262144', 'maxCellSize=0'))], 'Not confirmed (knob'),
    ('u-control', [(R, sub_line('PUT label=T0 row=r0008 ', r'accepted=1', 'accepted=0'))],
     'Not confirmed (a control'),
    ('u-othercheck', [(R, sub_line('PUT label=TS row=r0006 ', r'msg=.*', 'msg=IllegalArgumentException: KeyValue size '
                                                                         'too large'))],
     'Not confirmed (another check'),
    ('u-append-bypass', [(R, sub_line('APPEND label=TM row=r9000 ', r'accepted=0 appendMemDelta=0 valueLen=153600',
                                      'accepted=1 appendMemDelta=307227 valueLen=307200')),
                         (R, sub_line('FLUSH label=TM ', r'maxValueLen=262113', 'maxValueLen=307200'))],
     'Refuted (merged Append'),
    ('u-band', [(R, sub_line('PUT label=TS row=r0000 ', r'memDelta=4123', 'memDelta=4124'))],
     'Not confirmed (a band'),
    ('u-batch-partial', [(R, batch_partial)], 'Confirmed'),
    ('u-missing', [(R, drop_line('FLUSH label=TOVER '))], 'Not confirmed (invalid'),
    ('u-na', [(R, sub_line('PUT label=TM row=r0001 ', r'memDelta=\d+', 'memDelta=NA'))], 'Not confirmed (invalid'),
    ('u-surefire-fail', [(SF, lambda t: t.replace('Failures: 0', 'Failures: 1'))], 'Not confirmed (invalid'),
    ('u-marker-line', [(R, lambda t: t + '  PUT label=TS row=r0006 V=8162 operand=8193 accepted=1 memDelta=8189 '
                                         'msg=none\nDEBUG Cell[r0006/f:q] with size 8193 exceeds limit of 8192 bytes\n')],
     'Confirmed'),
]


def cl_sub(fn, pat, rep):
    def f(txt):
        t2 = re.sub(pat, rep, txt, count=1, flags=re.M)
        assert t2 != txt, (fn, pat)
        return t2
    return (fn, f)


CCASES = [
    ('c-pass', [], 'Confirmed'),
    ('c-refute-nocap', [cl_sub('client-i1-C.log', r'accepted=0 rejected=4 readable=0 maxLen=-1 minLen=-1',
                               'accepted=4 rejected=0 readable=4 maxLen=262114 minLen=262114')],
     'Refuted (an over-limit'),
    ('c-refute-hfile', [cl_sub('hfile-i1-1.txt', r'(Val length:\s*\n\s*min = \d+\s*\n\s*max = )\d+', r'\g<1>262114')],
     'Refuted (an over-limit'),
    ('c-refute-wal', [cl_sub('wal.txt', r'^(WAL after i1 D WALs=\S+ oldWALs=\S+ sum=)(\d+)',
                             lambda m: m.group(1) + str(int(m.group(2)) + 2097152))], 'Refuted (an over-limit'),
    ('c-early', [cl_sub('client-i1-B.log', r'accepted=4 rejected=0 readable=4 maxLen=262113 minLen=262113 (epoch=\d+) '
                                           r'first=none',
                        r'accepted=0 rejected=4 readable=0 maxLen=-1 minLen=-1 \1 first=org.apache.hadoop.hbase.'
                        r'DoNotRetryIOException: Cell[r0100/f:q/LATEST_TIMESTAMP/Put/vlen=262113/seqid=0] with size '
                        r'262144 exceeds limit of 262144 bytes'),
                cl_sub('hfile-i1-1.txt', r'(Val length:\s*\n\s*min = \d+\s*\n\s*max = )\d+', r'\g<1>131072'),
                cl_sub('hfile-i1-1.txt', r'(Val length:(?:.*\n)*?\s*count = )8', r'\g<1>4'),
                cl_sub('storefiles.txt', r'^(STOREFILE i1 bytes=)\d+', r'\g<1>527000'),
                cl_sub('wal.txt', r'^(WAL after i1 B WALs=\S+ oldWALs=\S+ sum=)\d+', r'\g<1>540942')],
     'Refuted (boundary shifted'),
    ('c-knob', [cl_sub('client-ialt-A.log', r'value=262144', 'value=null')], 'Not confirmed (knob'),
    ('c-site', [cl_sub('site-262144.txt', r'<value>262144</value>', '<value>0</value>')], 'Not confirmed (knob'),
    ('c-control', [cl_sub('client-i4-E.log', r'accepted=4 rejected=0 readable=4 maxLen=786432 minLen=786432',
                          'accepted=0 rejected=4 readable=0 maxLen=-1 minLen=-1')], 'Not confirmed (a control'),
    ('c-othercheck', [cl_sub('client-i1-C.log', r'first=.*', 'first=java.lang.IllegalArgumentException: KeyValue '
                                                            'size too large')], 'Not confirmed (another check'),
    ('c-alter-only', [cl_sub('client-ialt-C.log', r'accepted=0 rejected=4 readable=0 maxLen=-1 minLen=-1 (epoch=\d+) '
                                                  r'first=.*', r'accepted=4 rejected=0 readable=4 maxLen=262114 '
                                                               r'minLen=262114 \1 first=none')],
     'Confirmed (site path)'),
    ('c-band', [cl_sub('storefiles.txt', r'^(STOREFILE i0 bytes=)\d+', r'\g<1>999')], 'Not confirmed (a band'),
    ('c-missing', [('client-i1-E.log', lambda t: None)], 'Not confirmed (invalid'),
    ('c-na-wal', [cl_sub('wal.txt', r'^(WAL before i4 A WALs=)\S+', r'\1NA')], 'Not confirmed (invalid'),
    ('c-two-files', [cl_sub('storefiles.txt', r'^(STOREDIR i4 dir=\S* nfiles=)1', r'\g<1>2')],
     'Not confirmed (invalid'),
    ('c-leftover', [cl_sub('leftovers.json', r'"clean": true', '"clean": false')], 'Not confirmed (invalid'),
    ('c-memstore-na', [cl_sub('memstore.txt', r'value=\d+$', 'value=NA')], 'Confirmed'),
    ('c-not-ready', [cl_sub('wait-log-p3.json', r'"seconds": [0-9.]+', '"error": "timeout"')],
     'Not confirmed (invalid'),
]


def run(script, d, args):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, script), d] + args, capture_output=True, text=True)
    m = re.search(r'(?:UNIT|CLUSTER) VERDICT: (.*)', p.stdout)
    return m.group(1) if m else 'NO VERDICT (rc=%d %s)' % (p.returncode, p.stderr.strip()[-200:])


os.makedirs(W, exist_ok=True)
bad = 0
for name, edits, exp in UCASES:
    v = run('analyze_unit.py', mk(UNIT, name, edits), UARGS)
    ok = v.startswith(exp)
    bad += not ok
    print('%-18s expect %-32s got %-70s %s' % (name, exp, v, 'MATCH' if ok else 'MISMATCH'))
for name, edits, exp in CCASES:
    v = run('analyze_cluster.py', mk(CLU, name, edits), ['--mode', 'instcheck'])
    ok = v.startswith(exp)
    bad += not ok
    print('%-18s expect %-32s got %-70s %s' % (name, exp, v, 'MATCH' if ok else 'MISMATCH'))
print('TOTAL %d inputs, %d mismatches' % (len(UCASES) + len(CCASES), bad))
