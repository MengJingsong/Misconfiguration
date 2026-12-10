#!/usr/bin/env python3
"""Order 85: known-answer tests of analyze_unit.py and analyze_cluster.py (before the freeze).
Builds variants under known-answer/ from the real pre-freeze instcheck outputs (unit uinst; cluster IC, IC2) and checks the
verdict line of each. Usage: known_answer.py  (run from the harness folder). Prints one line per case and a total."""
import json, os, re, shutil, subprocess, sys

H = os.path.dirname(os.path.abspath(__file__))
KA = os.path.join(H, 'known-answer')
real = open(os.path.join(KA, 'unit', 'real-instcheck.txt')).read().splitlines()
res = [l for l in real if l.startswith('GMC-RESULT')][0]
log = [l for l in real if l.startswith('GMC-LOG')][0]


def unit_line(arm, frac, **ch):
    hm = 2863661056
    lim = int(hm * frac)
    d = dict(re.findall(r'(\w+)=(\S+)', res))
    d.update(frac='%.2f' % frac, limit=str(lim), lowMark=str(int(lim * 0.95)), maxHeap=str(lim + 2460680),
             maxData=str(lim + 392597))
    d.update({k: str(v) for k, v in ch.items()})
    return 'GMC-RESULT %s ' % arm + ' '.join('%s=%s' % kv for kv in d.items())


def unit_log(arm, **ch):
    d = dict(re.findall(r'(\w+)=(\S+)', log))
    d.update({k: str(v) for k, v in ch.items()})
    return 'GMC-LOG %s ' % arm + ' '.join('%s=%s' % kv for kv in d.items())


def good_unit(extra=None, drop=None):
    L = []
    for a, f in (('u01', .1), ('u02', .2), ('u03', .3)):
        if a == drop:
            continue
        L += [(extra or {}).get(a, unit_line(a, f)), unit_log(a)]
    L += [unit_line('uctl', .2, delay=0, blockedMs=0), unit_log('uctl', blocking=0, unblocking=0)]
    return L


UCASES = [
    ('u_real_instcheck', [res, log, unit_line('uctl', .2, delay=0), unit_log('uctl')], ['uinst'], 'Confirmed — caps'),
    ('u_pass', good_unit(), ['u01', 'u02', 'u03'], 'Confirmed — caps'),
    ('u_over_bound', good_unit({'u02': unit_line('u02', .2, maxHeap=int(2863661056 * .2) + 9 * 1035200)}),
     ['u01', 'u02', 'u03'], 'Refuted — does not cap'),
    ('u_never_reached', good_unit({'u03': unit_line('u03', .3, maxHeap=int(2863661056 * .3 * .5), blockedMs=0)}),
     ['u01', 'u02', 'u03'], 'Not confirmed'),
    ('u_error_line', good_unit() + ['GMC-ERROR u01 java.lang.OutOfMemoryError: Java heap space'],
     ['u01', 'u02', 'u03'], 'Not confirmed'),
    ('u_missing_arm', good_unit(drop='u02'), ['u01', 'u02', 'u03'], 'Not confirmed'),
    ('u_na_field', good_unit({'u01': unit_line('u01', .1, maxHeap='NA')}), ['u01', 'u02', 'u03'], 'Not confirmed'),
    ('u_toobusy', good_unit({'u01': unit_line('u01', .1, tooBusy=3)}), ['u01', 'u02', 'u03'], 'Not confirmed'),
    ('u_wrong_limit', good_unit({'u01': unit_line('u01', .1, limit=int(2863661056 * .4))}), ['u01', 'u02', 'u03'],
     'Not confirmed'),
]


def run(cmd):
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    m = [l for l in out.splitlines() if 'VERDICT' in l]
    return (m[-1].split(' ', 1)[1].split(' | ')[0] if m else 'NO VERDICT'), out


ok = 0
n = 0
for name, lines, st, want in UCASES:
    p = os.path.join(KA, 'unit', name + '.txt')
    with open(p, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    got, _ = run([sys.executable, os.path.join(H, 'analyze_unit.py'), p] + st + ['--control', 'uctl'])
    n += 1; ok += got == want
    print('%-4s unit %-22s expected %-24s got %s' % ('OK' if got == want else 'BAD', name, want, got))

C = os.path.join(KA, 'cluster')


def variant(name, src='IC2', edit=None):
    d = os.path.join(C, name)
    if os.path.exists(d):
        shutil.rmtree(d)
    shutil.copytree(os.path.join(C, src), d)
    if edit:
        edit(d)
    return name


def sub(d, fn, a, b):
    p = os.path.join(d, fn)
    s = open(p).read()
    open(p, 'w').write(s.replace(a, b))


def m1_scale(d, f):
    p = os.path.join(d, 'm1-poll.tsv')
    L = open(p).read().splitlines()
    out = [L[0]]
    for l in L[1:]:
        x = l.split('\t')
        x[1] = str(int(int(x[1]) * f))
        out.append('\t'.join(x))
    open(p, 'w').write('\n'.join(out) + '\n')


def m1_na(d):
    p = os.path.join(d, 'm1-poll.tsv')
    L = open(p).read().splitlines()
    open(p, 'w').write('\n'.join([L[0]] + ['%s\tNA\tNA\tNA\tNA\tNA' % l.split('\t')[0] for l in L[1:]]) + '\n')


variant('ctl_ok', edit=lambda d: open(os.path.join(d, 'spec.txt'), 'w').write('ctl_ok default 0 100000 8\n'))
CCASES = [
    ('c_real_ic2', ['IC2'], 'Confirmed — caps'),
    ('c_real_ic_old_oom_grep', ['IC'], 'Not confirmed'),
    ('c_over_cap', [variant('over', edit=lambda d: m1_scale(d, 1.2))], 'Refuted — does not cap'),
    ('c_chunks_high', [variant('chhigh', edit=lambda d: sub(d, 'heap-b.json', '"instances": 294', '"instances": 400'))],
     'Refuted — does not cap'),
    ('c_chunks_low', [variant('chlow', edit=lambda d: sub(d, 'heap-b.json', '"instances": 294', '"instances": 200'))],
     'Partial'),
    ('c_b_not_in_plateau', [variant('bout', edit=lambda d: sub(d, 'b-meta.txt', 'unblocking_after=0', 'unblocking_after=8'))],
     'Partial'),
    ('c_heapb_error', [variant('berr', edit=lambda d: open(os.path.join(d, 'heap-b.json'), 'w').write('jcmd failed\n'))],
     'Partial'),
    ('c_m1_all_na', [variant('m1na', edit=m1_na)], 'Not confirmed'),
    ('c_never_reached', [variant('low', edit=lambda d: (m1_scale(d, 0.5), sub(d, 'counts.txt', 'blocking=8', 'blocking=0')))],
     'Not confirmed'),
    ('c_toomanywals', [variant('wals', edit=lambda d: sub(d, 'counts.txt', 'toomanywals=0', 'toomanywals=2'))],
     'Not confirmed'),
    ('c_pe_unfinished', [variant('peun', edit=lambda d: sub(d, 'counts.txt', 'pe_finished_clients=8', 'pe_finished_clients=6'))],
     'Not confirmed'),
]
for name, st, want in CCASES:
    got, _ = run([sys.executable, os.path.join(H, 'analyze_cluster.py'), C] + st + ['--control', 'ctl_ok'])
    n += 1; ok += got == want
    print('%-4s cluster %-22s expected %-24s got %s' % ('OK' if got == want else 'BAD', name, want, got))
print('known-answer %d/%d as expected' % (ok, n))
