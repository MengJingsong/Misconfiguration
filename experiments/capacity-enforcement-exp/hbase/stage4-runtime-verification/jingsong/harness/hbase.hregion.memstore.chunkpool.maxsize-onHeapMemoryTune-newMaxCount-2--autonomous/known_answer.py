#!/usr/bin/env python3
"""Order 70: build known-answer inputs for analyze_unit.py and analyze_cluster.py from the REAL pre-freeze
instcheck outputs, run both analyzers on each, and compare the verdict with the expected one.
Usage: known_answer.py <unit instcheck readings.txt> <cluster instcheck T10 dir> <out dir>
Cluster arms are synthesised from the real T10 arm: the pool line, tune lines, stats lines and heap JSON are
rewritten to each arm's values (A: no tune, M0 409; T30/T20: k 307/204; C: M_C 102, no tune)."""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MIB = 1048576
CH = 2097152


def run(script, arg):
    out = subprocess.run([sys.executable, '-I', os.path.join(HERE, script), arg], capture_output=True,
                         text=True).stdout
    v = [l for l in out.split('\n') if l.startswith('VERDICT:')]
    return (v[0][9:].split(' (')[0].strip() if v else 'NO VERDICT'), out


def unit_cases(src, out):
    lines = open(src).read().split('\n')
    cases = {}
    cases['u-pass'] = (lines, 'Confirmed - does not cap')

    def edit(fn):
        return [fn(l) for l in lines]

    # refute: trimmed chunks freed at S1 (alive=k, chunks=k, total drops by (200-k)*2 MiB)
    def refute(l):
        m = re.match(r'TUNE arm=(M\d+) stage=S1 ', l)
        if not m:
            return l
        k = int(re.search(r'maxCount=(\d+)', l).group(1))
        t = int(re.search(r'totalDelta=(-?\d+)', l).group(1)) - (200 - k) * CH
        l = re.sub(r'alive=\d+', 'alive=%d' % k, l)
        l = re.sub(r'chunks=\d+', 'chunks=%d' % k, l)
        l = re.sub(r'mapped=\d+', 'mapped=%d' % k, l)
        l = re.sub(r'trimmedButMapped=\d+', 'trimmedButMapped=0', l)
        return re.sub(r'totalDelta=-?\d+', 'totalDelta=%d' % t, l)

    def refute_ctl(l):  # the control then frees nothing more than the queue's own chunks: CTL total = S1 total
        return l
    cases['u-refute'] = (edit(refute), 'Refuted - caps')
    cases['u-missing'] = ([l for l in lines if not l.startswith('TUNE arm=M200 stage=S1')], 'Not confirmed')
    cases['u-na'] = (edit(lambda l: l.replace('alive=200 chunks=200 totalDelta', 'alive=NA chunks=200 totalDelta')
                          if l.startswith('TUNE arm=M100 stage=S1') else l), 'Not confirmed')
    cases['u-control'] = (edit(lambda l: re.sub(r'alive=\d+', 'alive=200', l)
                               if l.startswith('TUNE arm=M300 stage=CTL') else l), 'Not confirmed')
    cases['u-inuse'] = (edit(lambda l: l.replace('aliveInUse=0', 'aliveInUse=50') if l.startswith('INUSE') else l),
                        'Not confirmed')
    cases['u-partial'] = (edit(lambda l: re.sub(r'alive=200', 'alive=120', l)
                               if l.startswith('TUNE arm=M000 stage=S1') else l), 'Not confirmed')
    cases['u-malformed'] = (edit(lambda l: l[:60] if l.startswith('TUNE arm=M400 stage=S0') else l), 'Not confirmed')
    res = []
    for name, (ls, want) in cases.items():
        p = os.path.join(out, name + '.txt')
        open(p, 'w').write('\n'.join(ls))
        got, _ = run('analyze_unit.py', p)
        res.append((name, want, got))
    return res


def set_heap(d, x, chunks, total):
    p = os.path.join(d, 'heap-%s.json' % x)
    j = json.load(open(p))
    j['classes']['org.apache.hadoop.hbase.regionserver.OnheapChunk']['instances'] = chunks
    j['live_bytes'] = total
    json.dump(j, open(p, 'w'), indent=1)


def build_arm(t10, d, name, M0, k, P, F, chunks, totals, stats_post=None):
    shutil.copytree(t10, d)
    log = open(os.path.join(d, 'cluster-run.log')).read().split('\n')
    log[0] = re.sub(r'maxsize=\S+ stepdown=\S+', 'maxsize=%s stepdown=%s' % (P, F), log[0])
    log[0] = log[0].replace('instcheck T10', 'ka ' + name)
    open(os.path.join(d, 'cluster-run.log'), 'w').write('\n'.join(log))
    rs = open(os.path.join(d, 'rs.log.copy'), errors='replace').read().split('\n')
    o = []
    for l in rs:
        l = re.sub(r'max count \d+, initial count \d+', 'max count %d, initial count %d' % (M0, M0), l)
        if 'max count for chunks decreased' in l or 'Setting block cache heap size' in l:
            if k is None:
                continue
            l = re.sub(r'decreased from \d+ to \d+', 'decreased from %d to %d' % (M0, k), l)
            l = re.sub(r'memstore heap size to \d+', 'memstore heap size to %d' % int((k + 0.4) * CH), l)
        m = re.search(r'current pool size=(\d+), created chunk count=(\d+)', l)
        if m:
            l = l.replace('created chunk count=%s' % m.group(2), 'created chunk count=%d' % M0)
            if stats_post is not None and int(m.group(1)) < 200:
                l = l.replace('current pool size=%s' % m.group(1), 'current pool size=%d' % stats_post)
        o.append(l)
    open(os.path.join(d, 'rs.log.copy'), 'w').write('\n'.join(o))
    for x, c, t in zip(('S0', 'S1', 'S2'), chunks, totals):
        set_heap(d, x, c, t)


def cluster_cases(t10, out):
    T = lambda x: json.load(open(os.path.join(t10, 'heap-%s.json' % x)))['live_bytes']
    S0, S1, S2 = T('S0'), T('S1'), T('S2')
    base = S0 - 409 * CH
    good = {
        'A': (409, None, '1.0', 'none', (409, 409, 409), (S0, S0 + MIB, S0 + 2 * MIB), None),
        'T30': (409, 307, '1.0', '0.30', (409, 409, 409), (S0, S0 - MIB, S0), 307),
        'T20': (409, 204, '1.0', '0.20', (409, 409, 409), (S0, S0 - MIB, S0), 204),
        'T10': (409, 102, '1.0', '0.10', (409, 409, 409), (S0, S0 - MIB, S0), 102),
        'C': (102, None, '0.25', 'none', (102, 102, 102), (base + 102 * CH, base + 102 * CH, base + 102 * CH), None),
    }
    cases = {}
    cases['c-pass'] = (good, 'Confirmed - does not cap')
    ref = dict(good)
    for n, k in (('T30', 307), ('T20', 204), ('T10', 102)):
        ref[n] = (409, k, '1.0', '0.%s' % n[1:], (409, k + 2, k + 2), (S0, base + (k + 2) * CH, base + (k + 2) * CH), k)
    cases['c-refute'] = (ref, 'Refuted - caps')
    part = dict(good)
    part['T10'] = (409, 102, '1.0', '0.10', (409, 250, 250), (S0, base + 250 * CH, base + 250 * CH), 102)
    cases['c-partial'] = (part, 'Not confirmed')
    ctl = dict(good)
    ctl['C'] = (102, None, '0.25', 'none', (409, 409, 409), (S0, S0, S0), None)
    cases['c-control-fail'] = (ctl, 'Not confirmed')
    notune = dict(good)
    notune['T20'] = (409, None, '1.0', '0.20', (409, 409, 409), (S0, S0, S0), 204)
    cases['c-no-tune-line'] = (notune, 'Not confirmed')
    nostat = dict(good)
    nostat['T30'] = (409, 307, '1.0', '0.30', (409, 409, 409), (S0, S0, S0), 400)
    cases['c-stats-not-trimmed'] = (nostat, 'Not confirmed')
    res = []
    for name, (arms, want) in cases.items():
        d = os.path.join(out, name)
        os.makedirs(d)
        for an, (M0, k, P, F, ch, tot, sp) in arms.items():
            build_arm(t10, os.path.join(d, an), an, M0, k, P, F, ch, tot, sp)
        got, _ = run('analyze_cluster.py', d)
        res.append((name, want, got))
    # malformed / NA: garbled heap JSON in one arm; missing arm
    d = os.path.join(out, 'c-malformed')
    shutil.copytree(os.path.join(out, 'c-pass'), d)
    open(os.path.join(d, 'T20', 'heap-S1.json'), 'w').write('{"error": "jcmd failed"')
    res.append(('c-malformed', 'Not confirmed', run('analyze_cluster.py', d)[0]))
    d = os.path.join(out, 'c-missing-arm')
    shutil.copytree(os.path.join(out, 'c-pass'), d)
    shutil.rmtree(os.path.join(d, 'A'))
    res.append(('c-missing-arm', 'Not confirmed', run('analyze_cluster.py', d)[0]))
    return res


def main():
    usrc, t10, out = sys.argv[1:4]
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    res = unit_cases(usrc, out) + cluster_cases(t10, out)
    ok = 0
    for name, want, got in res:
        m = want == got
        ok += m
        print('%-22s expected=%-26s actual=%-26s %s' % (name, want, got, 'MATCH' if m else 'MISMATCH'))
    print('%d/%d MATCH' % (ok, len(res)))


if __name__ == '__main__':
    main()
