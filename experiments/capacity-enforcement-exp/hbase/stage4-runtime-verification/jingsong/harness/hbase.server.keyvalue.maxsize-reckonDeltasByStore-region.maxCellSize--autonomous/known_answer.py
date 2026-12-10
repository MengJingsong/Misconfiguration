#!/usr/bin/env python3
"""Order 76: known-answer inputs for analyze_unit.py and analyze_cluster.py, built from the REAL pre-freeze
instcheck outputs (unit: d=3000 max=40; cluster: mode instcheck), one per verdict branch, then both analyzers run on
each and the verdict compared with the expected one.
Usage: known_answer.py <unit instcheck dir> <cluster instcheck out dir> <dest dir>   (prints MATCH/MISMATCH lines)"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def sub_line(path, startswith, fn):
    lines = open(path).read().split('\n')
    n = 0
    for i, ln in enumerate(lines):
        if ln.startswith(startswith):
            lines[i] = fn(ln)
            n += 1
    assert n >= 1, (path, startswith)
    open(path, 'w').write('\n'.join(lines))


def setf(ln, **kw):
    for k, v in kw.items():
        ln = re.sub(r'(?<= )%s=\S+' % k, '%s=%s' % (k, v), ln, count=1)
    return ln


def setfail(ln, text):
    return ln.split(' fail=')[0] + ' fail=' + text


def unit_cases(base, dest):
    cases = {
        'u-pass': (None, 'Confirmed'),
        'u-refute-nocap': (lambda d: sub_line(d + '/readings.txt', 'CAP label=u2 ', lambda l: setfail(
            setf(l, ok=40, valueLen=120000, storedSize=120027, memstore=2460920, storefiles=124972), 'none')),
            'Refuted (a capped arm'),
        'u-refute-early': (lambda d: sub_line(d + '/readings.txt', 'CAP label=u2 ', lambda l: setf(
            l, ok=10, valueLen=30000, storedSize=30027)), 'Refuted (appends rejected earlier'),
        'u-knob': (lambda d: sub_line(d + '/readings.txt', 'CAP label=u4 ', lambda l: setf(l, maxCellSize=0)),
                   'Not confirmed (knob'),
        'u-control': (lambda d: sub_line(d + '/readings.txt', 'CAP label=u0 ', lambda l: setf(
            l, ok=30, valueLen=90000, storedSize=90027)), 'Not confirmed (a control arm'),
        'u-othercheck': (lambda d: sub_line(d + '/readings.txt', 'CAP label=u1 ', lambda l: setfail(
            l, 'DoNotRetryIOException: Cell[r/f:q/LATEST_TIMESTAMP/Put/vlen=6000/seqid=0] with size 6027 exceeds'
               ' limit of 4096 bytes')), 'Not confirmed (another check'),
        'u-band': (lambda d: sub_line(d + '/readings.txt', 'CAP label=u0 ', lambda l: setf(l, storefiles=999999)),
                   'Not confirmed (a band failed'),
        'u-memstore': (lambda d: sub_line(d + '/readings.txt', 'CAP label=u3 ', lambda l: setf(l, memstore=2460921)),
                       'Not confirmed (a band failed'),
        'u-missing': (lambda d: sub_line(d + '/readings.txt', 'CAP label=u3 ', lambda l: 'garbled line'),
                      'Not confirmed (invalid'),
        'u-na': (lambda d: sub_line(d + '/readings.txt', 'CAP label=u5 ', lambda l: setf(l, memstore='NA')),
                 'Not confirmed (invalid'),
        'u-surefire-fail': (lambda d: sub_line(d + '/org.apache.hadoop.hbase.regionserver.TestAppendCellSizeCap.txt',
                                               'Tests run', lambda l: l.replace('Failures: 0', 'Failures: 1')),
                            'Not confirmed (invalid'),
        'u-marker-line': (lambda d: open(d + '/readings.txt', 'a').write(
            'echo: if (newCellSize > region.maxCellSize) "Cell with size 1 exceeds limit of 0 bytes in region"\n'),
            'Confirmed'),
    }
    out = []
    for name, (mut, exp) in cases.items():
        d = os.path.join(dest, name)
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(base, d)
        if mut:
            mut(d)
        r = subprocess.run([sys.executable, os.path.join(HERE, 'analyze_unit.py'), d, '--d', '3000', '--max', '40'],
                           stdout=subprocess.PIPE, universal_newlines=True).stdout
        got = [l for l in r.splitlines() if l.startswith('UNIT VERDICT: ')][0][len('UNIT VERDICT: '):]
        out.append('%s unit %-18s expect "%s" got "%s"' % ('MATCH' if got.startswith(exp) else 'MISMATCH', name,
                                                         exp, got))
    return out


def cluster_cases(base, dest):
    def client(d, step, fn):
        sub_line('%s/client-%s.log' % (d, step), 'APPEND ', fn)

    cases = {
        'c-pass': (None, 'Confirmed'),
        'c-refute-nocap': (lambda d: (client(d, 'p1-i_64k', lambda l: setfail(setf(l, ok=12, valueLen=120000),
                                                                                'none'))),
                           'Refuted (a capped table'),
        'c-refute-hfile': (lambda d: _rewrite(d + '/hfile-p2-i_site.txt', 'max = 30000', 'max = 40000'), 'Refuted (a capped table'),
        'c-refute-alter': (lambda d: client(d, 'alter-i_64k', lambda l: setfail(setf(l, ok=3, valueLen=90000),
                                                                                  'none')),
                           'Refuted (a capped table'),
        'c-early': (lambda d: client(d, 'p2-i_site', lambda l: setf(l, ok=1, valueLen=10000)),
                    'Refuted (appends rejected earlier'),
        'c-knob': (lambda d: sub_line(d + '/client-p1-i_64k.log', 'DESC ', lambda l: setf(l, value=32768)),
                   'Not confirmed (knob'),
        'c-control': (lambda d: client(d, 'p1-i_def', lambda l: setf(l, ok=5, valueLen=50000)),
                      'Not confirmed (a control table'),
        'c-othercheck': (lambda d: client(d, 'p1-i_64k', lambda l: setfail(
            l, 'org.apache.hadoop.hbase.DoNotRetryIOException: Cell[r/f:q/LATEST_TIMESTAMP/Put/vlen=70000/seqid=0]'
               ' with size 70027 exceeds limit of 65536 bytes  at org.apache.hadoop.hbase.regionserver.RSRpcServices'
               '.checkCellSizeLimit(RSRpcServices.java:977)')), 'Not confirmed (another check'),
        'c-band': (lambda d: sub_line(d + '/storefiles.txt', 'STOREFILE p1-i_off ', lambda l: setf(l, bytes=999999)),
                   'Not confirmed (a band failed'),
        'c-missing': (lambda d: os.remove(d + '/client-p2-i_off.log'), 'Not confirmed (invalid'),
        'c-na-hfile': (lambda d: open(d + '/hfile-p1-i_def.txt', 'w').write('ERROR reading file\n'),
                       'Not confirmed (invalid'),
        'c-two-files': (lambda d: sub_line(d + '/storefiles.txt', 'STOREDIR p1-i_def ', lambda l: setf(l, nfiles=2)),
                        'Not confirmed (invalid'),
        'c-leftover': (lambda d: _rewrite(d + '/leftovers.json', '"clean": true', '"clean": false'),
                       'Not confirmed (invalid'),
        'c-memstore-na': (lambda d: _rewrite(d + '/memstore.txt', 'value=', 'value=NA#'), 'Confirmed'),
    }
    out = []
    for name, (mut, exp) in cases.items():
        d = os.path.join(dest, name)
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(base, d)
        if mut:
            mut(d)
        r = subprocess.run([sys.executable, os.path.join(HERE, 'analyze_cluster.py'), d, '--mode', 'instcheck'],
                           stdout=subprocess.PIPE, universal_newlines=True).stdout
        got = [l for l in r.splitlines() if l.startswith('CLUSTER VERDICT: ')][0][len('CLUSTER VERDICT: '):]
        out.append('%s cluster %-16s expect "%s" got "%s"' % ('MATCH' if got.startswith(exp) else 'MISMATCH', name,
                                                            exp, got))
    return out


def _rewrite(path, old, new):
    s = open(path).read()
    assert old in s, (path, old)
    open(path, 'w').write(s.replace(old, new))


if __name__ == '__main__':
    res = unit_cases(sys.argv[1], sys.argv[3]) + cluster_cases(sys.argv[2], sys.argv[3])
    print('\n'.join(res))
    print('%d/%d MATCH' % (sum(r.startswith('MATCH') for r in res), len(res)))
