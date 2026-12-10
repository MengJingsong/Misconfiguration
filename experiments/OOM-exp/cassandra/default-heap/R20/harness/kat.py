#!/usr/bin/env python3
"""A17 R20 (new, 2026-12-10): known-answer fixtures for verdict.py (and, through it, stw.py), incl. malformed / NA input.
Builds synthetic run dirs in a temp dir, runs verdict.py run / category, compares with the expected endpoint and fields.
Usage: kat.py  (exit 1 on any mismatch)"""
import datetime as dt, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TZ = dt.timezone(dt.timedelta(hours=-7))
B = 1800000000.0   # base epoch s (load start = B)


def iso(t):
    return dt.datetime.fromtimestamp(t, TZ).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + '-0700'


GOOD_FLAGS = '-XX:MaxHeapSize=33285996544 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC\n'
OLD_FLAGS = '-XX:MaxHeapSize=16642998272 -XX:MaxDirectMemorySize=16642998272 -XX:+UseG1GC\n'


def gclog(pauses):
    """pauses: list of (start offset s, dur s, kind)"""
    L = []
    for i, (o, d, k) in enumerate(pauses):
        L.append('[%s][%.3fs][1][2][info ] GC(%d) Pause %s (G1 Evacuation Pause) 31000M->30900M(31744M) %.3fms' % (
            iso(B + o), 100 + o, i, k, d * 1000))
    return '\n'.join(L) + '\n'


def mk(root, name, *, arm='H', k1=3, k2=3, flags=GOOD_FLAGS, trig1=150.0, trig2=450.0, oom=None, banner=None,
       gone=None, alive_end=None, end=None, gc=None, trig_extra='', no_load=False, drv_extra=''):
    R = os.path.join(root, name); os.makedirs(R)
    d = ['%s run %s build=base heap=default arm=%s N=23 k=%d trig=gc hold_after=600 len=default tmax=600 k2=%d trig2=sat:128 diag=1'
         % (iso(B - 80), name, arm, k1, k2),
         '%s baseline done; client start' % iso(B - 1)]
    if oom is not None: d.append('%s OOM line seen in stdout' % iso(B + oom))
    if alive_end is not None: d.append('%s client ended; daemon alive (hold end) ' % iso(B + alive_end))
    if gone is not None: d.append('%s daemon gone while client running' % iso(B + gone))
    d.append(drv_extra) if drv_extra else None
    if end is not None: d.append('%s END %s' % (iso(B + (gone or alive_end or 900) + 5), end))
    open(os.path.join(R, 'driver.txt'), 'w').write('\n'.join(x for x in d if x) + '\n')
    open(os.path.join(R, 'vm-flags.txt'), 'w').write(flags)
    t = []
    if not no_load: t.append('load_start %d (last of 23 load connections sent its first request)' % (B * 1000))
    if trig1 is not None and k1: t.append('t_trig %d (+%.1f s after load start) rule gc k=3' % ((B + trig1) * 1000, trig1))
    if trig2 is not None and k2: t.append('t_trig2 %d (+%.1f s after load start) rule sat k2=3' % ((B + trig2) * 1000, trig2))
    if trig_extra: t.append(trig_extra)
    open(os.path.join(R, 'trigger.txt'), 'w').write('\n'.join(t) + '\n')
    s = []
    if banner: s += [banner, 'Dumping heap to /x.hprof ...', '# ' + banner, '#   Executing /bin/sh -c "kill -9 1"...']
    open(os.path.join(R, 'stdout.txt'), 'w').write('\n'.join(s) + '\n')
    open(os.path.join(R, 'gc.log'), 'w').write(gc if gc is not None else gclog([(o, 0.05, 'Young (Normal)') for o in range(0, 600, 10)]))
    return R


HEAP = 'java.lang.OutOfMemoryError: Java heap space'
VML = 'java.lang.OutOfMemoryError: Requested array size exceeds VM limit'
DIR = 'java.lang.OutOfMemoryError: Cannot reserve 33554432 bytes of direct buffer memory (allocated: 1, limit: 2)'
THRASH = gclog([(o, 0.95, 'Full') for o in range(100, 400)])   # one 0.95-s Full GC every second from +100 s


def main():
    root = tempfile.mkdtemp(prefix='a17r20-kat-')
    cases = [  # name, kwargs, expected {field: value}
        ('T_oom_wave2', dict(oom=457.6, banner=HEAP, gone=600, end='daemon-exit oom:' + HEAP),
         dict(endpoint='heap_OOM', wave='wave2', t_oom_minus_trig2=7.6, t_oom_minus_trig1=307.6)),
        ('T_oom_wave1', dict(oom=189.1, banner=HEAP, gone=300, end='daemon-exit oom:' + HEAP, trig2=None),
         dict(endpoint='heap_OOM', wave='wave1', t_oom_minus_trig1=39.1, t_trig2=None)),
        ('T_oom_pretrig', dict(oom=120.0, banner=HEAP, gone=250, end='daemon-exit oom:' + HEAP, trig1=None, trig2=None),
         dict(endpoint='heap_OOM', wave='pre-trigger')),
        ('T_service_loss', dict(alive_end=750, end='hold ', gc=THRASH), dict(endpoint='service_loss', stw_max_60s_pct=95)),
        ('T_alive_none', dict(alive_end=750, end='hold '), dict(endpoint='none')),
        ('T_vmlimit', dict(oom=200, banner=VML, gone=260, end='daemon-exit oom:' + VML),
         dict(endpoint='OOM_vmlimit', vm_limit_seen=True)),
        ('T_direct', dict(oom=200, banner=DIR, gone=260, end='daemon-exit oom:' + DIR), dict(endpoint='OOM_other')),
        ('T_dead_nobanner', dict(gone=300, end='daemon-exit'), dict(endpoint='dead_other')),
        ('T_budget_flags', dict(flags=OLD_FLAGS, alive_end=750, end='hold '), dict(endpoint='INVALID')),
        ('T_end_invalid', dict(end='INVALID budget'), dict(endpoint='INVALID')),
        ('T_no_end', dict(alive_end=750), dict(endpoint='INVALID')),
        ('T_presend_err', dict(alive_end=750, end='hold ', trig_extra='trig2-0 presend_error 1 [Errno_32]'), dict(endpoint='INVALID')),
        ('T_trig_not_sent', dict(alive_end=750, end='hold ', trig1=None, trig2=None,
                                 trig_extra='# trigger not sent: load connections ended at 1'), dict(endpoint='INVALID')),
        ('T_heap_banner_alive', dict(oom=300, banner=HEAP, alive_end=750, end='hold oom:' + HEAP), dict(endpoint='INVALID')),
        ('T_malformed_gc_NA', dict(alive_end=750, end='hold ', gc='garbage\n[NA][NA] GC(x) Pause Full NA\n\x00\x01\n'),
         dict(endpoint='none', stw_max_60s_pct=0)),
        ('T_no_loadstart', dict(alive_end=750, end='hold ', no_load=True), dict(endpoint='INVALID')),
        ('C_alive', dict(arm='C', alive_end=750, end='hold '), dict(endpoint='none', arm='C')),
    ]
    ok = 0; n = 0; lines = []
    for name, kw, exp in cases:
        R = mk(root, name, **kw)
        got = json.loads(subprocess.run([sys.executable, '-I', os.path.join(HERE, 'verdict.py'), 'run', R],
                                        stdout=subprocess.PIPE, universal_newlines=True).stdout or '{}')
        good = all(got.get(k) == v for k, v in exp.items())
        n += 1; ok += good
        lines.append('%-4s %-20s expected %s | got %s' % ('ok' if good else 'FAIL', name, exp,
                                                         {k: got.get(k) for k in list(exp) + ['reason']}))
    # category fixtures: build runs dirs by copying fixture kinds
    def series(name, kinds):
        D = os.path.join(root, 'S-' + name); os.makedirs(D)
        spec = {'oom': dict(oom=457.6, banner=HEAP, gone=600, end='daemon-exit oom:' + HEAP),
                'none': dict(alive_end=750, end='hold '), 'sl': dict(alive_end=750, end='hold ', gc=THRASH),
                'inv': dict(end='INVALID budget'), 'vml': dict(oom=200, banner=VML, gone=260, end='daemon-exit oom:' + VML)}
        for rid, k in zip(('D-T-1', 'D-T-2', 'D-T-3', 'D-C-1'), kinds):
            if k: mk(D, rid, **spec[k])
        return D
    cats = [('yes', ['oom', 'oom', 'oom', 'none'], 'yes', '3/3'),
            ('survives', ['none', 'none', 'none', 'none'], 'no – survives', '0/3'),
            ('sl', ['sl', 'none', 'sl', 'none'], 'no – service loss only', '0/3'),
            ('mixed', ['oom', 'none', 'oom', 'none'], 'mixed / conditional', '2/3'),
            ('dc_oom', ['oom', 'oom', 'oom', 'oom'], 'mixed / conditional', '3/3'),
            ('vml', ['vml', 'none', 'none', 'none'], 'mixed / conditional', '0/3'),
            ('no_dc', ['oom', 'oom', 'oom', None], 'incomplete', '3/3'),
            ('inv_dt', ['oom', 'inv', 'oom', 'none'], 'incomplete', '2/2')]
    for name, kinds, cat, frac in cats:
        D = series(name, kinds)
        got = json.loads(subprocess.run([sys.executable, '-I', os.path.join(HERE, 'verdict.py'), 'category', D],
                                        stdout=subprocess.PIPE, universal_newlines=True).stdout or '{}')
        good = got.get('category') == cat and got.get('dt_heap_oom') == frac
        n += 1; ok += good
        lines.append('%-4s category %-9s expected %s %s | got %s %s' % ('ok' if good else 'FAIL', name, cat, frac,
                                                                     got.get('category'), got.get('dt_heap_oom')))
    print('\n'.join(lines))
    print('KAT %d/%d' % (ok, n))
    return 0 if ok == n else 1


if __name__ == '__main__':
    sys.exit(main())
