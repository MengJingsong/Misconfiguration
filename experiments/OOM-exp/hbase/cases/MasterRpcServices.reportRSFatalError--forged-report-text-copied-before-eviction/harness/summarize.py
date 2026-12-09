#!/usr/bin/env python3
"""hbase:B2: one JSON line per run folder (readings for §3). Usage: summarize.py <run dir> [...]"""
import glob
import json
import os
import re
import sys


def rd(p):
    try:
        return open(p, errors='replace').read()
    except OSError:
        return ''


def one(R):
    o = {'run': os.path.basename(R)}
    log = rd(os.path.join(R, 'run.log'))
    m = re.search(r'ARM=(\S+) HEAP=(\S+) BUILD=(\S+)', log)
    if m:
        o['arm'], o['heap'], o['build'] = m.groups()
    m = re.search(r'T_GO=(\d+)', log)
    tgo = int(m.group(1)) if m else None
    vf = rd(os.path.join(R, 'master-vmflags.txt'))
    m = re.search(r'MaxHeapSize=(\d+)', vf)
    o['MaxHeapSize'] = int(m.group(1)) if m else None
    m = re.search(r'MaxDirectMemorySize=(\d+)', vf)
    o['MaxDirectMemorySize'] = int(m.group(1)) if m else 'unset(=heap)'
    ex = rd(os.path.join(R, 's', 'master-exit.txt')).split()
    o['master_exit_s'] = round((int(ex[1]) - tgo) / 1000, 1) if len(ex) > 1 and tgo else None
    o['master_up_at_end'] = 'MASTER ALIVE' in log
    mout = ''.join(rd(f) for f in glob.glob(os.path.join(R, 'logs', 'hbase-*-master-*.out')))
    mlog = ''.join(rd(f) for f in glob.glob(os.path.join(R, 'logs', 'hbase-*-master-*.log')))
    o['out_oom'] = [l.strip()[:160] for l in mout.splitlines()
                    if re.search(r'OutOfMemoryError|kill -9 \d|Dumping heap|Heap dump file', l)][:6]
    fat = [l[:300] for l in mlog.splitlines() if re.search(r'Run out of memory|exiting on OutOfMemoryError', l)]
    o['halt_line'] = fat[:2]
    m = re.search(r'\n(\S+ \S+ +\S+ +\[[^\]]+\] [^\n]*\n)(?:[^\n]*\n){0,3}?[^\n]*java\.lang\.OutOfMemoryError[^\n]*', mlog)
    oo = [i for i, l in enumerate(mlog.splitlines()) if 'java.lang.OutOfMemoryError' in l]
    if oo:
        L = mlog.splitlines()
        o['log_first_oom'] = [x[:250] for x in L[max(0, oo[0] - 1):oo[0] + 14]]
    warns = [l for l in mlog.splitlines() if 'master.MasterRpcServices: ' in l and 'warmup' not in l]
    o['warn_lines'] = len(warns)
    o['warn_first_last'] = [w[:140] + ' …' + w[-12:] for w in (warns[:1] + warns[-1:])] if warns else []
    att = sorted(glob.glob(os.path.join(R, 'attacker-*.log')))
    calls_ok = calls_err = 0
    errs = []
    for a in att:
        t = rd(a)
        calls_ok += len(re.findall(r'^CALL \d+ \d+ ok ', t, re.M))
        e = re.findall(r'^CALL \d+ \d+ (ERR [^\n]{0,160})', t, re.M)
        calls_err += len(e)
        errs += e[:2]
    o['calls_ok'], o['calls_err'], o['call_errs'] = calls_ok, calls_err, errs[:3]
    # jstat
    mx = mo = 0
    fgc = None
    for l in rd(os.path.join(R, 'jstat.log')).splitlines()[1:]:
        c = l.split()
        if len(c) < 17 or not re.match(r'^[0-9.]+$', c[0]):
            continue
        u = float(c[3]) + float(c[4]) + float(c[6]) + float(c[8])
        mx, mo = max(mx, u), max(mo, float(c[8]))
        fgc = c[15]
    o['jstat_max_used_MB'] = round(mx / 1024, 1)
    o['jstat_max_OU_MB'] = round(mo / 1024, 1)
    o['jstat_last_FGC'] = fgc
    for k in ('base', 'end'):
        try:
            o['live_heap_' + k] = json.load(open(os.path.join(R, 'live-heap-%s.json' % k)))['live_bytes']
        except Exception:
            o['live_heap_' + k] = None
    # NMT internal
    base = mxn = None
    for l in rd(os.path.join(R, 'direct.log')).splitlines():
        if not l.startswith('###'):
            continue
        try:
            d = json.loads(l.split(' ', 2)[2])
            v = d['nmt']['Internal']['committed']
        except Exception:
            continue
        base = base if base is not None else v
        mxn = max(mxn or 0, v)
    o['nmt_internal_delta_max'] = (mxn - base) if base is not None else None
    # K
    q = h = cq = 0
    for l in rd(os.path.join(R, 'k-poll.tsv')).splitlines()[1:]:
        c = l.split('\t')
        if len(c) < 7 or not c[0].isdigit():
            continue
        try:
            q = max(q, int(c[1])); h = max(h, int(c[2])); cq = max(cq, int(c[4]))
        except ValueError:
            pass
    o['K_max_queueSize'], o['max_active_prio_handlers'], o['callQueueTooBig'] = q, h, cq
    # GC log
    mp = re.search(r'master=(\d+)', log)
    mp = mp.group(1) if mp else 'x'
    g = rd(os.path.join(R, 'logs', 'gc-master-pid%s.log' % mp)) or rd(os.path.join(R, 'logs', 'gc-master.log'))
    if g:
        # last GC event before the exit
        ev = [l for l in g.splitlines() if re.match(r'^\d{4}-\d\d-\d\dT', l)]
        o['gc_last'] = [x[:230] for x in ev[-2:]]
    vm = rd(os.path.join(R, 'logs', 'master-vm-pid%s.log' % mp))
    if vm:
        L = vm.splitlines()
        oi = [i for i, l in enumerate(L) if 'java.lang.OutOfMemoryError' in l and 'LogFile' not in l]
        o['vm_oom'] = [re.sub('&quot;', '"', x) for x in L[oi[0]:oi[0] + 6] if x.startswith('#') or 'Dump' in x or 'Heap' in x][:5] if oi else []
        # the banner is printed by the VM Thread (VM_ReportJavaOutOfMemory), so its <writer> does not name the
        # throwing thread; the OOM thread and stack come from the D-hprof dumps.

    o['gc_full'] = len(re.findall(r'Full GC', g))
    o['gc_cmf'] = len(re.findall(r'concurrent mode failure', g))
    # probe
    ok_b = ok_a = er_b = er_a = 0
    for l in rd(os.path.join(R, 'probe.log')).splitlines():
        c = l.split()
        if len(c) < 2 or c[1] not in ('OK', 'ERR') or not tgo:
            continue
        before = int(c[0]) < tgo
        if c[1] == 'OK':
            ok_b += before; ok_a += not before
        else:
            er_b += before; er_a += not before
    o['probe'] = 'before OK %d ERR %d; after OK %d ERR %d' % (ok_b, er_b, ok_a, er_a)
    d = rd(os.path.join(R, 'master-dump.txt'))
    if d:
        sec = d.split('Recent regionserver aborts:', 1)[-1].split('\nLogs', 1)[0]
        o['rsFatals_kept'] = len(re.findall(r'reported a fatal error', sec))
        o['rsFatals_tail'] = [x[-90:] for x in re.findall(r'[^\n]*\|\d{3}-\d{2}\|[^\n]*|[^\n]*OOM-exp I-1[^\n]*', sec)][:2]
    h = rd(os.path.join(R, 'hprof-deleted.txt')).strip()
    if h:
        o['hprof'] = h
    return o


for r in sys.argv[1:]:
    print(json.dumps(one(r)))
