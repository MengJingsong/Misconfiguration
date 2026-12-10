#!/usr/bin/env python3
"""Order 67: build known-answer inputs for analyze_unit.py and analyze_cluster.py from the real pre-freeze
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
        'u-refute-created': (sub_line(base, 'P0125', 'loaded', created=129), 'Refuted'),
        'u-refute-retained': (sub_line(base, 'P0125', 'flushed', chunks=140, mapped=140, poolSize=140), 'Refuted'),
        'u-refute-tune': (sub_line(base, 'TUNE', 'flushed', chunks=1024, mapped=1024, poolSize=1024, rejected=0), 'Refuted'),
        'u-refute-flat': (sub_line(sub_line(base, 'P0125', 'flushed', totalDelta=157417960), 'P0500', 'flushed', totalDelta=157417960), 'Refuted'),
        'u-malformed-missing': ([('CAP arm=P0500 stage=loaded p=0.500 n=600 maxCount=garbled' if l.startswith('CAP arm=P0500 stage=loaded') else l)
                                 for l in base if not l.startswith('CAP arm=NOTUNE stage=flushed')], 'Not'),
        'u-na': (sub_line(base, 'P1000', 'flushed', chunks='NA'), 'Not'),
        'u-no-oor': ([l for l in base if not l.startswith('OOR ')], 'Not'),
        'u-oor-none': ([('OOR arm=OOR p=1.500 threw=none maxCount=1536' if l.startswith('OOR ') else l) for l in base], 'Not'),
        'u-heap': (sub_line(base, 'P0125', 'flushed', totalDelta=33586040 + 10 * MIB), 'Not'),
        'u-control': (sub_line(base, 'P0500', 'loaded', chunks=300), 'Not'),
        'u-rejected-fixed': (sub_line(base, 'P0500', 'flushed', poolSize=500, rejected=12), 'Not'),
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
    """Synthesize an arm where the cap does not bind (N > U+A) from the real binding arm: retained = loaded - 1."""
    shutil.copytree(src, dst)
    s = open(os.path.join(dst, 'conf', 'hbase-site.xml')).read()
    s = re.sub(r'(chunkpool\.maxsize</name><value>)[0-9.]+', r'\g<1>%s' % P, s)
    open(os.path.join(dst, 'conf', 'hbase-site.xml'), 'w').write(s)
    rl = json.load(open(os.path.join(dst, 'heap-L1.json')))['classes']['org.apache.hadoop.hbase.regionserver.OnheapChunk']['instances']
    for k in ['F1', 'F60']:
        set_heap(dst, k, instances=rl - 1)
    Y = rl - 3

    def fn(lines):
        out = []
        for ln in lines:
            ln = re.sub(r'(Allocating data MemStoreChunkPool with chunk size \S+ \S+, max count )\d+', r'\g<1>%d' % N, ln)
            if 'The chunk pool is full. Reached maxCount=' in ln:
                ln = ln.replace('The chunk pool is full. Reached maxCount=', 'trace line blanked for known answer, was pool-full')
            ln = re.sub(r'(data stats \(chunk size=\d+\): current pool size=)\d+(, created chunk count=)\d+', r'\g<1>%d\g<2>%d' % (Y - 3, Y), ln)
            out.append(ln)
        return out
    edit_log(dst, fn)


def cluster_cases(ph, od):
    res = []
    real = {'P01': os.path.join(ph, 'P01'), 'P00': os.path.join(ph, 'P00')}

    def mk(name):
        d = os.path.join(od, 'cluster', name)
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)
        for a, s in real.items():
            shutil.copytree(s, os.path.join(d, a))
        shutil.copytree(real['P01'], os.path.join(d, 'C01'))
        as_nonbinding(real['P01'], os.path.join(d, 'P10'), 1.0, 368)
        as_nonbinding(real['P01'], os.path.join(d, 'P05'), 0.5, 184)
        as_nonbinding(real['P01'], os.path.join(d, 'P025'), 0.25, 92)
        return d
    n01 = None
    for ln in open(os.path.join(real['P01'], 'rs.log.copy'), errors='replace'):
        m = re.search(r'Allocating data MemStoreChunkPool with chunk size \S+ \S+, max count (\d+)', ln)
        if m:
            n01 = int(m.group(1))
    cases = []
    d = mk('c-pass'); cases.append(('c-pass', d, 'Confirmed'))
    d = mk('c-refute-over'); set_heap(os.path.join(d, 'P01'), 'F1', instances=n01 + 20); cases.append(('c-refute-over', d, 'Refuted'))
    d = mk('c-refute-flat')
    for a in ('P05', 'P025'):
        for k in ('F1', 'F60'):
            set_heap(os.path.join(d, a), k, instances=n01 + 2)
    cases.append(('c-refute-flat', d, 'Refuted'))
    d = mk('c-malformed'); open(os.path.join(d, 'P01', 'heap-F60.json'), 'w').write('{"pid": 1, garbled'); cases.append(('c-malformed', d, 'Not'))
    d = mk('c-na-stats'); edit_log(os.path.join(d, 'P05'), lambda L: [l.replace('data stats (chunk size', 'stats line blanked for known answer') for l in L]); cases.append(('c-na-stats', d, 'Not'))
    d = mk('c-control-fail'); set_heap(os.path.join(d, 'P00'), 'L1', instances=20); cases.append(('c-control-fail', d, 'Not'))
    d = mk('c-heap'); set_heap(os.path.join(d, 'P01'), 'F1', dbytes=100 * MIB); cases.append(('c-heap', d, 'Not'))
    d = mk('c-no-trace'); edit_log(os.path.join(d, 'P01'), lambda L: [l.replace('The chunk pool is full', 'trace line blanked for known answer') for l in L]); cases.append(('c-no-trace', d, 'Not'))
    d = mk('c-premature-flush')
    def pf(L):
        return [l.replace('Finished flush of', 'blanked for known answer') if 'Finished flush of' in l and i < 0 else l for i, l in enumerate(L)]
    p = os.path.join(d, 'P01', 'marks.txt'); mk_ = open(p).read()
    mk_ = re.sub(r'MARK pe-r1 (\S+) (\d+)', lambda m: 'MARK pe-r1 %s %s' % (m.group(1), open(os.path.join(d, 'P01', 'marks.txt')).read().split('MARK flush-r1 ')[1].split()[1]), mk_)
    open(p, 'w').write(mk_)
    cases.append(('c-premature-flush', d, 'Not'))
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
