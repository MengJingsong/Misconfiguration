#!/usr/bin/env python3
"""Order 66: build known-answer inputs for analyze_unit.py and analyze_cluster.py from the real pre-freeze
instcheck outputs, run both analyzers on them and compare the verdict class with the expected one.
Usage: known_answer.py <unit-instcheck-readings.txt> <cluster-instcheck-phase-dir> <out-dir>
The cluster instcheck has two real arms, P000 (no pool) and P005 (binding). P010/P020 are synthesized from P005
(binding, N = 34/68) and P100 from P005 as a non-binding arm (N = 343: retained = loaded, no pool-full line).
Log edits replace text and never delete a line (the analyzer slices the log by line counts in marks.txt)."""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MIB = 1048576
CH = 2097152 + 200
OC = 'org.apache.hadoop.hbase.regionserver.OnheapChunk'


def run(cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True).stdout


def verdict(text):
    m = re.search(r'^VERDICT: (\S+)', text, re.M)
    return m.group(1) if m else 'NONE'


def sub_line(lines, prefix, **kv):
    out = []
    for ln in lines:
        if ln.startswith(prefix):
            for k, v in kv.items():
                ln = re.sub(r'\b%s=\S+' % k, '%s=%s' % (k, v), ln)
        out.append(ln)
    return out


def unit_cases(src, od):
    base = open(src).read().split('\n')
    cases = {
        'u-pass': (base, 'Confirmed'),
        'u-refute-created': (sub_line(base, 'CAP arm=P025 stage=loaded-r1 ', created=17), 'Refuted'),
        'u-refute-retained': (sub_line(base, 'CAP arm=P025 stage=flushed-r1 ', chunks=40, mapped=40), 'Refuted'),
        'u-refute-mslab': (sub_line(base, 'MSLAB stage=closed ', chunks=40), 'Refuted'),
        'u-malformed-missing': ([('CAP arm=P050 stage=loaded-r2 p=0.50 N=40 maxCount=garbled' if l.startswith('CAP arm=P050 stage=loaded-r2') else l)
                                 for l in base if not l.startswith('CAP arm=P100 stage=flushed-r2')], 'Not'),
        'u-na': (sub_line(base, 'CAP arm=P100 stage=flushed-r1 ', chunks='NA'), 'Not'),
        'u-heap': (sub_line(base, 'CAP arm=P025 stage=flushed-r1 ', totalDelta=16783544 + 10 * MIB), 'Not'),
        'u-control': (sub_line(base, 'CAP arm=P050 stage=loaded-r1 ', chunks=30), 'Not'),
        'u-mslab-missing': ([l for l in base if not l.startswith('MSLAB stage=live')], 'Not'),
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
    c = j['classes'][OC]
    if instances is not None:
        j['live_bytes'] += (instances - c['instances']) * CH
        c['instances'] = instances
    j['live_bytes'] += dbytes
    json.dump(j, open(p, 'w'), indent=1)


def get_inst(armdir, k):
    return json.load(open(os.path.join(armdir, 'heap-%s.json' % k)))['classes'][OC]['instances']


def edit_log(armdir, fn):
    p = os.path.join(armdir, 'master.log.copy')
    lines = open(p, errors='replace').read().split('\n')
    open(p, 'w').write('\n'.join(fn(lines)))


def set_p(dst, P):
    s = open(os.path.join(dst, 'conf', 'hbase-site.xml')).read()
    s = re.sub(r'(chunkpool\.maxsize</name><value>)[0-9.]+', r'\g<1>%s' % P, s)
    open(os.path.join(dst, 'conf', 'hbase-site.xml'), 'w').write(s)


def as_binding(src, dst, P, N, n0):
    """Binding arm with max count N from the real binding arm with max count n0: shift R_B/R_F by N - n0."""
    shutil.copytree(src, dst)
    set_p(dst, P)
    for k in ['B', 'F1', 'F2']:
        set_heap(dst, k, instances=get_inst(dst, k) + (N - n0))

    def fn(lines):
        out = []
        for ln in lines:
            ln = re.sub(r'(Allocating data MemStoreChunkPool with chunk size \S+ \S+, max count )\d+', r'\g<1>%d' % N, ln)
            ln = ln.replace('Reached maxCount= %d.' % n0, 'Reached maxCount= %d.' % N)
            ln = re.sub(r'(data stats \(chunk size=\d+\): current pool size=)(\d+)(, created chunk count=)\d+',
                        lambda m: '%s%d%s%d' % (m.group(1), int(m.group(2)) + (N - n0), m.group(3), N), ln)
            out.append(ln)
        return out
    edit_log(dst, fn)


def as_nonbinding(src, dst, P, N):
    """Non-binding arm (N > U + A) from the real binding arm: retained = loaded, no pool-full lines."""
    shutil.copytree(src, dst)
    set_p(dst, P)
    rl = {k: get_inst(dst, k) for k in ['L1', 'L2']}
    for k, l in [('F1', 'L1'), ('F2', 'L2')]:
        set_heap(dst, k, instances=rl[l])

    def fn(lines):
        out = []
        for ln in lines:
            ln = re.sub(r'(Allocating data MemStoreChunkPool with chunk size \S+ \S+, max count )\d+', r'\g<1>%d' % N, ln)
            if 'The chunk pool is full. Reached maxCount=' in ln:
                ln = ln.replace('The chunk pool is full. Reached maxCount=', 'trace text replaced for known answer, was pool-full')
            ln = re.sub(r'(data stats \(chunk size=\d+\): current pool size=)\d+(, created chunk count=)\d+',
                        r'\g<1>%d\g<2>%d' % (rl['L1'], rl['L1']), ln)
            out.append(ln)
        return out
    edit_log(dst, fn)


def cluster_cases(ph, od):
    res = []
    real = {a: os.path.join(ph, a) for a in ['P000', 'P005']}
    n0 = None
    for ln in open(os.path.join(real['P005'], 'master.log.copy'), errors='replace'):
        m = re.search(r'Allocating data MemStoreChunkPool with chunk size \S+ \S+, max count (\d+)', ln)
        if m:
            n0 = int(m.group(1))

    def mk(name):
        d = os.path.join(od, 'cluster', name)
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)
        for a, s in real.items():
            shutil.copytree(s, os.path.join(d, a))
        as_binding(real['P005'], os.path.join(d, 'P010'), 0.1, 34, n0)
        as_binding(real['P005'], os.path.join(d, 'P020'), 0.2, 68, n0)
        as_nonbinding(real['P005'], os.path.join(d, 'P100'), 1.0, 343)
        return d
    cases = []
    d = mk('c-pass'); cases.append(('c-pass', d, 'Confirmed'))
    d = mk('c-refute-over'); set_heap(os.path.join(d, 'P005'), 'F1', instances=n0 + 20); cases.append(('c-refute-over', d, 'Refuted'))
    d = mk('c-flat')
    for a in ['P010', 'P020', 'P100']:
        set_heap(os.path.join(d, a), 'F1', instances=get_inst(os.path.join(d, 'P005'), 'F1'))
    cases.append(('c-flat', d, 'Refuted'))
    d = mk('c-malformed'); open(os.path.join(d, 'P005', 'heap-F2.json'), 'w').write('{"pid": 1, garbled'); cases.append(('c-malformed', d, 'Not'))
    d = mk('c-na-stats'); edit_log(os.path.join(d, 'P100'), lambda L: [l.replace('data stats (chunk size', 'stats text replaced for known answer') for l in L]); cases.append(('c-na-stats', d, 'Not'))
    d = mk('c-control-fail'); set_heap(os.path.join(d, 'P005'), 'L1', instances=60); cases.append(('c-control-fail', d, 'Not'))
    d = mk('c-heap'); set_heap(os.path.join(d, 'P005'), 'F1', dbytes=100 * MIB); cases.append(('c-heap', d, 'Not'))
    d = mk('c-no-trace'); edit_log(os.path.join(d, 'P005'), lambda L: [l.replace('The chunk pool is full', 'trace text replaced for known answer') for l in L]); cases.append(('c-no-trace', d, 'Not'))

    def premature(L):
        enc = open(os.path.join(real['P000'], 't-regions.txt')).readline().split()[1]
        # turn the last line before the warm-up flush window into a t flush line (outside every flush window)
        marks = {l.split()[1]: int(l.split()[3]) for l in open(os.path.join(real['P000'], 'marks.txt'))}
        i = marks['flushstart-warm'] - 1
        L[i] = 'INFO  regionserver.HRegion: Finished flush of dataSize ~1.27 KB/1300, heapSize ~3 KB/3072, currentSize=0 B/0 for %s in 5ms, sequenceid=9, compaction requested=false' % enc
        return L
    d = mk('c-premature-flush'); edit_log(os.path.join(d, 'P000'), premature); cases.append(('c-premature-flush', d, 'Not'))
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
