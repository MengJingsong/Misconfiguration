#!/usr/bin/env python3
"""Cluster-tier analysis, order 69 (B3f/B3g as amended A5-A9, 2026-12-10).

Usage: analyze_cluster.py <M-arm-dir> <P-arm-dir> <Pn-arm-dir> [<Pf-arm-dir>] [--short]
  --short: instcheck runs (no M2/P2 stats-line readings; those bands are skipped, not failed).

Inputs per arm dir (written by cluster-run.sh): rs.log.copy, marks.txt ('MARK <name> <epoch> <RS-log line count>'),
heap-<label>.json (jvm.py live-heap: live_bytes = histogram Total; classes.OnheapChunk.instances), jmx-server-<label>.json.
Nd/Ni from 'Allocating (data|index) MemStoreChunkPool ... max count X, initial count Y'; nd/ni from the
'(data|index) max count for chunks decreased from X to Y' lines in order (M: 0.25 then 0.1; P: 0.1).

Validity (a failed one gives 'not confirmed'):
  M: 'tuneOn=true'; data and index pools pre-filled (initial count == max count); no 'decreased' line before the
     first shrink mark; two data and two index 'decreased' lines; M0 count >= 0.9 (Nd+Ni); no heap-occupancy alarm line.
  P (A10): 'tuneOn=true'; data initial count 0; the data 'decreased' line before mark pe-start; memStoreSize < 1 MiB
     at P1 (JMX). Pn: data initial count 0; no 'decreased' line; memStoreSize < 1 MiB at Pn1.
Frozen bands:
  M-B1 M0 OnheapChunk in [Nd+Ni, Nd+Ni+5]
  M-B2 M1a, M1, M2 OnheapChunk within +-5 of M0
  M-B3 M1a, M1, M2 live bytes within +-32 MiB of M0
  M-B4 last 'data stats' line before mark stats-M2: current pool size in [nd2-5, nd2]; 'index stats': in [ni2-5, ni2]
  P-B5 Pn1 OnheapChunk in [195, 215] (Pn: no tuning, after load + flush the pool keeps every chunk)
  P-B6 P1, P2 OnheapChunk in [nd-10, nd+10]
  P-B7 P1 live bytes <= Pn1 live bytes - (Pn1 count - P1 count) x 2 MiB + 32 MiB
  P-B8 last 'data stats' line before mark stats-P2: current pool size in [nd-5, nd]
  M3 (re-increase to 0.4) and the Pf arm (filed order: load, shrink, flush) are recorded only.
Row mapping (B3g):
  refuted        M1 or M2 count <= M0 - 0.5 x ((Nd-nd2)+(Ni-ni2)), or live bytes drop >= 0.5 x the trimmed bytes
  not confirmed  any validity check fails or a reading is NA; or M flat (B2, B3) and P did not move
                 (Pn1 count <= nd, or P1 count > Pn1 - 0.5 x (Pn1 - nd), or P-B7 fails)
  confirmed      every band holds
  partial        otherwise
"""
import json
import os
import re
import sys

MB = 1024 * 1024
DATA = 2097152
INDEX = 209715
CH = 'org.apache.hadoop.hbase.regionserver.OnheapChunk'


def load(arm):
    log = open(os.path.join(arm, 'rs.log.copy'), errors='replace').read().splitlines()
    marks = {}
    for l in open(os.path.join(arm, 'marks.txt')):
        f = l.split()
        if len(f) == 4 and f[0] == 'MARK':
            marks[f[1]] = int(f[3])

    def heap(lab):
        p = os.path.join(arm, 'heap-%s.json' % lab)
        try:
            d = json.load(open(p))
            return int(d['live_bytes']), int(d['classes'][CH]['instances'])
        except Exception:
            return None

    def jmx(lab, attr):
        try:
            return int(json.load(open(os.path.join(arm, 'jmx-server-%s.json' % lab)))['beans'][0][attr])
        except Exception:
            return None
    return log, marks, heap, jmx


def pools(log):
    a = {}
    for l in log:
        m = re.search(r'Allocating (data|index) MemStoreChunkPool with chunk size .*?, max count (\d+), initial count (\d+)', l)
        if m:
            a[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return a


def changes(log, kind, word='decreased', start=0, end=None):
    out = []
    for i, l in enumerate(log[start:end], start):
        m = re.search(r'\b%s max count for chunks %s from (\d+) to (\d+)' % (kind, word), l)
        if m:
            out.append((i, int(m.group(1)), int(m.group(2))))
    return out


def stats_before(log, kind, end):
    v = None
    for l in log[:end]:
        m = re.search(r'\b%s stats \(chunk size=\d+\): current pool size=(\d+), created chunk count=(\d+)' % kind, l)
        if m:
            v = (int(m.group(1)), int(m.group(2)))
    return v


class Bands:
    def __init__(self):
        self.rows, self.miss, self.na = [], [], []

    def add(self, name, got, lo, hi, kind='band'):
        if got is None:
            st = 'NA'
            self.na.append(name)
        else:
            ok = lo <= got <= hi
            st = 'ok' if ok else 'MISS'
            if not ok:
                self.miss.append(name)
        self.rows.append((kind, name, got, '%s..%s' % (lo, hi) if lo != hi else str(lo), st))
        return st == 'ok'


def main(M, P, Pn, Pf, short):
    b = Bands()
    valid = True
    # ---------------- M
    log, marks, heap, jmx = load(M)
    tune_on = any('Starting, tuneOn=true' in l for l in log)
    pl = pools(log)
    Nd, Nd_init = pl.get('data', (None, None))
    Ni, Ni_init = pl.get('index', (None, None))
    first_shrink = marks.get('tune-0.25-0.3')
    dd = changes(log, 'data')
    di = changes(log, 'index')
    early = [x for x in dd + di if first_shrink is None or x[0] < first_shrink]
    alarm = any('above heap occupancy alarm watermark' in l for l in log)
    print('M: tuneOn=%s data(max,init)=%s index(max,init)=%s data-decreased=%s index-decreased=%s alarm=%s'
          % (tune_on, pl.get('data'), pl.get('index'), [x[1:] for x in dd], [x[1:] for x in di], alarm))
    vM = [('M tuneOn=true', tune_on), ('M pools pre-filled', Nd is not None and Ni is not None and Nd == Nd_init and Ni == Ni_init),
          ('M no decreased line before first shrink', not early and first_shrink is not None),
          ('M two data + two index decreased lines', len(dd) >= 2 and len(di) >= 2), ('M no heap-occupancy alarm', not alarm)]
    m0 = heap('M0')
    if m0 and Nd and Ni:
        vM.append(('M0 count >= 0.9 (Nd+Ni)', m0[1] >= 0.9 * (Nd + Ni)))
    for n, ok in vM:
        b.rows.append(('valid', n, ok, 'True', 'ok' if ok else 'FAIL'))
        valid &= bool(ok)
    flat = True
    refuted = False
    if Nd and Ni and len(dd) >= 2 and len(di) >= 2:
        nd2, ni2 = dd[1][2], di[1][2]
        trimmed_n = (Nd - nd2) + (Ni - ni2)
        trimmed_b = (Nd - nd2) * DATA + (Ni - ni2) * INDEX
        print('M: Nd=%d Ni=%d nd(0.25)=%d ni(0.25)=%d nd2=%d ni2=%d trimmed=%d chunks %.1f MiB'
              % (Nd, Ni, dd[0][2], di[0][2], nd2, ni2, trimmed_n, trimmed_b / MB))
        b.add('M-B1 M0 OnheapChunk', m0[1] if m0 else None, Nd + Ni, Nd + Ni + 5)
        labs = ['M1a', 'M1'] + ([] if short else ['M2'])
        for lab in labs:
            h = heap(lab)
            c = h[1] if h else None
            mb = round((h[0] - m0[0]) / MB, 2) if (h and m0) else None
            f1 = b.add('M-B2 %s OnheapChunk - M0' % lab, (c - m0[1]) if (c is not None and m0) else None, -5, 5)
            f2 = b.add('M-B3 %s live MiB - M0' % lab, mb, -32, 32)
            flat &= f1 and f2
            if lab in ('M1', 'M2') and h and m0:
                if c <= m0[1] - 0.5 * trimmed_n or (m0[0] - h[0]) >= 0.5 * trimmed_b:
                    refuted = True
        if not short:
            end = marks.get('stats-M2')
            sd = stats_before(log, 'data', end) if end else None
            si = stats_before(log, 'index', end) if end else None
            b.add('M-B4 data stats pool size', sd[0] if sd else None, nd2 - 5, nd2)
            b.add('M-B4 index stats pool size', si[0] if si else None, ni2 - 5, ni2)
        m3 = heap('M3')
        inc = changes(log, 'data', 'increased')
        b.rows.append(('recorded', 'M3 OnheapChunk / live MiB / data increased lines', (m3[1], round(m3[0] / MB, 1)) if m3 else None,
                       '-', str([x[1:] for x in inc])))
    else:
        valid = False
    # ---------------- P (A10): P = shrink on the empty pool, then load + flush; Pn = same load + flush, no tuning
    log, marks, heap, jmx = load(P)
    tune_on = any('Starting, tuneOn=true' in l for l in log)
    pl = pools(log)
    dd = changes(log, 'data')
    pes = marks.get('pe-start')
    ms1 = jmx('P1', 'memStoreSize')
    print('P: tuneOn=%s data(max,init)=%s data-decreased=%s (log line %s, pe-start line %s) memStoreSize@P1=%s'
          % (tune_on, pl.get('data'), [x[1:] for x in dd], dd[0][0] if dd else None, pes, ms1))
    vP = [('P tuneOn=true', tune_on), ('P data initial count 0', pl.get('data', (0, -1))[1] == 0),
          ('P data decreased line before PE start', bool(dd) and pes is not None and dd[0][0] < pes),
          ('P memStoreSize < 1 MiB at P1', ms1 is not None and ms1 < MB)]
    nlog, nmarks, nheap, njmx = load(Pn)
    npl = pools(nlog)
    ndd = changes(nlog, 'data')
    nms = njmx('Pn1', 'memStoreSize')
    print('Pn: data(max,init)=%s data-decreased=%s memStoreSize@Pn1=%s' % (npl.get('data'), [x[1:] for x in ndd], nms))
    vP += [('Pn data initial count 0', npl.get('data', (0, -1))[1] == 0), ('Pn no decreased line', not ndd),
           ('Pn memStoreSize < 1 MiB at Pn1', nms is not None and nms < MB)]
    for n, ok in vP:
        b.rows.append(('valid', n, ok, 'True', 'ok' if ok else 'FAIL'))
        valid &= bool(ok)
    moved = False
    pn1, p1 = nheap('Pn1'), heap('P1')
    b.add('P-B5 Pn1 OnheapChunk (no tuning)', pn1[1] if pn1 else None, 195, 215)
    if dd:
        nd = dd[0][2]
        print('P: nd=%d' % nd)
        labs = ['P1'] + ([] if short else ['P2'])
        for lab in labs:
            h = heap(lab)
            b.add('P-B6 %s OnheapChunk' % lab, h[1] if h else None, nd - 10, nd + 10)
        if pn1 and p1:
            lim = pn1[0] - (pn1[1] - p1[1]) * DATA + 32 * MB
            ok7 = b.add('P-B7 P1 live MiB <= limit', round(p1[0] / MB, 2), -1e18, round(lim / MB, 2))
            moved = pn1[1] > nd and p1[1] <= pn1[1] - 0.5 * (pn1[1] - nd) and ok7
        else:
            b.add('P-B7 P1 live MiB <= limit', None, 0, 0)
        if not short:
            end = marks.get('stats-P2')
            sd = stats_before(log, 'data', end) if end else None
            b.add('P-B8 data stats pool size', sd[0] if sd else None, nd - 5, nd)
    if Pf:
        flog, fmarks, fheap, fjmx = load(Pf)
        f0, f1 = fheap('Pf0'), fheap('Pf1')
        fdd = changes(flog, 'data')
        b.rows.append(('recorded', 'Pf (filed order) OnheapChunk Pf0 -> Pf1, decreased', (f0[1] if f0 else None, f1[1] if f1 else None),
                       '-', str([x[1:] for x in fdd])))
    for kind, name, got, exp, st in b.rows:
        print('  [%-8s] %-46s %-22s expect %-18s %s' % (kind, name, got, exp, st))
    if refuted:
        row = 'refuted'
    elif not valid or b.na:
        row = 'not confirmed'
    elif flat and not moved:
        row = 'not confirmed'
    elif not b.miss:
        row = 'confirmed'
    else:
        row = 'partial'
    print('CLUSTER TIER: %s  (valid=%s flat=%s control_moved=%s misses=%s na=%s)'
          % ({'refuted': 'Refuted', 'not confirmed': 'Not confirmed', 'confirmed': 'Confirmed', 'partial': 'Partial'}[row],
             valid, flat, moved, b.miss, b.na))


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    main(a[0], a[1], a[2], a[3] if len(a) > 3 else None, '--short' in sys.argv)
