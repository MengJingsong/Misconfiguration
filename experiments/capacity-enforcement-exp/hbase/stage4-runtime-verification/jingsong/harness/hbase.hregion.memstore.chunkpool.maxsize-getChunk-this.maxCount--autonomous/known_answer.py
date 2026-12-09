#!/usr/bin/env python3
"""Order 65: build known-answer inputs for analyze_unit.py and analyze_cluster.py from the real pre-freeze
instcheck outputs, run both analyzers on them and compare the verdict class with the expected one.
Usage: known_answer.py <unit-instcheck-readings.txt> <cluster-instcheck-phase-dir> <out-dir>
Writes <out-dir>/{unit,cluster}/<case>/... and prints one line per case: case expected actual MATCH/MISMATCH."""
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


def verdict(text):
    m = re.search(r'^VERDICT: (\S+)', text, re.M)
    return m.group(1) if m else 'NONE'


def sub_line(lines, arm, stage, **kv):
    out = []
    for ln in lines:
        if ln.startswith('CAP arm=%s stage=%s ' % (arm, stage)):
            for k, v in kv.items():
                ln = re.sub(r'\b%s=\S+' % k, '%s=%s' % (k, v), ln)
        out.append(ln)
    return out


def unit_cases(src, od):
    base = open(src).read().split('\n')
    cases = {
        'u-pass': (base, 'Confirmed'),
        'u-refute-created': (sub_line(base, 'P01', 'loaded-r1', created=12), 'Refuted'),
        'u-refute-retained': (sub_line(base, 'P01', 'flushed-r1', chunks=20, mapped=20), 'Refuted'),
        'u-malformed-missing': ([('CAP arm=P01 stage=loaded-r2 p=0.10 K=40 maxCount=garbled' if l.startswith('CAP arm=P01 stage=loaded-r2') else l)
                                 for l in base if not l.startswith('CAP arm=P05 stage=flushed-r2')], 'Not'),
        'u-na': (sub_line(base, 'P10', 'flushed-r1', chunks='NA'), 'Not'),
        'u-heap': (sub_line(base, 'P01', 'flushed-r1', totalDelta=11542456 + 10 * MIB), 'Not'),
        'u-control': (sub_line(base, 'P05', 'loaded-r1', chunks=30), 'Not'),
    }
    res = []
    for name, (lines, exp) in cases.items():
        d = os.path.join(od, 'unit', name)
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, 'readings.txt')
        open(p, 'w').write('\n'.join(lines))
        t = run([sys.executable, os.path.join(HERE, 'analyze_unit.py'), p])
        open(os.path.join(d, 'analyze.out'), 'w').write(t)
        act = verdict(t)
        res.append((name, exp, act, 'MATCH' if act == exp else 'MISMATCH', [l for l in t.split('\n') if l.startswith('VERDICT')][0]))
    return res


def set_heap(armdir, k, instances=None, dbytes=0):
    p = os.path.join(armdir, 'heap-%s.json' % k)
    j = json.load(open(p))
    c = j['classes']['org.apache.hadoop.hbase.regionserver.OnheapChunk']
    if instances is not None:
        j['live_bytes'] += (instances - c['instances']) * CH
        c['instances'] = instances
    j['live_bytes'] += dbytes
    json.dump(j, open(p, 'w'), indent=1)


def edit_log(armdir, fn):
    p = os.path.join(armdir, 'rs.log.copy')
    lines = open(p, errors='replace').read().split('\n')
    open(p, 'w').write('\n'.join(fn(lines)))


def as_nonbinding(src, dst, P, N):
    """Synthesize an arm where the cap does not bind (N > U+A) from the real binding arm: retained = loaded."""
    shutil.copytree(src, dst)
    s = open(os.path.join(dst, 'conf', 'hbase-site.xml')).read()
    s = re.sub(r'(chunkpool\.maxsize</name><value>)[0-9.]+', r'\g<1>%s' % P, s)
    open(os.path.join(dst, 'conf', 'hbase-site.xml'), 'w').write(s)
    rl = {}
    for k in ['L1', 'L2']:
        rl[k] = json.load(open(os.path.join(dst, 'heap-%s.json' % k)))['classes']['org.apache.hadoop.hbase.regionserver.OnheapChunk']['instances']
    for k, l in [('F1', 'L1'), ('F2', 'L2')]:
        set_heap(dst, k, instances=rl[l] - 1)

    def fn(lines):
        out = []
        for ln in lines:
            ln = re.sub(r'(Allocating data MemStoreChunkPool with chunk size \S+ \S+, max count )\d+', r'\g<1>%d' % N, ln)
            if 'The chunk pool is full. Reached maxCount=' in ln:
                ln = ln.replace('The chunk pool is full. Reached maxCount=', 'trace line removed for known answer, was pool-full')
            ln = re.sub(r'(data stats \(chunk size=\d+\): current pool size=)\d+(, created chunk count=)\d+', r'\g<1>%d\g<2>%d' % (rl['L1'] - 1, rl['L1'] - 1), ln)
            out.append(ln)
        return out
    edit_log(dst, fn)


def cluster_cases(ph, od):
    res = []
    real = {a: os.path.join(ph, a) for a in ['P00', 'P01']}

    def mk(name):
        d = os.path.join(od, 'cluster', name)
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)
        for a, s in real.items():
            shutil.copytree(s, os.path.join(d, a))
        as_nonbinding(real['P01'], os.path.join(d, 'P05'), 0.5, 353)
        as_nonbinding(real['P01'], os.path.join(d, 'P10'), 1.0, 706)
        return d
    n01 = None
    for ln in open(os.path.join(real['P01'], 'rs.log.copy'), errors='replace'):
        m = re.search(r'Allocating data MemStoreChunkPool with chunk size \S+ \S+, max count (\d+)', ln)
        if m:
            n01 = int(m.group(1))
    cases = []
    d = mk('c-pass'); cases.append(('c-pass', d, 'Confirmed'))
    d = mk('c-refute-over'); set_heap(os.path.join(d, 'P01'), 'F1', instances=n01 + 20); cases.append(('c-refute-over', d, 'Refuted'))
    d = mk('c-malformed'); open(os.path.join(d, 'P01', 'heap-F2.json'), 'w').write('{"pid": 1, garbled'); cases.append(('c-malformed', d, 'Not'))
    d = mk('c-na-stats'); edit_log(os.path.join(d, 'P05'), lambda L: [l.replace('data stats (chunk size', 'stats line blanked for known answer') for l in L]); cases.append(('c-na-stats', d, 'Not'))
    d = mk('c-control-fail'); set_heap(os.path.join(d, 'P01'), 'L1', instances=60); cases.append(('c-control-fail', d, 'Not'))
    d = mk('c-heap'); set_heap(os.path.join(d, 'P01'), 'F1', dbytes=100 * MIB); cases.append(('c-heap', d, 'Not'))
    d = mk('c-no-trace'); edit_log(os.path.join(d, 'P01'), lambda L: [l.replace('The chunk pool is full', 'trace line blanked for known answer') for l in L]); cases.append(('c-no-trace', d, 'Not'))
    for name, d, exp in cases:
        t = run([sys.executable, os.path.join(HERE, 'analyze_cluster.py'), d])
        open(os.path.join(d, 'analyze.out'), 'w').write(t)
        act = verdict(t)
        res.append((name, exp, act, 'MATCH' if act == exp else 'MISMATCH', [l for l in t.split('\n') if l.startswith('VERDICT')][0]))
    return res


def main():
    ur, ph, od = sys.argv[1], sys.argv[2], sys.argv[3]
    allr = unit_cases(ur, od) + cluster_cases(ph, od)
    for r in allr:
        print('%-22s expected=%-10s actual=%-10s %s   | %s' % r)
    print('%d/%d MATCH' % (sum(1 for r in allr if r[3] == 'MATCH'), len(allr)))


if __name__ == '__main__':
    main()
