#!/usr/bin/env python3
"""Order 61: builds hand-made known-answer inputs for analyze_unit.py and analyze_cluster.py (one per verdict branch,
plus a malformed/echoed marker line and NA/missing samples) under <dir>, runs both scripts on them and compares the
VERDICT line with the expected one. Usage: known_answer.py <dir>   (prints one line per input and 'KA ALL OK')"""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model

H = os.path.dirname(os.path.abspath(__file__))
MiB = 1048576
BASE = 9_500_000
CBASE = 46_000_000


def unit_lines(method, L, warm, mut=None):
    """O61 lines for one arm generated from the model (heapDelta = model footprint delta + 1 KB)."""
    mo, ws = model.simulate(L, warm)
    out = ['O61 ARM method=%s limit=%d maxSizeBytesField=%d epochMs=1' % (method, L, L)]
    if warm:
        out.append('O61 WARMUP method=%s count=%d usage=%d epochMs=1' % (method, ws[0], ws[1]))
    for r in mo:
        d = dict(method=method, limit=L, wave=r['wave'], sent=r['sent'], count=r['count'], usage=r['usage'],
                 maxUsageAfterAdd=r['maxusage'], dumpCount=r['count'], first=r['first'], last=r['last'],
                 liveBytes=BASE + r['dfp'] + (1024 if r['wave'] else 0), logMsgInstances=r['count'],
                 heapDelta=r['dfp'] + (1024 if r['wave'] else 0))
        if mut:
            mut(d)
        if d is None or d.get('drop'):
            continue
        out.append('O61 SAMPLE ' + ' '.join('%s=%s' % (k, d[k]) for k in
                   ['method', 'limit', 'wave', 'sent', 'count', 'usage', 'maxUsageAfterAdd', 'dumpCount', 'first',
                    'last', 'liveBytes', 'logMsgInstances', 'heapDelta']) + ' epochMs=1')
    return out


def start(method):
    return ['O61 START method=%s pid=1 maxHeap=2051014656 gc=PS_Scavenge,PS_MarkSweep, assertions=true '
            'UseCompressedOops=true UseTLAB=true java=1.8.0_514 epochMs=1' % method]


def write(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').write('\n'.join(lines) + '\n')


def unit_case(d, name, muts=None, extra=None, vm_field=None, drop_file=None):
    muts = muts or {}
    base = os.path.join(d, 'unit', name)
    lines = start('direct')
    for L in (MiB, 16 * MiB, 256 * MiB):
        lines += unit_lines('direct', L, False, muts.get(('direct', L)))
    lines.append('O61 EDGE method=direct limit=1048576 countBefore=15 usageBefore=985245 countAfter=0 usageAfter=0 epochMs=1')
    lines += extra or []
    lines.append('O61 END method=direct epochMs=1')
    write(os.path.join(base, 'direct.txt'), lines)
    for L, tag in ((MiB, '1M'), (16 * MiB, '16M'), (256 * MiB, '256M')):
        ls = start('viaMaster') + unit_lines('viaMaster', L, True, muts.get(('viaMaster', L)))
        if vm_field and vm_field[0] == L:
            ls[1] = ls[1].replace('maxSizeBytesField=%d' % L, 'maxSizeBytesField=%d' % vm_field[1])
        ls.append('O61 END method=viaMaster limit=%d epochMs=1' % L)
        p = os.path.join(base, 'vm%s.txt' % tag)
        if drop_file != tag:
            write(p, ls)
    return [os.path.join(base, f) for f in ('direct.txt', 'vm1M.txt', 'vm16M.txt', 'vm256M.txt')]


def cluster_session(d, tag, L, mut=None, load_fail=False, no_dump=False, extra=None):
    mo, ws = model.simulate(L, True)
    p = os.path.join(d, tag, 'cluster-run.log')
    ls = ['[2026-12-08 21:00:00 MST epoch=1] session %s limit=%d waves=8 conf=x' % (tag, L),
          'O61LOAD master=pc91,16000,1 from=0 to=64 payload=1024 prefix=w perCall=true ok=64 fail=0 firstErr=none startMs=1 endMs=2',
          '[2026-12-08 21:00:01 MST epoch=1] O61C WARMUP session=%s' % tag]
    for r in mo:
        w = r['wave']
        if w >= 1:
            ok, fail = (249, 1) if (load_fail and w == 3) else (250, 0)
            ls.append('O61LOAD master=pc91,16000,1 from=%d to=%d payload=65536 prefix=- perCall=false ok=%d fail=%d '
                      'firstErr=none startMs=1 endMs=2' % ((w - 1) * 250, w * 250, ok, fail))
        s = {'live': CBASE + r['dfp'] + (20000 * w), 'inst': r['count'], 'logdir': 100000 + 280000 * w}
        if mut:
            mut(w, s)
        if s.get('drop'):
            continue
        ls.append('[2026-12-08 21:00:02 MST epoch=1] O61C SAMPLE session=%s limit=%d wave=%d sent=%d liveBytes=%s '
                  'logMsgInstances=%s logDirBytes=%d epochMs=1' % (tag, L, w, r['sent'], s['live'], s['inst'], s['logdir']))
    ls += extra or []
    if not no_dump:
        r8 = mo[8]
        ls.append('[2026-12-08 21:00:03 MST epoch=1] O61C DUMP session=%s limit=%d wave=8 dumpCount=%d first=%s last=%s '
                  'dumpBytes=999' % (tag, L, r8['count'], r8['first'], r8['last']))
    write(p, ls)


def cluster_case(d, name, special=None):
    base = os.path.join(d, 'cluster', name)
    for tag, L in (('C1M-a', MiB), ('C16M-a', 16 * MiB), ('C256M-a', 256 * MiB),
                   ('C1M-b', MiB), ('C16M-b', 16 * MiB), ('C256M-b', 256 * MiB)):
        kw = (special or {}).get(tag, {})
        cluster_session(base, tag, L, **kw)
    write(os.path.join(base, 'K0', 'cluster-run.log'),
          ['[2026-12-08 21:00:00 MST epoch=1] O61C KEY0 alive_after=no iae_lines=3 init_lines=0'])
    return base


def verdict(cmd):
    out = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True).stdout
    v = [l for l in out.splitlines() if l.startswith('VERDICT ')]
    return (v[-1][8:] if v else 'NO VERDICT'), out


def main(d):
    allok = True
    U = [sys.executable, os.path.join(H, 'analyze_unit.py')]
    C = [sys.executable, os.path.join(H, 'analyze_cluster.py')]

    def grow_count(dd):
        if dd['wave'] >= 2:
            dd['count'] += 10 * dd['wave']; dd['usage'] += 657000 * dd['wave']; dd['dumpCount'] = dd['count']

    def grow_heap(dd):
        if dd['wave'] >= 1:
            dd['heapDelta'] += 2 * MiB * dd['wave']; dd['liveBytes'] += 2 * MiB * dd['wave']

    def flat_ctl(dd):
        if dd['wave'] >= 1:
            dd['count'] = 255; dd['logMsgInstances'] = 255; dd['heapDelta'] = 16740240; dd['dumpCount'] = 255

    def na(dd):
        if dd['wave'] == 4:
            dd['liveBytes'] = -1; dd['logMsgInstances'] = -1

    def drop5(dd):
        if dd['wave'] == 5:
            dd['drop'] = True

    def scale2(dd):
        if dd['wave'] >= 1:
            dd['heapDelta'] = 2 * dd['heapDelta']; dd['liveBytes'] = BASE + dd['heapDelta']
    echo = ['O61 SAMPLE method=direct limit=1048576 wave=3 count=999 (echoed source line, malformed)',
            'some log text O61 SAMPLE method=direct limit=1048576 wave=3 sent=750 count=999']
    ucases = [
        ('pass', {}, {}, 'Confirmed - caps'),
        ('malformed-echo', {}, {'extra': echo}, 'Confirmed - caps'),
        ('refute-count-16M', {('direct', 16 * MiB): grow_count}, {}, 'Refuted'),
        ('refute-heap-1M', {('direct', MiB): grow_heap}, {}, 'Refuted'),
        ('control-flat', {('direct', 256 * MiB): flat_ctl}, {}, 'Not confirmed'),
        ('wiring', {}, {'vm_field': (16 * MiB, MiB)}, 'Not confirmed'),
        ('na-heap', {('viaMaster', MiB): na}, {}, 'Not confirmed'),
        ('missing-sample', {('direct', 16 * MiB): drop5}, {}, 'Not confirmed'),
        ('missing-file', {}, {'drop_file': '256M'}, 'Not confirmed'),
        ('scale-2x', {('direct', 16 * MiB): scale2}, {}, 'Partial'),
    ]
    for name, muts, kw, exp in ucases:
        files = unit_case(d, name, muts, **kw)
        v, out = verdict(U + files)
        open(os.path.join(d, 'unit', name, 'analysis.txt'), 'w').write(out)
        ok = v == exp; allok &= ok
        print('KA unit %-18s expected %-16s actual %-16s %s' % (name, exp, v, 'OK' if ok else 'MISMATCH'))

    def c_grow_inst(w, s):
        if w >= 2:
            s['inst'] += 5 * w; s['live'] += 5 * w * 65648

    def c_grow_heap(w, s):
        if w >= 1:
            s['live'] += int(1.5 * MiB) * w

    def c_flat_ctl(w, s):
        if w >= 1:
            s['inst'] = 255; s['live'] = CBASE + 16667536

    def c_na(w, s):
        if w == 6:
            s['live'] = 'NA'; s['inst'] = 'NA'

    def c_scale(w, s):
        if w >= 1:
            s['live'] = CBASE + 2 * 16667536
    cecho = ['[2026-12-08 21:00:02 MST epoch=1] log line echo: O61C SAMPLE session=C1M-a wave=3 logMsgInstances=999',
             'grep output O61LOAD ok=1 fail=999']
    ccases = [
        ('pass', {}, 'Confirmed - caps'),
        ('malformed-echo', {'C1M-a': {'extra': cecho}}, 'Confirmed - caps'),
        ('refute-count-1M', {'C1M-b': {'mut': c_grow_inst}}, 'Refuted'),
        ('refute-heap-16M', {'C16M-a': {'mut': c_grow_heap}}, 'Refuted'),
        ('control-flat', {'C256M-b': {'mut': c_flat_ctl}}, 'Not confirmed'),
        ('driver-fail', {'C16M-b': {'load_fail': True}}, 'Not confirmed'),
        ('na-heap', {'C1M-a': {'mut': c_na}}, 'Not confirmed'),
        ('missing-dump', {'C256M-a': {'no_dump': True}}, 'Not confirmed'),
        ('scale-2x-16M', {'C16M-a': {'mut': c_scale}}, 'Partial'),
    ]
    for name, sp, exp in ccases:
        base = cluster_case(d, name, sp)
        v, out = verdict(C + [base])
        open(os.path.join(base, 'analysis.txt'), 'w').write(out)
        ok = v == exp; allok &= ok
        print('KA cluster %-16s expected %-16s actual %-16s %s' % (name, exp, v, 'OK' if ok else 'MISMATCH'))
    print('KA ALL OK' if allok else 'KA MISMATCH')
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
