#!/usr/bin/env python3
"""Order 79: build known-answer inputs from the REAL pre-freeze instcheck outputs, run both analyzers on each and
compare the verdict with the expected one. Usage: known_answer.py <workdir>
  unit source:    <workdir>/run1/prefreeze/unit/{readings.txt,hmm-lines.txt}
  cluster source: <workdir>/run1/prefreeze/cluster/{S-F10-X0.60,S-F10-X0.62,R-F30,R-F10}
Writes <workdir>/harness/known-answer/<case>/ and prints '<case> expected=<v> actual=<v> MATCH|MISMATCH'."""
import os, re, shutil, subprocess, sys, json

W = sys.argv[1]
KA = os.path.join(W, 'harness', 'known-answer')
PU = os.path.join(W, 'run1', 'prefreeze', 'unit')
PC = os.path.join(W, 'run1', 'prefreeze', 'cluster')
AU = os.path.join(W, 'harness', 'analyze_unit.py')
AC = os.path.join(W, 'harness', 'analyze_cluster.py')
shutil.rmtree(KA, ignore_errors=True)
os.makedirs(KA)
results = []


def verdict(script, d):
    out = subprocess.run([sys.executable, script, d], stdout=subprocess.PIPE, universal_newlines=True).stdout
    v = [l for l in out.splitlines() if l.startswith('VERDICT:')]
    return v[-1].split(':', 1)[1].strip().split(' (')[0].replace(' - ', ' — ') if v else 'NONE'


def edit(path, fn):
    s = open(path).read()
    open(path, 'w').write(fn(s))


# ---------------- unit
def ucase(name, fn_r=None, fn_h=None, expect=''):
    d = os.path.join(KA, name)
    os.makedirs(d)
    shutil.copy(os.path.join(PU, 'readings.txt'), d)
    shutil.copy(os.path.join(PU, 'hmm-lines.txt'), d)
    if fn_r:
        edit(os.path.join(d, 'readings.txt'), fn_r)
    if fn_h:
        edit(os.path.join(d, 'hmm-lines.txt'), fn_h)
    results.append((name, expect, verdict(AU, d)))


def sub1(pat, rep):
    return lambda s: re.sub(pat, rep, s, count=1, flags=re.M)


ucase('u-pass', expect='Confirmed — caps')
ucase('u-refute-startup-over', sub1(r'^(O79-A key=\S+ F=20 X=0\.55 xPct=55 sum=105 result=)THROW msg=.*$', r'\1OK msg=-'),
      expect='Refuted')
ucase('u-refute-startup-in', sub1(r'^(O79-A key=\S+ F=30 X=0\.4 xPct=40 sum=100 result=)OK msg=-$',
                                  r'\1THROW msg=Current heap configuration for MemStore and BlockCache exceeds the allowed heap usage. hbase.regionserver.global.memstore.size.max.range'),
      expect='Refuted')
ucase('u-refute-runtime-over', sub1(r'^(O79-B key=\S+ F=40 Y=0\.35 sum=105 bcMax=)0\.3000( .* calls=2 applied=)0$',
                                    r'\g<1>0.3500\g<2>2'), expect='Refuted')
ucase('u-knob-not-landed', lambda s: s.replace(' F=30 ', ' F=20 '), expect='Not confirmed')
ucase('u-missing-line', sub1(r'^O79-B key=\S+ F=10 Y=0\.40 .*\n', ''), expect='Not confirmed')
ucase('u-malformed', sub1(r'^(O79-A key=\S+ F=0 X=0\.5 xPct=50) sum=.*$', r'\1 sum='), expect='Not confirmed')
ucase('u-tuner-no-calls', lambda s: re.sub(r'(O79-B key=0 F=0 Y=\S+ .*) calls=2 applied=2', r'\1 calls=0 applied=0', s),
      expect='Not confirmed')
ucase('u-log-mismatch', fn_h=sub1(r'^.*from HeapMemoryTuner exceeds.*\n', ''), expect='Not confirmed')
ucase('u-missing-file', expect='Not confirmed')
os.remove(os.path.join(KA, 'u-missing-file', 'hmm-lines.txt'))
results[-1] = ('u-missing-file', 'Not confirmed', verdict(AU, os.path.join(KA, 'u-missing-file')))

# ---------------- cluster: a full phase dir synthesized from the real instcheck boots/cases
S_BOOTS = [(0, '0.70', '0.72'), (10, '0.60', '0.62'), (20, '0.50', '0.52'), (30, '0.40', '0.42')]
FILES = ['marks.txt', 'cap.json', 'heap-mxbean.json', 'rs-window.log', 'poll.tsv', 'heap-pre.json', 'heap-post.json',
         'pe-read.out']


def build(d):
    os.makedirs(d)
    for f, xb, xo in S_BOOTS:
        for x, src in ((xb, 'S-F10-X0.60'), (xo, 'S-F10-X0.62')):
            t = os.path.join(d, 'S-F%d-X%s' % (f, x))
            os.makedirs(t)
            for fn in ('state.txt', 'key-lines.txt', 'heap-mxbean.json'):
                if os.path.exists(os.path.join(PC, src, fn)):
                    shutil.copy(os.path.join(PC, src, fn), t)
            edit(os.path.join(t, 'key-lines.txt'), lambda s, f=f: s.replace('At least 0.10 ', 'At least %.2f ' % (f / 100.0)))
    for c, src in (('F0', 'R-F10'), ('F10', 'R-F10'), ('F20', 'R-F10'), ('F30', 'R-F30'), ('ctl1', 'R-F10'),
                   ('base', 'R-F30')):
        t = os.path.join(d, 'R-' + c)
        os.makedirs(t)
        for fn in FILES:
            shutil.copy(os.path.join(PC, src, fn), t)
    # base: tuning off -> no exceeds lines, tuneOn=false
    edit(os.path.join(d, 'R-base', 'rs-window.log'),
         lambda s: re.sub(r'.*from HeapMemoryTuner exceeds.*\n', '', s).replace('tuneOn=true', 'tuneOn=false'))
    # ctl1: capacity 0.40 -> scale cap, Setting bytes, poll blockCacheSize and post heap by 0.8
    t = os.path.join(d, 'R-ctl1')
    cj = json.load(open(os.path.join(t, 'cap.json')))
    cj['blockCacheFreeSize'] = 858993472 - cj['blockCacheSize']
    json.dump(cj, open(os.path.join(t, 'cap.json'), 'w'))
    edit(os.path.join(t, 'rs-window.log'), lambda s: s.replace('heap size to 1073741824 ', 'heap size to 858993472 '))

    def scale_poll(s):
        ls = s.split('\n')
        out = [ls[0]]
        for l in ls[1:]:
            p = l.split('\t')
            if len(p) > 1 and p[1] != 'NA':
                p[1] = str(int(int(p[1]) * 0.8))
            out.append('\t'.join(p))
        return '\n'.join(out)
    edit(os.path.join(t, 'poll.tsv'), scale_poll)
    hp = json.load(open(os.path.join(t, 'heap-pre.json')))
    hq = json.load(open(os.path.join(t, 'heap-post.json')))
    hq['live_bytes'] = hp['live_bytes'] + int((hq['live_bytes'] - hp['live_bytes']) * 0.8)
    json.dump(hq, open(os.path.join(t, 'heap-post.json'), 'w'))


def ccase(name, fn=None, expect=''):
    d = os.path.join(KA, name)
    build(d)
    if fn:
        fn(d)
    results.append((name, expect, verdict(AC, d)))


def f_over_starts(d):
    t = os.path.join(d, 'S-F20-X0.52')
    open(os.path.join(t, 'state.txt'), 'w').write('alive90=yes exit_epoch=none\n')
    shutil.copy(os.path.join(PC, 'S-F10-X0.60', 'key-lines.txt'), t)


def f_boundary_refused(d):
    t = os.path.join(d, 'S-F30-X0.40')
    open(os.path.join(t, 'state.txt'), 'w').write('alive90=no exit_epoch=1\n')
    shutil.copy(os.path.join(PC, 'S-F10-X0.62', 'key-lines.txt'), t)


def f_f30_binds_not(d):
    t = os.path.join(d, 'R-F30')
    cj = json.load(open(os.path.join(t, 'cap.json')))
    cj['blockCacheFreeSize'] = 1073741824 - cj['blockCacheSize']
    json.dump(cj, open(os.path.join(t, 'cap.json'), 'w'))


def f_base_no_evict(d):
    t = os.path.join(d, 'R-base')
    edit(os.path.join(t, 'poll.tsv'), lambda s: '\n'.join(
        [s.split('\n')[0]] + ['\t'.join(l.split('\t')[:3] + ['0'] + l.split('\t')[4:]) for l in s.split('\n')[1:] if l]))


def f_alarm(d):
    p = os.path.join(d, 'R-F20', 'rs-window.log')
    open(p, 'a').write('2026-12-10T00:00:00,000 WARN  [chore] regionserver.HeapMemoryManager: heapOccupancyPercent 0.97 is above heap occupancy alarm watermark (0.95)\n')


def f_missing(d):
    os.remove(os.path.join(d, 'R-ctl1', 'cap.json'))


def f_all_na(d):
    p = os.path.join(d, 'R-F0', 'poll.tsv')
    ls = open(p).read().split('\n')
    open(p, 'w').write('\n'.join([ls[0]] + ['\t'.join([l.split('\t')[0]] + ['NA'] * 4) for l in ls[1:] if l]))


def f_malformed(d):
    open(os.path.join(d, 'R-F10', 'heap-post.json'), 'w').write('{"pid": 1, "live_by')


def f_heap_out(d):
    p = os.path.join(d, 'R-F30', 'heap-post.json')
    hq = json.load(open(p))
    hq['live_bytes'] += 200 * 1024 * 1024
    json.dump(hq, open(p, 'w'))


ccase('c-pass', expect='Confirmed — caps')
ccase('c-refute-over-starts', f_over_starts, 'Refuted')
ccase('c-refute-boundary-refused', f_boundary_refused, 'Refuted')
ccase('c-refute-f30-capacity', f_f30_binds_not, 'Refuted')
ccase('c-base-no-evictions', f_base_no_evict, 'Not confirmed')
ccase('c-alarm', f_alarm, 'Not confirmed')
ccase('c-missing-cap', f_missing, 'Not confirmed')
ccase('c-poll-all-na', f_all_na, 'Not confirmed')
ccase('c-malformed-heap', f_malformed, 'Not confirmed')
ccase('c-heap-out-of-band', f_heap_out, 'Not confirmed')

n = 0
for name, exp, act in results:
    ok = exp == act
    n += ok
    print('%s expected=%s actual=%s %s' % (name, exp, act, 'MATCH' if ok else 'MISMATCH'))
print('%d/%d MATCH' % (n, len(results)))
