#!/usr/bin/env python3
"""Order 85 cluster-tier analysis (frozen with case-amended.md, A4 + A5 of 2026-12-10).

Usage: analyze_cluster.py <phase dir> <stalled arm> [...] --control <arm>
Each arm dir (written by cluster-run.sh) holds spec.txt ('ARM FRAC DELAY ROWS CLIENTS'), rs-heap-mxbean.json,
m1-poll.tsv, heap-a.json, heap-b.json, heap-c.json, b-meta.txt, counts.txt, limit-lines.txt, pe.out.
limit = (long)(float(MaxHeap) * float(frac)) as MemorySizeUtil computes it (frac 0.4 for 'default').
Frozen bands (A4): stalled arm: C1 JMX max memStoreHeapSize >= 0.95*limit; C2 JMX max <= limit + 64 MiB;
C3 'Blocking updates' lines >= 1 and last updatesBlockedTime > 0; C4 (live OnheapChunk(b) - OnheapChunk(a)) * 2 MiB in
[0.85*limit, limit + 64 MiB], NA unless (b) was read inside the plateau (no 'Unblocking updates' during the reading).
Control arm: C2 only.
Validity (A4): MaxHeap == 3,221,225,472; toobusy == 0, toomanywals == 0, toomanystorefiles == 0, oom == 0,
pe_finished_clients == clients, pe_recreated == 0, tuneOn=false, M1 blockedRequestCount max == 0, >= 10 valid M1
samples; stalled arms: coprocessor loaded.
Verdict (A5): any invalid arm -> Not confirmed; else any C2 FAIL or C4 FAIL high -> Refuted — does not cap; else any
C1/C3 FAIL -> Not confirmed; else any C4 FAIL low / NA -> Partial; else Confirmed — caps.
Prints 'VALID', 'BAND', 'REC' lines and 'CLUSTER-VERDICT <verdict> | <reasons>'.
"""
import json
import os
import struct
import sys

MIB = 1048576
CHUNK = 2 * MIB
XMX = 3221225472
CH = 'org.apache.hadoop.hbase.regionserver.OnheapChunk'


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def read(p):
    try:
        return open(p, errors='replace').read()
    except OSError:
        return ''


def kvfile(p):
    d = {}
    for ln in read(p).replace(' ', '\n').splitlines():
        if '=' in ln:
            k, v = ln.split('=', 1)
            d[k.strip()] = v.strip()
    return d


def heap(p):
    try:
        d = json.loads(read(p))
        return {'chunks': int(d['classes'][CH]['instances']), 'total': int(d['live_bytes']),
                'B': int(d['classes']['[B']['bytes'])}
    except (ValueError, KeyError, TypeError):
        return None


def m1(p):
    txt = read(p).splitlines()
    out = {'max_heap': None, 'n_valid': 0, 'n_na': 0, 'last_blocked': None, 'max_rtb': None}
    if not txt:
        return out
    hdr = txt[0].split('\t')

    def col(name):
        for i, h in enumerate(hdr):
            if h.endswith('#' + name):
                return i
        return None
    ih, ib, ir = col('memStoreHeapSize'), col('updatesBlockedTime'), col('blockedRequestCount')
    if ih is None:
        out['n_na'] = len(txt) - 1
        return out
    for ln in txt[1:]:
        f = ln.split('\t')
        try:
            v = int(f[ih])
        except (ValueError, IndexError):
            out['n_na'] += 1
            continue
        out['n_valid'] += 1
        out['max_heap'] = v if out['max_heap'] is None else max(out['max_heap'], v)
        try:
            out['last_blocked'] = int(f[ib])
        except (ValueError, IndexError, TypeError):
            pass
        try:
            r = int(f[ir])
            out['max_rtb'] = r if out['max_rtb'] is None else max(out['max_rtb'], r)
        except (ValueError, IndexError, TypeError):
            pass
    return out


def main(argv):
    if '--control' not in argv or len(argv) < 4:
        print(__doc__)
        return 2
    i = argv.index('--control')
    pdir, stalled, controls = argv[1], argv[2:i], argv[i + 1:]
    invalid, refuted, notconf, partial = [], [], [], []
    for arm in stalled + controls:
        a = os.path.join(pdir, arm)
        ctl = arm in controls
        why = []
        spec = read(os.path.join(a, 'spec.txt')).split()
        if len(spec) != 5:
            print('VALID %s bad no spec' % arm)
            invalid.append(arm)
            continue
        frac = 0.4 if spec[1] == 'default' else float(spec[1])
        clients = int(spec[4])
        try:
            j = json.loads(read(os.path.join(a, 'rs-heap-mxbean.json')))
            mx = int(j['HeapMemoryUsage.max'] if 'HeapMemoryUsage.max' in j else j['HeapMemoryUsage']['max'])
        except (ValueError, KeyError, TypeError):
            mx = None
        if mx != XMX:
            why.append('MaxHeap %s != %d' % (mx, XMX))
        limit = int(f32(f32(float(XMX)) * f32(frac)))
        c = kvfile(os.path.join(a, 'counts.txt'))
        for k, want in (('toobusy', '0'), ('toomanywals', '0'), ('toomanystorefiles', '0'), ('oom', '0'),
                        ('pe_finished_clients', str(clients)), ('pe_recreated', '0'), ('tuneon', 'tuneOn=false')):
            if c.get(k) != want:
                why.append('%s=%s' % (k, c.get(k)))
        if not ctl:
            try:
                if int(c.get('cp_loaded', '0')) < 1:
                    why.append('coprocessor not loaded')
            except ValueError:
                why.append('cp_loaded=NA')
        s = m1(os.path.join(a, 'm1-poll.tsv'))
        if s['n_valid'] < 10:
            why.append('M1 valid samples %d' % s['n_valid'])
        if s['max_rtb'] not in (0,):
            why.append('blockedRequestCount max %s' % s['max_rtb'])
        print('VALID %s %s %s' % (arm, 'bad' if why else 'ok', '; '.join(why) or '-'))
        if why:
            invalid.append(arm)
            continue
        jm = s['max_heap']
        up = limit + 64 * MIB
        ok2 = jm <= up
        print('BAND %s C2 %s JMX max memStoreHeapSize=%d <= limit+64MiB=%d (limit=%d, max/limit=%.4f)'
              % (arm, 'PASS' if ok2 else 'FAIL', jm, up, limit, jm / limit))
        if not ok2:
            refuted.append(arm + ':C2')
        if not ctl:
            ok1 = jm >= 0.95 * limit
            print('BAND %s C1 %s JMX max=%d >= 0.95*limit=%d' % (arm, 'PASS' if ok1 else 'FAIL', jm, 0.95 * limit))
            try:
                nb = int(c.get('blocking'))
            except (TypeError, ValueError):
                nb = None
            lb = s['last_blocked']
            ok3 = None if nb is None or lb is None else (nb >= 1 and lb > 0)
            print('BAND %s C3 %s blocking_lines=%s updatesBlockedTime_last=%s'
                  % (arm, {None: 'NA', True: 'PASS', False: 'FAIL'}[ok3], nb, lb))
            if not ok1 or ok3 is not True:
                notconf.append(arm)
            ha, hb = heap(os.path.join(a, 'heap-a.json')), heap(os.path.join(a, 'heap-b.json'))
            bm = kvfile(os.path.join(a, 'b-meta.txt'))
            inside = bm.get('unblocking_after') is not None and bm.get('unblocking_after') == bm.get('unblocking_before')
            if ha is None or hb is None or not inside:
                print('BAND %s C4 NA heap-a=%s heap-b=%s inside_plateau=%s' % (arm, ha is not None, hb is not None, inside))
                partial.append(arm + ':C4 NA')
            else:
                d = (hb['chunks'] - ha['chunks']) * CHUNK
                lo4, hi4 = 0.85 * limit, limit + 64 * MIB
                st = 'PASS' if lo4 <= d <= hi4 else 'FAIL'
                print('BAND %s C4 %s dChunkBytes=%d (%d chunks) in [%d, %d] (d/limit=%.4f)'
                      % (arm, st, d, hb['chunks'] - ha['chunks'], lo4, hi4, d / limit))
                if d > hi4:
                    refuted.append(arm + ':C4 high')
                elif d < lo4:
                    partial.append(arm + ':C4 low')
                print('REC %s heap-b dTotal=%d dB=%d dTotal/limit=%.4f' % (arm, hb['total'] - ha['total'],
                                                                         hb['B'] - ha['B'], (hb['total'] - ha['total']) / limit))
        ha, hc = heap(os.path.join(a, 'heap-a.json')), heap(os.path.join(a, 'heap-c.json'))
        if ha and hc:
            print('REC %s heap-c dChunks=%d (=%d B, /limit=%.4f) poolcap_pred=%d dTotal=%d'
                  % (arm, hc['chunks'] - ha['chunks'], (hc['chunks'] - ha['chunks']) * CHUNK,
                     (hc['chunks'] - ha['chunks']) * CHUNK / limit, int(0.9 * limit / CHUNK), hc['total'] - ha['total']))
        print('REC %s limit=%d jmx_max=%s blocking=%s unblocking=%s m1_valid=%d m1_na=%d updatesBlockedTime=%s'
              % (arm, limit, jm, c.get('blocking'), c.get('unblocking'), s['n_valid'], s['n_na'], s['last_blocked']))
    if invalid:
        v, why = 'Not confirmed', 'invalid arm(s) ' + ','.join(invalid)
    elif refuted:
        v, why = 'Refuted — does not cap', ','.join(refuted)
    elif notconf:
        v, why = 'Not confirmed', 'limit not reached / no block evidence in ' + ','.join(notconf)
    elif partial:
        v, why = 'Partial', ','.join(partial)
    else:
        v, why = 'Confirmed — caps', 'all bands pass in %d arms' % len(stalled + controls)
    print('CLUSTER-VERDICT %s | %s' % (v, why))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
