#!/usr/bin/env python3
"""hbase:B11: one JSON line per run folder (readings for §3). Usage: summarize.py <run dir> [...]"""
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


def num(x):
    try:
        return float(x)
    except ValueError:
        return None


def one(R):
    o = {'run': os.path.basename(R)}
    log = rd(os.path.join(R, 'run.log'))
    m = re.search(r'ARM=(\S+) HEAP=(\S+) BUILD=(\S+) JFR=(\S+) HPROF=(\S+) STACK=(\S+)', log)
    if m:
        o['arm'], o['heap'], o['build'], o['jfr'], o['hprof'], o['stack'] = m.groups()
    m = re.search(r'T_GO=(\d+)', log)
    tgo = int(m.group(1)) if m else None
    vf = rd(os.path.join(R, 'rs-vmflags.txt'))
    for k in ('MaxHeapSize', 'MaxNewSize', 'MaxDirectMemorySize'):
        m = re.search(k + r'=(\d+)', vf)
        o[k] = int(m.group(1)) if m else None
    o['CMS'] = '+UseConcMarkSweepGC' in vf
    o['wal'] = (re.findall(r'Instantiating WALProvider of type (?:class )?(\S+)', rd(os.path.join(R, 'wal-provider.txt'))) or [None])[0]
    o['swapmax'] = rd(os.path.join(R, 'rs-swapmax.txt')).strip()
    ex = rd(os.path.join(R, 's', 'rs-exit.txt')).split()
    rs_exit = int(ex[1]) if len(ex) > 1 else None
    o['rs_exit_s_after_go'] = round((rs_exit - tgo) / 1000, 1) if rs_exit and tgo else None
    o['rs_gone_before_go'] = bool(rs_exit and tgo and rs_exit < tgo)
    o['rs_up_at_end'] = 'RS ALIVE at hold end' in log
    o['stack'] = [l.split(' ', 2)[2][:230] for l in log.splitlines() if re.search(r' (stack|scan \d|fillms|after flush|FILL|FLUSHED|COMPACTIONS|baseline)', l)]
    vm = ''.join(rd(f) for f in glob.glob(os.path.join(R, 'logs', 'rs-vm-pid*.log')))
    L = vm.splitlines()
    oi = [i for i, l in enumerate(L) if 'java.lang.OutOfMemoryError' in l and 'LogFile' not in l and 'OnOutOfMemoryError=' not in l]
    o['vm_oom'] = [re.sub('&quot;', '"', x)[:160] for x in L[oi[0]:oi[0] + 6] if x.startswith('#')][:4] if oi else []
    # clients
    puts = []
    burst = {}
    for f in sorted(glob.glob(os.path.join(R, 'client-*.log'))):
        t = rd(f)
        for mm in re.finditer(r'^(\d+) (T\d+ )?PUT (\d+) (OK|ERR) (?:region=\d+ )?start=(\d+) ms=(\d+)', t, re.M):
            puts.append((os.path.basename(f), (mm.group(2) or '').strip(), int(mm.group(3)), mm.group(4), int(mm.group(5)), int(mm.group(6))))
        d = re.findall(r'DONE ok=(\d+) err=(\d+)(?: MB=(\d+) s=([\d.]+) MBps=([\d.]+))?', t)
        if d:
            burst[os.path.basename(f)] = d[-1]
        pr = re.findall(r'PROGRESS ok=(\d+) err=(\d+) MB=(\d+) MBps=([\d.]+)', t)
        if pr and not d:
            burst[os.path.basename(f)] = ('progress',) + pr[-1]
    big = [p for p in puts if p[0] != 'x']
    o['puts_ok'] = sum(1 for p in big if p[3] == 'OK')
    o['puts_err'] = sum(1 for p in big if p[3] == 'ERR')
    o['put_ms'] = [p[5] for p in big if p[3] == 'OK'][:40]
    if rs_exit:
        before = [p for p in big if p[4] < rs_exit]
        o['puts_started_before_exit'] = len(before)
        o['puts_ok_before_exit'] = sum(1 for p in before if p[3] == 'OK' and p[4] + p[5] <= rs_exit)
        inflight = [p for p in big if p[4] <= rs_exit and (p[3] == 'ERR' or p[4] + p[5] > rs_exit)]
        o['puts_inflight_at_exit'] = ['%s %s#%d started %.1f s before exit' % (p[0], p[1], p[2], (rs_exit - p[4]) / 1000) for p in inflight][:6]
    o['clients'] = burst
    # jstat RS: columns Timestamp S0C S1C S0U S1U EC EU OC OU MC MU CCSC CCSU YGC YGCT FGC FGCT GCT
    mx = mo = 0.0
    oc = fgc = None
    for l in rd(os.path.join(R, 'jstat.log')).splitlines()[1:]:
        c = l.split()
        if len(c) < 17 or num(c[0]) is None:
            continue
        u = float(c[3]) + float(c[4]) + float(c[6]) + float(c[8])
        mx, mo = max(mx, u), max(mo, float(c[8]))
        oc, fgc = c[7], c[15]
    o['jstat_max_used_MB'] = round(mx / 1024, 1)
    o['jstat_max_OU_MB'] = round(mo / 1024, 1)
    o['jstat_OC_MB'] = round(float(oc) / 1024, 1) if oc else None
    o['jstat_last_FGC'] = fgc
    mo = mu = 0.0
    for l in rd(os.path.join(R, 'jstat-master.log')).splitlines()[1:]:
        c = l.split()
        if len(c) >= 17 and num(c[0]) is not None:
            mo = max(mo, float(c[8]))
            mu = max(mu, float(c[3]) + float(c[4]) + float(c[6]) + float(c[8]))
    o['master_max_OU_MB'] = round(mo / 1024, 1)
    o['master_max_used_MB'] = round(mu / 1024, 1)
    # K poll
    rows = [l.split('\t') for l in rd(os.path.join(R, 'k-poll.tsv')).splitlines()]
    if rows and rows[0][0] == 'epoch_ms':
        rows = [r for r in rows if not r[0].startswith('#')]
        hdr = [h.split('#')[-1] for h in rows[0]]
        mxv = {}
        for r in rows[1:]:
            for h, v in zip(hdr[1:], r[1:]):
                v = num(v) if v != 'NA' else None
                if v is not None and (tgo is None or int(r[0]) >= tgo):
                    mxv[h] = max(mxv.get(h, v), v)
        o['kpoll_max_after_go'] = {k: int(v) for k, v in mxv.items()}
    # GC log
    g = ''.join(rd(f) for f in glob.glob(os.path.join(R, 'logs', 'gc-rs-pid*.log')))
    o['gc_full'] = len(re.findall(r'Full GC', g))
    o['gc_cmf'] = len(re.findall(r'concurrent mode failure', g))
    ev = [l for l in g.splitlines() if re.match(r'^\d{4}-\d\d-\d\dT', l)]
    o['gc_last'] = [x[:200] for x in ev[-2:]]
    gm = ''.join(rd(f) for f in glob.glob(os.path.join(R, 'logs', 'gc-master-pid*.log')))
    o['master_gc_full'] = len(re.findall(r'Full GC', gm))
    # probe
    ok_b = ok_a = er_b = er_a = 0
    gap = 0
    last_ok = None
    for l in rd(os.path.join(R, 'probe.log')).splitlines():
        c = l.split()
        if len(c) < 2 or c[1] not in ('OK', 'ERR') or not tgo:
            continue
        t = int(c[0])
        before = t < tgo
        if c[1] == 'OK':
            ok_b += before; ok_a += not before
            if last_ok and not before:
                gap = max(gap, t - last_ok)
            last_ok = t
        else:
            er_b += before; er_a += not before
    o['probe'] = 'before OK %d ERR %d; after OK %d ERR %d; max OK gap after go %.1f s' % (ok_b, er_b, ok_a, er_a, gap / 1000)
    h = rd(os.path.join(R, 'hprof-deleted.txt')).strip()
    if h:
        o['hprof'] = h
    c = rd(os.path.join(R, 'census.txt')).strip().splitlines()
    if c:
        o['census'] = [x for x in c if x.startswith('  ') or x.startswith('TOTAL')]
    hi = rd(os.path.join(R, 'histo-end.txt'))
    m = re.search(r'Total\s+(\d+)\s+(\d+)', hi)
    if m:
        o['histo_end_live_bytes'] = int(m.group(2))
    return o


for r in sys.argv[1:]:
    print(json.dumps(one(r)))
