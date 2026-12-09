#!/usr/bin/env python3
"""Frozen cluster-tier analysis for order 64 (B3f/B3g as amended, A6-A8).

usage: analyze_cluster.py <mode dir> <instcheck|run1>
Each arm dir (written by cluster-run.sh) holds run.log (ARM line with kind, C, NCELLS, T2FLUSH), readings.txt,
rs-conf.xml, rs-chunkpool-lines.txt, live-{B,N1,N2}.json (measure-lib live-heap), load-*.out, and for C2/C2CTL:
put-control.out, get-control.out, put-trigger.out/.rc, get-trigger.out, rs-out-oome.txt, hist-onheapchunk.txt.
Prints BAND lines (PASS/FAIL/NA), then VERDICT and EFFECT.
"""
import json, math, os, re, sys

MIB = 1024 * 1024
OC = 'org.apache.hadoop.hbase.regionserver.OnheapChunk'
ARMS = {'run1': ['C1-64K', 'C1-2M', 'C1-8M', 'C2', 'C2CTL'], 'instcheck': ['IC1', 'IC2b', 'IC3']}
TOL = {65536: 5, 2097152: 2, 8388608: 1}
bands = []


def band(bid, ok, value, expected, group):
    st = 'NA' if ok is None else ('PASS' if ok else 'FAIL')
    bands.append((bid, st, value, expected, group))


def read(p):
    try:
        if not os.path.exists(p) and os.path.exists(p + '.gz'):   # excerpts keep rs-conf.xml gzipped
            import gzip
            return gzip.open(p + '.gz', 'rt', errors='replace').read()
        return open(p, errors='replace').read()
    except Exception:
        return None


def conf(xml, key):
    if xml is None:
        return None
    m = re.search(r'<name>%s</name>\s*<value>([^<]*)</value>' % re.escape(key), xml)
    return m.group(1) if m else None


def readings(a):
    out = {}
    t = read(os.path.join(a, 'readings.txt')) or ''
    for line in t.splitlines():
        if not line.startswith('READING '):
            continue
        d = dict(re.findall(r'(\w+)=(\S+)', line))
        if 'label' in d:
            out[d['label']] = d
        if line.startswith('READING regions '):
            out['regions'] = d
    return out


def live(a, label):
    try:
        j = json.load(open(os.path.join(a, 'live-%s.json' % label)))
        return int(j['live_bytes']), int(j['classes'][OC]['instances'])
    except Exception:
        return None


def loaded(a, table, n):
    t = read(os.path.join(a, 'load-%s.out' % table)) or ''
    return re.search(r'^LOADED %d table=%s ' % (n, table), t, re.M) is not None


def i(x):
    try:
        return int(x)
    except Exception:
        return None


def arm_params(a):
    t = read(os.path.join(a, 'run.log')) or ''
    m = re.search(r'ARM \S+ kind=(\S+) C=(\d+) NCELLS=(\d+) T2FLUSH=(\d+)', t)
    return (m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))) if m else None


def c1(name, a, C, N, T2):
    g = name
    rc = read(os.path.join(a, 'rs-conf.xml'))
    band(g + '.conf chunksize', None if rc is None else conf(rc, 'hbase.hregion.memstore.mslab.chunksize') == str(C),
         conf(rc, 'hbase.hregion.memstore.mslab.chunksize'), C, 'validity')
    band(g + '.conf max.allocation', None if rc is None else conf(rc, 'hbase.hregion.memstore.mslab.max.allocation') == '32768',
         conf(rc, 'hbase.hregion.memstore.mslab.max.allocation'), 32768, 'validity')
    pl = read(os.path.join(a, 'rs-chunkpool-lines.txt')) or ''
    band(g + '.pool off (RS log)', 'data poolSizePercentage is less than 0' in pl, 'line present' if 'data poolSize' in pl else 'absent',
         'data poolSizePercentage is less than 0', 'validity')
    band(g + '.t1 loaded', loaded(a, 't1', N), 'LOADED', N, 'validity')
    band(g + '.t2 loaded', loaded(a, 't2', N), 'LOADED', N, 'validity')
    rd = readings(a)
    f1 = [i(rd.get(l, {}).get('flushes_t1')) for l in ('N1', 'N2')]
    band(g + '.t1 not flushed', None if None in f1 else f1 == [0, 0], f1, '[0, 0]', 'validity')
    B, N1, N2 = live(a, 'B'), live(a, 'N1'), live(a, 'N2')
    k = (C - 4) // 1000
    pred = -(-N // k)
    tol = TOL.get(C, max(1, math.ceil(0.005 * pred)))
    res = {'C': C, 'd1': None, 'bytes1': None}
    if B and N1:
        d1 = N1[1] - B[1]
        res['d1'], res['bytes1'] = d1, d1 * C
        band(g + '.dChunks t1 (N1-B)', abs(d1 - pred) <= tol, d1, '%d+-%d' % (pred, tol), 'core')
        lo, hi = 0.96 * N * 1000, 1.2 * N * 1000
        band(g + '.chunk bytes t1 (N1-B)*C', lo <= d1 * C <= hi, d1 * C, '[%d,%d]' % (lo, hi), 'core')
        dl = N1[0] - B[0]
        lo2, hi2 = d1 * C - 4 * MIB, d1 * C + 24 * MIB
        band(g + '.dLive t1 (N1-B)', lo2 <= dl <= hi2, dl, '[%d,%d]' % (lo2, hi2), 'core')
    else:
        for x in ('.dChunks t1 (N1-B)', '.chunk bytes t1 (N1-B)*C', '.dLive t1 (N1-B)'):
            band(g + x, None, 'NA', 'live-heap B,N1', 'core')
    fl2 = i(rd.get('N2', {}).get('flushes_t2'))
    need = max(1, int(N * 1000 // (1.5 * T2)))  # flushes overshoot the threshold (instcheck: +23 %); 50 % allowance
    band(g + '.t2 flushes (positive control)', None if fl2 is None else fl2 >= need, fl2, '>=%d' % need, 'pos')
    if N1 and N2:
        d2 = N2[1] - N1[1]
        bnd = math.ceil(T2 / (k * 1000)) + 1
        band(g + '.dChunks t2 (N2-N1) (positive control)', d2 <= bnd, d2, '<=%d' % bnd, 'pos')
    else:
        band(g + '.dChunks t2 (N2-N1) (positive control)', None, 'NA', 'live-heap N1,N2', 'pos')
    return res


def c2(name, a, C, kind):
    g = name
    rc = read(os.path.join(a, 'rs-conf.xml'))
    ma_exp = str(C) if kind == 'C2' else '262144'
    band(g + '.conf chunksize', None if rc is None else conf(rc, 'hbase.hregion.memstore.mslab.chunksize') == str(C),
         conf(rc, 'hbase.hregion.memstore.mslab.chunksize'), C, 'validity')
    band(g + '.conf max.allocation', None if rc is None else conf(rc, 'hbase.hregion.memstore.mslab.max.allocation') == ma_exp,
         conf(rc, 'hbase.hregion.memstore.mslab.max.allocation'), ma_exp, 'validity')
    pl = read(os.path.join(a, 'rs-chunkpool-lines.txt')) or ''
    band(g + '.pool on (RS log)', 'Allocating data MemStoreChunkPool' in pl, 'present' if 'Allocating data' in pl else 'absent',
         'Allocating data MemStoreChunkPool', 'validity')
    rd = readings(a)
    ctl = rd.get('control', {})
    band(g + '.control put ok, RS alive', None if not ctl else (ctl.get('rc') == '0' and ctl.get('rs_alive') == '1'),
         'rc=%s alive=%s' % (ctl.get('rc'), ctl.get('rs_alive')), 'rc=0 alive=1', 'ctl')
    gl = re.search(r'^GOTLEN c1 (-?\d+)', read(os.path.join(a, 'get-control.out')) or '', re.M)
    band(g + '.control cell read back', None if gl is None else int(gl.group(1)) == C - 1000 - 24,
         gl.group(1) if gl else None, C - 1024, 'ctl')
    tw = rd.get('trigger_watch', {})
    dead, dt = tw.get('rs_dead_epoch'), i(tw.get('dt'))
    ts = rd.get('trigger_shell', {})
    oome = read(os.path.join(a, 'rs-out-oome.txt'))
    hist = read(os.path.join(a, 'hist-onheapchunk.txt'))
    res = {'kind': kind, 'dead': dead not in (None, 'none'), 'trigger_ok': None}
    if kind == 'C2':
        band(g + '.trigger: RS dead within 60 s', None if not tw else (dt is not None and dt <= 60), 'dt=%s' % tw.get('dt'), '<=60', 'loop')
        band(g + '.trigger: OOME + kill -9 in RS .out', None if oome is None else
             ('java.lang.OutOfMemoryError' in oome and 'kill -9' in oome), 'present' if oome and 'OutOfMemoryError' in oome else 'absent',
             'OutOfMemoryError and kill -9', 'loop')
        put = read(os.path.join(a, 'put-trigger.out'))
        succ = put is not None and re.search(r'^Took [0-9.]+ seconds', put, re.M) is not None and ts.get('rc') == '0'
        # a shell killed after the RS died writes no rc file: that is 'not successful', not a missing reading
        band(g + '.trigger: put not successful', None if put is None else not succ,
             'rc=%s took=%s' % (ts.get('rc'), put is not None and 'Took' in put), 'no success', 'loop')
        res['trigger_ok'] = succ and not res['dead']
        cnt = [int(x) for x in re.findall(r'OnheapChunk instances=(\d+)', hist or '')]
        need = math.ceil(0.5 * 2 * 1024 * MIB / C)
        band(g + '.trigger: OnheapChunk in last pre-full-GC histogram', None if not cnt else cnt[-1] >= need,
             'last=%s of %d histograms' % (cnt[-1] if cnt else None, len(cnt)), '>=%d' % need, 'loop')
    else:
        band(g + '.trigger: RS alive', None if not tw else not res['dead'], 'dead_epoch=%s' % dead, 'none', 'ctl')
        band(g + '.trigger: put rc 0', None if not ts else ts.get('rc') == '0', ts.get('rc'), 0, 'ctl')
        gl = re.search(r'^GOTLEN r1 (-?\d+)', read(os.path.join(a, 'get-trigger.out')) or '', re.M)
        band(g + '.trigger cell read back', None if gl is None else int(gl.group(1)) == C - 2 - 24, gl.group(1) if gl else None, C - 26, 'ctl')
        a60 = rd.get('after60', {})
        band(g + '.RS alive after 60 s', None if not a60 else a60.get('rs_alive') == '1', a60.get('rs_alive'), 1, 'ctl')
        band(g + '.no OOME in RS .out', None if oome is None else 'OutOfMemoryError' not in oome, 'absent' if oome == '' else 'present', 'absent', 'ctl')
    return res


def main():
    md, mode = sys.argv[1], sys.argv[2]
    c1res, c2res = [], []
    for arm in ARMS[mode]:
        a = os.path.join(md, arm)
        p = arm_params(a)
        if p is None:
            band(arm + '.present', None, 'missing', 'arm dir with ARM line', 'validity')
            continue
        kind, C, N, T2 = p
        if kind == 'C1':
            c1res.append(c1(arm, a, C, N, T2))
        else:
            c2res.append(c2(arm, a, C, kind))
    if mode == 'run1':
        b = [r['bytes1'] for r in c1res if r['bytes1']]
        if len(b) == 3:
            band('X.chunk bytes t1 max/min over C', max(b) / min(b) <= 1.2, round(max(b) / min(b), 4), '<=1.2 (128 if bytes followed C)', 'core')
        else:
            band('X.chunk bytes t1 max/min over C', None, 'NA', '3 C1 arms', 'core')
    for bid, st, v, e, g in bands:
        print('BAND %-58s %-4s value=%s expected=%s group=%s' % (bid, st, v, e, g))
    nf = sum(b[1] == 'FAIL' for b in bands)
    nn = sum(b[1] == 'NA' for b in bands)
    print('SUMMARY pass=%d fail=%d na=%d' % (sum(b[1] == 'PASS' for b in bands), nf, nn))
    # B3g rows, refutation first
    d1 = [r['d1'] for r in c1res if r['d1'] is not None]
    ref1 = any(r['d1'] is not None and r['d1'] <= 1 for r in c1res) or (len(d1) >= 2 and len(set(r['C'] for r in c1res)) >= 2 and max(d1) / max(1, min(d1)) <= 1.5)
    ref2 = any(r['kind'] == 'C2' and r['trigger_ok'] for r in c2res)
    ctl_bad = any(b[1] != 'PASS' for b in bands if b[4] in ('pos', 'ctl', 'validity'))
    if ref1 or ref2:
        print('VERDICT Refuted (%s)' % ', '.join(x for x, f in (('C1: chunk memory follows C / one chunk', ref1), ('C2: edge put stored, RS up', ref2)) if f))
        print('EFFECT %s' % ('caps' if ref1 else 'does not cap'))
    elif nn:
        print('VERDICT Not confirmed (missing/NA reading)')
        print('EFFECT undetermined')
    elif ctl_bad:
        print('VERDICT Not confirmed (a validity check or control failed)')
        print('EFFECT undetermined')
    elif nf:
        print('VERDICT Partial (%d band(s) missed outside the refutation rows)' % nf)
        print('EFFECT undetermined')
    else:
        print('VERDICT Confirmed')
        print('EFFECT does not cap')


if __name__ == '__main__':
    main()
