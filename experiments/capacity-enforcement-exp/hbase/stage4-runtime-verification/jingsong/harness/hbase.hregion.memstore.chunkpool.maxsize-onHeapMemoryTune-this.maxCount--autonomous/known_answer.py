#!/usr/bin/env python3
"""Order 68: build known-answer inputs for analyze_unit.py and analyze_cluster.py from the real pre-freeze instcheck
outputs (one per verdict branch), run both analyzers and compare the verdict class with the expected one.
Usage: known_answer.py <unit-instcheck-readings.txt> <cluster-instcheck-phase-dir> <out-dir>
Prints one line per case: case expected actual MATCH/MISMATCH verdict-line."""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MIB = 1048576
CH = 2097152 + 200


def run(cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True).stdout


def vclass(text):
    m = re.search(r'^VERDICT: (.*)$', text, re.M)
    if not m:
        return 'NONE', ''
    v = m.group(1)
    if v.startswith('Refuted (secondary'):
        return 'Refuted-secondary', v
    if v.startswith('Refuted'):
        return 'Refuted-main', v
    return v.split()[0], v


def sub_line(lines, arm, stage, **kv):
    out = []
    for ln in lines:
        if ln.startswith('CAP arm=%s stage=%s ' % (arm, stage)):
            for k, v in kv.items():
                ln = re.sub(r'\b%s=\S+' % k, '%s=%s' % (k, v), ln)
        out.append(ln)
    return out


def get(lines, arm, stage, k):
    for ln in lines:
        if ln.startswith('CAP arm=%s stage=%s ' % (arm, stage)):
            return int(re.search(r'\b%s=(\S+)' % k, ln).group(1))


def unit_cases(src, od):
    b = open(src).read().split('\n')
    td = get(b, 'P025', 'U3-flushed', 'totalDelta')
    cases = {
        'u-pass': (b, 'Confirmed'),
        'u-main-noraise': (sub_line(b, 'P025', 'U2-tuneUp', maxCount=64), 'Refuted-main'),
        'u-main-overshoot': (sub_line(b, 'P050', 'U3-flushed', created=300, poolSize=300), 'Refuted-main'),
        'u-sec-freed': (sub_line(b, 'P025', 'U4-tuneDown', mapped=32, chunks=32), 'Refuted-secondary'),
        'u-malformed': ([('CAP arm=P050 stage=U3-loaded p=0.50 D=100 maxCount=garbled' if l.startswith('CAP arm=P050 stage=U3-loaded') else l)
                         for l in b], 'Not'),
        'u-missing': ([l for l in b if not l.startswith('CAP arm=P100 stage=U5-flushed')], 'Not'),
        'u-na': (sub_line(b, 'P100', 'U4-tuneDown', chunks='NA'), 'Not'),
        'u-heap': (sub_line(b, 'P025', 'U3-flushed', totalDelta=td + 10 * MIB), 'Not'),
        'u-control': (sub_line(b, 'P000', 'U1-flushed', poolSize=5), 'Not'),
        'u-band': (sub_line(b, 'P050', 'U1-loaded', fromPool=99), 'Not'),
    }
    res = []
    for name, (lines, exp) in cases.items():
        d = os.path.join(od, 'unit', name)
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, 'readings.txt')
        open(p, 'w').write('\n'.join(lines))
        t = run([sys.executable, os.path.join(HERE, 'analyze_unit.py'), p])
        open(os.path.join(d, 'analyze.out'), 'w').write(t)
        act, v = vclass(t)
        res.append((name, exp, act, 'MATCH' if act == exp else 'MISMATCH', v))
    return res


def set_heap(armdir, k, instances=None, dbytes=0, raw=None):
    p = os.path.join(armdir, 'heap-%s.json' % k)
    if raw is not None:
        open(p, 'w').write(raw)
        return
    j = json.load(open(p))
    c = j['classes']['org.apache.hadoop.hbase.regionserver.OnheapChunk']
    if instances is not None:
        j['live_bytes'] += (instances - c['instances']) * CH
        c['instances'] = instances
    j['live_bytes'] += dbytes
    json.dump(j, open(p, 'w'), indent=1)


def heapn(armdir, k):
    return json.load(open(os.path.join(armdir, 'heap-%s.json' % k)))['classes']['org.apache.hadoop.hbase.regionserver.OnheapChunk']['instances']


def edit_log(armdir, pat, repl='[blanked for known-answer]'):
    p = os.path.join(armdir, 'rs.log.copy')
    lines = open(p, errors='replace').read().split('\n')
    open(p, 'w').write('\n'.join((repl if re.search(pat, l) else l) for l in lines))


def blank_after_mark(armdir, mark, pat, n, repl='[blanked for known-answer]'):
    start = None
    for ln in open(os.path.join(armdir, 'marks.txt')):
        f = ln.split()
        if len(f) == 4 and f[1] == mark:
            start = int(f[3])
    p = os.path.join(armdir, 'rs.log.copy')
    lines = open(p, errors='replace').read().split('\n')
    for i in range(start, len(lines)):
        if n > 0 and re.search(pat, lines[i]):
            lines[i] = repl
            n -= 1
    open(p, 'w').write('\n'.join(lines))


def cluster_cases(src, od, arms):
    def mk(name):
        d = os.path.join(od, 'cluster', name)
        if os.path.exists(d):
            shutil.rmtree(d)
        for a in arms:
            shutil.copytree(os.path.join(src, a), os.path.join(d, a), ignore=shutil.ignore_patterns('logs', 'root', 'wal', 'zk', 'tmp', 'pids'))
        return d
    res = []
    B = 'P010'
    plan = [('c-pass', 'Confirmed', lambda d: None),
            ('c-main-notraised', 'Refuted-main', lambda d: set_heap(os.path.join(d, B), 'FC', instances=heapn(os.path.join(d, B), 'FA'))),
            ('c-main-no444line', 'Refuted-main', lambda d: edit_log(os.path.join(d, B), r'data max count for chunks increased')),
            ('c-main-overshoot', 'Refuted-main', lambda d: set_heap(os.path.join(d, B), 'FC', instances=200)),
            ('c-sec-freed', 'Refuted-secondary', lambda d: set_heap(os.path.join(d, B), 'T2', instances=heapn(os.path.join(d, B), 'FC') - 20)),
            ('c-malformed', 'Not', lambda d: set_heap(os.path.join(d, B), 'T3', raw='{"pid": 1, "live_bytes": garbled')),
            ('c-na', 'Not', lambda d: set_heap(os.path.join(d, 'P000'), 'FE', raw='{"pid": 1, "error": "NA after GC"}')),
            ('c-notune', 'Not', lambda d: edit_log(os.path.join(d, 'P000'), r'and memstore heap size to')),
            ('c-heap', 'Not', lambda d: set_heap(os.path.join(d, B), 'FC', dbytes=100 * MIB)),
            ('c-notrace', 'Not', lambda d: edit_log(os.path.join(d, B), r'The chunk pool is full')),
            ('c-sec-regrew', 'Refuted-secondary', lambda d: blank_after_mark(os.path.join(d, B), 'heap-T3', r'The chunk pool is full', 32)),
            ('c-control', 'Not', lambda d: set_heap(os.path.join(d, 'P000'), 'FA', instances=60))]
    for name, exp, fn in plan:
        d = mk(name)
        fn(d)
        t = run([sys.executable, os.path.join(HERE, 'analyze_cluster.py'), d, '--arms', ','.join(arms)])
        open(os.path.join(d, 'analyze.out'), 'w').write(t)
        act, v = vclass(t)
        res.append((name, exp, act, 'MATCH' if act == exp else 'MISMATCH', v))
    return res


if __name__ == '__main__':
    out = unit_cases(sys.argv[1], sys.argv[3]) + cluster_cases(sys.argv[2], sys.argv[3], ['P010', 'P000'])
    for r in out:
        print('%-18s expected=%-18s actual=%-18s %s  | %s' % r)
    print('%d/%d MATCH' % (sum(r[3] == 'MATCH' for r in out), len(out)))
