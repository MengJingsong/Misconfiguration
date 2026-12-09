#!/usr/bin/env python3
"""Known-answer inputs for analyze_cluster.py (order 60).
Usage: known_answer_cluster.py <real-instcheck-dir> <out-dir> <analyze_cluster.py>
Each case copies the real pre-freeze instcheck arms (IC1 unset/50, IC2 32 MiB/100, IC3 1 GiB/100) and mutates one
reading; every sender.log also gets an echoed, non-FLOOD line with wrong numbers that must be ignored."""
import json, os, shutil, subprocess, sys

LM = 'org.apache.hadoop.hbase.monitoring.MemoryBoundedLogMessageBuffer$LogMessage'


def jload(p):
    return json.load(open(p))


def jsave(p, j):
    json.dump(j, open(p, 'w'))


def set_held(d, lm=None, total_add=None, b_add=None):
    p = os.path.join(d, 'live-held.json')
    j = jload(p)
    if lm is not None:
        j['classes'][LM]['instances'] = lm
    if total_add is not None:
        j['live_bytes'] = jload(os.path.join(d, 'live-base.json'))['live_bytes'] + total_add
    if b_add is not None:
        j['classes']['[B']['bytes'] = jload(os.path.join(d, 'live-base.json'))['classes']['[B']['bytes'] + b_add
    jsave(p, j)


def set_kv(path, **kw):
    lines = open(path).read().splitlines()
    out = []
    for l in lines:
        k = l.split('=', 1)[0]
        out.append('%s=%s' % (k, kw[k]) if k in kw else l)
    open(path, 'w').write('\n'.join(out) + '\n')


def mutations():
    yield 'pass', lambda r: None, 'Confirmed'
    yield 'overshoot', lambda r: (set_held(os.path.join(r, 'IC2'), lm=40),
                                  set_kv(os.path.join(r, 'IC2', 'dump-summary.txt'), fake_headers=40, index_lines=40,
                                         min_index=60)), 'Refuted'
    yield 'key-not-applied', lambda r: (set_held(os.path.join(r, 'IC2'), lm=101, total_add=100260640, b_add=100119568),
                                        set_kv(os.path.join(r, 'IC2', 'dump-summary.txt'), fake_headers=100,
                                               warmup_headers=1, index_lines=100, min_index=0)), 'Refuted'
    yield 'heap-over-cap', lambda r: set_held(os.path.join(r, 'IC1'), total_add=1048576 + 9 * 1048576), 'Refuted'
    yield 'missing-held', lambda r: os.remove(os.path.join(r, 'IC2', 'live-held.json')), 'Not confirmed'
    yield 'malformed-held', lambda r: open(os.path.join(r, 'IC3', 'live-held.json'), 'w').write(
        'Traceback (most recent call last):\n  RuntimeError: jcmd failed\n'), 'Not confirmed'
    yield 'sender-errors', lambda r: open(os.path.join(r, 'IC2', 'sender.log'), 'a').write(
        'ERROR i=5 x\nFLOOD sent=99 errors=1 start=1 end=2\n'), 'Not confirmed'
    yield 'control-flat', lambda r: set_held(os.path.join(r, 'IC3'), total_add=0, b_add=0), 'Not confirmed'
    yield 'fifo-off', lambda r: set_kv(os.path.join(r, 'IC2', 'dump-summary.txt'), min_index=66, contiguous='no'), 'Partial'


def main(src, out, analyzer):
    ok = True
    for name, mut, want in mutations():
        d = os.path.join(out, name)
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(src, d, ignore=shutil.ignore_patterns('*.txt.orig-grep', '*.fixed', 'analyze_*'))
        for a in ('IC1', 'IC2', 'IC3'):
            with open(os.path.join(d, a, 'sender.log'), 'a') as f:
                f.write('echo: FLOOD sent=7 errors=0 (echoed, must be ignored)\n')
        mut(d)
        r = subprocess.run([sys.executable, analyzer, d], capture_output=True, text=True)
        got = [l for l in r.stdout.splitlines() if l.startswith('VERDICT ')]
        got = got[-1][8:] if got else 'NONE'
        print('%-16s expected=%-14s actual=%-14s %s' % (name, want, got, 'OK' if got == want else 'MISMATCH'))
        ok &= got == want
    print('KA-CLUSTER ' + ('ALL OK' if ok else 'MISMATCH'))


if __name__ == '__main__':
    main(*sys.argv[1:4])
